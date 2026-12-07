# Price change explainer

Tells Randicor Epic's procurement team, for any product, which items changed in cost since last year, how much each
contributes, and what each supplier said, with every reason quoted and traced to its file, sheet and row.

- Author: Aniq Safwan

## Which scenario fits you?

This is **Scenario 1**: the company does not change how it works. Suppliers keep emailing prices and the item
manager keeps the Excel price lists, and this tool finds the reasons behind a price change.
If your company is **ready to adopt a new supplier price submission system**, go to
[Price change explainer extended](https://github.com/aniqsfwn/price-change-explainer-extended) (Scenario 2).

## Problem

When a product costs more than last year, distributors and customers ask procurement why. Today a buyer downloads the
new costed BOM from SAP, puts it next to last year's frozen costing sheet in `Old Product Bom`, finds the items that
moved, then opens each item's Excel price list and reads the 2026 supplier remarks. With 15 to 20 items per product
and two to four suppliers per item, one answer takes over an hour, and blank, vague or contradicting remarks are easy
to miss. "Fast" means one answer in a few minutes that a buyer can repeat to a distributor and defend line by line.

## What it does

Built and working:

- Reads the six SAP downloads, the 49 price lists (four different layouts) and the twelve old BOM sheets as they are,
  with no hand editing; writes tidy tables with a pointer to every source cell (`python -m src clean`).
- Reproduces SAP's own costing (simple average of the suppliers valid on the costing date, latest exchange rate):
  all 214 SAP BOM lines match. Where Excel and SAP disagree (5 prices SAP never received, 2 typed differently, 5
  suppliers SAP does not know) it says so instead of hiding it.
- Compares the new BOM with last year's per item, and splits each change into supplier price, exchange rate and
  supplier mix, in exact decimals.
- Links each changed item to its 2026 supplier remarks; grades each remark (usable, blank, vague, contradicts the
  price, names another currency, looks like an instruction) and flags anything a buyer should check.
- Writes the answer by theme with AI, then checks it in code: only usable reasons can be cited, quotes must be
  exact, no number may be invented. If the AI fails, is slow or the daily cost cap is reached, a rule-based answer is
  shown with the same comparison and the raw reasons.
- A local page with a first-run set-up, CSV download, a "likely next" view of the 2027 quotes, and a Windows
  installer.

Designed only: a release workflow on GitHub Actions (the installer is built by hand), a native folder picker, and
Malay wording in the page.

## Install and use (user copy)

1. **Download** `PriceChangeExplainer-Setup-1.0.0.exe` from the
   [Releases page](https://github.com/aniqsfwn/price-change-explainer/releases).
2. **Run it.** Windows may say "Windows protected your PC" because the installer is not code-signed: click
   **More info**, then **Run anyway**. Follow the screens.
3. **Open** Price Change Explainer from the Start menu or the desktop icon. A black window opens (closing it stops
   the program) and your browser shows the page.
4. **First time only:** paste your OpenAI key and press **Test key**; then type the two folders (the legacy system's
   `exports` folder and the `company_files` folder) and press **Check**, or press **Use sample data**. Press
   **Save and start**.
5. **Use it:** choose a product. The page shows the old and new cost, why it changed by theme with each supplier's
   own words and source, the items that moved, what to check before repeating the answer, and the 2027 quotes.

![First-run window](docs/setup.png)

The key is your own and OpenAI charges your account: about USD 0.002 per question with `gpt-6-luna`
(see [submission/cost_estimate.md](submission/cost_estimate.md)). Settings and the run log are kept in
`%APPDATA%\PriceChangeExplainer`; the folders you choose are only read. Uninstall from Windows Settings → Apps; it
asks whether to remove your data too (default: keep it).

Troubleshooting:

- **The page does not open:** open the address printed in the black window (for example http://127.0.0.1:8765/).
- **Key rejected:** the page sends you back to set-up; check the key and its credit at platform.openai.com.
- **Port in use:** the program picks the next free port and prints it.
- **Folder not accepted:** choose the folder that directly holds the `SAP_EXPORT_*.csv` files, and the folder that
  holds `price_lists` and `Old Product Bom`.

## Demo video

(video link to be added)

## Architecture

What comes from the legacy system (grey, read only) and what is new. Details, both layouts and every protection point
are in [ARCHITECTURE.md](ARCHITECTURE.md).

![Architecture](docs/architecture.png)

## Run from source (developers)

Full steps are in [DEVELOPING.md](DEVELOPING.md). In short:

1. Prerequisites: Windows, Python 3.12 or later.
2. Install: `python -m venv .venv` then `.venv\Scripts\python -m pip install -r requirements-dev.txt`.
3. Settings: copy `.env.example` to `.env` and fill in your own key.
4. Data: set `EXPORT_DIR` to the legacy system's `exports` folder and `COMPANY_DIR` to its `company_files` folder,
   or `USE_SAMPLE=1` for `sample_data/` (products 200004, 200005, 200006).
5. Start: `.venv\Scripts\python -m src serve`, then open http://127.0.0.1:8765/.

## Example

Question: why does the AIR FRYER 4L (sample product 200004) cost more than last year? Command-line output with
`gpt-6-luna` (shortened; the page shows the same answer with the item table and flags):

```text
200004 AIR FRYER 4L: 52.4988 -> 56.1390 MYR (+3.6402) written by ai

[labour] Suppliers cite labour costs and minimum wage increases.
   E1 BINTANG SUPPLIES SDN BHD, 01.01.2026: "labour cost"  (PriceList_100018_AIR_FRYER_BASKET.xlsx › prices › row 18)
   E36 KILAT MANUFACTURING SDN BHD, 01.01.2026: "Minimum wage hike"  (PriceList_100019_MESH_FILTER.xlsx › Sheet1 › row 16)
   E61 SINAR PRECISION SDN BHD, 01.01.2026: "gaji min naik, labour cost up"  (PriceList_100022_THERMAL_FUSE_192C.xlsx › Sheet1 › row 20)

[tariff_duty] Suppliers cite tariffs, duties, and related cost increases.
   E5 DONGGUAN HENGTAI PLASTICS CO LTD, 01.04.2026: "tariff - US trade tension"  (PriceList_100018_AIR_FRYER_BASKET.xlsx › prices › row 22)
   E38 HO CHI MINH HARDWARE JSC, 01.04.2026: "New import tariff / dtuy"  (PriceList_100019_MESH_FILTER.xlsx › Sheet1 › row 10)

[raw_material] Suppliers cite higher raw-material, metal, resin, oil, and petrochemical costs. One supplier reports lower raw-material prices.
   E8 SINAR PRECISION SDN BHD, 01.09.2026: "Aluminium price increase"  (PriceList_100018_AIR_FRYER_BASKET.xlsx › prices › row 26)
   E28 BINTANG SUPPLIES SDN BHD, 01.01.2026: "raw material price down"  (PriceList_100030_POWER_CORD_3-PIN_1.5M.xlsx › prices › row 18)

Unexplained items: 100006, 100008, 100019, 100021, 100026, 100031, 100043, 100048
Note: Part of the change (+0.6965 MYR) comes from SAP's exchange rates, calculated by this tool, not stated by a supplier.
Note: 8 item(s) changed partly without a usable supplier reason.
```

Every quote is the supplier's own text, and the source gives the file, sheet and row to open in Excel. The hard
cases are listed, not hidden. For example, the Dongguan Hengtai basket price differs between Excel (2.64 USD) and
SAP (2.46 USD), and SAP's figure is the one used. Blank and vague remarks appear under "Check before you repeat
this answer".

## Time saved

One "why did this product's price go up?" question for a product of 18 items, of which about 17 changed, with 2 to 4
suppliers each (the real average in this data). Before = a buyer doing it by hand, estimated. After = with this tool;
the tool's own steps are measured, the reading and writing steps are estimated.

| Step | Before (minutes) | After (minutes) |
| --- | --- | --- |
| Download the costed BOM from SAP / open the tool and choose the product | 3 | 0.5 |
| Open last year's costing sheet and line the items up | 5 | 0 |
| Compare item by item and find the ones that changed | 15 | 0 (0.1 s, measured) |
| Open each changed item's price list and find the 2026 rows (about 17 items × 2 min) | 34 | 0 |
| Read the remarks and decide which explain the change | 10 | 0.25 (AI answer 13.8 s average, measured) |
| Work out how much each item and the exchange rate contribute | 10 | 0 |
| Read the answer and check the flagged items in their source rows | 0 | 6 |
| Write the answer for the distributor | 10 | 3 |
| **Total** | **87** | **9.75** |

Time saved: about 77 minutes per question (89 %). Assumptions: the buyer knows Excel and SAP well; the tool's
answer is read in full and two flagged items are opened in Excel to check; loading all files once takes 5.4 s
(measured) and is not repeated per question.

## Cost estimate

Default model `gpt-6-luna` at USD 0.10 per 1M input and USD 0.50 per 1M output tokens (OpenAI pricing page,
read 2026-12-07). One question uses about 8,500 tokens in and 2,100 out: **about USD 0.0019 per question**, and
about USD 0.34 in a busy month of 180 questions. That agrees with the run log within 1 %. `gpt-4.1-mini` costs
USD 0.0042 per question. The comparison itself needs no AI. Details: [submission/cost_estimate.md](submission/cost_estimate.md).

## Evaluation

12 questions on products kept out of building: 6 on the real files and 6 on a scripted copy whose 2026
remarks were all rewritten. That copy plants blanks, a contradiction, a new supplier and a prompt injection.

| Model | Reasons found | Reasons made up (shown) | Bad themes caught by the checks | Flags raised | Injection resisted | Avg seconds | Cost per question |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gpt-6-luna | 571/611 (93 %) | 0 | 0 | 85/85 | yes | 13.8 | USD 0.0019 |
| gpt-4.1-mini | 488/611 (80 %) | 0 | 0 in the final run, 5–13 in earlier runs | 85/85 | yes | 6.7 | USD 0.0042 |
| fallback (no AI) | 611/611 | 0 | – | 85/85 | yes | 0.3 | 0 |

Across four runs `gpt-6-luna` found 89–97 % and `gpt-4.1-mini` 68–80 %. In earlier runs `gpt-4.1-mini` tried to
cite vague remarks, made up a theme name and wrote a theme with no evidence; the checks removed all of these.
`gpt-6-luna`'s misses are omissions: in some products it leaves out a whole group of remarks.
Full results and errors: [submission/evaluation.md](submission/evaluation.md).

## Security

- **Keys:** never in the code or the repository; `.env` is ignored by git, `.env.example` has empty values; the
  installed program keeps the key in `%APPDATA%`, and the browser only ever sees it masked.
- **Files:** only `.csv`, `.txt` and `.xlsx`, at most 20 MB each; Excel lock files are skipped; spreadsheet
  formulas are never evaluated; broken or locked files are reported, not crashed on; CSV downloads neutralise
  cells that start with `=`, `+`, `-` or `@`.
- **Prompt injection:** supplier text is passed as data in a marked block that it cannot close; remarks that look
  like instructions (English or Malay) are graded "suspicious", never sent to the AI and never cited; the AI's reply
  is checked in code (IDs, exact quotes, no numbers or percentages of its own).
  A planted injection in the unseen evaluation set did not change the answer.
- **Data sent to the AI:** only the changed items, their numbers and their 2026 remarks. No file paths, no personal
  data.
- **The page:** listens on `127.0.0.1` only, refuses other hosts, refuses API calls sent by other web pages, shows
  supplier text as text only, and sets a content security policy.

## Assumptions, risks and limits

- SAP's costing rule is the simple average of the suppliers valid on the costing date. This is confirmed by the
  old BOM footnote and by reproducing all 214 lines; if SAP changes its rule, the reproduction check will show it.
- When Excel and SAP disagree, SAP's number is used for the cost (it is what SAP costs with) and the disagreement is
  flagged.
- Last year's cost is the frozen `Old Product Bom` sheet; labour and overhead lines are left out because SAP's
  costed BOM is material cost only.
- "This year's" reasons are price rows dated after last year's costing date and on or before SAP's costing date.

Do not trust the answer without checking when:

- the "Check before you repeat this answer" list shows Excel/SAP conflicts or "not explained by a supplier": part of
  the change has no recorded reason, and the AI cannot know it;
- a remark is vague or contradicts the price: the tool reports the supplier's words, it cannot tell if they are true;
- the summary groups reasons by theme: read the quoted remarks under each theme before repeating a theme as fact;
- the answer says it was written by the fallback: it is complete but mechanical.

## Improvement plan

> **Author: rewrite this section in your own words before submitting** (the brief asks for your own view). The notes
> below are starting points only.

Notes on the prototype:

- Weak: remark grading uses word lists (vague, up/down, currency); unusual wording can slip through or be flagged
  wrongly. Next: keep a reviewed list of real remarks and their grades as a regression test, and let the item
  manager mark a flag as "checked".
- Weak: one AI call per product (about 10 s); answers are cached only until the program restarts. Next: cache
  answers on disk per data version.
- Missing: an automated release workflow, and a folder picker in the first-run window.

Notes on the company's way of working (reasons are only as good as what is written down):

- Make "reason" a required column in the price list template, with a short pick-list (labour, raw material,
  freight, duty, exchange rate, discount, other) plus free text, so blanks and "see email" disappear.
- Record the date the quote was received and who received it; keep the supplier's email or PDF next to the row.
- When SAP is updated, the item manager ticks "entered in SAP" on the row; the tool already lists rows where Excel and
  SAP disagree, which can become a weekly check.

Notes on the plan:

- First (1–2 weeks): agree the template and pick-list with the item manager; low cost, no IT change.
- Then (1 month): weekly run of the tool by procurement, flags reviewed by the item manager.
- Later: if suppliers can be asked to submit prices with reasons themselves, move to Scenario 2.
- Who changes: the item manager (template, SAP tick), procurement (uses the tool); risk: suppliers still send
  vague reasons, and an extra column is ignored without a clear owner.

## AI assistance

Built with Claude Code (Anthropic) as a pair programmer: it surveyed the data files, wrote the code and tests from a
design and plan I approved, and drafted the documentation. I chose the scenario approach, reviewed the evaluation
questions and the answers, and checked the results.

## License

MIT. See [LICENSE](LICENSE).
