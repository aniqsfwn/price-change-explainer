from pathlib import Path

import openpyxl

from src.records import Issue

ALLOWED = {".csv", ".txt", ".xlsx"}
MAX_BYTES = 20 * 1024 * 1024
ENCODINGS = ("utf-8-sig", "cp1252")


def list_inputs(folder: Path, pattern: str, issues: list[Issue]) -> list[Path]:
    found = []
    for path in sorted(Path(folder).glob(pattern)):
        if not path.is_file() or path.name.startswith("~$"):
            continue
        if path.suffix.lower() not in ALLOWED:
            issues.append(Issue("unsupported_type", f"{path.name}: only .csv, .txt and .xlsx files are read"))
        elif path.stat().st_size > MAX_BYTES:
            issues.append(Issue("too_large", f"{path.name}: larger than {MAX_BYTES // (1024 * 1024)} MB, skipped"))
        else:
            found.append(path)
    return found


def read_text(path: Path, issues: list[Issue]) -> str | None:
    try:
        raw = Path(path).read_bytes()
    except OSError as error:
        issues.append(Issue("source_problem", f"{Path(path).name}: cannot be read ({error.strerror})"))
        return None
    for encoding in ENCODINGS:
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    issues.append(Issue("source_problem", f"{Path(path).name}: unknown text encoding"))
    return None


def open_workbook(path: Path, issues: list[Issue]):
    # data_only: formulas are never evaluated by us; their cached values are read as plain values.
    try:
        return openpyxl.load_workbook(path, data_only=True)
    except Exception as error:
        issues.append(Issue("source_problem", f"{Path(path).name}: not a readable Excel file ({type(error).__name__})"))
        return None


def cell_text(value) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text or None
