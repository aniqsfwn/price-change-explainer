import csv
import hashlib
import io
import re
from dataclasses import replace
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, Response
from pydantic import BaseModel

from src import clean, compare, explain, harness, sap_files
from src.answer import to_json
from src.settings import is_configured, load_settings, masked, resource, save_settings

LOCAL_HOSTS = {"127.0.0.1", "::1"}
LOCAL_NAMES = {"127.0.0.1", "localhost"}
PRODUCT = re.compile(r"^\d{1,18}$")
SAP_FILES = (sap_files.BOM_FILE, sap_files.COSTED_FILE, sap_files.CONDITIONS_FILE, sap_files.MARA_FILE,
             sap_files.LFA1_FILE, sap_files.TCURR_FILE)
HEADERS = {"Content-Security-Policy": "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'",
           "X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer",
           "Cache-Control": "no-store"}


def cross_site(request: Request) -> bool:
    """True when another web page sent the request (stops a site from triggering reloads or paid AI calls)."""
    origin = request.headers.get("origin")
    if origin is not None and origin != f"http://{request.headers.get('host', '')}":
        return True
    return request.headers.get("sec-fetch-site", "same-origin") in {"cross-site", "same-site"}


class KeyTest(BaseModel):
    key: str
    model: str = ""


class FolderCheck(BaseModel):
    path: str
    kind: str


class SetupSave(BaseModel):
    key: str = ""
    model: str = ""
    export_dir: str = ""
    company_dir: str = ""
    use_sample: bool = False


def web(name: str) -> Path:
    return resource("src", "web", name)


def data_folders(s) -> tuple[Path, Path]:
    if s.use_sample:
        return resource("sample_data", "exports"), resource("sample_data", "company_files")
    return Path(s.export_dir), Path(s.company_dir)


def fingerprint(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def describe_folder(path: Path, kind: str) -> tuple[bool, str]:
    if not path.is_dir():
        return False, "That folder does not exist."
    if kind == "exports":
        names = {p.name.lower() for p in path.iterdir() if p.is_file()}
        found = [n for n in SAP_FILES if n.lower() in names]
        missing = [n for n in SAP_FILES if n.lower() not in names]
        if not found:
            return False, "No SAP export files were found in this folder."
        message = f"Found {len(found)} SAP files."
        return not missing, message + (f" Missing: {', '.join(missing)}." if missing else "")
    prices, olds = clean.subfolder(path, "price"), clean.subfolder(path, "old", "bom")
    n_prices = len(list(prices.glob("*.xlsx"))) if prices else 0
    n_olds = len(list(olds.glob("*.xlsx"))) if olds else 0
    if not n_prices or not n_olds:
        return False, "Expected a 'price_lists' and an 'Old Product Bom' folder with Excel files inside."
    return True, f"Found {n_prices} price lists and {n_olds} old BOM files."


def answer_csv(data: dict) -> str:
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["material", "description", "status", "old_value", "new_value", "change", "share",
                     "price_effect", "fx_effect", "reason_id", "supplier", "date", "remark", "quality", "source"])
    reasons = data["evidence"]["items"]
    for item in data["comparison"]["items"]:
        base = [item["material"], item["description"], item["status"], item["old_value"], item["new_value"],
                item["change"], item["share"], item["price_effect"], item["fx_effect"]]
        rows = reasons.get(item["material"], {}).get("reasons") or [None]
        for r in rows:
            extra = ([r["id"], r["vendor_name"], r["effective"], r["remark"], r["quality"],
                      f'{r["source"]["file"]} > {r["source"]["sheet"]} > row {r["source"]["row"]}'] if r else [""] * 6)
            writer.writerow([clean.safe_cell(v) for v in base + extra])
    return out.getvalue()


def create_app() -> FastAPI:
    app = FastAPI(title="Price change explainer", docs_url=None, redoc_url=None, openapi_url=None)
    app.state.check_key = harness.check_key
    app.state.key_ok = None
    app.state.cache = {}

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        host = (request.headers.get("host") or "").rsplit(":", 1)[0].strip("[]")
        client = request.client.host if request.client else ""
        if client not in LOCAL_HOSTS or host not in LOCAL_NAMES | {"::1"}:
            return JSONResponse({"error": "This program only answers on this computer."}, 403, headers=HEADERS)
        if request.url.path.startswith("/api/") and cross_site(request):
            return JSONResponse({"error": "Only this program's own page may call it."}, 403, headers=HEADERS)
        response = await call_next(request)
        response.headers.update(HEADERS)
        return response

    def dataset():
        s = load_settings()
        key = tuple(map(str, data_folders(s)))
        if app.state.cache.get("key") != key:
            app.state.cache = {"key": key, "ds": clean.load_dataset(*data_folders(s)), "answers": {}}
        return s, app.state.cache["ds"]

    @app.get("/")
    def index():
        if not is_configured(load_settings()):
            return RedirectResponse("/setup", 307)
        return FileResponse(web("index.html"))

    @app.get("/setup")
    def setup_page():
        return FileResponse(web("setup.html"))

    @app.get("/static/{name}")
    def static(name: str):
        if name not in {"app.js", "setup.js", "style.css"}:
            return JSONResponse({"error": "not found"}, 404)
        return FileResponse(web(name))

    @app.get("/api/status")
    def status():
        s = load_settings()
        return {"configured": is_configured(s), "key_masked": masked(s.llm_api_key), "model": s.llm_model,
                "use_sample": s.use_sample, "export_dir": s.export_dir, "company_dir": s.company_dir}

    @app.get("/api/products")
    def products():
        _, ds = dataset()
        return [{"code": code, "name": name} for code, name in compare.list_products(ds)]

    @app.get("/api/answer/{product}")
    def answer(product: str, ai: int = 1):
        if not PRODUCT.match(product):
            return JSONResponse({"error": "A product number has only digits."}, 400)
        s, ds = dataset()
        if product not in ds.costed:
            return JSONResponse({"error": f"Product {product} is not in the SAP costed BOM."}, 404)
        cached = app.state.cache["answers"].get((product, ai))
        if cached is None:
            try:
                result = explain.explain(ds, product, s if ai else replace(s, llm_api_key=""))
            except harness.KeyRejected:
                return JSONResponse({"setup": True, "message": "Your AI key was rejected. Enter a new one."}, 409)
            cached = app.state.cache["answers"][(product, ai)] = to_json(result)
        return cached

    @app.get("/api/csv/{product}")
    def answer_download(product: str):
        data = answer(product, 0)
        if isinstance(data, Response):
            return data
        return Response(answer_csv(data), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="price_change_{product}.csv"'})

    @app.post("/api/reload")
    def reload():
        app.state.cache = {}
        return {"ok": True}

    @app.post("/api/setup/test-key")
    def test_key(body: KeyTest):
        ok, message = app.state.check_key(body.key.strip(), body.model.strip() or load_settings().llm_model,
                                          load_settings().llm_base_url)
        app.state.key_ok = fingerprint(body.key.strip()) if ok else None
        return {"ok": ok, "message": message}

    @app.post("/api/setup/check-folder")
    def check_folder(body: FolderCheck):
        ok, message = describe_folder(Path(body.path.strip().strip('"')), body.kind)
        return {"ok": ok, "message": message}

    @app.post("/api/setup/save")
    def save(body: SetupSave):
        current = load_settings()
        key = body.key.strip() or current.llm_api_key
        if not key or (body.key.strip() and app.state.key_ok != fingerprint(key)):
            return JSONResponse({"error": "Test the key first; Save works only after the test passes."}, 400)
        if not body.use_sample:
            for path, kind in ((body.export_dir, "exports"), (body.company_dir, "company")):
                ok, message = describe_folder(Path(path.strip().strip('"')), kind)
                if not ok:
                    return JSONResponse({"error": message}, 400)
        save_settings({"LLM_API_KEY": key, "LLM_MODEL": body.model.strip() or current.llm_model,
                       "EXPORT_DIR": body.export_dir.strip().strip('"'),
                       "COMPANY_DIR": body.company_dir.strip().strip('"'), "USE_SAMPLE": "1" if body.use_sample else "0"})
        app.state.cache = {}
        return {"ok": True}

    return app
