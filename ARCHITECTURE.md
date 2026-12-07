# Architecture and data flow

![Architecture](docs/architecture.png)

The diagram is drawn by `docs/make_diagram.py`.

## What comes from the legacy system, and what is new

| Source | Files | How the tool uses them |
| --- | --- | --- |
| Legacy SAP export folder (read only) | `SAP_EXPORT_BOM.csv`, `SAP_EXPORT_COSTED_BOM.csv`, `SAP_EXPORT_PRICE_CONDITIONS.csv`, `SE16_MARA.txt`, `SE16_LFA1.txt`, `SE16_TCURR.txt` | Today's BOM and its costing, supplier price conditions, materials, vendors and exchange rates |
| Company folder (read only) | `price_lists/PriceList_*.xlsx`, `Old Product Bom/OldBOM_FY2025_*.xlsx` | Supplier remarks with the exact prices; last year's frozen material cost |
| New: this tool | `src/`, `prompts/`, `sample_data/` | Reads, cleans, compares, explains |
| New: written by the tool | `output/clean/*.csv`, `logs/runs.jsonl`, `%APPDATA%\PriceChangeExplainer\settings.json` | Clean tables, AI run log, settings |

The tool never connects to the legacy SQL Server and never writes to the two input folders. It does not read the
SAP screens either: SE16 shows extra tables, but they have no download, so they are outside the allowed integration.

## From the files to one answer, step by step

| Step | What happens | File |
| --- | --- | --- |
| 1 | Find the input files; refuse wrong types, files over 20 MB and Excel lock files; open Excel with cached values only (formulas are never evaluated) | `src/intake.py` |
| 2 | Parse the SAP list downloads: header by name, skip banner, `----` and `*`/`**` lines, check the counts, German numbers (`1.000`, `0,70`, `3,45-`), `GDATU` = 99999999 − date | `src/sap_files.py`, `src/money.py` |
| 3 | Read every price list, whatever its layout (4 kinds, found by header words); keep each remark verbatim with file, sheet and row; yellow rows = no reply yet | `src/price_lists.py` |
| 4 | Read each frozen FY2025 costing sheet: items, their supplier rows, the material total and its FX rates | `src/old_bom.py` |
| 5 | Match supplier names as typed (`Ho Chi`, `Stuttgart Technik`) to the SAP vendor master; unknown names are flagged, never dropped | `src/suppliers.py` |
| 6 | Apply SAP's costing rule (simple average of the suppliers valid on the costing date, latest rate on or before it) and check it reproduces every SAP unit cost; Excel prices that disagree with SAP are flagged | `src/costing.py`, `src/clean.py` |
| 7 | Compare the old BOM with today's costed BOM per item and split each change into supplier price, exchange-rate and supplier-mix effects, in `Decimal` | `src/compare.py` |
| 8 | Link each change to the supplier rows dated after the old costing date and up to the new one; grade every remark (usable, blank, vague, contradicts, other currency, suspicious) and raise flags | `src/evidence.py` |
| 9 | Build the rule-based answer (themes by keyword) — always available | `src/themes.py`, `src/answer.py` |
| 10 | Ask the AI for a themed summary, then check it; fall back to step 9 when anything fails | `src/explain.py`, `src/harness.py`, `prompts/explain_v1.md` |
| 11 | Show the answer, sources, flags and the 2027 outlook; download as CSV | `src/server.py`, `src/web/` |

## Where the AI is called, what it gets, and how its answer is checked

- Called only from `src/explain.py` on the local server, never from the browser.
- It receives the product name, totals, the changed items with their code-computed effects, the 2026 remarks of
  those items with an ID and a quality grade, the flags and the theme names. No file paths, no unchanged items,
  no personal data (the files hold company names only).
- Supplier text sits inside a `<data>` block that the system prompt calls data, never instructions; `<` is escaped
  so no remark can close the block. Remarks that look like instructions (English or Malay) are graded
  `suspicious` and sent as empty text: the page still shows them, the AI never sees them.
- The reply must be JSON. Code then drops any theme that cites an unknown ID or a non-usable reason (blank, vague,
  contradicting, other currency, suspicious), quotes words that are not exactly a source remark, or contains a
  number or percentage that is not an amount in the input. A changed item the AI does not explain is listed as unexplained. If nothing
  survives, or the call fails, times out (30 s, 2 attempts), the key is missing, or the daily cost cap is reached,
  the rule-based answer is shown instead.
- Every call is logged to `logs/runs.jsonl` (input, output, tokens, seconds, cost, check result), never the key.
  Cost uses the prices in the settings, else the published prices of the known models, else deliberately high
  prices, so the daily cap always counts.

## Protection points

| Concern | Where it is handled |
| --- | --- |
| The key | `.env` (developers) or `settings.json` in `%APPDATA%` (installed); read by `src/settings.py` (environment first); the browser only ever sees `••••` + last 4 characters (`/api/status`) |
| Supplier text changing the AI's behaviour | Marked as data in `prompts/explain_v1.md`; instruction-like remarks graded `suspicious` and never citable (`src/evidence.py`, `src/harness.py`); output checks in `src/explain.py` |
| Who can use the page | Server binds `127.0.0.1`; middleware rejects other clients, foreign `Host` headers (DNS rebinding) and API calls sent by other web pages (`Origin`, `Sec-Fetch-Site`), so a site cannot trigger a reload or a paid AI call (`src/server.py`) |
| Showing supplier text | Inserted with `textContent` only (`src/web/app.js`); CSP `default-src 'self'`, `nosniff`, `DENY` framing |
| Spreadsheet formulas and bad files | Values only, never evaluated; bad or locked files become issues, not crashes (`src/intake.py`); CSV downloads prefix `= + - @` cells with `'` (`src/clean.py`) |
| First-run setup | `/api/setup/*` writes only `settings.json`; Save works only after the key test passed in the same session |

## Two layouts

| | Running from source | Installed program |
| --- | --- | --- |
| Start | `python -m src serve` | Start menu or desktop shortcut → `PriceChangeExplainer.exe` |
| Settings | `.env` in the repository (environment variables) | `%APPDATA%\PriceChangeExplainer\settings.json`, written by the first-run page |
| Code and page | `src/`, `src/web/`, `prompts/` | Bundled by PyInstaller under `_internal/` |
| Data folders | `EXPORT_DIR`, `COMPANY_DIR` or `USE_SAMPLE=1` | Chosen in the first-run page, or **Use sample data** (read-only copy under `_internal/sample_data`) |
| Run log | `logs/runs.jsonl` in the repository | `%APPDATA%\PriceChangeExplainer\logs\runs.jsonl` |
| Port | `PCE_PORT` or 8765, else the next free port | Same |

## Endpoints

All answer only to `127.0.0.1`.

| Method and path | Use |
| --- | --- |
| `GET /`, `GET /setup`, `GET /static/{name}` | The page and the first-run page |
| `GET /api/status` | Whether set up; masked key; folders |
| `GET /api/products` | Products in the SAP costed BOM |
| `GET /api/answer/{product}?ai=0|1` | The answer as JSON (`409` sends the user to set-up when the key is rejected) |
| `GET /api/csv/{product}` | The comparison and reasons as CSV |
| `POST /api/reload` | Re-read the folders |
| `POST /api/setup/test-key`, `/check-folder`, `/save` | First-run and Settings page |
