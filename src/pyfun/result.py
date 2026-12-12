"""The outcome of an operation that can fail: `Result[T, F] = Ok[T] | Fail[F]`.

`Ok(value)` holds a success value. `Fail(reason)` holds a `FailReason`, or a
subclass of it that says which failure happened. Chain steps with `map` and
`then` on the success side, and `fail_as` and `recover` on the failure side.
Get a plain value back out with `or_default`, `or_fail_reason` or `or_raise`.

`Ok` and `Fail` are covariant, so a `Result[int, ParseError]` is accepted
where a `Result[object, FailReason]` is expected.
"""

import traceback
from dataclasses import dataclass
from functools import wraps
from traceback import StackSummary
from typing import Callable, Final, Never, cast, final

from pyfun.maybe import Maybe, Nothing, Some

type DummyFunc = Callable[[Never], object]
"""The type of a function argument that this variant ignores.

It accepts any one-argument function, which is never called.
"""


@dataclass(frozen=True, kw_only=True)
class FailReason:
    """Why an operation failed. The payload of a `Fail`.

    Use it directly for failures that callers only log or pass on. Subclass
    it for failures that callers need to tell apart; a subclass can add its
    own fields. Subclasses must also be frozen dataclasses. The base fields
    are keyword-only, so a subclass can add positional fields:

    ```python
    @dataclass(frozen=True)
    class ParseError(FailReason):
        raw: str

    ParseError("abc", message="not a number")
    ```

    Two reasons are equal when they are of the same class and all their
    fields are equal.
    """

    message: str
    """A description of what went wrong."""

    code: int = 0
    """An optional error code."""

    cause: Maybe[FailReason] = Nothing()
    """The earlier reason this one wraps, if any."""

    exception: Maybe[Exception] = Nothing()
    """The exception this reason came from, if any."""

    @staticmethod
    def from_exception(exc: Exception, *, code: int = 0) -> FailReason:
        """Builds a FailReason that keeps exc.

        The message is `str(exc)`, or the exception's class name if that is
        empty. Keeping exc lets `stacktrace` and `Fail.or_raise` use it.
        """
        return FailReason(
            message=str(exc) or type(exc).__name__, code=code, exception=Some(exc)
        )

    @property
    def stacktrace(self) -> Maybe[StackSummary]:
        """Where the exception was raised, if this reason came from one."""
        return self.exception.map(lambda exc: traceback.extract_tb(exc.__traceback__))


@final
class Ok[T]:
    """The variant of Result that holds a success value.

    Match on it with `case Ok(value):`. Two Oks are equal when their values
    are equal.
    """

    __slots__ = ("_value",)
    __match_args__ = ("_value",)

    def __init__(self, value: T):
        self._value: Final = value

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Ok) and self._value == cast(Ok[object], other)._value

    def __hash__(self) -> int:
        return hash((Ok, self._value))

    def __repr__(self) -> str:
        return f"Ok({self._value!r})"

    def map[U](self, func: Callable[[T], U]) -> Ok[U]:
        """Applies func to the value and gives Ok of the result.

        Use it for a step that cannot fail. A None result stays `Ok(None)`.
        For a step that can fail, use `then`.
        """
        return Ok(func(self._value))

    def fail_as(self, _: DummyFunc) -> Ok[T]:
        """Returns self; the function is not called."""
        return self

    def then[U, F: FailReason = Never](
        self, func: Callable[[T], Result[U, F]]
    ) -> Result[U, F]:
        """Calls func with the value and gives func's result.

        Use it for a next step that can itself fail. The failure types of
        the steps add up:

        ```python
        def load_port(raw: str) -> Result[int, ParseError | OutOfRange]:
            return parse_port(raw).then(check_range)
        ```
        """
        return func(self._value)

    def recover(self, func: DummyFunc) -> Ok[T]:
        """Returns self; func is not called."""
        return self

    def filter[F: FailReason](
        self, pred: Callable[[T], bool], fail_reason: Callable[[T], F]
    ) -> Result[T, F]:
        """Keeps the value if pred returns True.

        Otherwise gives `Fail(fail_reason(value))`.

        ```python
        Ok(port).filter(
            lambda p: p >= 1024,
            lambda p: OutOfRange(p, message=f"port {p} is reserved"),
        )
        ```
        """
        return self if pred(self._value) else Fail(fail_reason(self._value))

    def tap(self, func: Callable[[T], object]) -> Ok[T]:
        """Calls func with the value for its side effect and returns self.

        Use it for logging or debugging in the middle of a chain. func's
        return value is ignored.
        """
        func(self._value)
        return self

    def tap_fail(self, func: DummyFunc) -> Ok[T]:
        """Returns self; func is not called."""
        return self

    def or_fail_reason(self) -> T:
        """Returns the value.

        On a `Result[T, F]` the result is typed `T | F`.
        """
        return self._value

    def or_default[D](self, default: D) -> T | D:
        """Returns the value; default is not used.

        On a `Result[T, F]` the result is typed `T | D`.
        """
        return self._value

    def or_raise(self) -> T:
        """Returns the value. On a `Result[T, F]` the result is typed `T`."""
        return self._value


@final
class Fail[F: FailReason]:
    """The variant of Result that holds a FailReason.

    Match on it with `case Fail(reason):`. Two Fails are equal when their
    reasons are equal. Success-side methods skip their function and return
    self.
    """

    __slots__ = ("_reason",)
    __match_args__ = ("_reason",)

    def __init__(self, reason: F):
        self._reason = reason

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, Fail)
            and self._reason == cast(Fail[FailReason], other)._reason
        )

    def __hash__(self) -> int:
        return hash((Fail, self._reason))

    def __repr__(self) -> str:
        return f"Fail({self._reason!r})"

    def map(self, func: DummyFunc) -> Fail[F]:
        """Returns self; func is not called."""
        return self

    def fail_as[E: FailReason](self, func: Callable[[F], E]) -> Fail[E]:
        """Replaces the reason with func(reason). The result is still a Fail.

        Use it to add context, or to turn a lower layer's reason into one
        that suits the caller:

        ```python
        read_text(path).fail_as(
            lambda r: FailReason(message=f"cannot load {path}", cause=Some(r))
        )
        ```
        """
        return Fail(func(self._reason))

    def then(self, func: DummyFunc) -> Fail[F]:
        """Returns self; func is not called."""
        return self

    def recover[U, E: FailReason = Never](
        self, func: Callable[[F], Result[U, E]]
    ) -> Result[U, E]:
        """Calls func with the reason and gives func's result.

        func can recover by returning an `Ok`, or return a different `Fail`.

        ```python
        load_config(path).recover(lambda r: load_config(DEFAULT_PATH))
        ```
        """
        return func(self._reason)

    def filter(self, pred: Callable[[Never], bool], fail_reason: DummyFunc) -> Fail[F]:
        """Returns self; neither function is called."""
        return self

    def tap(self, func: DummyFunc) -> Fail[F]:
        """Returns self; func is not called."""
        return self

    def tap_fail(self, func: Callable[[F], object]) -> Fail[F]:
        """Calls func with the reason for its side effect and returns self.

        Use it to log or count failures in the middle of a chain. func's
        return value is ignored.
        """
        func(self._reason)
        return self

    def or_fail_reason(self) -> F:
        """Returns the reason."""
        return self._reason

    def or_default[D](self, default: D) -> D:
        """Returns default."""
        return default

    def or_raise(self) -> Never:
        """Raises an exception for this failure.

        If the reason came from an exception, that exception is raised again
        with its traceback. Otherwise raises `RuntimeError` with the reason.
        """
        match self._reason.exception:
            case Some(exc):
                raise exc
            case _:
                raise RuntimeError(f"{self._reason!r}")


type Result[T, F: FailReason = FailReason] = Ok[T] | Fail[F]
"""Either `Ok[T]` or `Fail[F]`. F defaults to `FailReason`.

To tell the failures apart, match in two steps; Pyright checks that every
reason type is handled:

```python
match load_port(raw):
    case Ok(port):
        ...
    case Fail(reason):
        match reason:
            case ParseError(raw=bad):
                ...
            case OutOfRange(port=p):
                ...
```
"""


def result_value[T](val: T | Exception) -> Result[T]:
    """Converts a value that may be an exception.

    An exception becomes `Fail(FailReason.from_exception(val))`; anything
    else becomes `Ok(val)`. If val is typed as a union that includes an
    exception type, that type also shows up in the Ok type.
    """
    if isinstance(val, Exception):
        return Fail(FailReason.from_exception(val))
    else:
        return Ok(val)


def result_func[**P, R](
    func: Callable[P, R],
    at_least_one_exception: type[Exception],
    *other_exceptions: type[Exception],
) -> Callable[P, Result[R]]:
    """Returns a version of func that gives a Fail instead of raising.

    Only the listed exception types are caught; any other exception still
    propagates. A caught exception is kept in the reason, so its traceback
    is not lost. The returned function has func's parameters, name and
    docstring.

    ```python
    read_text = result_func(Path.read_text, OSError)
    read_text(Path("missing.txt"))    # Fail(FailReason(message=..., ...))
    ```
    """
    all_exceptions = (at_least_one_exception, *other_exceptions)

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> Result[R]:
        try:
            return Ok(func(*args, **kwargs))
        except all_exceptions as exc:
            return Fail(FailReason.from_exception(exc))

    return wrapper
