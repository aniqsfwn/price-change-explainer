import argparse
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path

from src import clean, costing, explain, launcher
from src.answer import to_json
from src.settings import load_settings


def run_clean(args) -> None:
    ds = clean.load_dataset(Path(args.exports), Path(args.company))
    counts = clean.write_clean(ds, Path(args.out))
    found = costing.check_reproduction(ds)
    print(f"SAP unit costs reproduced: {sum(r.matches for r in found)} of {len(found)}")
    print("Rows written:", ", ".join(f"{k} {v}" for k, v in counts.items()))
    for kind, n in sorted(Counter(i.kind for i in ds.issues).items()):
        print(f"  issue {kind}: {n}")


def run_explain(args) -> None:
    s = load_settings()
    s = replace(s, llm_api_key="") if args.no_ai else s
    ds = clean.load_dataset(Path(args.exports), Path(args.company))
    answer = explain.explain(ds, args.product, s)
    if args.json:
        print(json.dumps(to_json(answer), indent=2, ensure_ascii=False))
        return
    reasons = {r.id: r for item in answer.evidence.items.values() for r in item.reasons}
    cmp = answer.comparison
    change = f"{cmp.change:+}" if cmp.change is not None else "no FY2025 costing found"
    print(f"{cmp.product} {cmp.name}: {cmp.old_total} -> {cmp.new_total} MYR ({change}) written by {answer.written_by}")
    for theme in answer.themes:
        print(f"\n[{theme.theme}] {theme.summary}")
        for rid in theme.evidence:
            r = reasons[rid]
            print(f"   {rid} {r.vendor_name}, {r.effective:%d.%m.%Y}: \"{r.remark}\"  ({r.source.label()})")
    print("\nUnexplained items:", ", ".join(answer.unexplained) or "none")
    for line in answer.caveats + answer.notes:
        print("Note:", line)


def main() -> None:
    s = load_settings()
    parser = argparse.ArgumentParser(prog="python -m src")
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("clean", help="clean the legacy files into tidy CSV tables")
    cmd.add_argument("--exports", default=s.export_dir, help="SAP export folder")
    cmd.add_argument("--company", default=s.company_dir, help="company Excel folder")
    cmd.add_argument("--out", default="output/clean")
    cmd.set_defaults(run=run_clean)
    cmd = sub.add_parser("explain", help="explain one product's cost change")
    cmd.add_argument("product")
    cmd.add_argument("--exports", default=s.export_dir)
    cmd.add_argument("--company", default=s.company_dir)
    cmd.add_argument("--no-ai", action="store_true", help="use the rule-based answer only")
    cmd.add_argument("--json", action="store_true")
    cmd.set_defaults(run=run_explain)
    cmd = sub.add_parser("serve", help="start the local page")
    cmd.set_defaults(run=lambda args: launcher.main())
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
