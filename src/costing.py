from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from src.money import round_unit
from src.records import Condition, Issue, PriceRow, Rate, Source

CENT = Decimal("0.01")


@dataclass
class SupplierPrice:
    vendor: str
    currency: str
    price: Decimal
    per: Decimal
    rate: Decimal
    myr_per_unit: Decimal
    source: Source | None
    sap_price: Decimal | None


@dataclass
class Reproduction:
    product: str
    material: str
    sap_unit_cost: Decimal
    our_unit_cost: Decimal | None
    matches: bool


def rate_on(rates: list[Rate], currency: str, on: date) -> Decimal | None:
    if currency == "MYR":
        return Decimal(1)
    known = [r for r in rates if r.currency == currency and r.valid_from <= on]
    return max(known, key=lambda r: r.valid_from).myr if known else None


def same_as_sap(row: PriceRow, cond: Condition) -> bool:
    """SAP's price download keeps 2 decimals; the Excel list keeps 4."""
    per = row.per or cond.per
    return (row.price / per * cond.per).quantize(CENT, ROUND_HALF_UP) == cond.price.quantize(CENT, ROUND_HALF_UP)


def conditions_on(conditions: list[Condition], material: str, on: date) -> dict[str, Condition]:
    live = {}
    for c in conditions:
        if c.material == material and c.valid_from <= on <= c.valid_to:
            if c.vendor not in live or c.valid_from > live[c.vendor].valid_from:
                live[c.vendor] = c
    return live


def latest_row(rows: list[PriceRow], vendor: str, on: date) -> PriceRow | None:
    mine = [r for r in rows if r.vendor == vendor and not r.pending and r.price is not None and r.effective <= on]
    return max(mine, key=lambda r: r.effective) if mine else None


def valid_prices(ds, material: str, on: date) -> list[SupplierPrice]:
    """Suppliers SAP knows on that date; the exact Excel price when it agrees with SAP, else SAP's own."""
    rows = ds.price_rows.get(material, [])
    prices = []
    for vendor, cond in sorted(conditions_on(ds.conditions, material, on).items()):
        rate = rate_on(ds.rates, cond.currency, on)
        if rate is None:
            continue
        row = latest_row(rows, vendor, on)
        if row is not None and same_as_sap(row, cond):
            price, source = row.price / (row.per or cond.per) * cond.per, row.source
        else:
            price, source = cond.price, None
        prices.append(SupplierPrice(vendor, cond.currency, price, cond.per, rate, price / cond.per * rate,
                                    source, cond.price))
    return prices


def average(prices: list[SupplierPrice]) -> Decimal | None:
    if not prices:
        return None
    return sum((p.myr_per_unit for p in prices), Decimal(0)) / len(prices)


def cross_check(ds) -> list[Issue]:
    """Excel rows that SAP does not know or disagrees with, up to the latest SAP costing date."""
    cutoff = max((c.costing_date for c in ds.costed.values() if c.costing_date), default=date.max)
    issues, unknown = [], set()
    for material, rows in sorted(ds.price_rows.items()):
        for row in rows:
            if row.vendor is None:
                if (material, row.supplier_raw) not in unknown:
                    unknown.add((material, row.supplier_raw))
                    unit = "" if row.per else "; its price unit (per 1, 100 or 1000) is unknown"
                    issues.append(Issue("not_in_sap", f"'{row.supplier_raw}' is not a vendor in SAP; its prices are "
                                                      f"listed but not used in costing{unit}", row.source, material))
                continue
            if not any(c.vendor == row.vendor and c.material == material for c in ds.conditions):
                if (material, row.vendor) not in unknown:
                    unknown.add((material, row.vendor))
                    issues.append(Issue("no_sap_condition", f"'{row.supplier_raw}' has no SAP price for this item; "
                                                            "its Excel prices are listed but not used in costing",
                                        row.source, material))
                continue
            if row.pending or row.price is None or row.effective > cutoff:
                continue
            cond = conditions_on(ds.conditions, material, row.effective).get(row.vendor)
            if cond is None or same_as_sap(row, cond):
                continue
            if cond.valid_from == row.effective:
                issues.append(Issue("excel_sap_conflict", f"Excel price {row.price} {row.currency} differs from "
                                                          f"SAP price {cond.price} for the same date; SAP's is used",
                                    row.source, material))
            else:
                issues.append(Issue("sap_not_updated", f"Excel price {row.price} {row.currency} from "
                                                       f"{row.effective:%d.%m.%Y} is not in SAP (SAP still has "
                                                       f"{cond.price}); SAP's is used", row.source, material))
    return issues


def check_reproduction(ds) -> list[Reproduction]:
    found = []
    for product, bom in sorted(ds.costed.items()):
        for line in bom.lines:
            ours = average(valid_prices(ds, line.material, bom.costing_date))
            ours = round_unit(ours) if ours is not None else None
            found.append(Reproduction(product, line.material, line.unit_cost, ours, ours == line.unit_cost))
    return found
