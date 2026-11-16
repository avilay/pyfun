import functools
from collections.abc import Callable, Iterable, Iterator
from itertools import islice
from typing import Any, overload

from pyfun.maybe import Maybe, Nothing, Some

# Marks a missing initial value, since None is a valid initial value.
_MISSING: Any = object()


class Iter[T]:
    """A lazy, chainable wrapper around an iterable.

    Methods that return an Iter do no work until the result is consumed, for
    example by to_list() or first(). Like any iterator, an Iter can only be
    consumed once.
    """

    __slots__ = ("_it",)

    def __init__(self, items: Iterable[T]) -> None:
        self._it: Iterator[T] = iter(items)

    def __iter__(self) -> Iterator[T]:
        return self._it

    # --- Lazy transformations ---

    def map[U](self, func: Callable[[T], U]) -> Iter[U]:
        """Applies func to each item."""
        return Iter(map(func, self._it))

    def filter(self, pred: Callable[[T], bool]) -> Iter[T]:
        """Keeps the items for which pred returns True."""
        return Iter(filter(pred, self._it))

    def take(self, n: int) -> Iter[T]:
        """Keeps at most the first n items."""
        return Iter(islice(self._it, n))

    def filter_map[U](self, func: Callable[[T], Maybe[U]]) -> Iter[U]:
        """Applies func to each item, keeping the values of the Somes.

        Items for which func returns Nothing() are dropped.
        """

        def values() -> Iterator[U]:
            for item in self._it:
                match func(item):
                    case Some(value):
                        yield value
                    case Nothing():
                        pass

        return Iter(values())

    # --- Consuming operations ---

    def to_list(self) -> list[T]:
        """Returns the items as a list."""
        return list(self._it)

    def first(self) -> Maybe[T]:
        """Returns the first item, or Nothing() if there are none."""
        for item in self._it:
            return Some(item)
        return Nothing()

    def find(self, pred: Callable[[T], bool]) -> Maybe[T]:
        """Returns the first item for which pred returns True, or Nothing()."""
        return self.filter(pred).first()

    @overload
    def reduce(self, func: Callable[[T, T], T]) -> Maybe[T]: ...

    @overload
    def reduce[U](self, func: Callable[[U, T], U], initial: U) -> U: ...

    def reduce(
        self, func: Callable[[Any, T], Any], initial: Any = _MISSING
    ) -> Any:
        """Combines the items into one value, like functools.reduce.

        func is called as func(accumulated, item). With an initial value, it
        starts from initial and returns the result directly, which is initial
        itself if there are no items. Without one, it starts from the first
        item, so it returns Some(result), or Nothing() if there are no items.
        """
        if initial is not _MISSING:
            return functools.reduce(func, self._it, initial)
        for first in self._it:
            return Some(functools.reduce(func, self._it, first))
        return Nothing[T]()

    def traverse[U](self, func: Callable[[T], Maybe[U]]) -> Maybe[list[U]]:
        """Applies func to each item, succeeding only if every call does.

        Returns Some with the list of values, or Nothing() as soon as any call
        returns Nothing(). Later items are not processed.
        """
        values: list[U] = []
        for item in self._it:
            match func(item):
                case Some(value):
                    values.append(value)
                case Nothing():
                    return Nothing()
        return Some(values)
