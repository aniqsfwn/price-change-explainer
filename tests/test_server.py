import json

import pytest
from fastapi.testclient import TestClient

from src import server, settings
from tests.fixtures import write_all

LOCAL = ("127.0.0.1", 50000)
BASE = "http://127.0.0.1:8765"


@pytest.fixture
def folders(tmp_path):
    return write_all(tmp_path / "data")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PCE_DATA_DIR", str(tmp_path / "appdata"))
    for name in settings.NAMES:
        monkeypatch.delenv(name, raising=False)
    app = server.create_app()
    app.state.check_key = lambda key, model, base_url="": (key == "sk-good-1234", "checked")
    return TestClient(app, client=LOCAL, base_url=BASE)


@pytest.fixture
def configured(client, folders):
    exports, company = folders
    assert client.post("/api/setup/test-key", json={"key": "sk-good-1234", "model": "m"}).json()["ok"]
    saved = client.post("/api/setup/save", json={"key": "sk-good-1234", "model": "m", "export_dir": str(exports),
                                                 "company_dir": str(company), "use_sample": False})
    assert saved.status_code == 200, saved.text
    return client


def test_redirects_to_setup_when_unconfigured(client):
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307 and response.headers["location"] == "/setup"
    assert client.get("/setup").status_code == 200


def test_rejects_non_local_client(tmp_path, monkeypatch):
    monkeypatch.setenv("PCE_DATA_DIR", str(tmp_path))
    remote = TestClient(server.create_app(), client=("192.168.1.20", 50000), base_url=BASE)
    assert remote.get("/api/status").status_code == 403


def test_rejects_foreign_host_header(client):
    assert client.get("/api/status", headers={"host": "evil.example.com"}).status_code == 403


def test_status_never_returns_key(configured):
    data = configured.get("/api/status").json()
    assert data["configured"] is True
    assert data["key_masked"] == "••••1234"
    assert "sk-good" not in json.dumps(data)


def test_save_requires_passed_key_test(client, folders):
    exports, company = folders
    body = {"key": "sk-good-1234", "model": "m", "export_dir": str(exports), "company_dir": str(company),
            "use_sample": False}
    assert client.post("/api/setup/save", json=body).status_code == 400
    assert not client.post("/api/setup/test-key", json={"key": "sk-bad-0000", "model": "m"}).json()["ok"]
    assert client.post("/api/setup/save", json=body | {"key": "sk-bad-0000"}).status_code == 400


def test_check_folder_plain_words(client, folders):
    exports, company = folders
    found = client.post("/api/setup/check-folder", json={"path": str(exports), "kind": "exports"}).json()
    assert found["ok"] and "6 SAP files" in found["message"]
    found = client.post("/api/setup/check-folder", json={"path": str(company), "kind": "company"}).json()
    assert found["ok"] and "2 price lists" in found["message"] and "1 old BOM" in found["message"]
    empty = client.post("/api/setup/check-folder", json={"path": str(company / "nope"), "kind": "exports"}).json()
    assert not empty["ok"]


def test_answer_and_csv(configured):
    assert configured.get("/api/products").json() == [{"code": "200001", "name": "RICE COOKER 1.8L"}]
    data = configured.get("/api/answer/200001?ai=0").json()
    assert data["written_by"] == "fallback" and data["comparison"]["change"] == "0.0804"
    csv = configured.get("/api/csv/200001")
    assert csv.status_code == 200 and "text/csv" in csv.headers["content-type"]
    assert "SILICONE SEAL RING" in csv.text


def test_bad_and_unknown_product(configured):
    assert configured.get("/api/answer/abc").status_code == 400
    assert configured.get("/api/answer/999999?ai=0").status_code == 404


def test_rejected_key_sends_user_to_setup(configured, monkeypatch):
    from src import explain, harness

    def rejected(*args, **kwargs):
        raise harness.KeyRejected("bad")
    monkeypatch.setattr(explain, "explain", rejected)
    response = configured.get("/api/answer/200001")
    assert response.status_code == 409 and response.json()["setup"] is True


def test_security_headers(client):
    headers = client.get("/setup").headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in headers["content-security-policy"]
    assert headers["referrer-policy"] == "no-referrer"


# A web page on another site must not make this program reload or spend on the AI.
@pytest.mark.parametrize("headers", [{"Origin": "https://evil.example"}, {"Origin": "null"},
                                     {"Origin": "http://localhost:9999"}, {"Sec-Fetch-Site": "cross-site"},
                                     {"Sec-Fetch-Site": "same-site"}])
def test_refuses_cross_site_api_calls(configured, headers):
    assert configured.post("/api/reload", headers=headers).status_code == 403
    assert configured.get("/api/answer/200004?ai=1", headers=headers).status_code == 403


def test_allows_own_page_api_calls(configured):
    own = {"Origin": BASE, "Sec-Fetch-Site": "same-origin"}
    assert configured.post("/api/reload", headers=own).status_code == 200
    assert configured.get("/api/status", headers={"Sec-Fetch-Site": "none"}).status_code == 200
