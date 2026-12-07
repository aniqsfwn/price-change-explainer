from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal


@dataclass(frozen=True)
class Source:
    file: str
    sheet: str
    row: int

    def label(self) -> str:
        return f"{self.file} › {self.sheet} › row {self.row}"


@dataclass
class Issue:
    kind: str
    message: str
    source: Source | None = None
    material: str | None = None
    product: str | None = None


@dataclass
class Material:
    code: str
    description: str
    kind: str
    uom: str


@dataclass
class Vendor:
    code: str
    name: str
    country: str
    city: str
    currency: str


@dataclass
class Rate:
    currency: str
    valid_from: date
    myr: Decimal


@dataclass
class BomLine:
    product: str
    product_name: str
    item: str
    material: str
    description: str
    qty: Decimal
    uom: str


@dataclass
class CostedLine:
    product: str
    material: str
    description: str
    qty: Decimal
    uom: str
    unit_cost: Decimal
    value: Decimal
    currency: str


@dataclass
class CostedBom:
    product: str
    name: str
    costing_date: date
    lines: list[CostedLine]
    material_cost: Decimal


@dataclass
class Condition:
    vendor: str
    material: str
    price: Decimal
    currency: str
    per: Decimal
    valid_from: date
    valid_to: date


@dataclass
class PriceRow:
    material: str
    supplier_raw: str
    vendor: str | None
    currency: str
    price: Decimal | None
    per: Decimal | None
    effective: date
    remark: str | None
    pending: bool
    layout: str
    source: Source


@dataclass
class OldSupplierPrice:
    supplier_raw: str
    vendor: str | None
    currency: str
    price: Decimal
    per: Decimal
    myr_per_unit: Decimal
    source: Source


@dataclass
class OldBomItem:
    material: str
    description: str
    qty: Decimal
    uom: str
    unit_cost: Decimal
    value: Decimal
    suppliers: list[OldSupplierPrice]
    source: Source


@dataclass
class OldBom:
    product: str
    name: str
    costing_date: date
    items: list[OldBomItem]
    material_cost: Decimal
    rates: dict[str, Decimal] = field(default_factory=dict)
    file: str = ""
