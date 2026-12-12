"""A value that may be missing: `Maybe[T] = Some[T] | Nothing[T]`.

`Some(value)` holds a value and `Nothing()` holds none. Chain steps with
methods such as `map` and `then`; once a step gives `Nothing()`, the later
steps are skipped. Get a plain value back out with `or_none` or `or_default`.

The `>>` operator offers a shorter form: `m >> func` is `m.then(func)`,
`m >> it.a.b` follows attributes, `typed(kind)` makes the chain typed again
after `it`, and the markers `tap()`, `or_none()` and `or_default()` end or
extend a chain without parentheses.
"""

from functools import wraps
from typing import Any, Callable, Final, Never, cast, final, overload

type Func = Callable[[Any], object]
"""A one-argument function whose types are not checked."""


def _lift(v: object) -> Maybe[Any]:
    """Wraps v in a Maybe: a Maybe stays as it is, None becomes Nothing()."""
    if isinstance(v, (Some, Nothing)):
        return v  # pyright: ignore[reportUnknownVariableType]
    return Some(v) if v is not None else Nothing()


class _Path:
    """Attribute accesses and calls recorded by `it`, replayed by `>>`.

    Names that _Path itself uses (`_run` and `_steps`) cannot be reached
    through `it`.
    """

    def __init__(self, steps: tuple[Func, ...] = ()):
        self._steps = steps

    def __getattr__(self, name: str) -> _Path:
        if name.startswith("__") and name.endswith("__"):
            raise AttributeError(name)
        return _Path((*self._steps, lambda v: getattr(v, name)))

    def __call__(self, *args: Any, **kwargs: Any) -> _Path:
        return _Path((*self._steps, lambda f: f(*args, **kwargs)))

    def _run(self, m: Maybe[Any]) -> Maybe[Any]:
        """Applies each step to m in order, stopping at the first Nothing()."""
        for step in self._steps:
            m = m.then(lambda v: _lift(step(v)))
        return m


it = _Path()
"""Stands for the value inside a Maybe, for use on the right of `>>`.

`m >> it.a.b()` gets attribute `a` of the value, then calls its method `b`.
Each step that gives `None` turns the chain into `Nothing()`, and a step that
gives a `Maybe` is used as it is rather than wrapped again. The result is
typed `Maybe[Any]`, so type checking stops at `it`; follow it with
`typed(kind)` to make the chain typed again.

```python
eta = order.shipment >> it.tracking.eta                 # Maybe[Any]
eta = order.shipment >> it.tracking.eta >> typed(str)   # Maybe[str]
```
"""


class _Tap:
    """Marker made by `tap()`."""

    def __init__(self, func: Callable[[Any], object]):
        self.func = func


def tap(func: Callable[[Any], object]) -> _Tap:
    """Marker for `>>` that calls func with the value, like `Some.tap`.

    `m >> tap(func)` is `m.tap(func)`. func's parameter is not type checked.

    ```python
    port = read_port() >> tap(print) >> or_default(8080)
    ```
    """
    return _Tap(func)


class _OrDefault[D]:
    """Marker made by `or_default()`."""

    def __init__(self, default: D):
        self.default = default


def or_default[D](default: D) -> _OrDefault[D]:
    """Marker for `>>` that ends a chain like `Some.or_default`.

    `m >> or_default(d)` is `m.or_default(d)`: the value, or d if there is none.
    """
    return _OrDefault(default)


class _OrNone:
    """Marker made by `or_none()`."""


def or_none() -> _OrNone:
    """Marker for `>>` that ends a chain like `Some.or_none`.

    `m >> or_none()` is `m.or_none()`: the value, or None if there is none.
    """
    return _OrNone()


@final
class Some[T]:
    """The variant of Maybe that holds a value.

    Match on it with `case Some(value):`. Two Somes are equal when their
    values are equal.
    """

    __slots__ = ("_value",)
    __match_args__ = ("_value",)

    def __init__(self, value: T):
        self._value: Final = value

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, Some) and self._value == cast(Some[object], other)._value
        )

    def __hash__(self) -> int:
        return hash((Some, self._value))

    def __repr__(self) -> str:
        return f"Some({self._value!r})"

    def map[U](self, func: Callable[[T], U | None]) -> Maybe[U]:
        """Applies func to the value.

        Gives `Some` of the result, or `Nothing()` if func returns None, so
        functions such as `dict.get` can be used directly. For a function
        that returns a Maybe, use `then` instead.

        ```python
        Some({"port": 80}).map(lambda d: d.get("port"))    # Some(80)
        Some({}).map(lambda d: d.get("port"))              # Nothing()
        ```
        """
        return maybe_value(func(self._value))

    def then[U](self, func: Callable[[T], Maybe[U]]) -> Maybe[U]:
        """Calls func with the value and gives func's result.

        Use it for a next step that can itself give `Nothing()`.

        ```python
        Some("2026-12-12").then(parse_date)    # Some(date(2026, 12, 12))
        ```
        """
        return func(self._value)

    def filter(self, pred: Callable[[T], bool]) -> Maybe[T]:
        """Keeps the value if pred returns True, otherwise gives Nothing()."""
        return self if pred(self._value) else Nothing()

    def tap(self, func: Callable[[T], object]) -> Some[T]:
        """Calls func with the value for its side effect and returns self.

        Use it for logging or debugging in the middle of a chain. func's
        return value is ignored.
        """
        func(self._value)
        return self

    def or_none(self) -> T:
        """Returns the value. On a `Maybe[T]` the result is typed `T | None`."""
        return self._value

    def or_default[D](self, default: D) -> T | D:
        """Returns the value; default is not used.

        On a `Maybe[T]` the result is typed `T | D`.
        """
        return self._value

    @overload
    def __rshift__(self, rhs: _Path) -> Maybe[Any]: ...

    @overload
    def __rshift__(self, rhs: _Tap) -> Maybe[T]: ...

    @overload
    def __rshift__(self, rhs: _OrNone) -> T: ...

    @overload
    def __rshift__[D](self, rhs: _OrDefault[D]) -> T | D: ...

    @overload
    def __rshift__[U](self, rhs: Callable[[T], Maybe[U]]) -> Maybe[U]: ...

    def __rshift__(self, rhs: Any) -> Any:
        """The `>>` operator.

        Depending on the right-hand side, `m >> rhs` means:

        | rhs | Same as |
        |---|---|
        | a function returning a Maybe | `m.then(rhs)` |
        | `it.a.b` | following the path on the value |
        | `tap(func)` | `m.tap(func)` |
        | `or_none()` | `m.or_none()` |
        | `or_default(d)` | `m.or_default(d)` |
        """
        if isinstance(rhs, _Path):
            return rhs._run(self)  # pyright: ignore[reportPrivateUsage]
        elif isinstance(rhs, _Tap):
            return self.tap(rhs.func)
        elif isinstance(rhs, _OrNone):
            return self.or_none()
        elif isinstance(rhs, _OrDefault):
            return self.or_default(cast(_OrDefault[object], rhs).default)
        else:
            return self.then(rhs)


@final
class Nothing[T]:
    """The variant of Maybe that holds no value.

    Match on it with `case Nothing():`. Every method skips its function and
    gives `Nothing()` or the fallback. All Nothings are equal, whatever their
    type parameter.
    """

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Nothing)

    def __hash__(self) -> int:
        return hash(Nothing)

    def __repr__(self) -> str:
        return "Nothing()"

    def map[U](self, func: Callable[[Never], U | None]) -> Nothing[U]:
        """Gives Nothing(); func is not called."""
        return Nothing()

    def then[U](self, func: Callable[[Never], Maybe[U]]) -> Nothing[U]:
        """Gives Nothing(); func is not called."""
        return Nothing()

    def filter(self, pred: Callable[[Never], object]) -> Nothing[T]:
        """Returns self; pred is not called."""
        return self

    def tap(self, func: Callable[[Never], object]) -> Nothing[T]:
        """Returns self; func is not called."""
        return self

    def or_none(self) -> None:
        """Returns None."""
        return None

    def or_default[D](self, default: D) -> D:
        """Returns default."""
        return default

    @overload
    def __rshift__(self, rhs: _Path) -> Maybe[Any]: ...

    @overload
    def __rshift__(self, rhs: _Tap) -> Maybe[T]: ...

    @overload
    def __rshift__(self, rhs: _OrNone) -> None: ...

    @overload
    def __rshift__[D](self, rhs: _OrDefault[D]) -> D: ...

    @overload
    def __rshift__[U](self, rhs: Callable[[Never], Maybe[U]]) -> Nothing[U]: ...

    def __rshift__(self, rhs: Any) -> Any:
        """The `>>` operator, see `Some.__rshift__`.

        `or_none()` gives None and `or_default(d)` gives d; anything else
        gives `Nothing()` without being called.
        """
        if isinstance(rhs, _OrNone):
            return None
        elif isinstance(rhs, _OrDefault):
            return cast(_OrDefault[object], rhs).default
        else:
            return Nothing[Never]()


type Maybe[T] = Some[T] | Nothing[T]
"""A value of type T that may be missing: either `Some[T]` or `Nothing[T]`."""


def maybe_value[T](optval: T | None) -> Maybe[T]:
    """Converts an optional value: None becomes Nothing(), anything else Some.

    ```python
    maybe_value(os.environ.get("PORT"))    # Maybe[str]
    ```
    """
    return Some(optval) if optval is not None else Nothing()


def maybe_func[**P, R](
    func: Callable[P, R | None],
    at_least_one_exception: type[Exception],
    *other_exceptions: type[Exception],
) -> Callable[P, Maybe[R]]:
    """Returns a version of func that gives Nothing() instead of raising.

    Only the listed exception types are caught; any other exception still
    propagates. A call that returns a value gives `Some(result)`, and a call
    that returns None gives `Nothing()`, as with `maybe_value`. The returned
    function has func's parameters, name and docstring.

    ```python
    to_int = maybe_func(int, ValueError)
    to_int("42")      # Some(42)
    to_int("abc")     # Nothing()

    match_ = maybe_func(re.match, re.error)
    match_("[0-9]+", "abc")    # Nothing(): re.match returned None
    match_(r"(", "abc")       # Nothing(): re.match raised re.error
    ```
    """
    all_exceptions = (at_least_one_exception, *other_exceptions)

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> Maybe[R]:
        try:
            return maybe_value(func(*args, **kwargs))
        except all_exceptions:
            return Nothing()

    return wrapper


def typed[U](kind: type[U]) -> Callable[[object], Maybe[U]]:
    """Returns a function that checks a value is a kind and gives Some(value).

    Use it after `it` in a `>>` chain, where Pyright sees the value as `Any`,
    to make the chain typed again. A `Nothing()` passes through without a
    check. It can also be passed to `then`.

    ```python
    eta = order.shipment >> it.tracking.eta >> typed(str)    # Maybe[str]
    due = order.shipment >> it.tracking.eta >> typed(str) >> parse_date
    ```

    Raises:
        TypeError: When the value is not an instance of kind. The check uses
            `isinstance`, so kind must be a plain class: `typed(list)` works,
            but `typed(list[int])` fails when the check runs.
    """

    def check(value: object) -> Maybe[U]:
        if not isinstance(value, kind):
            raise TypeError(f"expected {kind.__name__}, got {type(value).__name__}")
        return Some(value)

    return check
