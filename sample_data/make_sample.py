"""Cuts the legacy folders down to a few products, keeping every file's own layout.

Usage: python -m sample_data.make_sample --exports <SAP export folder> --company <company folder>
"""
import argparse
import re
import shutil
from pathlib import Path

from src import sap_files
from src.money import code

PRODUCTS = ["200004", "200005", "200006"]
HERE = Path(__file__).resolve().parent
COUNT_FIELD = re.compile(r"^\d+$")


def lines_of(path: Path) -> list[str]:
    return path.read_bytes().decode("utf-8-sig").splitlines()


def write(path: Path, lines: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))


def set_count(line: str, count: int) -> str:
    fields = line.split(";")
    i = next(i for i, f in enumerate(fields) if i > 0 and COUNT_FIELD.match(f.strip()))
    fields[i] = str(count)
    return ";".join(fields)


def cut_report(path: Path, keep) -> list[str]:
    """Keeps data rows for which keep(fields) is true, and rewrites the group and total counts."""
    lines = lines_of(path)
    start = next(i for i, line in enumerate(lines) if line.startswith("-"))
    out, group, total = lines[:start + 1], [], 0
    for line in lines[start + 1:]:
        fields = line.split(";")
        if fields[0].isdigit():
            if keep(fields):
                group.append(line)
        elif fields[0] == "*":
            if group:
                has_money = any("," in f for f in fields[1:])
                out += group + [line if has_money else set_count(line, len(group))]
                total += len(group)
            group = []
        elif fields[0] == "**":
            out.append(set_count(line, total))
    return out


def cut_table(path: Path, keep_codes: set[str], column: str) -> list[str]:
    lines = lines_of(path)
    start = next(i for i, line in enumerate(lines) if "\t" in line)
    index = lines[start].split("\t").index(column)
    rows = [line for line in lines[start + 1:] if "\t" in line and code(line.split("\t")[index]) in keep_codes]
    head = [re.sub(r"\d+$", str(len(rows)), line) if line.startswith("Number of entries") else line
            for line in lines[:start + 1]]
    return head + rows


def make_sample(exports: Path, company: Path, out: Path, products: list[str]) -> None:
    exports, company = Path(exports), Path(company)
    bom = sap_files.load_bom(exports, [])
    wanted = set(products)
    materials = {line.material for p in products for line in bom.get(p, [])}
    conditions = [c for c in sap_files.load_conditions(exports, []) if c.material in materials]
    vendors = {c.vendor for c in conditions}
    target = Path(out) / "exports"
    if target.parent.exists():
        shutil.rmtree(target.parent / "exports", ignore_errors=True)
        shutil.rmtree(target.parent / "company_files", ignore_errors=True)
    write(target / sap_files.BOM_FILE, cut_report(exports / sap_files.BOM_FILE, lambda f: code(f[0]) in wanted))
    write(target / sap_files.COSTED_FILE, cut_report(exports / sap_files.COSTED_FILE, lambda f: code(f[0]) in wanted))
    write(target / sap_files.CONDITIONS_FILE,
          cut_report(exports / sap_files.CONDITIONS_FILE, lambda f: code(f[2]) in materials))
    write(target / sap_files.MARA_FILE, cut_table(exports / sap_files.MARA_FILE, materials | wanted, "MATNR"))
    write(target / sap_files.LFA1_FILE, cut_table(exports / sap_files.LFA1_FILE, vendors, "LIFNR"))
    shutil.copyfile(exports / sap_files.TCURR_FILE, target / sap_files.TCURR_FILE)
    for folder in company.iterdir():
        if not folder.is_dir():
            continue
        dest = Path(out) / "company_files" / folder.name
        for path in folder.glob("*.xlsx"):
            numbers = set(re.findall(r"_(\d{6})_", path.name))
            if numbers & (materials | wanted):
                dest.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, dest / path.name)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exports", required=True)
    parser.add_argument("--company", required=True)
    parser.add_argument("--out", default=str(HERE))
    parser.add_argument("--products", nargs="+", default=PRODUCTS)
    args = parser.parse_args()
    make_sample(Path(args.exports), Path(args.company), Path(args.out), args.products)
    print(f"Sample written to {args.out} for products {', '.join(args.products)}")


if __name__ == "__main__":
    main()
