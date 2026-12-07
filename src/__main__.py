import argparse
from collections import Counter
from pathlib import Path

from src import clean, costing
from src.settings import load_settings


def run_clean(args) -> None:
    ds = clean.load_dataset(Path(args.exports), Path(args.company))
    counts = clean.write_clean(ds, Path(args.out))
    found = costing.check_reproduction(ds)
    print(f"SAP unit costs reproduced: {sum(r.matches for r in found)} of {len(found)}")
    print("Rows written:", ", ".join(f"{k} {v}" for k, v in counts.items()))
    for kind, n in sorted(Counter(i.kind for i in ds.issues).items()):
        print(f"  issue {kind}: {n}")


def main() -> None:
    s = load_settings()
    parser = argparse.ArgumentParser(prog="python -m src")
    sub = parser.add_subparsers(dest="command", required=True)
    cmd = sub.add_parser("clean", help="clean the legacy files into tidy CSV tables")
    cmd.add_argument("--exports", default=s.export_dir, help="SAP export folder")
    cmd.add_argument("--company", default=s.company_dir, help="company Excel folder")
    cmd.add_argument("--out", default="output/clean")
    cmd.set_defaults(run=run_clean)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
