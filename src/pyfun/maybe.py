from dataclasses import dataclass
from functools import wraps
from typing import Callable, final


@final
@dataclass(frozen=True, slots=True)
class Some[T]:
    value: T

    def map[U](self, func: Callable[[T], U]) -> Some[U]:
        return Some(func(self.value))

    def bind[U](self, func: Callable[[T], Maybe[U]]) -> Maybe[U]:
        return func(self.value)

    def then[U](self, func: Callable[[], Maybe[U]]) -> Maybe[U]:
        return func()

    def filter(self, pred: Callable[[T], bool]) -> Maybe[T]:
        """Keeps this value if pred returns True for it, otherwise gives Nothing()."""
        return self if pred(self.value) else Nothing[T]()

    def value_or(self, default: T) -> T:
        return self.value

    def to_optional(self) -> T:
        return self.value


@final
@dataclass(frozen=True, slots=True)
class Nothing[T]:
    def map[U](self, func: Callable[[T], U]) -> Nothing[U]:
        return Nothing()

    def bind[U](self, func: Callable[[T], Maybe[U]]) -> Nothing[U]:
        return Nothing()

    def then[U](self, func: Callable[[], Maybe[U]]) -> Nothing[U]:
        return Nothing()

    def filter(self, pred: Callable[[T], bool]) -> Nothing[T]:
        """Returns Nothing() without calling pred."""
        return self

    def value_or(self, default: T) -> T:
        return default

    def to_optional(self) -> None:
        return None


type Maybe[T] = Some[T] | Nothing[T]


def maybe[T](optional: T | None) -> Maybe[T]:
    return Some(optional) if optional is not None else Nothing()


def ensure(cond: bool) -> Maybe[bool]:
    return Some(True) if cond else Nothing()


def wrap_exc[**P, R](
    func: Callable[P, R],
    exception: type[Exception],
    *others: type[Exception],
) -> Callable[P, Maybe[R]]:
    """Returns a version of func that gives Nothing() instead of raising.

    Only the listed exception types are caught, so any other exception still
    propagates. A successful result is wrapped in Some.
    """
    caught = (exception, *others)

    @wraps(func)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> Maybe[R]:
        try:
            return Some(func(*args, **kwargs))
        except caught:
            return Nothing()

    return wrapper
