# Result

`Result[T, F]` is the outcome of an operation that can fail. It is either
`Ok(value)` or `Fail(reason)`:

```python
type Result[T, F: FailReason = FailReason] = Ok[T] | Fail[F]
```

Unlike `Maybe`, a failure carries a reason that says what went wrong. The
reason's type is part of the Result's type, so Pyright knows which failures
a function can return.

## Failure reasons

Every reason is a `FailReason` or a subclass of it. A `FailReason` has a
`message`, an optional `code`, an optional `cause` (an earlier reason it
wraps), and an optional `exception` it came from.

Use `FailReason` directly for failures that callers only log or pass on.
Subclass it for failures that callers need to tell apart. Subclasses must
also be frozen dataclasses, and can add their own fields:

```python
from dataclasses import dataclass
from pyfun import FailReason

@dataclass(frozen=True)
class ParseError(FailReason):
    raw: str

@dataclass(frozen=True)
class OutOfRange(FailReason):
    port: int
    lo: int = 1024
    hi: int = 65_535
```

The base fields are keyword-only, so the subclass's own fields come first:

```python
ParseError("abc", message="not a number: 'abc'")
```

## Creating a Result

Return `Ok` or `Fail` from your own functions:

```python
from pyfun import Ok, Fail, Result

def parse_port(raw: str) -> Result[int, ParseError]:
    if raw.isdigit():
        return Ok(int(raw))
    return Fail(ParseError(raw, message=f"not a number: {raw!r}"))
```

`result_func` turns a function that raises into one that gives a `Fail`. Only
the exception types you list are caught, and the exception is kept in the
reason so its traceback is not lost:

```python
from pyfun import result_func

read_text = result_func(Path.read_text, OSError)
read_text(Path("config.toml"))    # Ok("...") or Fail(FailReason(...))
```

`result_value` converts a value that may be an exception into a Result.

## The success side

| Method | The function returns | Use it for |
|---|---|---|
| `map(func)` | a plain value | a step that cannot fail |
| `then(func)` | a `Result` | a step that can fail itself |
| `filter(pred, fail_reason)` | `bool`, and a reason | failing values that do not pass a check |
| `tap(func)` | anything (ignored) | logging or debugging |

These only run on an `Ok`; a `Fail` passes through unchanged. The failure
types of the steps add up:

```python
def check_range(port: int) -> Result[int, OutOfRange]:
    return Ok(port).filter(
        lambda p: 1024 <= p <= 65_535,
        lambda p: OutOfRange(p, message=f"port {p} out of range"),
    )

def load_port(raw: str) -> Result[int, ParseError | OutOfRange]:
    return parse_port(raw).then(check_range)
```

Unlike `Maybe.map`, `Result.map` does not treat `None` specially: a function
that returns `None` gives `Ok(None)`, because `None` is a normal success value
for many operations.

## The failure side

| Method | The function receives | Gives |
|---|---|---|
| `fail_as(func)` | the reason, returns a new reason | always a `Fail` |
| `recover(func)` | the reason, returns a `Result` | an `Ok` or a `Fail` |
| `tap_fail(func)` | the reason (return value ignored) | the same `Fail` |

These only run on a `Fail`; an `Ok` passes through unchanged.

Use `fail_as` to add context as a failure moves up, or to turn a lower
layer's reason into one that suits your callers. Keep the original as the
`cause`:

```python
def load_config(path: Path) -> Result[str]:
    return read_text(path).fail_as(
        lambda r: FailReason(message=f"cannot load config {path}", cause=Some(r))
    )
```

Use `recover` to try something else:

```python
config = load_config(path).recover(lambda r: load_config(DEFAULT_PATH))
```

## Getting a value out

| Method | On `Ok(v)` | On `Fail(r)` | Typed as |
|---|---|---|---|
| `or_default(d)` | `v` | `d` | `T \| D` |
| `or_fail_reason()` | `v` | `r` | `T \| F` |
| `or_raise()` | `v` | raises | `T` |

`or_raise` raises the original exception again if the reason came from one,
for example through `result_func`. Otherwise it raises `RuntimeError`.

## Matching on failures

To handle each failure type, match in two steps. Pyright checks that every
reason type is handled:

```python
def describe(raw: str) -> str:
    match load_port(raw):
        case Ok(port):
            return f"port {port}"
        case Fail(reason):
            match reason:
                case ParseError(raw=bad):
                    return f"{bad!r} is not a number"
                case OutOfRange(port=p, lo=lo, hi=hi):
                    return f"{p} is not in {lo}..{hi}"
```

!!! note
    Pyright does not treat a single `match` with nested patterns, such as
    `case Fail(ParseError())` and `case Fail(OutOfRange())`, as covering every
    case. Use the two-step form above.

## Typing notes

`Ok` and `Fail` are covariant, so a specific Result is accepted where a more
general one is expected:

```python
def log_result(r: Result[object]) -> None: ...

log_result(load_port("80"))    # Result[int, ParseError | OutOfRange] is fine
```
