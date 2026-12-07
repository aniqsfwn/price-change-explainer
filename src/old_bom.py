from decimal import Decimal
from pathlib import Path

from src import intake
from src.money import code, parse_date, parse_number, round_value
from src.records import Issue, OldBom, OldBomItem, OldSupplierPrice, Source, Vendor
from src.suppliers import match_vendor

COLUMNS = {"part": "part no", "description": "part description", "qty": "qty", "uom": "uom",
           "supplier": "supplier", "currency": "cur", "price": "price", "per": "per",
           "myr": "myr / unit", "unit": "unit cost (avg)", "value": "ext. cost"}
TOTAL_LABEL = "TOTAL MATERIAL COST"
HEADER_SEARCH_ROWS = 15


def find_sheet(wb):
    for ws in wb.worksheets:
        for row in ws.iter_rows(max_row=HEADER_SEARCH_ROWS):
            texts = [str(c.value).strip().lower() if c.value is not None else "" for c in row]
            if "part no" in texts:
                return ws, row[0].row, {k: texts.index(v) for k, v in COLUMNS.items() if v in texts}
    return None


def header_value(ws, label: str, header_row: int):
    """The first non-empty cell to the right of a label in the header block."""
    for row in ws.iter_rows(max_row=header_row - 1):
        for i, cell in enumerate(row):
            if str(cell.value or "").strip().lower().rstrip(":") == label:
                return next((c.value for c in row[i + 1:] if c.value not in (None, "")), None)
    return None


def read_rates(wb) -> dict[str, Decimal]:
    if "FX Rates" not in wb.sheetnames:
        return {}
    rates = {}
    for row in wb["FX Rates"].iter_rows(values_only=True):
        name, value = (row + (None, None))[:2]
        if isinstance(name, str) and len(name.strip()) == 3 and isinstance(value, (int, float)):
            rates[name.strip().upper()] = parse_number(value)
    return rates


def read_old_bom(path: Path, vendors: dict[str, Vendor], issues: list[Issue]) -> OldBom | None:
    wb = intake.open_workbook(path, issues)
    if wb is None:
        return None
    found = find_sheet(wb)
    if found is None:
        issues.append(Issue("layout_unknown", f"{path.name}: no 'Part No' header found"))
        return None
    ws, header_row, col = found
    product = code(header_value(ws, "product", header_row) or "")
    filled = [[v for v in row if v not in (None, "")] for row in ws.iter_rows(max_row=header_row, values_only=True)]
    name = next((str(row[2]).strip() for row in filled
                 if len(row) > 2 and str(row[0]).strip().lower() == "product"), "")
    bom = OldBom(product, name, parse_date(header_value(ws, "costing date", header_row)), [], Decimal(0),
                 read_rates(wb), path.name)
    for cells in ws.iter_rows(min_row=header_row + 1):
        get = lambda key: cells[col[key]].value if key in col and col[key] < len(cells) else None
        label = str(cells[0].value or "").strip().upper()
        if label.startswith(TOTAL_LABEL):
            bom.material_cost = parse_number(get("value")) or Decimal(0)
            break
        source = Source(path.name, ws.title, cells[0].row)
        part = intake.cell_text(get("part"))
        if part and part.isdigit():
            bom.items.append(OldBomItem(code(part), intake.cell_text(get("description")) or "",
                                        parse_number(get("qty")), intake.cell_text(get("uom")) or "",
                                        parse_number(get("unit")), parse_number(get("value")), [], source))
        supplier = intake.cell_text(get("supplier"))
        if supplier and bom.items and get("price") is not None:
            bom.items[-1].suppliers.append(OldSupplierPrice(
                supplier, match_vendor(supplier, vendors), intake.cell_text(get("currency")) or "",
                parse_number(get("price")), parse_number(get("per")) or Decimal(1), parse_number(get("myr")), source))
    if round_value(sum((i.value for i in bom.items), Decimal(0))) != round_value(bom.material_cost):
        issues.append(Issue("count_mismatch", f"{path.name}: item values do not add up to the material total",
                            product=product))
    return bom
