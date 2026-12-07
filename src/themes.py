import re
from decimal import Decimal
from difflib import SequenceMatcher

from src.answer import Answer, Theme
from src.compare import ProductComparison
from src.evidence import Evidence

THEMES = {
    "labour": ("labour", "labor", "wage", "wages", "gaji", "worker", "workers", "minimum", "min wage"),
    "tariff_duty": ("tariff", "duty", "import duty", "customs"),
    "exchange_rate": ("exchange", "currency", "rmb", "usd stronger", "eur rate", "fx", "forex"),
    "freight": ("freight", "shipping", "container", "sea freight", "red sea", "logistics"),
    "raw_material": ("resin", "aluminium", "aluminum", "alu", "steel", "copper", "nickel", "metal", "oil",
                     "petrochemical", "plastic", "raw material", "material", "ingot", "brass", "cu"),
    "discount": ("discount", "promo", "competitive", "better price", "volume", "rebate"),
    "general": ("inflation", "annual", "yearly", "general cost", "cost up", "price revision", "across the board",
                "increment"),
}
THEME_NAMES = {"labour": "Labour and wages", "tariff_duty": "Tariffs and import duty",
               "exchange_rate": "Supplier currency adjustments", "freight": "Freight and shipping",
               "raw_material": "Raw material costs", "discount": "Discounts and better terms",
               "general": "General or annual increases", "other": "Other reasons", "no_reason": "No reason recorded"}
BLANKS = {"", "-", "--", "n/a", "na"}
FUZZY = 0.8


def close(token: str, keyword: str) -> bool:
    if token == keyword:
        return True
    if len(keyword) <= 4:
        return sorted(token) == sorted(keyword) and len(token) == len(keyword)
    return sorted(token) == sorted(keyword) or SequenceMatcher(None, token, keyword).ratio() >= FUZZY


def theme_of(remark: str | None) -> str:
    text = (remark or "").strip().lower()
    if text in BLANKS:
        return "no_reason"
    tokens = re.findall(r"[a-z]+", text)
    for theme, keywords in THEMES.items():
        for keyword in keywords:
            if " " in keyword and keyword in text:
                return theme
            if " " not in keyword and any(close(t, keyword) for t in tokens):
                return theme
    return "other"


def fallback_answer(cmp: ProductComparison, ev: Evidence) -> Answer:
    """An answer built only from code: every usable reason grouped by theme, nothing reworded."""
    descriptions = {i.material: i.description for i in cmp.items}
    grouped: dict[str, list] = {}
    for item in ev.items.values():
        for reason in item.reasons:
            if reason.quality == "usable":
                grouped.setdefault(theme_of(reason.remark), []).append(reason)
    result = []
    for theme in [t for t in list(THEMES) + ["other"] if t in grouped]:
        reasons = grouped[theme]
        items = sorted({descriptions[r.material] for r in reasons})
        suppliers = sorted({r.vendor_name for r in reasons})
        summary = (f"{THEME_NAMES[theme]}: {len(reasons)} supplier price change(s) on {', '.join(items)}, "
                   f"from {', '.join(suppliers)}.")
        result.append(Theme(theme, summary, [r.id for r in reasons]))
    unexplained = [m for m, item in ev.items.items() if item.unexplained]
    caveats = []
    fx = sum((i.fx_effect for i in cmp.items), Decimal(0))
    if fx:
        caveats.append(f"Part of the change ({fx:+.4f} MYR) comes from SAP's exchange rates, calculated by this "
                       f"tool, not stated by a supplier.")
    if unexplained:
        caveats.append(f"{len(unexplained)} item(s) changed partly without a usable supplier reason.")
    return Answer(cmp.product, cmp.name, cmp, ev, result, unexplained, caveats, "fallback", notes=list(cmp.notes))
