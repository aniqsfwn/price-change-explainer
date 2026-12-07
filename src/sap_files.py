import re
from decimal import Decimal
from pathlib import Path

from src import intake
from src.money import code, parse_date, parse_number
from src.records import BomLine, Condition, CostedBom, CostedLine, Issue, Material, Rate, Vendor

BOM_FILE = "SAP_EXPORT_BOM.csv"
COSTED_FILE = "SAP_EXPORT_COSTED_BOM.csv"
CONDITIONS_FILE = "SAP_EXPORT_PRICE_CONDITIONS.csv"
MARA_FILE = "SE16_MARA.txt"
LFA1_FILE = "SE16_LFA1.txt"
TCURR_FILE = "SE16_TCURR.txt"
COSTING_DATE = re.compile(r"Costing date:\s*(\d{2}\.\d{2}\.\d{4})")
ENTRIES = re.compile(r"Number of entries selected:\s*(\d+)")


def find(folder: Path, name: str, issues: list[Issue]) -> Path | None:
    for path in intake.list_inputs(Path(folder), "*", []):
        if path.name.lower() == name.lower():
            return path
    issues.append(Issue("missing_file", f"{name} not found in the SAP export folder"))
    return None


def read_report(folder: Path, name: str, issues: list[Issue]) -> tuple[list[str], list[dict]]:
    """Rows of an SAP list download, with the '*' group and '**' total lines checked."""
    path = find(folder, name, issues)
    text = intake.read_text(path, issues) if path else None
    if text is None:
        return [], []
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.split(";")[0] in ("Product", "Vendor")), None)
    if start is None:
        issues.append(Issue("layout_unknown", f"{name}: header line not found"))
        return lines, []
    header = [h.strip() for h in lines[start].split(";")]
    rows, group = [], []
    for number, line in enumerate(lines[start + 1:], start + 2):
        fields = [f.strip() for f in line.split(";")]
        first = fields[0]
        if first.startswith("-") or not any(fields):
            continue
        if first == "**":
            check_count(name, fields, len(rows), "total", issues)
        elif first == "*":
            check_group(name, fields, group, issues)
            group = []
        elif first.isdigit():
            row = dict(zip(header, fields)) | {"_line": number}
            rows.append(row)
            group.append(row)
    return lines[:start], rows


def check_count(name: str, fields: list[str], counted: int, what: str, issues: list[Issue]) -> None:
    stated = next((int(f) for f in fields[1:] if f.isdigit()), None)
    if stated is not None and stated != counted:
        issues.append(Issue("count_mismatch", f"{name}: {what} line says {stated} rows, {counted} found"))


def check_group(name: str, fields: list[str], group: list[dict], issues: list[Issue]) -> None:
    money = [f for f in fields[1:] if "," in f]
    if money and group and "Value" in group[0]:
        stated = parse_number(money[0], german=True)
        counted = sum(parse_number(r["Value"], german=True) or 0 for r in group)
        if stated != counted:
            issues.append(Issue("count_mismatch", f"{name}: subtotal {stated} differs from line sum {counted}"))
    else:
        check_count(name, fields, len(group), "group", issues)


def read_table(folder: Path, name: str, issues: list[Issue]) -> list[dict]:
    path = find(folder, name, issues)
    text = intake.read_text(path, issues) if path else None
    if text is None:
        return []
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if "\t" in line), None)
    if start is None:
        return []
    header = lines[start].split("\t")
    rows = [dict(zip(header, line.split("\t"))) for line in lines[start + 1:] if "\t" in line]
    stated = next((int(m.group(1)) for line in lines[:start] if (m := ENTRIES.search(line))), None)
    if stated is not None and stated != len(rows):
        issues.append(Issue("count_mismatch", f"{name}: says {stated} entries, {len(rows)} found"))
    return rows


def load_materials(folder: Path, issues: list[Issue]) -> dict[str, Material]:
    rows = read_table(folder, MARA_FILE, issues)
    return {code(r["MATNR"]): Material(code(r["MATNR"]), r.get("MAKTX", "").strip(), r.get("MTART", ""),
                                       r.get("MEINS", "")) for r in rows}


def load_vendors(folder: Path, issues: list[Issue]) -> dict[str, Vendor]:
    rows = read_table(folder, LFA1_FILE, issues)
    return {code(r["LIFNR"]): Vendor(code(r["LIFNR"]), r.get("NAME1", "").strip(), r.get("LAND1", ""),
                                     r.get("ORT01", ""), r.get("WAERS", "")) for r in rows}


def load_rates(folder: Path, issues: list[Issue]) -> list[Rate]:
    rates = []
    for r in read_table(folder, TCURR_FILE, issues):
        if r.get("KURST") != "M" or r.get("TCURR") != "MYR":
            continue
        # SAP stores GDATU as 99999999 minus the date.
        gdatu, rate = r.get("GDATU", ""), parse_number(r.get("UKURS"))
        valid = parse_date(str(99999999 - int(gdatu))) if gdatu.strip().isdigit() else None
        if valid is None or not rate:
            issues.append(Issue("bad_row", f"{TCURR_FILE}: rate line for {r.get('FCURR')} could not be read; skipped"))
            continue
        factor = parse_number(r.get("FFACT") or "1") or Decimal(1)
        rates.append(Rate(r["FCURR"], valid, rate / factor))
    return rates


def load_bom(folder: Path, issues: list[Issue]) -> dict[str, list[BomLine]]:
    bom: dict[str, list[BomLine]] = {}
    for r in read_report(folder, BOM_FILE, issues)[1]:
        line = BomLine(code(r["Product"]), r["Product description"], r["Item"], code(r["Component"]),
                       r["Component description"], parse_number(r["Qty"], german=True), r["UoM"])
        bom.setdefault(line.product, []).append(line)
    return bom


def load_costed(folder: Path, issues: list[Issue]) -> dict[str, CostedBom]:
    banner, rows = read_report(folder, COSTED_FILE, issues)
    found = next((m.group(1) for line in banner if (m := COSTING_DATE.search(line))), None)
    costing_date = parse_date(found) if found else None
    if rows and costing_date is None:
        issues.append(Issue("layout_unknown", f"{COSTED_FILE}: costing date not found in the header, so no "
                                              "product can be compared"))
        return {}
    costed: dict[str, CostedBom] = {}
    for r in rows:
        qty, unit, value = (parse_number(r[k], german=True) for k in ("Qty", "Unit cost", "Value"))
        if None in (qty, unit, value):
            issues.append(bad_row(COSTED_FILE, r))
            continue
        line = CostedLine(code(r["Product"]), code(r["Component"]), r["Component description"], qty, r["UoM"],
                          unit, value, r.get("Crcy", "MYR"))
        bom = costed.setdefault(line.product, CostedBom(line.product, r["Product description"], costing_date, [],
                                                        Decimal(0)))
        bom.lines.append(line)
        bom.material_cost += line.value
    return costed


def bad_row(name: str, row: dict) -> Issue:
    return Issue("bad_row", f"{name} line {row['_line']}: a number or date could not be read; the line is skipped")


def load_conditions(folder: Path, issues: list[Issue]) -> list[Condition]:
    conditions = []
    for r in read_report(folder, CONDITIONS_FILE, issues)[1]:
        price, per = parse_number(r["Net price"], german=True), parse_number(r["Per"], german=True) or Decimal(1)
        start, end = parse_date(r["Valid from"]), parse_date(r["Valid to"])
        if price is None or start is None or end is None:
            issues.append(bad_row(CONDITIONS_FILE, r))
            continue
        conditions.append(Condition(code(r["Vendor"]), code(r["Material"]), price, r["Crcy"], per, start, end))
    return conditions
