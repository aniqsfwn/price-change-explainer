# PyInstaller build of the installed program: one folder, console window kept (closing it stops the program).
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules

ROOT = Path(SPECPATH).parent

datas = [
    (str(ROOT / "src" / "web"), "src/web"),
    (str(ROOT / "prompts"), "prompts"),
    (str(ROOT / "sample_data" / "exports"), "sample_data/exports"),
    (str(ROOT / "sample_data" / "company_files"), "sample_data/company_files"),
    (str(ROOT / "sample_data" / "README.md"), "sample_data"),
]

a = Analysis(
    [str(ROOT / "installer" / "run.py")],
    pathex=[str(ROOT)],
    datas=datas,
    hiddenimports=collect_submodules("uvicorn") + ["src.launcher"],
    excludes=["tkinter", "pytest", "PyInstaller"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="PriceChangeExplainer", console=True)
coll = COLLECT(exe, a.binaries, a.datas, name="PriceChangeExplainer")
