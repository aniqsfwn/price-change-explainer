from dataclasses import asdict, dataclass, field
from datetime import date
from decimal import Decimal

from src.compare import ProductComparison
from src.evidence import Evidence

MAX_PLACES = Decimal("0.000001")


@dataclass
class Theme:
    theme: str
    summary: str
    evidence: list[str]


@dataclass
class Answer:
    product: str
    name: str
    comparison: ProductComparison
    evidence: Evidence
    themes: list[Theme]
    unexplained: list[str]
    caveats: list[str]
    written_by: str
    model: str | None = None
    prompt_version: str | None = None
    notes: list[str] = field(default_factory=list)


def plain(value):
    if isinstance(value, Decimal):
        # Effects divide by supplier counts, so cap long expansions at 6 decimals for display.
        return format(value if value.as_tuple().exponent >= -6 else value.quantize(MAX_PLACES), "f")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: plain(v) for k, v in value.items()}
    if isinstance(value, list):
        return [plain(v) for v in value]
    return value


def to_json(a: Answer) -> dict:
    return plain(asdict(a))
