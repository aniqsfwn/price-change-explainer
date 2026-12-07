import re

from src.records import Vendor

SUFFIXES = {"SDN", "BHD", "BERHAD", "CO", "LTD", "LIMITED", "GMBH", "INC", "JSC", "PLC"}
PUNCTUATION = re.compile(r"[^A-Z0-9 ]+")


def normalise(name: str) -> str:
    words = PUNCTUATION.sub(" ", (name or "").upper()).split()
    return " ".join(w for w in words if w not in SUFFIXES)


def match_vendor(name: str, vendors: dict[str, Vendor]) -> str | None:
    """SAP vendor code for a name as typed in Excel, or None when no single vendor fits."""
    wanted = (name or "").strip().upper()
    if not wanted:
        return None
    for code, vendor in vendors.items():
        if vendor.name.upper() == wanted:
            return code
    short = normalise(wanted)
    known = {code: normalise(v.name) for code, v in vendors.items()}
    for test in (lambda n: n == short,
                 lambda n: len(short) >= 3 and n.startswith(short),
                 lambda n: n.split()[:2] == short.split()[:2] and len(short.split()) >= 2):
        hits = [code for code, n in known.items() if test(n)]
        if len(hits) == 1:
            return hits[0]
        if hits:
            return None
    return None
