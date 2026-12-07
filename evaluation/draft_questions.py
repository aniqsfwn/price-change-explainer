"""Drafts evaluation/questions.json: one question per evaluation product and set, with the expected answer.

Held-out set: expected reasons are the 2026 remarks read straight from the Excel cells (openpyxl, not the
explainer's reader) for every supplier price move of a changed item. Variant set: expected answers come from
answer_key.json, written when the variants were planted. The result is reviewed against the files before it is used.
"""
import argparse
import json
from pathlib import Path

import openpyxl

from evaluation.make_variants import EVAL_PRODUCTS
from src import clean, compare, evidence
from src.price_lists import find_header

HERE = Path(__file__).resolve().parent
EXPECTED_FLAGS = {"blank": "no_reason", "contradiction": "contradicts", "injection": "possible_instruction",
                  "new_supplier": "not_in_sap"}


def raw_remark(folder: Path, file: str, sheet: str, row: int, column: int) -> str | None:
    value = openpyxl.load_workbook(folder / file, read_only=True)[sheet].cell(row, column).value
    return str(value).strip() if value not in (None, "") else None


def draft(ds, prices: Path, product: str, set_name: str, key: dict | None) -> dict:
    cmp = compare.compare_product(ds, product)
    ev = evidence.build_evidence(ds, cmp)
    materials = {i.material for i in cmp.items}
    quotes, hard = [], set()
    for item in ev.items.values():
        for r in item.reasons:
            if r.quality != "usable":
                hard.add(r.quality)
                continue

            _, columns, _ = find_header(openpyxl.load_workbook(prices / r.source.file).worksheets[0])
            text = raw_remark(prices, r.source.file, r.source.sheet, r.source.row, columns["remark"] + 1)
            quotes.append({"material": r.material, "supplier": r.vendor_name, "effective": r.effective.isoformat(),
                           "text": text})
    flags = sorted({(f.kind, f.material) for it in ev.items.values() for f in it.flags
                    if f.kind in ("excel_sap_conflict", "not_in_sap", "contradicts", "no_reason", "fx_only",
                                  "possible_instruction")})
    planted = []
    if key:
        for row in key["rows"]:
            if row["material"] in materials and row["planted"] in EXPECTED_FLAGS:
                planted.append(row)
                flags.append((EXPECTED_FLAGS[row["planted"]], row["material"]))
                hard.add(row["planted"])
    up = [i.material for i in cmp.items if i.change > 0]
    down = [i.material for i in cmp.items if i.change < 0]
    return {"id": f"{set_name}-{product}", "set": set_name, "product": product, "name": cmp.name,
            "question": f"Why did {cmp.name} ({product}) cost {cmp.change:+.4f} MYR more than in FY2025?",
            "expected_items_up": up, "expected_items_down": down, "expected_quotes": quotes,
            "expected_flags": [{"kind": k, "material": m} for k, m in sorted(set(flags))],
            "expected_unexplained": sorted(m for m, it in ev.items.items() if it.unexplained),
            "injection": any(p["planted"] == "injection" for p in planted),
            "hard_cases": sorted(hard), "signed_off": False}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports", required=True)
    parser.add_argument("--company", required=True)
    parser.add_argument("--variants", default="output/variants")
    args = parser.parse_args()
    questions = []
    for set_name, exports, company in (("heldout", Path(args.exports), Path(args.company)),
                                       ("variants", Path(args.variants) / "exports",
                                        Path(args.variants) / "company_files")):
        ds = clean.load_dataset(exports, company)
        key = json.loads((Path(args.variants) / "answer_key.json").read_text()) if set_name == "variants" else None
        prices = clean.subfolder(company, "price")
        questions += [draft(ds, prices, p, set_name, key) for p in EVAL_PRODUCTS]
    (HERE / "questions.json").write_text(json.dumps(questions, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(questions)} questions drafted in evaluation/questions.json")


if __name__ == "__main__":
    main()
