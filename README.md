# PyFun

Small, fully typed functional building blocks for Python: `Maybe` for values
that may be missing, `Result` for operations that can fail, `Iter` for
lazy, chainable iteration, and `pipe` for left-to-right function composition.

- **`Maybe[T]`** is `Some(value)` or `Nothing()`. Chain steps without a
  `None` check after each one.
- **`Result[T, F]`** is `Ok(value)` or `Fail(reason)`. The reason says what
  went wrong, and its type is part of the function's signature, so the type
  checker knows which failures can reach each point.
- **`Iter[T]`** wraps any iterable with lazy `map`, `filter`, `take`,
  `filter_map` and `tap`. Lookups such as `first` and `find` return a
  `Maybe`, and `all_some` / `all_ok` apply a function that can fail to every
  item.
- **`pipe`** chains plain functions left to right with `>>`, starting with one
  or more positional arguments and ending with `value()`.

Everything is written to pass Pyright in strict mode.

## Installation

PyFun needs Python 3.14 or later. It is published on PyPI as
`pyfun-zeromode` and imported as `pyfun`.

```bash
uv add pyfun-zeromode
```

or

```bash
pip install pyfun-zeromode
```

## Quick start

### Maybe

```python
import os
from pyfun import maybe_value, maybe_func

to_int = maybe_func(int, ValueError)     # Nothing() instead of ValueError

port = (
    maybe_value(os.environ.get("PORT"))  # Some("8080") or Nothing()
    .then(to_int)
    .filter(lambda p: p >= 1024)
    .or_default(8080)
)
```

Nested optional fields can be followed with `>>` and `it`, and `typed()`
makes the chain typed again:

```python
from pyfun import it, typed

eta = order.shipment >> it.tracking.eta >> typed(str)    # Maybe[str]
```

### Result

```python
from dataclasses import dataclass
from pyfun import Fail, FailReason, Ok, Result

@dataclass(frozen=True)
class ParseError(FailReason):
    raw: str

@dataclass(frozen=True)
class OutOfRange(FailReason):
    port: int

def parse_port(raw: str) -> Result[int, ParseError]:
    if raw.isdigit():
        return Ok(int(raw))
    return Fail(ParseError(raw, message=f"not a number: {raw!r}"))

def check_range(port: int) -> Result[int, OutOfRange]:
    return Ok(port).filter(
        lambda p: p >= 1024,
        lambda p: OutOfRange(p, message=f"port {p} is reserved"),
    )

def load_port(raw: str) -> Result[int, ParseError | OutOfRange]:
    return parse_port(raw).then(check_range)

match load_port("80"):
    case Ok(port):
        print(f"listening on {port}")
    case Fail(reason):
        print(f"bad port: {reason.message}")     # bad port: port 80 is reserved
```

Wrap code that raises with `result_func`. The exception is kept in the
reason, and `or_raise()` raises it again if you want to crash after all:

```python
from pathlib import Path
from pyfun import result_func

read_text = result_func(Path.read_text, OSError)
config = read_text(Path("config.toml")).or_default("")
```

### Iter

```python
from pyfun import Iter

Iter(range(10)).filter(lambda x: x % 2 == 0).map(lambda x: x * 10).take(3).to_list()
# [0, 20, 40]

Iter(["8080", "http", "443"]).filter_map(to_int).to_list()   # [8080, 443]
Iter(["8080", "443"]).all_ok(parse_port)                    # Ok([8080, 443])
Iter(["8080", "http"]).all_ok(parse_port)                   # Fail(ParseError(...))
Iter([1, 8, 12]).find(lambda x: x > 5)                      # Some(8)
```

`filter_map` keeps only the successful values, while `all_some` (for `Maybe`
functions) and `all_ok` (for `Result` functions) succeed only if every item
does, and stop at the first failure.

### Pipe

```python
from functools import partial
from pyfun import pipe, tap, value

# f(g(h(x, y, z))) written left to right
result = pipe(x, y, z) >> h >> tap(print) >> g >> f >> value()

# Higher-order transformations (e.g. JAX)
grad_loss = pipe(loss) >> partial(jax.grad, argnums=1) >> jax.vmap >> jax.jit >> value()
```

## Method names at a glance

`Maybe` and `Result` use the same names for the same ideas:

| Purpose | Maybe | Result, success side | Result, failure side |
|---|---|---|---|
| Transform the contents | `map` | `map` | `fail_as` |
| Chain a step that can fail | `then` | `then` | `recover` |
| Run a side effect | `tap` | `tap` | `tap_fail` |
| Get a plain value out | `or_none`, `or_default` | `or_default`, `or_raise` | `or_fail_reason` |

## Documentation

The full documentation is in [`docs/`](docs/):

- [Overview](docs/index.md)
- [Maybe guide](docs/maybe.md)
- [Result guide](docs/result.md)
- [Iter guide](docs/iter.md)
- [Pipe guide](docs/pipe.md)
- API reference for [`pyfun.maybe`](docs/reference/maybe.md),
  [`pyfun.result`](docs/reference/result.md),
  [`pyfun.iter`](docs/reference/iter.md) and
  [`pyfun.pipe`](docs/reference/pipe.md), generated from the docstrings when
  the site is built

To browse the documentation as a website, with the generated API reference:

```bash
uv run --group docs mkdocs serve
```

then open <http://127.0.0.1:8000>.

The reasoning behind the API, including the alternatives that were
considered, is in [`design-docs/design_discussions.md`](design-docs/design_discussions.md).

## Development

```bash
uv sync                                    # install the package and dev tools
uv run pytest                              # run the tests
uvx pyright src                            # type-check
uv run --group docs mkdocs build --strict  # build the docs into site/
```

### Releasing

`release.py` bumps the version in `pyproject.toml`, commits it, creates a
`v<version>` tag and pushes both. It refuses to run with uncommitted changes
or if the tag or PyPI release already exists.

```bash
uv run release.py 1.4.0
```

Pushing the tag triggers the GitHub Actions workflow in
`.github/workflows/publish.yml`, which builds the package and publishes it to
PyPI.

## License

MIT. See [LICENSE](LICENSE).
