import re
from decimal import Decimal
from pathlib import Path

from src import intake
from src.money import code, currency_in, parse_date, parse_number
from src.records import Condition, Issue, PriceRow, Source, Vendor
from src.suppliers import match_vendor

HEADERS = {
    "date": {"date", "eff. date", "effective"},
    "supplier": {"supplier", "vendor", "supplier name"},
    "currency": {"cur", "curr", "ccy"},
    "price": {"price", "after", "unit price", "new price"},
    "per": {"uom qty", "per"},
    "remark": {"why", "remarks", "supplier remarks", "reason (supplier)"},
}
LAYOUT_MARKERS = {"why": "A", "uom qty": "B", "new price": "C", "after": "D"}
REQUIRED = ("date", "supplier", "currency", "price")
HEADER_SEARCH_ROWS = 15
PENDING_FILL = "FFF2CC"
MATERIAL_IN_TEXT = re.compile(r"\b(\d{6})\b")
MATERIAL_IN_NAME = re.compile(r"PriceList_(\d+)_", re.IGNORECASE)


def find_header(ws) -> tuple[int, dict[str, int], str] | None:
    for row in ws.iter_rows(min_row=1, max_row=HEADER_SEARCH_ROWS):
        texts = [str(c.value).strip().lower() if c.value is not None else "" for c in row]
        columns = {field: texts.index(t) for field, names in HEADERS.items() for t in texts if t in names}
        if all(field in columns for field in REQUIRED):
            layout = next((label for marker, label in LAYOUT_MARKERS.items() if marker in texts), "?")
            return row[0].row, columns, layout
    return None


def material_code(ws, header_row: int, path: Path, issues: list[Issue]) -> str | None:
    in_sheet = None
    for row in ws.iter_rows(min_row=1, max_row=header_row - 1, values_only=True):
        for value in row:
            found = MATERIAL_IN_TEXT.search(str(value)) if value is not None else None
            if found:
                in_sheet = found.group(1)
                break
        if in_sheet:
            break
    named = MATERIAL_IN_NAME.search(path.name)
    in_name = code(named.group(1)) if named else None
    if in_sheet and in_name and in_sheet != in_name:
        issues.append(Issue("material_mismatch", f"{path.name}: sheet says material {in_sheet}, file name says {in_name}",
                            material=in_sheet))
    return in_sheet or in_name


def sap_per(vendor: str | None, material: str, conditions: list[Condition]) -> Decimal | None:
    mine = [c for c in conditions if c.vendor == vendor and c.material == material]
    return max(mine, key=lambda c: c.valid_from).per if mine else None


def is_pending(cells) -> bool:
    return any(c.fill is not None and c.fill.fill_type and str(c.fill.fgColor.rgb).upper().endswith(PENDING_FILL)
               for c in cells)


def read_price_list(path: Path, vendors: dict[str, Vendor], conditions: list[Condition],
                    issues: list[Issue]) -> list[PriceRow]:
    wb = intake.open_workbook(path, issues)
    if wb is None:
        return []
    ws = wb.worksheets[0]
    found = find_header(ws)
    if found is None:
        issues.append(Issue("layout_unknown", f"{path.name}: no price-list header row recognised"))
        return []
    header_row, columns, layout = found
    material = material_code(ws, header_row, path, issues)
    rows, supplier = [], None
    for cells in ws.iter_rows(min_row=header_row + 1):
        value = lambda field: cells[columns[field]].value if field in columns and columns[field] < len(cells) else None
        written = intake.cell_text(value("supplier"))
        if written:
            supplier = written
        elif layout != "C":
            supplier = None
        effective = parse_date(value("date"))
        if effective is None or supplier is None:
            continue
        source = Source(path.name, ws.title, cells[0].row)
        currency = intake.cell_text(value("currency")) or ""
        raw_price = value("price")
        named = currency_in(raw_price) if isinstance(raw_price, str) else None
        if named and named != currency:
            issues.append(Issue("currency_mismatch", f"price '{raw_price}' is not in {currency}", source, material))
        vendor = match_vendor(supplier, vendors)
        per = parse_number(value("per")) if isinstance(value("per"), (int, float)) else None
        if per is None and str(value("per") or "").strip().lower() == "pc":
            per = Decimal(1)
        rows.append(PriceRow(material, supplier, vendor, currency, parse_number(raw_price),
                             per or sap_per(vendor, material, conditions), effective,
                             intake.cell_text(value("remark")), is_pending(cells), layout, source))
    return rows
