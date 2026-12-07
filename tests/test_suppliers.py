from src.records import Vendor
from src.suppliers import match_vendor, normalise

VENDORS = {code: Vendor(code, name, "", "", "") for code, name in [
    ("100009", "ANGGUN PACKAGING SDN BHD"), ("100015", "STUTTGART TECHNIK KOMPONENTEN GMBH"),
    ("100018", "HO CHI MINH HARDWARE JSC"), ("100014", "HAMBURG PRAEZISION MOTOREN GMBH"),
    ("100019", "SEOUL MICRO DEVICES CO LTD")]}


def test_normalise_drops_company_suffixes():
    assert normalise("Anggun Packaging Sdn. Bhd.") == "ANGGUN PACKAGING"
    assert normalise("SEOUL MICRO DEVICES CO LTD") == "SEOUL MICRO DEVICES"


def test_match_variants():
    assert match_vendor("ANGGUN PACKAGING SDN BHD", VENDORS) == "100009"
    assert match_vendor("Anggun Packaging", VENDORS) == "100009"
    assert match_vendor("Ho Chi", VENDORS) == "100018"
    assert match_vendor("Stuttgart Technik", VENDORS) == "100015"
    assert match_vendor("Seoul Micro", VENDORS) == "100019"


def test_unknown_supplier_is_none():
    assert match_vendor("Munich Sensortechnik", VENDORS) is None
    assert match_vendor("FOSHAN GREENLINE MOULDING CO LTD", VENDORS) is None
    assert match_vendor("", VENDORS) is None
