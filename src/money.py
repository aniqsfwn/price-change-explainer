import re
from datetime import date, datetime
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

DATE_FORMATS = ("%d/%m/%Y", "%d-%b-%y", "%d-%b-%Y", "%d.%m.%Y", "%Y%m%d", "%Y-%m-%d", "%d/%m/%y")
CURRENCY = re.compile(r"\b([A-Z]{3})\b")
NUMBER = re.compile(r"[-+]?\d[\d.,]*-?")
ENGLISH_THOUSANDS = re.compile(r"^\d{1,3}(,\d{3})+$")
UNIT = Decimal("0.00001")
VALUE = Decimal("0.0001")


def parse_number(value, german: bool = False) -> Decimal | None:
    """german=True only for SAP list downloads, where '.' groups thousands and ',' is the decimal mark."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        return Decimal(str(value))
    text = str(value).strip().replace(" ", "")
    found = NUMBER.search(text)
    if not found:
        return None
    raw = found.group()
    negative = raw.startswith("-") or (raw.endswith("-") and len(raw) > 1)
    raw = raw.strip("+-")
    if german:
        raw = raw.replace(".", "").replace(",", ".")
    elif "," in raw and "." in raw:
        raw = raw.replace(".", "").replace(",", ".") if raw.rfind(",") > raw.rfind(".") else raw.replace(",", "")
    elif "," in raw:
        raw = raw.replace(",", "") if ENGLISH_THOUSANDS.match(raw) else raw.replace(",", ".")
    try:
        number = Decimal(raw)
    except InvalidOperation:
        return None
    return -number if negative else number


def currency_in(text) -> str | None:
    found = CURRENCY.search(str(text or ""))
    return found.group(1) if found else None


def parse_date(value) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def round_unit(x: Decimal) -> Decimal:
    return x.quantize(UNIT, ROUND_HALF_UP)


def round_value(x: Decimal) -> Decimal:
    return x.quantize(VALUE, ROUND_HALF_UP)


def code(raw) -> str:
    text = str(raw).strip()
    if not text.isdigit():
        return text
    return text.lstrip("0") or "0"
