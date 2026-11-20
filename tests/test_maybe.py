import copy
from dataclasses import dataclass

import pytest

from pyfun import Maybe, Nothing, Dot, Some, maybe, wrap_exc

parse_int = wrap_exc(int, ValueError)


def is_valid_port(port: int) -> bool:
    return 1023 < port < 65_536


def test_filter_keeps_a_value_that_passes() -> None:
    assert Some(8080).filter(is_valid_port) == Some(8080)


def test_filter_gives_nothing_for_a_value_that_fails() -> None:
    assert Some(80).filter(is_valid_port) == Nothing()


def test_filter_on_nothing_is_nothing() -> None:
    assert Nothing[int]().filter(is_valid_port) == Nothing()


def test_filter_does_not_call_pred_on_nothing() -> None:
    calls: list[int] = []

    def record(x: int) -> bool:
        calls.append(x)
        return True

    Nothing[int]().filter(record)
    assert calls == []


def test_filter_returns_the_same_object_when_kept() -> None:
    value = Some([1, 2])
    assert value.filter(lambda items: len(items) == 2) is value


def test_filter_in_a_chain() -> None:
    def port(raw: str) -> Maybe[int]:
        return parse_int(raw).filter(is_valid_port)

    assert port("8080") == Some(8080)
    assert port("80") == Nothing()
    assert port("http") == Nothing()


def test_filter_with_a_lambda_then_map() -> None:
    result = parse_int("8080").filter(lambda p: p > 1023).map(lambda p: p + 1)
    assert result.value_or(-1) == 8081


# --- Dot proxy ---


@dataclass
class Address:
    city: str | None

    def lookup_zip(self) -> Maybe[str]:
        return Some("98101") if self.city == "Seattle" else Nothing()


@dataclass
class User:
    name: str
    address: Address | None


def test_dot_plain_value_is_wrapped_in_some() -> None:
    user = User("ann", Address(" Seattle "))
    assert maybe(user).dot.address.city.strip().maybe() == Some("Seattle")


def test_dot_none_attribute_becomes_nothing() -> None:
    assert maybe(User("ann", None)).dot.address.city.maybe() == Nothing()


def test_dot_none_return_value_becomes_nothing() -> None:
    assert Some({"a": 1}).dot.get("b").maybe() == Nothing()


def test_dot_returned_some_is_not_nested() -> None:
    user = User("ann", Address("Seattle"))
    assert Some(user).dot.address.lookup_zip().maybe() == Some("98101")


def test_dot_returned_nothing_is_not_nested() -> None:
    user = User("ann", Address("Tacoma"))
    assert Some(user).dot.address.lookup_zip().maybe() == Nothing()


def test_dot_chain_continues_after_returned_some() -> None:
    user = User("ann", Address("Seattle"))
    assert Some(user).dot.address.lookup_zip().zfill(7).maybe() == Some("0098101")


def test_dot_on_nothing_is_nothing() -> None:
    assert Nothing[User]().dot.address.city.strip().maybe() == Nothing()


def test_dot_skips_steps_after_nothing() -> None:
    calls: list[str] = []

    class Spy:
        @property
        def missing(self) -> None:
            calls.append("missing")
            return None

        @property
        def after(self) -> str:
            calls.append("after")
            return "x"

    assert Some(Spy()).dot.missing.after.maybe() == Nothing()
    assert calls == ["missing"]


def test_dot_does_not_call_methods_on_nothing() -> None:
    calls: list[int] = []

    class Recorder:
        def record(self, x: int) -> None:
            calls.append(x)

    Nothing[Recorder]().dot.record(1)
    assert calls == []
    Some(Recorder()).dot.record(2)
    assert calls == [2]


def test_dot_reaches_attributes_shadowed_on_some() -> None:
    @dataclass
    class HasMap:
        map: str

    assert Some(HasMap("m")).dot.map.maybe() == Some("m")


def test_dot_missing_attribute_on_some_raises() -> None:
    with pytest.raises(AttributeError):
        Some(User("ann", None)).dot.adress


def test_dot_does_not_forward_dunders() -> None:
    proxy = Some([1]).dot
    assert not hasattr(proxy, "__iter__")
    assert copy.copy(proxy) == proxy
    assert isinstance(proxy, Dot)
