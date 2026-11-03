from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True, slots=True)
class Some[T]:
    value: T

    def map[U](self, func: Callable[[T], U]) -> Some[U]:
        return Some(func(self.value))

    def bind[U](self, func: Callable[[T], Maybe[U]]) -> Maybe[U]:
        return func(self.value)

    def then[U](self, func: Callable[[], Maybe[U]]) -> Maybe[U]:
        return func()

    def value_or(self, default: T) -> T:
        return self.value

    def to_optional(self) -> T:
        return self.value


@dataclass(frozen=True, slots=True)
class Nothing[T]:
    def map[U](self, func: Callable[[T], U]) -> Nothing[U]:
        return Nothing()

    def bind[U](self, func: Callable[[T], Maybe[U]]) -> Nothing[U]:
        return Nothing()

    def then[U](self, func: Callable[[], Maybe[U]]) -> Nothing[U]:
        return Nothing()

    def value_or(self, default: T) -> T:
        return default

    def to_optional(self) -> None:
        return None


type Maybe[T] = Some[T] | Nothing[T]


def maybe[T](optional: T | None) -> Maybe[T]:
    return Some(optional) if optional is not None else Nothing()


def ensure(cond: bool) -> Maybe[bool]:
    return Some(True) if cond else Nothing()
