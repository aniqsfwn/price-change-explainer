from dataclasses import replace
from decimal import Decimal

import pytest

from src import clean, compare
from tests.fixtures import write_all


@pytest.fixture
def ds(tmp_path):
    return clean.load_dataset(*write_all(tmp_path))


def item(cmp, material):
    return next(i for i in cmp.items if i.material == material)


def effects(i):
    return i.price_effect + i.fx_effect + i.mix_effect + i.other_effect


def test_product_totals(ds):
    cmp = compare.compare_product(ds, "200001")
    assert (cmp.old_total, cmp.new_total, cmp.change) == (Decimal("0.8463"), Decimal("0.9267"), Decimal("0.0804"))
    assert cmp.name == "RICE COOKER 1.8L"
    assert compare.list_products(ds) == [("200001", "RICE COOKER 1.8L")]


def test_effects_sum_to_change(ds):
    cmp = compare.compare_product(ds, "200001")
    seal = item(cmp, "100005")
    assert seal.status == "changed"
    assert seal.change == Decimal("0.0980")
    assert effects(seal) == seal.change
    assert seal.price_effect > 0 and seal.fx_effect > 0 and seal.mix_effect == 0


def test_supplier_moves(ds):
    seal = item(compare.compare_product(ds, "200001"), "100005")
    moves = {m.vendor: m for m in seal.suppliers}
    assert moves["100015"].old_price == Decimal("0.1117") and moves["100015"].new_price == Decimal("0.1268")
    assert moves["100015"].old_rate == Decimal("4.95") and moves["100015"].new_rate == Decimal("5.02")
    assert sum(m.price_effect for m in seal.suppliers) == seal.price_effect


def test_fx_only_item(ds):
    screw = ds.old_boms["200001"].items[1]
    screw.suppliers = [replace(screw.suppliers[0], price=Decimal("17.94")),
                       replace(screw.suppliers[1], price=Decimal("3.95"))]
    found = item(compare.compare_product(ds, "200001"), "100043")
    assert found.price_effect == 0
    assert found.fx_effect > 0
    assert effects(found) == found.change


def test_added_and_removed_items(ds):
    old = ds.old_boms["200001"]
    old.items = [old.items[0], replace(old.items[1], material="100099", description="OLD PART")]
    cmp = compare.compare_product(ds, "200001")
    assert item(cmp, "100043").status == "added"
    assert item(cmp, "100043").old_value is None
    gone = item(cmp, "100099")
    assert gone.status == "removed" and gone.new_value is None and gone.change == -gone.old_value


def test_qty_change_goes_to_other(ds):
    old = ds.old_boms["200001"]
    old.items[1] = replace(old.items[1], qty=Decimal("10"), value=Decimal("0.2035"))
    found = item(compare.compare_product(ds, "200001"), "100043")
    assert found.old_qty == Decimal("10") and found.new_qty == Decimal("12.000")
    assert found.other_effect != 0
    assert effects(found) == found.change


def test_no_old_bom_product(ds):
    del ds.old_boms["200001"]
    cmp = compare.compare_product(ds, "200001")
    assert cmp.old_total is None and cmp.change is None
    assert {i.status for i in cmp.items} == {"added"}
    assert all(i.share is None for i in cmp.items)
    assert "no FY2025 costing found" in cmp.notes[0]


def test_cost_down_and_zero_change_shares(ds):
    ds.old_boms["200001"].material_cost = Decimal("1.9267")
    cmp = compare.compare_product(ds, "200001")
    assert cmp.change == Decimal("-1.0000")
    assert item(cmp, "100005").share < 0
    ds.old_boms["200001"].material_cost = Decimal("0.9267")
    cmp = compare.compare_product(ds, "200001")
    assert all(i.share is None for i in cmp.items)


def test_items_sorted_by_size(ds):
    cmp = compare.compare_product(ds, "200001")
    sizes = [abs(i.change) for i in cmp.items]
    assert sizes == sorted(sizes, reverse=True)


def test_unknown_product_raises(ds):
    with pytest.raises(KeyError):
        compare.compare_product(ds, "999999")
