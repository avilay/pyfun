# Maybe

`Maybe[T]` is a value of type `T` that may be missing. It is either
`Some(value)` or `Nothing()`:

```python
type Maybe[T] = Some[T] | Nothing[T]
```

Use it instead of `T | None` when you want to chain several steps that can
each come up empty, without checking for `None` after every one.

## Creating a Maybe

```python
from pyfun import Some, Nothing, maybe_value, maybe_func

Some(42)                               # holds 42
Nothing()                              # holds nothing
maybe_value(os.environ.get("PORT"))    # Some(...) or Nothing() if unset
```

`maybe_func` turns a function that raises into one that gives `Nothing()`.
Only the exception types you list are caught. A `None` result also gives
`Nothing()`, so it suits functions that report "not found" either way:

```python
to_int = maybe_func(int, ValueError)
to_int("42")     # Some(42)
to_int("abc")    # Nothing()

match_ = maybe_func(re.match, re.error)
match_("[0-9]+", "abc")    # Nothing(): no match, re.match returned None
match_(r"(", "abc")      # Nothing(): bad pattern, re.match raised re.error
```

## Transforming and chaining

| Method | The function returns | Use it for |
|---|---|---|
| `map(func)` | a plain value, or `None` | a step that cannot fail, or returns `None` when it has nothing |
| `then(func)` | a `Maybe` | a step that can give `Nothing()` itself |
| `filter(pred)` | `bool` | dropping values that fail a check |
| `tap(func)` | anything (ignored) | logging or debugging in the middle of a chain |

Once a step gives `Nothing()`, every later step is skipped.

```python
def parse_date(text: str) -> Maybe[date]: ...

due = (
    maybe_value(form.get("due"))       # Maybe[str]
    .map(str.strip)
    .filter(lambda s: s != "")
    .then(parse_date)                  # Maybe[date]
    .tap(lambda d: log.debug("due %s", d))
)
```

`map` turns a `None` result into `Nothing()`, so functions such as `dict.get`
work directly:

```python
Some(config).map(lambda c: c.get("port"))    # Maybe[int]
```

## Getting a value out

| Method | On `Some(v)` | On `Nothing()` | Typed as |
|---|---|---|---|
| `or_none()` | `v` | `None` | `T \| None` |
| `or_default(d)` | `v` | `d` | `T \| D` |

Or match on the variants:

```python
match due:
    case Some(d):
        print(f"due on {d}")
    case Nothing():
        print("no due date")
```

## The `>>` operator

`>>` is a shorter way to write a chain. With a function on the right, it
means `then`:

```python
due = maybe_value(form.get("due")) >> parse_date
```

`it` stands for the value inside the Maybe and follows attributes and method
calls. A step that gives `None` turns the chain into `Nothing()`, and a step
that gives a `Maybe` is not wrapped again, so nested optional fields are easy
to walk:

```python
from pyfun import it

eta = order.shipment >> it.tracking.eta    # Maybe[Any]
```

Pyright cannot see through `it`, so the result is typed `Maybe[Any]`. Add
`typed(kind)` to check the value's class and make the chain typed again:

```python
from pyfun import typed

eta = order.shipment >> it.tracking.eta >> typed(str)                  # Maybe[str]
due = order.shipment >> it.tracking.eta >> typed(str) >> parse_date    # Maybe[date]
```

`typed` raises `TypeError` if the value is not an instance of `kind`, because
that means the path or the data is not what the code expects. A `Nothing()`
passes through without a check. The check uses `isinstance`, so `kind` must be
a plain class: `typed(list)` works, but `typed(list[int])` fails when the
check runs.

The markers `tap()`, `or_none()` and `or_default()` let a `>>` chain run a
side effect or end without parentheses:

```python
from pyfun import tap, or_default

port = maybe_value(os.environ.get("PORT")) >> to_int >> tap(print) >> or_default(8080)
```

## Equality

Two `Some`s are equal when their values are equal. All `Nothing`s are equal
to each other, whatever their type parameter, just as `[] == []` whatever the
list was declared to hold. Both variants are hashable if their contents are.
