"""Draws docs/architecture.png. Run: python docs/make_diagram.py (needs matplotlib)."""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

OUT = Path(__file__).resolve().parent / "architecture.png"
LEGACY, NEW, OUTSIDE, STORE = "#e8e8e8", "#dbeafe", "#fde7c8", "#e3f4e1"


def box(ax, x, y, w, h, title, lines=(), color=NEW, bold=True):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.12",
                                fc=color, ec="#44505f", lw=1.2))
    ax.text(x + w / 2, y + h - 0.22, title, ha="center", va="top", fontsize=9.5, weight="bold" if bold else None)
    for i, line in enumerate(lines):
        ax.text(x + w / 2, y + h - 0.55 - i * 0.27, line, ha="center", va="top", fontsize=7.6)


def arrow(ax, a, b, text="", color="#44505f", style="-|>"):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=12, lw=1.3, color=color))
    if text:
        ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 0.12, text, ha="center", fontsize=7.2, color=color)


def main() -> None:
    fig, ax = plt.subplots(figsize=(15, 8.6))
    ax.set_xlim(0, 15)
    ax.set_ylim(0, 8.6)
    ax.axis("off")
    ax.text(7.5, 8.35, "Price change explainer (Scenario 1): architecture and data flow", ha="center",
            fontsize=13, weight="bold")

    box(ax, 0.2, 5.9, 3.2, 1.9, "Legacy SAP (unchanged)", ["SQL Server: never connected", "Display screens MM03 CS03 ME13",
                                                           "EXPORT writes the downloads"], LEGACY)
    box(ax, 0.2, 3.3, 3.2, 2.3, "SAP export folder (read only)", ["SAP_EXPORT_BOM.csv", "SAP_EXPORT_COSTED_BOM.csv",
                                                                  "SAP_EXPORT_PRICE_CONDITIONS.csv",
                                                                  "SE16_MARA / LFA1 / TCURR.txt"], LEGACY)
    box(ax, 0.2, 0.5, 3.2, 2.5, "Company folder (read only)", ["price_lists/PriceList_*.xlsx",
                                                               "(4 layouts, supplier remarks)",
                                                               "Old Product Bom/OldBOM_FY2025_*.xlsx",
                                                               "(frozen FY2025 costing)"], LEGACY)
    arrow(ax, (1.8, 5.9), (1.8, 5.6))

    box(ax, 4.1, 4.9, 3.0, 2.9, "1. Read and clean", ["intake.py: type, size, lock files", "sap_files.py: SAP reports",
                                                     "price_lists.py: 4 layouts", "old_bom.py: costing sheets",
                                                     "suppliers.py: name matching", "clean.py: tidy CSV + issues"])
    box(ax, 4.1, 1.7, 3.0, 2.9, "2. Cost and compare", ["costing.py: SAP rule, 214/214", "reproduced; Excel vs SAP",
                                                       "conflicts flagged", "compare.py: old vs new per item,",
                                                       "price / FX / mix effects (Decimal)"])
    box(ax, 7.6, 4.9, 3.1, 2.9, "3. Evidence", ["evidence.py: 2026 remarks", "with file > sheet > row",
                                               "flags: blank, vague, contradicts,", "other currency, not in SAP,",
                                               "suspicious text, unexplained"])
    box(ax, 7.6, 1.7, 3.1, 2.9, "4. Explain", ["themes.py: rule-based answer", "explain.py + prompts/explain_v1.md",
                                              "validate: IDs exist, quotes exact,", "no invented numbers",
                                              "fallback if AI fails or over cap"])
    box(ax, 11.3, 5.7, 3.5, 2.1, "OpenAI API (outside)", ["only changed items, numbers,", "remarks as untrusted data",
                                                         "key stays on the server", "timeout 30 s, 2 attempts"], OUTSIDE)
    box(ax, 11.3, 3.0, 3.5, 2.3, "Local page 127.0.0.1", ["server.py (FastAPI) + web/", "answer, sources, flags, CSV",
                                                          "first-run setup, local only", "textContent only, CSP"])
    box(ax, 11.3, 0.4, 3.5, 2.2, "Stored by the tool", ["%APPDATA%\\PriceChangeExplainer", "settings.json (key, folders)",
                                                        "logs/runs.jsonl (AI run log)", "output/clean/*.csv"], STORE)

    arrow(ax, (3.4, 4.4), (4.1, 5.6))
    arrow(ax, (3.4, 1.8), (4.1, 5.2))
    arrow(ax, (5.6, 4.9), (5.6, 4.6))
    arrow(ax, (7.1, 3.2), (7.6, 5.8))
    arrow(ax, (9.15, 4.9), (9.15, 4.6))
    arrow(ax, (10.7, 3.6), (11.3, 6.2), "prompt")
    arrow(ax, (11.3, 6.6), (10.7, 4.0), "JSON answer")
    arrow(ax, (10.7, 2.8), (11.3, 3.8), "answer")
    arrow(ax, (10.7, 2.0), (11.3, 1.5), "run log")
    ax.plot([0.6, 3.0], [6.45, 6.45], color="#b42318", lw=1.4)
    ax.text(1.8, 6.12, "no database access", ha="center", fontsize=7.4, color="#b42318")
    for x, label, color in ((0.3, "legacy, read only", LEGACY), (3.2, "new code", NEW), (5.4, "outside service", OUTSIDE),
                            (8.0, "local files", STORE)):
        ax.add_patch(FancyBboxPatch((x, 0.02), 0.3, 0.18, boxstyle="round,pad=0.01", fc=color, ec="#44505f"))
        ax.text(x + 0.4, 0.11, label, va="center", fontsize=7.6)
    fig.savefig(OUT, dpi=150, bbox_inches="tight")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
