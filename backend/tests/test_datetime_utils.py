from app.utils.datetime_utils import normalize_date, normalize_time


def test_normalize_date_handles_relative_and_common_formats() -> None:
    assert normalize_date("2026-04-30") == "2026-04-30"
    assert normalize_date("30-04-2026") == "2026-04-30"
    assert normalize_date("04/30/2026") == "2026-04-30"
    assert normalize_date("today") is not None


def test_normalize_time_handles_12h_and_24h() -> None:
    assert normalize_time("19:36") == "19:36"
    assert normalize_time("7:36 PM") == "19:36"
