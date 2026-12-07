# Building the Windows installer

Built on Windows (PyInstaller does not cross-compile): by `.github/workflows/release.yml` on a version tag, or by hand
from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1
```

It needs Python 3.12+ and Inno Setup 6 or 7 (https://jrsoftware.org/isdl.php). Output:

- `dist\PriceChangeExplainer\` – the program folder (PyInstaller, one folder, console window kept).
- `build\PriceChangeExplainer-Setup-1.0.1.exe` – the installer to attach to a GitHub Release.

| File | Job |
| --- | --- |
| `run.py` | Entry point: starts `src.launcher.main` |
| `pce.spec` | PyInstaller build: bundles `src/web`, `prompts` and `sample_data` (no key, no `.env`, no full company data) |
| `setup.iss` | Inno Setup: per-user install, Start menu and desktop shortcuts, read-only sample data, uninstall asks "Also remove my data?" (default No) |
| `build.ps1` | Runs both and refuses to finish if a `.env` or `settings.json` ended up in the build |
