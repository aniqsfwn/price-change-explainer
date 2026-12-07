from datetime import date
from decimal import Decimal

from src import old_bom, sap_files
from tests.fixtures import OLD_ITEMS, write_exports, write_old_bom


def load(tmp_path, **kwargs):
    write_exports(tmp_path / "exports")
    vendors = sap_files.load_vendors(tmp_path / "exports", [])
    path = tmp_path / "OldBOM_FY2025_200001_RICE_COOKER_1.8L.xlsx"
    write_old_bom(path, **kwargs)
    issues = []
    return old_bom.read_old_bom(path, vendors, issues), issues


def test_reads_items_and_suppliers(tmp_path):
    bom, issues = load(tmp_path)
    assert [i.material for i in bom.items] == ["100005", "100043"]
    screw = bom.items[1]
    assert (screw.qty, screw.unit_cost, screw.value) == (Decimal("12"), Decimal("0.02035"), Decimal("0.2442"))
    assert [(s.vendor, s.currency, s.price, s.per) for s in screw.suppliers] == [
        ("100009", "MYR", Decimal("20.05"), Decimal("1000")), ("100015", "EUR", Decimal("4.17"), Decimal("1000"))]
    assert screw.suppliers[1].supplier_raw == "Stuttgart Technik"
    assert issues == []


def test_material_total_date_and_rates(tmp_path):
    bom, _ = load(tmp_path)
    assert (bom.product, bom.name) == ("200001", "RICE COOKER 1.8L")
    assert bom.costing_date == date(2025, 12, 31)
    assert bom.material_cost == Decimal("0.8463")
    assert bom.rates == {"USD": Decimal("4.2"), "EUR": Decimal("4.95")}


def test_sections_and_subtotals_skipped(tmp_path):
    bom, _ = load(tmp_path)
    assert len(bom.items) == len(OLD_ITEMS)
    assert bom.items[0].source.row == 9
    assert bom.items[0].source.sheet == "Costing FY2025"


def test_total_mismatch_flagged(tmp_path):
    _, issues = load(tmp_path, total=0.9)
    assert [i.kind for i in issues] == ["count_mismatch"]


def test_unreadable_file_returns_none(tmp_path):
    path = tmp_path / "OldBOM_bad.xlsx"
    path.write_bytes(b"junk")
    issues = []
    assert old_bom.read_old_bom(path, {}, issues) is None
    assert issues[0].kind == "source_problem"
