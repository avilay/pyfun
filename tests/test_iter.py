import operator
from collections.abc import Iterator
from itertools import count

from pyfun import Iter, Maybe, Nothing, Some, wrap_exc

parse_int = wrap_exc(int, ValueError)


def evens(x: int) -> bool:
    return x % 2 == 0


def tracked(items: list[int], seen: list[int]) -> Iterator[int]:
    for item in items:
        seen.append(item)
        yield item


def test_map_filter_take() -> None:
    result = Iter(range(10)).filter(evens).map(lambda x: x * 10).take(3).to_list()
    assert result == [0, 20, 40]


def test_transformations_are_lazy() -> None:
    seen: list[int] = []
    chain = Iter(tracked([1, 2, 3], seen)).map(lambda x: x + 1)
    assert seen == []
    assert chain.first() == Some(2)
    assert seen == [1]


def test_works_with_infinite_iterables() -> None:
    assert Iter(count()).filter(evens).take(3).to_list() == [0, 2, 4]


def test_iter_is_single_use() -> None:
    chain = Iter([1, 2, 3])
    assert chain.to_list() == [1, 2, 3]
    assert chain.to_list() == []


def test_supports_for_loops() -> None:
    assert [x for x in Iter([1, 2]).map(str)] == ["1", "2"]


def test_first() -> None:
    assert Iter([5, 6]).first() == Some(5)
    assert Iter[int]([]).first() == Nothing()


def test_find() -> None:
    assert Iter([1, 8, 12]).find(lambda x: x > 5) == Some(8)
    assert Iter([1, 2]).find(lambda x: x > 5) == Nothing()


def test_find_returns_a_chainable_maybe() -> None:
    assert Iter([1, 8]).find(lambda x: x > 5).map(str).value_or("none") == "8"
    assert Iter([1, 2]).find(lambda x: x > 5).map(str).value_or("none") == "none"


def test_filter_map_drops_nothings() -> None:
    assert Iter(["8080", "http", "443"]).filter_map(parse_int).to_list() == [
        8080,
        443,
    ]


def test_filter_map_with_all_nothings() -> None:
    assert Iter(["a", "b"]).filter_map(parse_int).to_list() == []


def test_traverse_all_succeed() -> None:
    assert Iter(["1", "2", "3"]).traverse(parse_int) == Some([1, 2, 3])


def test_traverse_any_fails() -> None:
    assert Iter(["1", "x", "3"]).traverse(parse_int) == Nothing()


def test_traverse_stops_at_first_failure() -> None:
    seen: list[str] = []

    def record(raw: str) -> Maybe[int]:
        seen.append(raw)
        return parse_int(raw)

    Iter(["1", "x", "3"]).traverse(record)
    assert seen == ["1", "x"]


def test_traverse_empty_is_some_empty_list() -> None:
    assert Iter[str]([]).traverse(parse_int) == Some([])


def test_reduce_without_initial() -> None:
    assert Iter([1, 2, 3, 4]).reduce(operator.add) == Some(10)


def test_reduce_without_initial_on_empty_is_nothing() -> None:
    assert Iter[int]([]).reduce(operator.add) == Nothing()


def test_reduce_without_initial_on_one_item() -> None:
    assert Iter([7]).reduce(operator.add) == Some(7)


def test_reduce_passes_accumulator_first() -> None:
    assert Iter([10, 3, 2]).reduce(operator.sub) == Some(5)


def test_reduce_with_initial() -> None:
    assert Iter([1, 2, 3]).reduce(operator.add, 100) == 106


def test_reduce_with_initial_on_empty_returns_initial() -> None:
    assert Iter[int]([]).reduce(operator.add, 100) == 100


def test_reduce_with_initial_of_a_different_type() -> None:
    def count_words(counts: dict[str, int], word: str) -> dict[str, int]:
        return counts | {word: counts.get(word, 0) + 1}

    empty: dict[str, int] = {}
    result = Iter(["a", "b", "a"]).reduce(count_words, empty)
    assert result == {"a": 2, "b": 1}


def test_reduce_with_none_as_initial() -> None:
    def keep_last(_: int | None, item: int) -> int | None:
        return item

    assert Iter[int]([]).reduce(keep_last, None) is None
    assert Iter([1, 2]).reduce(keep_last, None) == 2


def test_reduce_chains_with_maybe() -> None:
    assert Iter([3, 9, 4]).reduce(max).map(str).value_or("empty") == "9"
    assert Iter[int]([]).reduce(max).map(str).value_or("empty") == "empty"
