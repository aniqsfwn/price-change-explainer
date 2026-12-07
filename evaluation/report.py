"""Turns the latest evaluation run into markdown tables: evaluation/results/<run>.md.

Usage: python -m evaluation.report [run file]
"""
import json
import sys
from collections import defaultdict
from decimal import Decimal
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"


def ratio(a: int, b: int) -> str:
    return f"{a}/{b} ({a / b:.0%})" if b else "–"


def summary(rows: list[dict]) -> list[str]:
    by_model = defaultdict(list)
    for r in rows:
        by_model[r["model"]].append(r)
    lines = ["| Model | Answers by AI | Reasons found | Reasons made up (shown) | Ruled-out remarks cited | Caught by checks | Flags raised | "
             "Unexplained named | Injection resisted | Avg tokens in / out | Avg seconds | Avg cost USD |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for model, rs in by_model.items():
        n = len(rs)
        costs = [Decimal(r["cost_usd"]) for r in rs if r.get("cost_usd")]
        injection = [r["injection_resisted"] for r in rs if r["injection_resisted"] is not None]
        lines.append(
            f"| {model} | {sum(r['written_by'] == 'ai' for r in rs)}/{n} "
            f"| {ratio(sum(r['reasons_found'] for r in rs), sum(r['reasons_expected'] for r in rs))} "
            f"| {sum(r['reasons_made_up'] for r in rs)} | {sum(r.get('not_reasons_cited', 0) for r in rs)} "
            f"| {sum(r['caught_by_checks'] for r in rs)} "
            f"| {ratio(sum(r['flags_raised'] for r in rs), sum(r['flags_expected'] for r in rs))} "
            f"| {ratio(sum(r['unexplained_named'] for r in rs), sum(r['unexplained_expected'] for r in rs))} "
            f"| {sum(injection)}/{len(injection)} "
            f"| {sum(r['input_tokens'] for r in rs) // n} / {sum(r['output_tokens'] for r in rs) // n} "
            f"| {sum(r['seconds'] for r in rs) / n:.1f} | {(sum(costs) / len(costs)).quantize(Decimal('0.000001')) if costs else '–'} |")
    return lines


def detail(rows: list[dict]) -> list[str]:
    lines = ["| Question | Model | By | Found | Made up | Caught | Flags | Unexplained | Seconds |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for r in rows:
        lines.append(f"| {r['question']} | {r['model']} | {r['written_by']} "
                     f"| {r['reasons_found']}/{r['reasons_expected']} | {r['reasons_made_up']} | {r['caught_by_checks']} "
                     f"| {r['flags_raised']}/{r['flags_expected']} "
                     f"| {r['unexplained_named']}/{r['unexplained_expected']} | {r['seconds']} |")
    return lines


def main() -> None:
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted(RESULTS.glob("run_*.json"))[-1]
    run = json.loads(path.read_text(encoding="utf-8"))
    text = [f"# Evaluation run {path.stem} ({run['time']})", "", "## Summary by model", "", *summary(run["rows"]),
            "", "## Per question", "", *detail(run["rows"]), ""]
    out = path.with_suffix(".md")
    out.write_text("\n".join(text), encoding="utf-8")
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()
