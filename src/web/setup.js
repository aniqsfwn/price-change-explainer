const $ = (id) => document.getElementById(id);
const state = { keyOk: false, keySaved: false, exports: false, company: false, sample: false };

function show(id, text, ok) {
  $(id).textContent = text;
  $(id).classList.toggle("error", ok === false);
  $(id).classList.toggle("ok", ok === true);
}

function refresh() {
  const keyReady = state.keyOk || (state.keySaved && !$("key").value);
  $("save").disabled = !(keyReady && (state.sample || (state.exports && state.company)));
}

async function post(url, body) {
  const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  const data = await response.json().catch(() => ({}));
  return { ok: response.ok, data };
}

async function testKey() {
  show("key-status", "Checking the key…");
  const { data } = await post("/api/setup/test-key", { key: $("key").value, model: $("model").value });
  state.keyOk = Boolean(data.ok);
  show("key-status", data.message || "The key could not be checked.", state.keyOk);
  refresh();
}

async function checkFolder(kind) {
  show(`${kind}-status`, "Looking…");
  const { data } = await post("/api/setup/check-folder", { path: $(kind).value, kind });
  state[kind] = Boolean(data.ok);
  state.sample = false;
  show("sample-status", "");
  show(`${kind}-status`, data.message, state[kind]);
  refresh();
}

async function save(event) {
  event.preventDefault();
  show("save-status", "Saving…");
  const { ok, data } = await post("/api/setup/save", {
    key: $("key").value, model: $("model").value, export_dir: $("exports").value,
    company_dir: $("company").value, use_sample: state.sample,
  });
  if (!ok) return show("save-status", data.error || "Saving failed.", false);
  window.location.href = "/";
}

async function start() {
  const params = new URLSearchParams(window.location.search);
  if (params.get("reason") === "key") {
    $("reason").textContent = "Your AI key was rejected (wrong, revoked or out of credit). Enter a new one.";
    $("reason").hidden = false;
  }
  const status = await (await fetch("/api/status")).json();
  $("model").value = status.model || "";
  if (status.configured) {
    state.keySaved = params.get("reason") !== "key";
    $("key").placeholder = `Saved key ${status.key_masked} – leave empty to keep it`;
    $("exports").value = status.export_dir || "";
    $("company").value = status.company_dir || "";
    state.sample = status.use_sample;
    state.exports = state.company = Boolean(status.export_dir && status.company_dir);
    $("back").hidden = false;
  }
  $("test-key").addEventListener("click", testKey);
  $("key").addEventListener("input", () => { state.keyOk = false; refresh(); });
  document.querySelectorAll("[data-check]").forEach((b) => b.addEventListener("click", () => checkFolder(b.dataset.check)));
  $("sample").addEventListener("click", () => {
    state.sample = true;
    show("sample-status", "The small built-in sample (3 products) will be used instead of the two folders.", true);
    refresh();
  });
  $("setup").addEventListener("submit", save);
  refresh();
}

start();
