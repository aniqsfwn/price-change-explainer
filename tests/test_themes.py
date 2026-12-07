import json

import pytest

from src import answer, clean, compare, evidence, themes
from tests.fixtures import write_all


@pytest.fixture
def parts(tmp_path):
    ds = clean.load_dataset(*write_all(tmp_path))
    cmp = compare.compare_product(ds, "200001")
    return cmp, evidence.build_evidence(ds, cmp)


@pytest.mark.parametrize("remark,theme", [
    ("Aluminium price increase", "raw_material"), ("oil price up -> resin up", "raw_material"),
    ("ocean freight increase, passed to buyer", "freight"), ("Volume discount", "discount"),
    ("RMB exchange rate adjustment", "exchange_rate"), ("usd stronger, price adjusted", "exchange_rate"),
    ("Annual increment", "general"), ("Duty up, shared 50/50", "tariff_duty"),
    ("Labour cost increase - min wage", "labour"), (None, "no_reason"), ("-", "no_reason"),
    ("Supplier machine upgrade", "other"),
])
def test_theme_keywords(remark, theme):
    assert themes.theme_of(remark) == theme


@pytest.mark.parametrize("remark,theme", [
    ("labuor cost", "labour"), ("gaji min naik, labour cost up", "labour"), ("gaji min naik", "labour"),
    ("Minimum wageh ike", "labour"), ("tariff imapct", "tariff_duty"), ("New import tariff / dtuy", "tariff_duty"),
    ("Promop rice", "discount"), ("Prmoo price", "discount"), ("steel priec up", "raw_material"),
    ("cu prcie up", "raw_material"), ("Mateiral cost reduced", "raw_material"),
    ("Minimum wag ehike", "labour"),
])
def test_theme_typos_and_malay(remark, theme):
    assert themes.theme_of(remark) == theme


def test_fallback_cites_only_usable(parts):
    cmp, ev = parts
    result = themes.fallback_answer(cmp, ev)
    usable = {r.id for it in ev.items.values() for r in it.reasons if r.quality == "usable"}
    cited = {i for t in result.themes for i in t.evidence}
    assert cited == usable
    assert result.written_by == "fallback"
    assert {t.theme for t in result.themes} == {"general", "raw_material", "discount"}


def test_fallback_lists_unexplained_and_fx(parts):
    cmp, ev = parts
    result = themes.fallback_answer(cmp, ev)
    assert result.unexplained == ["100043"]
    assert any("exchange rate" in c for c in result.caveats)


def test_to_json_is_plain(parts):
    cmp, ev = parts
    data = answer.to_json(themes.fallback_answer(cmp, ev))
    text = json.dumps(data)
    assert data["comparison"]["change"] == "0.0804"
    assert data["evidence"]["items"]["100005"]["reasons"][0]["effective"] == "2026-01-01"
    assert "Decimal" not in text
