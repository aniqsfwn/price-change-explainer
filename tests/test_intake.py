from src import intake


def test_skips_lock_and_wrong_type(tmp_path):
    (tmp_path / "~$PriceList_1.xlsx").write_bytes(b"lock")
    (tmp_path / "PriceList_2.xlsm").write_bytes(b"macro")
    (tmp_path / "PriceList_3.xlsx").write_bytes(b"x")
    issues = []
    found = intake.list_inputs(tmp_path, "PriceList_*", issues)
    assert [p.name for p in found] == ["PriceList_3.xlsx"]
    assert [i.kind for i in issues] == ["unsupported_type"]


def test_oversize_file_is_issue(tmp_path, monkeypatch):
    monkeypatch.setattr(intake, "MAX_BYTES", 10)
    (tmp_path / "big.csv").write_bytes(b"x" * 11)
    issues = []
    assert intake.list_inputs(tmp_path, "*.csv", issues) == []
    assert issues[0].kind == "too_large"


def test_locked_or_corrupt_workbook_is_issue(tmp_path):
    path = tmp_path / "broken.xlsx"
    path.write_bytes(b"not a zip")
    issues = []
    assert intake.open_workbook(path, issues) is None
    assert issues[0].kind == "source_problem"
    assert "broken.xlsx" in issues[0].message


def test_formula_text_kept_as_text():
    assert intake.cell_text('=HYPERLINK("http://x","y")') == '=HYPERLINK("http://x","y")'
    assert intake.cell_text("  labour cost ") == "labour cost"
    assert intake.cell_text("   ") is None
    assert intake.cell_text(None) is None


def test_read_text_falls_back_to_cp1252(tmp_path):
    path = tmp_path / "a.txt"
    path.write_bytes("caf\xe9".encode("cp1252"))
    assert intake.read_text(path, []) == "café"
