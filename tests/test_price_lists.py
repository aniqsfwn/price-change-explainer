from datetime import date
from decimal import Decimal

import pytest
from openpyxl import Workbook

from src import price_lists, sap_files
from tests.fixtures import PRICE_ROWS, write_exports, write_price_list

ROWS = [
    (date(2026, 1, 1), "ANGGUN PACKAGING SDN BHD", "MYR", 17.94, 1000, None, False),
    ("01-Jan-26", "Stuttgart Technik", "EUR", 3.95, 1000, "Volume discount", False),
    ("01/10/2025", "ANGGUN PACKAGING SDN BHD", "MYR", 20.05, 1000, "labour cost ?", False),
    (date(2027, 1, 1), "Stuttgart Technik", "EUR", None, 1000, "TBC", True),
]


@pytest.fixture
def sap(tmp_path):
    write_exports(tmp_path / "exports")
    issues = []
    return sap_files.load_vendors(tmp_path / "exports", issues), sap_files.load_conditions(tmp_path / "exports", issues)


def read(tmp_path, sap, layout, rows=ROWS, material="100043", name=None):
    path = tmp_path / (name or f"PriceList_{material}_SCREW.xlsx")
    write_price_list(path, layout, material, "SCREW M4X12 PAN HEAD", rows)
    issues = []
    return price_lists.read_price_list(path, *sap, issues), issues


@pytest.mark.parametrize("layout", ["A", "B", "C", "D"])
def test_each_layout_reads(tmp_path, sap, layout):
    rows, issues = read(tmp_path, sap, layout)
    got = sorted((r.effective, r.vendor, r.price, r.per, r.pending) for r in rows)
    assert got == [
        (date(2025, 10, 1), "100009", Decimal("20.05"), Decimal("1000"), False),
        (date(2026, 1, 1), "100009", Decimal("17.94"), Decimal("1000"), False),
        (date(2026, 1, 1), "100015", Decimal("3.95"), Decimal("1000"), False),
        (date(2027, 1, 1), "100015", None, Decimal("1000"), True),
    ]
    assert {r.layout for r in rows} == {layout}
    assert issues == []


def test_layout_c_carries_supplier(tmp_path, sap):
    rows, _ = read(tmp_path, sap, "C")
    assert sum(1 for r in rows if r.vendor == "100009") == 2


def test_yellow_row_pending(tmp_path, sap):
    rows, _ = read(tmp_path, sap, "A")
    pending = [r for r in rows if r.pending]
    assert len(pending) == 1 and pending[0].remark == "TBC"


def test_per_from_sap_when_missing(tmp_path, sap):
    rows, _ = read(tmp_path, sap, "D")
    assert {r.per for r in rows} == {Decimal("1000")}


def test_unknown_supplier_kept_without_vendor(tmp_path, sap):
    rows, _ = read(tmp_path, sap, "A", rows=[(date(2027, 1, 1), "Munich Sensortechnik", "EUR", 18.28, 1000, "New vendor", False)])
    assert rows[0].vendor is None and rows[0].per is None
    assert rows[0].supplier_raw == "Munich Sensortechnik"


def test_text_price_and_currency_check(tmp_path, sap):
    good = [(date(2027, 1, 1), "Anggun Packaging", "MYR", "MYR 18.54", 1000, "x", False)]
    rows, issues = read(tmp_path, sap, "B", rows=good)
    assert rows[0].price == Decimal("18.54") and issues == []
    bad = [(date(2027, 1, 1), "Anggun Packaging", "MYR", "EUR 18.54", 1000, "x", False)]
    _, issues = read(tmp_path, sap, "B", rows=bad, name="PriceList_100043_B.xlsx")
    assert [i.kind for i in issues] == ["currency_mismatch"]


def test_unknown_header_is_issue(tmp_path, sap):
    path = tmp_path / "PriceList_100043_X.xlsx"
    wb = Workbook()
    wb.active.append(["When", "Who", "How much"])
    wb.save(path)
    issues = []
    assert price_lists.read_price_list(path, *sap, issues) == []
    assert issues[0].kind == "layout_unknown"


def test_remark_verbatim_and_source(tmp_path, sap):
    rows, _ = read(tmp_path, sap, "A")
    row = next(r for r in rows if r.remark == "labour cost ?")
    assert row.source.file == "PriceList_100043_SCREW.xlsx"
    assert row.source.sheet == "Price History"
    assert row.source.row == 7


def test_material_code_from_sheet_beats_file_name(tmp_path, sap):
    rows, issues = read(tmp_path, sap, "B", name="PriceList_999999_WRONG.xlsx")
    assert {r.material for r in rows} == {"100043"}
    assert [i.kind for i in issues] == ["material_mismatch"]


def test_fixture_rows_all_read(tmp_path, sap):
    rows, _ = read(tmp_path, sap, "A", rows=PRICE_ROWS["100005"], material="100005")
    assert len(rows) == len(PRICE_ROWS["100005"])
