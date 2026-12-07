import json
from datetime import date

from evaluation.make_variants import make_variants
from sample_data.make_sample import make_sample
from src import clean, costing, sap_files
from tests.fixtures import write_all


def test_sample_loads_and_reproduces(tmp_path):
    exports, company = write_all(tmp_path / "full")
    out = tmp_path / "sample"
    make_sample(exports, company, out, ["200001"])
    ds = clean.load_dataset(out / "exports", out / "company_files")
    assert list(ds.costed) == ["200001"]
    assert all(r.matches for r in costing.check_reproduction(ds))
    assert not [i for i in ds.issues if i.kind in ("count_mismatch", "missing_file")]


def test_sample_has_only_needed_files(tmp_path):
    exports, company = write_all(tmp_path / "full")
    extra = company / "price_lists" / "PriceList_100999_UNUSED_PART.xlsx"
    extra.write_bytes((company / "price_lists" / "PriceList_100005_SILICONE_SEAL_RING.xlsx").read_bytes())
    out = tmp_path / "sample"
    make_sample(exports, company, out, ["200001"])
    names = sorted(p.name for p in (out / "company_files" / "price_lists").iterdir())
    assert names == ["PriceList_100005_SILICONE_SEAL_RING.xlsx", "PriceList_100043_SCREW_M4X12_PAN_HEAD.xlsx"]
    vendors = sap_files.load_vendors(out / "exports", [])
    assert set(vendors) == {"100009", "100015"}


def test_variants_rewrite_remarks_and_keep_costs(tmp_path):
    exports, company = write_all(tmp_path / "full")
    before = clean.load_dataset(exports, company)
    out = tmp_path / "variants"
    make_variants(exports, company, out, ["200001"], seed=7)
    ds = clean.load_dataset(out / "exports", out / "company_files")
    assert all(r.matches for r in costing.check_reproduction(ds))
    key = json.loads((out / "answer_key.json").read_text())
    planted = {row["planted"] for row in key["rows"]}
    assert {"rewritten", "injection", "new_supplier"} <= planted
    old_remarks = {r.remark for rows in before.price_rows.values() for r in rows}
    window = [r for rows in ds.price_rows.values() for r in rows
              if date(2025, 12, 31) < r.effective <= date(2026, 12, 1) and r.vendor]
    assert not {r.remark for r in window if r.remark} & (old_remarks - {None})
    assert any(r.vendor is None and r.effective.year == 2026 for rows in ds.price_rows.values() for r in rows)
