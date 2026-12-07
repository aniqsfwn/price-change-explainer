from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from src import costing
from src.records import OldBomItem

ZERO = Decimal(0)


@dataclass
class SupplierMove:
    vendor: str
    name: str
    currency: str
    per: Decimal
    old_price: Decimal | None
    new_price: Decimal | None
    old_rate: Decimal | None
    new_rate: Decimal | None
    price_effect: Decimal


@dataclass
class ItemChange:
    material: str
    description: str
    status: str
    old_qty: Decimal | None
    new_qty: Decimal | None
    old_value: Decimal | None
    new_value: Decimal | None
    change: Decimal
    share: Decimal | None
    price_effect: Decimal
    fx_effect: Decimal
    mix_effect: Decimal
    other_effect: Decimal
    suppliers: list[SupplierMove] = field(default_factory=list)


@dataclass
class ProductComparison:
    product: str
    name: str
    old_date: date | None
    new_date: date
    old_total: Decimal | None
    new_total: Decimal
    change: Decimal | None
    items: list[ItemChange]
    notes: list[str] = field(default_factory=list)


def list_products(ds) -> list[tuple[str, str]]:
    return [(code, bom.name) for code, bom in sorted(ds.costed.items())]


def mean(values: list[Decimal]) -> Decimal:
    return sum(values, ZERO) / len(values) if values else ZERO


def split_effects(ds, old: OldBomItem, qty: Decimal, rates: dict[str, Decimal], new_date: date):
    """Price, exchange-rate and supplier-mix effects of one item, plus its supplier moves."""
    rate_old = lambda cur: Decimal(1) if cur == "MYR" else rates.get(cur, ZERO)
    old_units = {s.vendor: (s.price / s.per, rate_old(s.currency), s) for s in old.suppliers if s.vendor}
    old_all = [s.price / s.per * rate_old(s.currency) for s in old.suppliers]
    new = {p.vendor: p for p in costing.valid_prices(ds, old.material, new_date)}
    common = sorted(set(old_units) & set(new))
    n = Decimal(len(common)) if common else Decimal(1)
    moves, price, fx = [], ZERO, ZERO
    for vendor in sorted(set(old_units) | set(new)):
        u_old, r_old, src = old_units.get(vendor, (None, None, None))
        p = new.get(vendor)
        u_new = p.price / p.per if p else None
        effect = ZERO
        if vendor in common:
            effect = qty * (u_new - u_old) * r_old / n
            price += effect
            fx += qty * u_new * (p.rate - r_old) / n
        name = ds.vendors[vendor].name if vendor in ds.vendors else (src.supplier_raw if src else vendor)
        per = p.per if p else src.per
        moves.append(SupplierMove(vendor, name, p.currency if p else src.currency, per,
                                  src.price if src else None, p.price if p else None, r_old,
                                  p.rate if p else None, effect))
    new_m = [p.myr_per_unit for p in new.values()]
    common_new = [new[v].myr_per_unit for v in common]
    common_old = [old_units[v][0] * old_units[v][1] for v in common]
    mix = qty * (mean(new_m) - mean(common_new)) - qty * (mean(old_all) - mean(common_old))
    return price, fx, mix, moves


def compare_product(ds, product: str) -> ProductComparison:
    costed = ds.costed[product]
    old = ds.old_boms.get(product)
    new_lines = {line.material: line for line in costed.lines}
    old_items = {i.material: i for i in old.items} if old else {}
    total_change = costed.material_cost - old.material_cost if old else None
    items = []
    for material in list(new_lines) + [m for m in old_items if m not in new_lines]:
        line, before = new_lines.get(material), old_items.get(material)
        new_value = line.value if line else None
        old_value = before.value if before else None
        change = (new_value or ZERO) - (old_value or ZERO)
        price = fx = mix = ZERO
        moves = []
        if line and before:
            status = "changed" if change or line.qty != before.qty else "unchanged"
            price, fx, mix, moves = split_effects(ds, before, line.qty, old.rates, costed.costing_date)
        else:
            status = "added" if line else "removed"
        share = change / total_change if total_change else None
        items.append(ItemChange(material, (line or before).description, status, before.qty if before else None,
                                line.qty if line else None, old_value, new_value, change, share,
                                price, fx, mix, change - price - fx - mix, moves))
    items.sort(key=lambda i: abs(i.change), reverse=True)
    notes = [] if old else ["no FY2025 costing found for this product; every item is shown as added"]
    return ProductComparison(product, costed.name, old.costing_date if old else None, costed.costing_date,
                             old.material_cost if old else None, costed.material_cost, total_change, items, notes)
