from datetime import date
from decimal import Decimal

from src import sap_files
from tests.fixtures import write_exports


def test_rates_inverted_date(tmp_path):
    write_exports(tmp_path)
    rates = sap_files.load_rates(tmp_path, [])
    eur = sorted((r.valid_from, r.myr) for r in rates if r.currency == "EUR")
    assert eur == [(date(2025, 10, 1), Decimal("4.95")), (date(2026, 10, 1), Decimal("5.02"))]


def test_vendors_and_materials(tmp_path):
    write_exports(tmp_path)
    vendors = sap_files.load_vendors(tmp_path, [])
    assert vendors["100015"].name == "STUTTGART TECHNIK KOMPONENTEN GMBH"
    assert vendors["100015"].currency == "EUR"
    materials = sap_files.load_materials(tmp_path, [])
    assert materials["200001"].kind == "FERT"


def test_costed_bom_parsed(tmp_path):
    write_exports(tmp_path)
    issues = []
    costed = sap_files.load_costed(tmp_path, issues)["200001"]
    assert costed.costing_date == date(2026, 12, 1)
    assert costed.name == "RICE COOKER 1.8L"
    assert costed.material_cost == Decimal("0.9267")
    screw = costed.lines[1]
    assert (screw.material, screw.qty, screw.unit_cost, screw.value) == ("100043", Decimal("12.000"), Decimal("0.01888"), Decimal("0.2266"))
    assert issues == []


def test_bom_parsed(tmp_path):
    write_exports(tmp_path)
    bom = sap_files.load_bom(tmp_path, [])
    assert [line.material for line in bom["200001"]] == ["100005", "100043"]


def test_conditions_per_and_dates(tmp_path):
    write_exports(tmp_path)
    conditions = sap_files.load_conditions(tmp_path, [])
    screw = [c for c in conditions if c.material == "100043" and c.vendor == "100009"]
    assert screw[0].per == Decimal("1000")
    assert screw[-1].valid_to == date(9999, 12, 31)
    assert screw[-1].price == Decimal("17.94")


def test_count_mismatch_flagged(tmp_path):
    write_exports(tmp_path)
    path = tmp_path / "SAP_EXPORT_BOM.csv"
    lines = path.read_text().splitlines()
    path.write_text("\n".join(lines[:6] + lines[7:]))
    issues = []
    sap_files.load_bom(tmp_path, issues)
    assert [i.kind for i in issues] == ["count_mismatch", "count_mismatch"]


def test_missing_file_is_issue(tmp_path):
    issues = []
    assert sap_files.load_bom(tmp_path, issues) == {}
    assert issues[0].kind == "missing_file"
