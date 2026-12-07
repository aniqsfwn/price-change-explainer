import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from src.compare import ProductComparison
from src.harness import looks_like_instruction
from src.records import PriceRow, Source

NO_REASON = "no_reason"
VAGUE = "vague"
CONTRADICTS = "contradicts"
OTHER_CURRENCY = "other_currency"
EXCEL_SAP_CONFLICT = "excel_sap_conflict"
NOT_IN_SAP = "not_in_sap"
FX_ONLY = "fx_only"
UNEXPLAINED = "unexplained"
POSSIBLE_INSTRUCTION = "possible_instruction"
SOURCE_PROBLEM = "source_problem"

ISSUE_FLAGS = {"excel_sap_conflict": EXCEL_SAP_CONFLICT, "sap_not_updated": EXCEL_SAP_CONFLICT,
               "not_in_sap": NOT_IN_SAP, "no_sap_condition": NOT_IN_SAP}
QUALITY_FLAGS = {"blank": NO_REASON, "vague": VAGUE, "contradicts": CONTRADICTS, "other_currency": OTHER_CURRENCY}
BLANKS = {"", "-", "--", "n/a", "na", "nil"}
VAGUE_EXACT = {"price up", "increase", "price increase", "cost up", "price adjusted", "adjustment", "tbc",
               "see email", "see attached", "as discussed", "revised price"}
VAGUE_CONTAINS = ("see email", "supplier said", "tbc", "as per email")
UP_WORDS = re.compile(r"(?i)\b(up|increase\w*|increment|higher|hike|surge|rise|rising|naik|surcharge|dearer)\b")
DOWN_WORDS = re.compile(r"(?i)\b(down|discount|promo\w*|reduc\w*|lower|decrease\w*|better price|competitive|cheaper)\b")
SAME_WORDS = re.compile(r"(?i)\b(no change|unchanged|same as last year|hold price|same price)\b")
CURRENCY_WORDS = {"CNY": r"rmb|cny|yuan|renminbi", "USD": r"usd|us dollar|dollar", "EUR": r"eur|euro",
                  "MYR": r"myr|ringgit|rm"}


@dataclass
class Flag:
    kind: str
    message: str
    material: str | None = None
    source: Source | None = None


@dataclass
class Reason:
    id: str
    material: str
    vendor: str
    vendor_name: str
    effective: date
    old_price: Decimal | None
    new_price: Decimal
    currency: str
    direction: str
    remark: str | None
    quality: str
    source: Source


@dataclass
class ItemEvidence:
    material: str
    reasons: list[Reason] = field(default_factory=list)
    flags: list[Flag] = field(default_factory=list)
    unexplained: Decimal = Decimal(0)


@dataclass
class OutlookRow:
    material: str
    description: str
    vendor_name: str
    effective: date
    old_price: Decimal | None
    new_price: Decimal | None
    currency: str
    remark: str | None
    pending: bool
    source: Source


@dataclass
class Evidence:
    items: dict[str, ItemEvidence]
    flags: list[Flag]
    outlook: list[OutlookRow]


def unit(row: PriceRow) -> Decimal | None:
    return row.price / row.per if row.price is not None and row.per else row.price


def previous(rows: list[PriceRow], row: PriceRow) -> PriceRow | None:
    same = (lambda r: r.vendor == row.vendor) if row.vendor else \
        (lambda r: r.supplier_raw.upper() == row.supplier_raw.upper())
    earlier = [r for r in rows if same(r) and r.effective < row.effective and r.price is not None and not r.pending]
    return max(earlier, key=lambda r: r.effective) if earlier else None


def direction(old: Decimal | None, new: Decimal) -> str:
    if old is None:
        return "new"
    return "up" if new > old else "down" if new < old else "same"


def qualities(remark: str | None, moved: str, currency: str) -> list[str]:
    text = (remark or "").strip()
    if text.lower() in BLANKS:
        return ["blank"]
    found = []
    ups, downs, same = UP_WORDS.search(text), DOWN_WORDS.search(text), SAME_WORDS.search(text)
    if (same and moved in ("up", "down")) or (ups and not downs and moved == "down") \
            or (downs and not ups and moved == "up"):
        found.append("contradicts")
    named = {cur for cur, words in CURRENCY_WORDS.items() if re.search(rf"(?i)\b({words})\b", text)}
    if named and currency not in named:
        found.append("other_currency")
    plain = re.sub(r"[^a-z ]", "", text.lower()).strip()
    if plain in VAGUE_EXACT or any(p in text.lower() for p in VAGUE_CONTAINS) or text.endswith("?"):
        found.append("vague")
    return found


def quality_of(found: list[str]) -> str:
    for kind in ("blank", "contradicts", "other_currency", "vague"):
        if kind in found:
            return kind
    return "usable"


def build_evidence(ds, cmp: ProductComparison) -> Evidence:
    start = cmp.old_date or date(cmp.new_date.year - 1, 12, 31)
    items, counter = {}, 0
    materials = {i.material for i in cmp.items}
    for item in cmp.items:
        found = ItemEvidence(item.material)
        rows = ds.price_rows.get(item.material, [])
        vendors = {m.vendor: m for m in item.suppliers}
        window = sorted((r for r in rows if not r.pending and r.price is not None
                         and start < r.effective <= cmp.new_date), key=lambda r: (r.effective, r.vendor or ""))
        usable_vendors = set()
        for row in window:
            before = previous(rows, row)
            moved = direction(unit(before) if before else None, unit(row))
            # A price that did not move needs no reason, so its remark is never flagged.
            kinds = qualities(row.remark, moved, row.currency) if moved != "same" else []
            quality = quality_of(kinds) if moved != "same" else "no_change"
            if row.vendor not in vendors:
                kinds, quality = [], "not_in_sap"
            if looks_like_instruction(row.remark):
                quality = "suspicious"
            counter += 1
            name = vendors[row.vendor].name if row.vendor in vendors else \
                (ds.vendors[row.vendor].name if row.vendor in ds.vendors else row.supplier_raw)
            reason = Reason(f"E{counter}", item.material, row.vendor or "", name, row.effective,
                            before.price if before else None, row.price, row.currency, moved, row.remark,
                            quality, row.source)
            found.reasons.append(reason)
            if reason.quality == "usable":
                usable_vendors.add(row.vendor)
            for kind in kinds:
                found.flags.append(Flag(QUALITY_FLAGS[kind], f"{name}, {row.effective:%d.%m.%Y}: "
                                        f"{describe(kind, row.remark, moved)}", item.material, row.source))
            if looks_like_instruction(row.remark):
                found.flags.append(Flag(POSSIBLE_INSTRUCTION, "the remark reads like an instruction; it is "
                                        "quoted as data and never followed", item.material, row.source))
        found.unexplained = sum((m.price_effect for m in item.suppliers if m.price_effect
                                 and m.vendor not in usable_vendors), Decimal(0))
        if found.unexplained:
            found.flags.append(Flag(UNEXPLAINED, "part of this change has no usable supplier reason", item.material))
        if item.price_effect == 0 and item.fx_effect != 0:
            found.flags.append(Flag(FX_ONLY, "no supplier changed its price; the change comes from exchange "
                                    "rates in SAP", item.material))
        items[item.material] = found
    product_flags = []
    for issue in ds.issues:
        if issue.material in materials:
            kind = ISSUE_FLAGS.get(issue.kind, SOURCE_PROBLEM)
            items[issue.material].flags.append(Flag(kind, issue.message, issue.material, issue.source))
        elif issue.product == cmp.product or (issue.material is None and issue.product is None):
            product_flags.append(Flag(SOURCE_PROBLEM, issue.message, None, issue.source))
    return Evidence(items, product_flags, outlook(ds, cmp))


def describe(kind: str, remark: str | None, moved: str) -> str:
    return {"blank": "no reason recorded",
            "vague": f"reason too vague to rely on: \"{remark}\"",
            "contradicts": f"reason does not match the price, which went {moved}: \"{remark}\"",
            "other_currency": f"reason names a different currency: \"{remark}\""}[kind]


def outlook(ds, cmp: ProductComparison) -> list[OutlookRow]:
    rows = []
    for item in cmp.items:
        history = ds.price_rows.get(item.material, [])
        for row in history:
            if row.effective > cmp.new_date:
                before = previous(history, row)
                name = ds.vendors[row.vendor].name if row.vendor in ds.vendors else row.supplier_raw
                rows.append(OutlookRow(item.material, item.description, name, row.effective,
                                       before.price if before else None, row.price, row.currency, row.remark,
                                       row.pending, row.source))
    return sorted(rows, key=lambda r: (r.material, r.effective, r.vendor_name))
