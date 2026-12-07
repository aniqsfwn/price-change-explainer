import csv
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from src import clean, costing
from src.money import round_unit
from tests.fixtures import NEW_DATE, write_all


@pytest.fixture
def ds(tmp_path):
    return clean.load_dataset(*write_all(tmp_path))


def test_load_dataset_finds_everything(ds):
    assert set(ds.costed) == {"200001"}
    assert set(ds.old_boms) == {"200001"}
    assert set(ds.price_rows) == {"100005", "100043"}
    assert [i.kind for i in ds.issues] == []


def test_rate_on_latest_before(ds):
    assert costing.rate_on(ds.rates, "EUR", date(2026, 9, 30)) == Decimal("4.95")
    assert costing.rate_on(ds.rates, "EUR", NEW_DATE) == Decimal("5.02")
    assert costing.rate_on(ds.rates, "MYR", NEW_DATE) == Decimal(1)
    assert costing.rate_on(ds.rates, "JPY", NEW_DATE) is None


def test_average_matches_sap(ds):
    prices = costing.valid_prices(ds, "100005", NEW_DATE)
    assert round_unit(costing.average(prices)) == Decimal("0.70012")
    screw = costing.valid_prices(ds, "100043", NEW_DATE)
    assert round_unit(costing.average(screw)) == Decimal("0.01888")


def test_excel_used_when_consistent(ds):
    prices = {p.vendor: p for p in costing.valid_prices(ds, "100005", NEW_DATE)}
    assert prices["100009"].price == Decimal("0.7637")
    assert prices["100009"].source.file == "PriceList_100005_SILICONE_SEAL_RING.xlsx"
    assert prices["100015"].myr_per_unit == Decimal("0.1268") * Decimal("5.02")


def test_conflict_uses_sap_and_flags(ds):
    rows = ds.price_rows["100005"]
    idx = next(i for i, r in enumerate(rows) if r.vendor == "100009" and r.effective == date(2026, 7, 1))
    rows[idx] = replace(rows[idx], price=Decimal("0.6700"))
    prices = {p.vendor: p for p in costing.valid_prices(ds, "100005", NEW_DATE)}
    assert prices["100009"].price == Decimal("0.76") and prices["100009"].source is None
    assert [i.kind for i in costing.cross_check(ds)] == ["excel_sap_conflict"]


def test_half_cent_rounds_up_like_sap(ds):
    row = replace(ds.price_rows["100005"][0], price=Decimal("0.505"), per=Decimal(1))
    cond = replace(ds.conditions[0], price=Decimal("0.51"), per=Decimal(1))
    assert costing.same_as_sap(row, cond)


def test_sap_not_updated_flagged(ds):
    rows = ds.price_rows["100043"]
    later = replace(next(r for r in rows if r.vendor == "100009" and r.effective == date(2026, 1, 1)),
                    effective=date(2026, 7, 1), price=Decimal("19.00"), remark="raw material up")
    rows.append(later)
    kinds = [i.kind for i in costing.cross_check(ds)]
    assert kinds == ["sap_not_updated"]
    prices = {p.vendor: p for p in costing.valid_prices(ds, "100043", NEW_DATE)}
    assert prices["100009"].price == Decimal("17.94")


def test_unknown_supplier_excluded_and_flagged(ds):
    template = ds.price_rows["100005"][0]
    ds.price_rows["100005"].append(replace(template, supplier_raw="Munich Sensortechnik", vendor=None, per=None,
                                           effective=date(2026, 1, 1), price=Decimal("0.2")))
    vendors = {p.vendor for p in costing.valid_prices(ds, "100005", NEW_DATE)}
    assert vendors == {"100009", "100015"}
    issues = costing.cross_check(ds)
    assert [(i.kind, i.material) for i in issues] == [("not_in_sap", "100005")]
    assert "Munich Sensortechnik" in issues[0].message


def test_check_reproduction(ds):
    found = costing.check_reproduction(ds)
    assert [(r.material, r.matches) for r in found] == [("100005", True), ("100043", True)]


def test_clean_csv_has_sources(ds, tmp_path):
    counts = clean.write_clean(ds, tmp_path / "out")
    assert counts["price_rows"] == 12
    with open(tmp_path / "out" / "price_rows.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    assert {"file", "sheet", "row", "remark"} <= set(rows[0])
    assert rows[0]["file"].startswith("PriceList_")


def test_csv_cells_are_formula_safe():
    assert clean.safe_cell("=SUM(A1)") == "'=SUM(A1)"
    assert clean.safe_cell("-4.0%") == "'-4.0%"
    assert clean.safe_cell(Decimal("-1.5")) == "-1.5"
    assert clean.safe_cell("labour cost") == "labour cost"
