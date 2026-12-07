# Developing

Users install the program from the Releases page (see README). This page is for developers.

## Get the code

```powershell
git clone https://github.com/aniqsfwn/price-change-explainer.git
```

To suggest a change, fork the repository, clone your fork, work on a branch and open a pull request.

## Run from source (Windows PowerShell)

Requires Python 3.12 or later (developed on 3.14).

1. Create the environment and install:

   ```powershell
   python -m venv .venv
   ```

   ```powershell
   .venv\Scripts\python -m pip install -r requirements-dev.txt
   ```

2. Copy the settings template and fill in your own key. Never share or commit `.env`:

   ```powershell
   Copy-Item .env.example .env
   ```

3. Point it at the data: set `EXPORT_DIR` and `COMPANY_DIR` in `.env` to the legacy system's `exports` and
   `company_files` folders, or set `USE_SAMPLE=1` to use `sample_data/`.

4. Start the page and open the address it prints (default http://127.0.0.1:8765/):

   ```powershell
   .venv\Scripts\python -m src serve
   ```

Command-line tools:

```powershell
.venv\Scripts\python -m src clean --exports <exports folder> --company <company folder>
```

```powershell
.venv\Scripts\python -m src explain 200004 --exports sample_data\exports --company sample_data\company_files
```

`clean` writes tidy CSV tables to `output/clean/` and prints how many SAP unit costs it reproduced.
`explain --no-ai` uses the rule-based answer only.

## Tests

```powershell
.venv\Scripts\python -m pytest
```

The tests never call the AI service (a stand-in model is used) and build their own tiny files in the real
formats (`tests/fixtures.py`). `tests/test_real_data.py` also runs when `EXPORT_DIR` and `COMPANY_DIR` point at real
folders.

## Evaluation and sample data

```powershell
.venv\Scripts\python -m sample_data.make_sample --exports <exports> --company <company_files>
```

```powershell
.venv\Scripts\python -m evaluation.make_variants --exports <exports> --company <company_files>
```

```powershell
.venv\Scripts\python -m evaluation.draft_questions --exports <exports> --company <company_files>
```

```powershell
.venv\Scripts\python -m evaluation.eval --models gpt-6-luna gpt-4.1-mini fallback
```

```powershell
.venv\Scripts\python -m evaluation.report
```

`eval` writes `evaluation/results/run_*.json` and logs every AI call to `logs/runs.jsonl`; `report` turns the
latest run into the tables in `submission/evaluation.md`.

## Build the installer

See `installer/README.md`. In short, on Windows with Inno Setup installed:

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1
```

`.github/workflows/release.yml` builds the same installer on a Windows runner when a `v*` tag is pushed, and attaches it
to the GitHub Release. Test it on a clean Windows machine with no Python before publishing.

## Working rules

- Work on a branch and merge through a pull request; commit small.
- Never commit `.env`, a key, `dist/`, `build/`, installer files or the company's files.
- Before pushing, both of these must print nothing:

  ```powershell
  git ls-files | Select-String -Pattern '(^|/)\.env$'
  ```

  ```powershell
  git grep -n -I -E "sk-[A-Za-z0-9_-]{20,}"
  ```

- A pull request says what changed and how you checked it.

## Where things live

| To change | Edit |
| --- | --- |
| The prompt (make a new version, e.g. `explain_v2.md`, and set `PROMPT_VERSION`) | `prompts/`, `src/explain.py` |
| How SAP files are read | `src/sap_files.py`, `src/money.py` |
| Price-list layouts and header words | `src/price_lists.py` (`HEADERS`) |
| Old BOM sheet reading | `src/old_bom.py` |
| Supplier name matching | `src/suppliers.py` |
| The costing rule | `src/costing.py` |
| Effects and shares | `src/compare.py` |
| Remark grading and flags (vague words, injection patterns) | `src/evidence.py`, `src/harness.py` |
| Themes and the no-AI answer | `src/themes.py` |
| AI checks, fallback, cost cap, run log | `src/explain.py`, `src/harness.py` |
| Settings names and where they are stored | `src/settings.py`, `.env.example` |
| The page and the first-run page | `src/web/`, `src/server.py` |
| The installer | `installer/` |
