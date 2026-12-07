"""Runs only when EXPORT_DIR and COMPANY_DIR point at real legacy folders."""
import os
from pathlib import Path

import pytest

from src import clean, costing

EXPORTS, COMPANY = os.environ.get("EXPORT_DIR"), os.environ.get("COMPANY_DIR")
pytestmark = pytest.mark.skipif(not (EXPORTS and COMPANY), reason="real folders not configured")


def test_every_sap_cost_reproduced_or_flagged():
    ds = clean.load_dataset(Path(EXPORTS), Path(COMPANY))
    flagged = {i.material for i in ds.issues if i.kind in ("excel_sap_conflict", "sap_not_updated")}
    for r in costing.check_reproduction(ds):
        assert r.matches or r.material in flagged, r


def test_no_source_problems():
    ds = clean.load_dataset(Path(EXPORTS), Path(COMPANY))
    assert not [i for i in ds.issues if i.kind in ("source_problem", "layout_unknown", "missing_file")]
