# PyFun

PyFun gives Python small, fully typed building blocks for missing values,
failures, lazy iteration and function composition:

- [`Maybe`](maybe.md): a value that may be missing, `Some(value)` or `Nothing()`.
- [`Result`](result.md): the outcome of an operation that can fail, `Ok(value)`
  or `Fail(reason)`, where the reason says what went wrong.
- [`Iter`](iter.md): chainable, lazy iteration whose lookups return a `Maybe`
  and whose `all_some` / `all_ok` apply a function that can fail to every item.
- [`Pipe`](pipe.md): left-to-right function composition with `>>`, ending with
  `value()`.

All four are fully typed. They are written to be checked with Pyright in
strict mode, and the type checker tracks which values and failure reasons can
reach each point in a chain.

## Installation

PyFun needs Python 3.14 or later.

```bash
uv add pyfun-zeromode
```

The package is imported as `pyfun`:

```python
from pyfun import Maybe, Some, Nothing, Result, Ok, Fail, FailReason
```

## A quick look

A `Maybe` chain stops at the first missing value:

```python
from pyfun import maybe_value

port = (
    maybe_value(os.environ.get("PORT"))
    .then(to_int)                       # to_int returns Maybe[int]
    .filter(lambda p: p >= 1024)
    .or_default(8080)
)
```

A `Result` chain stops at the first failure, and keeps track of why:

```python
def load_port(raw: str) -> Result[int, ParseError | OutOfRange]:
    return parse_port(raw).then(check_range)

match load_port("80"):
    case Ok(port):
        print(f"listening on {port}")
    case Fail(reason):
        print(f"bad port: {reason.message}")
```

## Method names

The two types use the same names for the same ideas:

| Purpose | Maybe | Result, success side | Result, failure side |
|---|---|---|---|
| Transform the contents | `map` | `map` | `fail_as` |
| Chain a step that can fail | `then` | `then` | `recover` |
| Run a side effect | `tap` | `tap` | `tap_fail` |
| Get a plain value out | `or_none`, `or_default` | `or_default`, `or_raise` | `or_fail_reason` |
