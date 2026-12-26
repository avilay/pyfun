"""Left-to-right function composition: `pipe(x, y, z) >> h >> g >> f >> value()`.

`pipe(x)` wraps a single value in a `Pipe`, and `pipe(x, y, z)` collects
multiple positional arguments in a `PipeStart` for the first function. Chain
unary functions with `>>`, run side effects with `tap(func)`, and unwrap the
final result with `value()`.
"""

from collections.abc import Callable
from typing import Any, Final, cast, final, overload

from pyfun.maybe import _Tap  # pyright: ignore[reportPrivateUsage]


class _Value:
    """Marker made by `value()`."""


def value() -> _Value:
    """Marker for `>>` that ends a `pipe` chain and returns the unwrapped value.

    ```python
    result = pipe(x, y, z) >> h >> g >> f >> value()
    ```
    """
    return _Value()


@final
class Pipe[T]:
    """Holds a value inside a left-to-right `>>` pipeline.

    Create one with `pipe(x)`, or by feeding a `PipeStart` into its first
    function with `>>`. End the pipeline with `>> value()` to get the raw
    value back out.
    """

    __slots__ = ("_value",)

    def __init__(self, value: T) -> None:
        self._value: Final = value

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, Pipe) and self._value == cast(Pipe[object], other)._value
        )

    def __hash__(self) -> int:
        return hash((Pipe, self._value))

    def __repr__(self) -> str:
        return f"Pipe({self._value!r})"

    @overload
    def __rshift__(self, rhs: _Tap) -> Pipe[T]: ...

    @overload
    def __rshift__(self, rhs: _Value) -> T: ...

    @overload
    def __rshift__[U](self, rhs: Callable[[T], U]) -> Pipe[U]: ...

    def __rshift__(self, rhs: Any) -> Any:
        """The `>>` operator.

        Depending on the right-hand side, `p >> rhs` means:

        | rhs | Effect |
        |---|---|
        | a unary function `f` | `Pipe(f(value))` |
        | `tap(func)` | calls `func(value)` and returns `self` |
        | `value()` | returns the unwrapped `value` |
        """
        if isinstance(rhs, _Tap):
            rhs.func(self._value)
            return self
        elif isinstance(rhs, _Value):
            return self._value
        else:
            return Pipe(rhs(self._value))


@final
class PipeStart[*Ts]:
    """Holds multiple positional arguments for the first function in a `pipe`.

    Created by `pipe(x, y, ...)` when more than one argument is given. Feed it
    into a function accepting those arguments with `>>` to obtain a `Pipe` of
    the result.
    """

    __slots__ = ("_args",)

    def __init__(self, *args: *Ts) -> None:
        self._args: Final = args

    def __repr__(self) -> str:
        args = ", ".join(repr(a) for a in self._args)
        return f"PipeStart({args})"

    def __rshift__[R](self, rhs: Callable[[*Ts], R]) -> Pipe[R]:
        """Calls `rhs` with the stored positional arguments and wraps the result."""
        return Pipe(rhs(*self._args))


@overload
def pipe[T](arg: T, /) -> Pipe[T]: ...


@overload
def pipe[*Ts](*args: *Ts) -> PipeStart[*Ts]: ...


def pipe(*args: Any) -> Any:
    """Starts a left-to-right `>>` pipeline.

    A single argument returns a `Pipe` that can be chained with unary functions,
    `tap(func)`, and ended with `value()`. Multiple positional arguments return
    a `PipeStart` that passes them to the first function on `>>`.

    For functions that need keyword arguments (such as `jax.grad(loss, argnums=1)`),
    use `functools.partial`:

    ```python
    from functools import partial
    from pyfun import pipe, tap, value

    grad_loss = (
        pipe(loss)
        >> partial(jax.grad, argnums=1)
        >> jax.vmap
        >> jax.jit
        >> value()
    )

    total = pipe(2, 3) >> add >> (lambda n: n * 10) >> tap(print) >> value()
    ```
    """
    if len(args) == 1:
        return Pipe(args[0])
    return PipeStart(*args)
