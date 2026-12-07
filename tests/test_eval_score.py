from evaluation.eval import score


def answer(*cited):
    reasons = [{"id": f"E{i}", "material": m, "vendor_name": v, "effective": d} for i, (m, v, d) in enumerate(cited)]
    return {"evidence": {"items": {"1": {"reasons": reasons, "flags": []}}},
            "themes": [{"summary": "", "evidence": [r["id"] for r in reasons]}], "unexplained": [], "written_by": "ai"}


QUESTION = {"expected_quotes": [{"material": "1", "supplier": "A", "effective": "2026-01-01", "text": "labour"}],
            "expected_not_reasons": [{"material": "1", "supplier": "B", "effective": "2026-09-01", "text": "steel up"}],
            "expected_flags": [], "expected_unexplained": [], "injection": False}


# A real remark that should not be cited is counted on its own, never as made up.
def test_not_reason_cited_is_counted_apart_from_made_up():
    result = score(QUESTION, answer(("1", "A", "2026-01-01"), ("1", "B", "2026-09-01"), ("1", "C", "2026-01-01")), [])
    assert result["reasons_found"] == 1
    assert result["not_reasons_cited"] == 1
    assert result["reasons_made_up"] == 1


def test_questions_without_not_reasons_still_score():
    plain = {k: v for k, v in QUESTION.items() if k != "expected_not_reasons"}
    assert score(plain, answer(("1", "B", "2026-09-01")), [])["reasons_made_up"] == 1
