# Pipe

`pipe` chains plain functions left to right with `>>`, turning nested calls
like `f(g(h(x, y, z)))` into a flat pipeline:

```python
from pyfun import pipe, value

result = pipe(x, y, z) >> h >> g >> f >> value()
```

It is especially handy when chaining higher-order transformations such as
JAX's `grad`, `vmap` and `jit`:

```python
from functools import partial
from pyfun import pipe, value

grad_loss = (
    pipe(loss)
    >> partial(jax.grad, argnums=1)
    >> jax.vmap
    >> jax.jit
    >> value()
)
```

`value()` unwraps the final result, so `grad_loss` is the exact object
returned by `jax.jit`, not a wrapper.

## Starting a pipeline

`pipe` accepts any number of positional arguments:

| Call | Returns | Next `>>` step |
|---|---|---|
| `pipe(x)` | `Pipe[T]` | unary function, `tap(func)`, or `value()` |
| `pipe(x, y, ...)` | `PipeStart[*Ts]` | a function accepting those positional arguments |
| `pipe()` | `PipeStart[()]` | a zero-argument function |

After the first function runs, a `PipeStart` becomes a normal `Pipe[R]`, and
every later step takes a single argument.

## Right-hand side of `>>`

On a `Pipe[T]`, `>>` accepts:

| Right-hand side | Does |
|---|---|
| a unary function `f` | calls `f(v)` and wraps the result in a `Pipe` |
| `tap(func)` | calls `func(v)` for its side effect and keeps the `Pipe` |
| `value()` | ends the chain and returns the unwrapped `v` |

`tap` is the same marker used with [`Maybe`](maybe.md):

```python
from pyfun import pipe, tap, value

total = pipe(2, 3) >> add >> tap(print) >> (lambda n: n * 10) >> value()
```

`Pipe` deliberately has no `.value` attribute; `>> value()` is the one way to
unwrap the result and avoids wrapping the whole pipeline in parentheses.

## Keyword arguments

`pipe` takes positional arguments only so that the first step stays strictly
typed via `TypeVarTuple`. When a function needs keyword arguments (for example
`jax.grad(loss, argnums=1)`), bind them with `functools.partial`:

```python
pipe(loss) >> partial(jax.grad, argnums=1) >> jax.jit >> value()
```

## Typing

Each `>>` step joins only two types, so Pyright infers arbitrarily long chains
with no overload limit. `Pipe[T]` is covariant, matching `Some[T]` and
`Ok[T]`. Note that `tap(func)` leaves `func`'s parameter untyped (`Any`), just
as in `Maybe`.
