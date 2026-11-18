from pyfun import Maybe, Nothing, Some, wrap_exc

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
