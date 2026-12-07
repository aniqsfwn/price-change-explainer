from datetime import date, datetime
from decimal import Decimal

from src.money import code, currency_in, parse_date, parse_number, round_unit, round_value


def test_parse_number_german():
    assert parse_number("1.000", german=True) == Decimal("1000")
    assert parse_number("0,70012", german=True) == Decimal("0.70012")
    assert parse_number("3,45-", german=True) == Decimal("-3.45")
    assert parse_number(" 61,6005 ", german=True) == Decimal("61.6005")


def test_parse_number_percent_and_blank():
    assert parse_number("+2.6%") == Decimal("2.6")
    assert parse_number("-4.0%") == Decimal("-4.0")
    assert parse_number("") is None
    assert parse_number(None) is None
    assert parse_number("pc") is None


def test_parse_number_text_price():
    assert parse_number("CNY 21.58") == Decimal("21.58")
    assert currency_in("CNY 21.58") == "CNY"
    assert currency_in("21.58") is None


def test_parse_number_float_exact():
    assert parse_number(0.1268) == Decimal("0.1268")
    assert parse_number(1000) == Decimal("1000")


def test_parse_date_formats():
    want = date(2025, 10, 1)
    assert parse_date(datetime(2025, 10, 1)) == want
    assert parse_date("01/10/2025") == want
    assert parse_date("01-Oct-25") == want
    assert parse_date("01.10.2025") == want
    assert parse_date("20251001") == want
    assert parse_date("01-Jan-27") == date(2027, 1, 1)
    assert parse_date("--- 2026 ---") is None


def test_round_rules():
    assert round_unit(Decimal("0.700118")) == Decimal("0.70012")
    assert round_value(Decimal("0.935948")) == Decimal("0.9359")
    assert round_value(Decimal("0.22655")) == Decimal("0.2266")


def test_code_strips_zeros():
    assert code("000000000000100005") == "100005"
    assert code("0000100009") == "100009"
    assert code(" 100001 ") == "100001"
