"""Writes tiny copies of the legacy files in their real formats, so tests never need the real folders."""
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import PatternFill

YELLOW = PatternFill("solid", fgColor="FFF2CC")
GREY = PatternFill("solid", fgColor="D9D9D9")
OPEN_END = date(9999, 12, 31)

VENDORS = [
    ("0000100009", "ANGGUN PACKAGING SDN BHD", "MY", "SUBANG JAYA", "MYR"),
    ("0000100015", "STUTTGART TECHNIK KOMPONENTEN GMBH", "DE", "STUTTGART", "EUR"),
    ("0000100006", "HARMONI INDUSTRIAL SDN BHD", "MY", "SEREMBAN", "MYR"),
]
MATERIALS = [
    ("100005", "ROH", "PLAS", "SILICONE SEAL RING", "EA"),
    ("100043", "ROH", "FAST", "SCREW M4X12 PAN HEAD", "EA"),
    ("200001", "FERT", "FINISHED", "RICE COOKER 1.8L", "EA"),
]
RATES = [("EUR", date(2025, 10, 1), "4.95"), ("EUR", date(2026, 10, 1), "5.02"),
         ("USD", date(2025, 10, 1), "4.2"), ("USD", date(2026, 10, 1), "4.28")]
# (vendor, material, sap price, currency, per, valid from, valid to)
CONDITIONS = [
    ("0000100009", "100005", "0.65", "MYR", 1, date(2025, 10, 1), date(2025, 12, 31)),
    ("0000100009", "100005", "0.70", "MYR", 1, date(2026, 1, 1), date(2026, 6, 30)),
    ("0000100009", "100005", "0.76", "MYR", 1, date(2026, 7, 1), OPEN_END),
    ("0000100015", "100005", "0.11", "EUR", 1, date(2025, 1, 1), date(2025, 12, 31)),
    ("0000100015", "100005", "0.12", "EUR", 1, date(2026, 1, 1), date(2026, 6, 30)),
    ("0000100015", "100005", "0.13", "EUR", 1, date(2026, 7, 1), OPEN_END),
    ("0000100009", "100043", "20.05", "MYR", 1000, date(2025, 10, 1), date(2025, 12, 31)),
    ("0000100009", "100043", "17.94", "MYR", 1000, date(2026, 1, 1), OPEN_END),
    ("0000100015", "100043", "4.17", "EUR", 1000, date(2025, 1, 1), date(2025, 12, 31)),
    ("0000100015", "100043", "3.95", "EUR", 1000, date(2026, 1, 1), OPEN_END),
]
# product, name, [(item, material, description, qty, uom, unit cost, value)], material cost
COSTED = ("200001", "RICE COOKER 1.8L", [
    ("0010", "100005", "SILICONE SEAL RING", "1", "EA", "0.70012", "0.7001"),
    ("0020", "100043", "SCREW M4X12 PAN HEAD", "12", "EA", "0.01888", "0.2266"),
], "0.9267")
NEW_DATE = date(2026, 12, 1)
OLD_DATE = date(2025, 12, 31)

# Price list rows: date, supplier as written, currency, price, per, remark, pending
PRICE_ROWS = {
    "100005": [
        (date(2027, 1, 1), "ANGGUN PACKAGING SDN BHD", "MYR", 0.8006, 1, "Labour cost increase - min wage", False),
        (date(2027, 1, 1), "Stuttgart Technik", "EUR", None, 1, "TBC", True),
        (date(2026, 7, 1), "ANGGUN PACKAGING SDN BHD", "MYR", 0.7637, 1, "oil price up -> resin up", False),
        ("01/07/2026", "STUTTGART TECHNIK KOMPONENTEN GMBH", "EUR", 0.1268, 1, "PP resin cost increase", False),
        (date(2026, 1, 1), "ANGGUN PACKAGING SDN BHD", "MYR", 0.6959, 1, "Annual increment", False),
        ("01-Jan-26", "STUTTGART TECHNIK KOMPONENTEN GMBH", "EUR", 0.1195, 1, "usd stronger, price adjusted", False),
        ("01-Oct-25", "ANGGUN PACKAGING SDN BHD", "MYR", 0.6513, 1, "labour cost", False),
        (date(2025, 1, 1), "Stuttgart Technik", "EUR", 0.1117, 1, "Plastic raw material up", False),
    ],
    "100043": [
        (date(2025, 10, 1), "ANGGUN PACKAGING SDN BHD", "MYR", 20.05, 1000, "Labour cost increase - min wage", False),
        (date(2025, 1, 1), "STUTTGART TECHNIK KOMPONENTEN GMBH", "EUR", 4.17, 1000, "Price revision for next year", False),
        (date(2026, 1, 1), "ANGGUN PACKAGING SDN BHD", "MYR", 17.94, 1000, None, False),
        (date(2026, 1, 1), "Stuttgart Technik", "EUR", 3.95, 1000, "Volume discount", False),
    ],
}
NAMES = {"100005": "SILICONE_SEAL_RING", "100043": "SCREW_M4X12_PAN_HEAD"}
LAYOUT_FOR = {"100005": "A", "100043": "B"}

# Old BOM: material, description, qty, uom, unit cost, value, [(supplier, origin, cur, price, per, myr/unit)]
OLD_ITEMS = [
    ("100005", "Silicone Seal Ring", 1, "EA", 0.60211, 0.6021, [
        ("ANGGUN PACKAGING SDN BHD", "Local", "MYR", 0.6513, 1, 0.6513),
        ("STUTTGART TECHNIK KOMPONENTEN GMBH", "Overseas", "EUR", 0.1117, 1, 0.55291)]),
    ("100043", "SCREW M4X12 PAN HEAD", 12, "EA", 0.02035, 0.2442, [
        ("ANGGUN PACKAGING SDN BHD", "Local", "MYR", 20.05, 1000, 0.02005),
        ("Stuttgart Technik", "Overseas", "EUR", 4.17, 1000, 0.02064)]),
]
OLD_TOTAL = 0.8463


def de(value, places: int | None = None) -> str:
    number = Decimal(str(value))
    if places is not None:
        number = number.quantize(Decimal(1).scaleb(-places))
    text = f"{abs(number):,f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return text + ("-" if number < 0 else "")


def sap_date(d: date) -> str:
    return d.strftime("%d.%m.%Y")


def pad18(c: str) -> str:
    return c.zfill(18)


def write_exports(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    banner = "Run date: 01.12.2026  08:15:42   Page 1"
    product, name, lines, total = COSTED
    bom = ["Bill of Material Listing - Material/Plant;;;;;;;", "Plant: 1000   BOM usage: 1 (Production);;;;;;;",
           f"{banner};;;;;;;", ";;;;;;;", "Product;Product description;Item;Component;Component description;Qty;UoM;Valid from",
           "-------;-------------------;----;---------;---------------------;---;---;----------"]
    costed = ["Costed Bill of Material - current prices;;;;;;;;;",
              f"Plant: 1000   Costing date: {sap_date(NEW_DATE)};;;;;;;;;", f"{banner};;;;;;;;;", ";;;;;;;;;",
              "Product;Product description;Item;Component;Component description;Qty;UoM;Unit cost;Value;Crcy",
              "-------;-------------------;----;---------;---------------------;---;---;---------;-----;----"]
    for item, mat, desc, qty, uom, unit, value in lines:
        head = f"{pad18(product)};{name:<40};{item};{pad18(mat)};{desc:<40};{de(qty, 3)};{uom}"
        bom.append(f"{head};01.01.2024")
        costed.append(f"{head};{de(unit, 5)};{de(value, 4)};MYR")
    bom += [f"*;;;Components for {pad18(product)}:;{len(lines)};;;", f"**;;;Total lines;{len(lines)};;;"]
    costed += [f"*;;;;Material cost {pad18(product)}:;;;;{de(total, 4)};MYR", f"**;;;;Total lines;{len(lines)};;;;"]
    names = {v[0]: v[1] for v in VENDORS}
    descs = {m[0]: m[3] for m in MATERIALS}
    cond = ["Info record price conditions - list by vendor;;;;;;;;;;",
            "Purchasing org: 1000   Condition type: PB00;;;;;;;;;;", f"{banner};;;;;;;;;;", ";;;;;;;;;;",
            "Vendor;Vendor name;Material;Material description;Net price;Crcy;Per;UoM;Valid from;Valid to;Chg %",
            "------;-----------;--------;--------------------;---------;----;---;---;----------;--------;-----"]
    for vendor in sorted({c[0] for c in CONDITIONS}):
        rows = [c for c in CONDITIONS if c[0] == vendor]
        for v, mat, price, cur, per, frm, to in rows:
            cond.append(f"{v};{names[v]:<35};{pad18(mat)};{descs[mat]:<40};{de(price, 2)};{cur};{de(per)};EA;"
                        f"{sap_date(frm)};{sap_date(to)};")
        cond.append(f"*;;;Vendor {vendor}:;{len(rows)};;;;;;")
    cond.append(f"**;;;Total conditions;{len(CONDITIONS)};;;;;;")
    write_lines(folder / "SAP_EXPORT_BOM.csv", bom)
    write_lines(folder / "SAP_EXPORT_COSTED_BOM.csv", costed)
    write_lines(folder / "SAP_EXPORT_PRICE_CONDITIONS.csv", cond)
    se16(folder / "SE16_LFA1.txt", "LFA1", ["LIFNR", "NAME1", "LAND1", "ORT01", "WAERS"], VENDORS)
    se16(folder / "SE16_MARA.txt", "MARA", ["MATNR", "MTART", "MATKL", "MAKTX", "MEINS", "ERSDA"],
         [(pad18(m[0]), *m[1:], "20240101") for m in MATERIALS])
    rates = [("M", cur, "MYR", str(99999999 - int(d.strftime("%Y%m%d"))), rate, "1", "1") for cur, d, rate in RATES]
    se16(folder / "SE16_TCURR.txt", "TCURR", ["KURST", "FCURR", "TCURR", "GDATU", "UKURS", "FFACT", "TFACT"], rates)


def write_lines(path: Path, lines: list[str]) -> None:
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))


def se16(path: Path, table: str, header: list[str], rows) -> None:
    lines = [f"Table:   {table}", f"Number of entries selected:   {len(rows)}", "", "\t".join(header)]
    lines += ["\t".join(str(x) for x in row) for row in rows]
    write_lines(path, lines)


def write_company(folder: Path) -> None:
    prices = folder / "price_lists"
    prices.mkdir(parents=True, exist_ok=True)
    for material, rows in PRICE_ROWS.items():
        write_price_list(prices / f"PriceList_{material}_{NAMES[material]}.xlsx", LAYOUT_FOR[material],
                         material, NAMES[material].replace("_", " "), rows)
    old = folder / "Old Product Bom"
    old.mkdir(parents=True, exist_ok=True)
    write_old_bom(old / "OldBOM_FY2025_200001_RICE_COOKER_1.8L.xlsx")


def write_price_list(path: Path, layout: str, material: str, name: str, rows) -> None:
    wb = Workbook()
    ws = wb.active
    if layout == "A":
        ws.title = "Price History"
        ws.append([f"Price history: {name.title()}"])
        ws.append([f"Material {material} "])
        ws.append([None, None, None, None, "yellow = no reply yet from supplier"])
        header = ["Date", "Supplier", "Cur", "Price", "Why"]
        body = [[d, s, c, p, r] for d, s, c, p, per, r, pend in rows]
    elif layout == "B":
        ws.title = "Sheet1"
        ws.append(["ITEM PRICE LIST (all suppliers)"])
        ws.append([])
        ws.append(["Part No:", None, int(material)])
        ws.append(["Part Name:", None, name])
        ws.append([None] * 8 + ["yellow = no reply yet from supplier"])
        header = ["Eff. Date", "Supplier Name", "Origin", "CCY", "UOM Qty", "Unit Price", "chg %", "Supplier remarks", "Recv"]
        body = [[d, s, "Local" if c == "MYR" else "Overseas", c, per, p, None, r, None]
                for d, s, c, p, per, r, pend in rows]
    elif layout == "C":
        ws.title = "prices"
        ws.append(["MASTER PRICE LIST"])
        ws.append(["Item Code", str(material), None, "Prepared by: Item Manager"])
        ws.append(["Description", name])
        ws.append([None] * 9 + ["yellow = no reply yet from supplier"])
        header = ["Supplier", "Local/OS", "Effective", "Cur", "Per", "Old Price", "New Price", "%", "Reason (supplier)", "Date rec'd"]
        body, last = [], None
        for d, s, c, p, per, r, pend in sorted(rows, key=lambda x: (x[1], str(x[0]))):
            body.append([s if s != last else None, "Local", d, c, per, None, p, None, r, None])
            last = s
    else:
        ws.title = "PRICE LIST"
        ws.append([f"{material}  {name}  - supplier prices"])
        ws.append([None] * 7 + ["yellow = no reply yet from supplier"])
        header = ["No.", "Date", "Vendor", "Curr", "Before", "After", "Chg", "Remarks"]
        body = [[i + 1, d, s, c, None, p, None, r] for i, (d, s, c, p, per, r, pend) in enumerate(rows)]
    ws.append(header)
    for cell in ws[ws.max_row]:
        cell.fill = GREY
    for values, row in zip(body, rows):
        ws.append([v if not isinstance(v, date) or isinstance(v, datetime) else datetime(v.year, v.month, v.day)
                   for v in values])
        if row[6]:
            for cell in ws[ws.max_row]:
                cell.fill = YELLOW
    wb.save(path)


def write_old_bom(path: Path, items=None, total=None) -> None:
    items = OLD_ITEMS if items is None else items
    wb = Workbook()
    ws = wb.active
    ws.title = "Costing FY2025"
    ws.append(["PRODUCT COSTING SHEET - FY2025  (frozen copy)"])
    ws.append(["Product", None, 200001, None, None, "RICE COOKER 1.8L"])
    ws.append(["Plant", None, "1000", None, None, "Costing date:", datetime(2025, 12, 31)])
    ws.append(["Base qty", None, "1 EA", None, None, "Prepared by: Costing Dept          Currency: MYR"])
    ws.append([])
    ws.append(["COMPONENT", None, None, "USAGE", None, "SUPPLIER PRICES AT COSTING DATE", None, None, None, None, None, "COST IN MYR"])
    ws.append(["Item", "Part No", "Part Description", "Qty", "UoM", "Supplier", "Origin", "Cur", "Price", "Per",
               "MYR / unit", "Unit Cost (avg)", "Ext. Cost", "% of Matl"])
    ws.append(["PLASTIC PARTS"])
    for n, (mat, desc, qty, uom, unit, value, sups) in enumerate(items):
        first = sups[0]
        ws.append([f"{(n + 1) * 10:04d}", mat, desc, qty, uom, *first, unit, value, 0.5])
        for sup in sups[1:]:
            ws.append([None] * 5 + list(sup))
        if n == 0:
            ws.merge_cells(start_row=ws.max_row - len(sups) + 1, start_column=1, end_row=ws.max_row, end_column=1)
    ws.append(["Sub-total parts"] + [None] * 11 + [sum(i[5] for i in items)])
    ws.append([])
    ws.append(["TOTAL MATERIAL COST"] + [None] * 11 + [OLD_TOTAL if total is None else total])
    ws.append(["Assembly labour (8% of material)"] + [None] * 11 + [0.0677])
    ws.append(["Factory overhead (12% of material)"] + [None] * 11 + [0.1016])
    ws.append(["TOTAL PRODUCT COST"] + [None] * 11 + [1.0156])
    fx = wb.create_sheet("FX Rates")
    fx.append(["Exchange rates used for this costing"])
    fx.append(["Currency", "MYR per 1 unit", "Valid from"])
    fx.append(["USD", 4.2, datetime(2025, 10, 1)])
    fx.append(["EUR", 4.95, datetime(2025, 10, 1)])
    wb.create_sheet("Summary").append(["Cost summary by category"])
    wb.save(path)


def write_all(root: Path) -> tuple[Path, Path]:
    exports, company = root / "exports", root / "company_files"
    write_exports(exports)
    write_company(company)
    return exports, company
