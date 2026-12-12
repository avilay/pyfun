"""Lazy, chainable iteration that works with Maybe and Result.

`Iter(items)` wraps any iterable. Transformations such as `map`, `filter`
and `filter_map` do no work until the result is consumed. Operations that
may find nothing, such as `first` and `find`, return a `Maybe`, and
`all_some` / `all_ok` apply a function that can fail to every item.
"""

import functools
from collections.abc import Callable, Iterable, Iterator
from itertools import islice
from typing import Any, Never, overload

from pyfun.maybe import Maybe, Nothing, Some
from pyfun.result import Fail, FailReason, Ok, Result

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
        """Applies func to each item.

        Like Python's built-in `map`, a None result is kept as an item. To
        drop items that have no result, use `filter_map`.
        """
        return Iter(map(func, self._it))

    def filter(self, pred: Callable[[T], bool]) -> Iter[T]:
        """Keeps the items for which pred returns True."""
        return Iter(filter(pred, self._it))

    def take(self, n: int) -> Iter[T]:
        """Keeps at most the first n items."""
        return Iter(islice(self._it, n))

    @overload
    def filter_map[U](self, func: Callable[[T], Maybe[U]]) -> Iter[U]: ...

    @overload
    def filter_map[U, F: FailReason](
        self, func: Callable[[T], Result[U, F]]
    ) -> Iter[U]: ...

    def filter_map(self, func: Callable[[T], Any]) -> Iter[Any]:
        """Applies func to each item and keeps the successful values.

        func returns a Maybe or a Result. The values of Somes and Oks are
        kept; items for which func returns Nothing() or a Fail are dropped,
        and so are the failure reasons. To stop at the first failure
        instead, use `all_some` or `all_ok`.

        ```python
        Iter(["8080", "http", "443"]).filter_map(to_int).to_list()    # [8080, 443]
        ```
        """

        def values() -> Iterator[Any]:
            for item in self._it:
                match func(item):
                    case Some(value) | Ok(value):
                        yield value
                    case _:
                        pass

        return Iter(values())

    def tap(self, func: Callable[[T], object]) -> Iter[T]:
        """Calls func with each item for its side effect, and keeps the item.

        func runs as each item flows through, when the Iter is consumed, not
        when tap is called. Its return value is ignored.

        ```python
        Iter(raws).tap(log.debug).filter_map(to_int).to_list()
        ```
        """

        def items() -> Iterator[T]:
            for item in self._it:
                func(item)
                yield item

        return Iter(items())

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

    def all_some[U](self, func: Callable[[T], Maybe[U]]) -> Maybe[list[U]]:
        """Applies func to each item, succeeding only if every call does.

        Returns Some with the list of values, or Nothing() as soon as any call
        returns Nothing(). Later items are not processed. With no items, the
        result is `Some([])`.

        ```python
        Iter(["1", "2"]).all_some(to_int)    # Some([1, 2])
        Iter(["1", "x"]).all_some(to_int)    # Nothing()
        ```
        """
        values: list[U] = []
        for item in self._it:
            match func(item):
                case Some(value):
                    values.append(value)
                case Nothing():
                    return Nothing()
        return Some(values)

    def all_ok[U, F: FailReason = Never](
        self, func: Callable[[T], Result[U, F]]
    ) -> Result[list[U], F]:
        """Applies func to each item, succeeding only if every call does.

        Returns Ok with the list of values, or the first Fail, with its
        reason. Later items are not processed. With no items, the result is
        `Ok([])`.

        ```python
        Iter(["8080", "443"]).all_ok(parse_port)    # Ok([8080, 443])
        Iter(["8080", "x"]).all_ok(parse_port)      # Fail(ParseError(...))
        ```
        """
        values: list[U] = []
        for item in self._it:
            match func(item):
                case Ok(value):
                    values.append(value)
                case Fail() as failed:
                    return failed
        return Ok(values)
