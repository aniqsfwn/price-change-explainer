import csv
import re
from dataclasses import asdict, dataclass, field, is_dataclass
from decimal import Decimal
from pathlib import Path

from src import costing, intake, old_bom, price_lists, sap_files
from src.records import (BomLine, Condition, CostedBom, Issue, Material, OldBom, PriceRow, Rate, Source,
                         Vendor)

FORMULA_START = ("=", "+", "-", "@")
PRICE_LIST_NAME = re.compile(r"PriceList_(\d+)_", re.IGNORECASE)
OLD_BOM_NAME = re.compile(r"OldBOM_FY\d+_(\d+)_", re.IGNORECASE)


@dataclass
class Dataset:
    materials: dict[str, Material] = field(default_factory=dict)
    vendors: dict[str, Vendor] = field(default_factory=dict)
    rates: list[Rate] = field(default_factory=list)
    bom: dict[str, list[BomLine]] = field(default_factory=dict)
    costed: dict[str, CostedBom] = field(default_factory=dict)
    conditions: list[Condition] = field(default_factory=list)
    price_rows: dict[str, list[PriceRow]] = field(default_factory=dict)
    old_boms: dict[str, OldBom] = field(default_factory=dict)
    issues: list[Issue] = field(default_factory=list)


def subfolder(company: Path, *words: str) -> Path | None:
    for path in sorted(Path(company).iterdir()) if Path(company).is_dir() else []:
        if path.is_dir() and all(w in path.name.lower().replace("_", " ") for w in words):
            return path
    return None


def load_dataset(export_dir: Path, company_dir: Path) -> Dataset:
    ds, issues = Dataset(), []
    ds.materials = sap_files.load_materials(export_dir, issues)
    ds.vendors = sap_files.load_vendors(export_dir, issues)
    ds.rates = sap_files.load_rates(export_dir, issues)
    ds.bom = sap_files.load_bom(export_dir, issues)
    ds.costed = sap_files.load_costed(export_dir, issues)
    ds.conditions = sap_files.load_conditions(export_dir, issues)
    prices = subfolder(company_dir, "price")
    olds = subfolder(company_dir, "old", "bom")
    if prices is None or olds is None:
        issues.append(Issue("missing_file", "price_lists or Old Product Bom folder not found in the company folder"))
    for path in intake.list_inputs(prices, "*", issues) if prices else []:
        start = len(issues)
        for row in price_lists.read_price_list(path, ds.vendors, ds.conditions, issues):
            ds.price_rows.setdefault(row.material, []).append(row)
        tag(issues[start:], material=number_in(path.name, PRICE_LIST_NAME))
    for path in intake.list_inputs(olds, "*", issues) if olds else []:
        start = len(issues)
        bom = old_bom.read_old_bom(path, ds.vendors, issues)
        if bom is not None:
            ds.old_boms[bom.product] = bom
        tag(issues[start:], product=bom.product if bom else number_in(path.name, OLD_BOM_NAME))
    ds.issues = issues + costing.cross_check(ds)
    return ds


def number_in(name: str, pattern: re.Pattern) -> str | None:
    found = pattern.search(name)
    return found.group(1).lstrip("0") if found else None


def tag(issues: list[Issue], material: str | None = None, product: str | None = None) -> None:
    """File-level problems belong to the item or product the file is about."""
    for issue in issues:
        issue.material = issue.material or material
        issue.product = issue.product or product


def safe_cell(value) -> str:
    if value is None:
        return ""
    text = str(value)
    if not isinstance(value, (Decimal, int, float)) and text.startswith(FORMULA_START):
        return "'" + text
    return text


def flatten(record) -> dict:
    row = {}
    for key, value in (asdict(record) if is_dataclass(record) else record).items():
        if isinstance(value, dict) and set(value) == {"file", "sheet", "row"}:
            row.update(value)
        elif not isinstance(value, (list, dict)):
            row[key] = value
    return row


def write_csv(path: Path, records) -> int:
    rows = [flatten(r) for r in records]
    columns = list(dict.fromkeys(k for r in rows for k in r))
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, columns)
        writer.writeheader()
        writer.writerows({k: safe_cell(v) for k, v in r.items()} for r in rows)
    return len(rows)


def old_rows(ds: Dataset):
    for bom in ds.old_boms.values():
        for item in bom.items:
            for sup in item.suppliers or [None]:
                yield {"product": bom.product, "costing_date": bom.costing_date, "material": item.material,
                       "description": item.description, "qty": item.qty, "unit_cost": item.unit_cost,
                       "value": item.value, "supplier": sup and sup.supplier_raw, "vendor": sup and sup.vendor,
                       "currency": sup and sup.currency, "price": sup and sup.price, "per": sup and sup.per,
                       **asdict(sup.source if sup else item.source)}


def write_clean(ds: Dataset, out: Path) -> dict[str, int]:
    out.mkdir(parents=True, exist_ok=True)
    tables = {
        "materials": ds.materials.values(), "vendors": ds.vendors.values(), "rates": ds.rates,
        "bom": [line for lines in ds.bom.values() for line in lines],
        "costed_bom": [line | {"costing_date": bom.costing_date} for bom in ds.costed.values()
                       for line in map(asdict, bom.lines)],
        "conditions": ds.conditions, "price_rows": [r for rows in ds.price_rows.values() for r in rows],
        "old_bom": list(old_rows(ds)), "issues": ds.issues, "reproduction": costing.check_reproduction(ds),
    }
    return {name: write_csv(out / f"{name}.csv", records) for name, records in tables.items()}
