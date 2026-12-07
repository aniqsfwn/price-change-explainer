// Every value from the files is inserted with textContent, never as HTML.
const $ = (id) => document.getElementById(id);

const FLAG_LABELS = {
  no_reason: "No reason recorded", vague: "Reason too vague", contradicts: "Reason does not match the price",
  other_currency: "Reason names another currency", excel_sap_conflict: "Excel and SAP disagree",
  not_in_sap: "Supplier not in SAP", fx_only: "Exchange rate only", unexplained: "Not explained by a supplier",
  possible_instruction: "Remark looks like an instruction", source_problem: "Problem in a source file",
};

function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function money(value, sign = false) {
  if (value === null || value === undefined) return "–";
  const n = Number(value);
  const text = n.toFixed(4);
  return sign && n > 0 ? `+${text}` : text;
}

function percent(value) {
  return value === null || value === undefined ? "–" : `${(Number(value) * 100).toFixed(1)}%`;
}

function source(s) {
  return `${s.file} › ${s.sheet} › row ${s.row}`;
}

function setStatus(text, isError = false) {
  $("status").textContent = text;
  $("status").classList.toggle("error", isError);
}

async function getJson(url) {
  const response = await fetch(url);
  const data = await response.json().catch(() => ({}));
  if (response.status === 409 && data.setup) {
    window.location.href = "/setup?reason=key";
    throw new Error(data.message);
  }
  if (!response.ok) throw new Error(data.error || `The request failed (${response.status}).`);
  return data;
}

function reasonLine(r) {
  const li = el("li");
  li.append(el("span", r.id, "tag"));
  li.append(el("q", r.remark || "no reason recorded"));
  const prices = r.old_price ? `${r.old_price} → ${r.new_price} ${r.currency}` : `${r.new_price} ${r.currency}`;
  li.append(el("span", ` ${r.vendor_name}, ${r.effective}, ${prices}`, "who"));
  li.append(el("span", source(r.source), "source"));
  return li;
}

function renderThemes(data, reasons) {
  const box = $("themes");
  box.replaceChildren();
  if (!data.themes.length) box.append(el("p", "No usable supplier reason was found for this product."));
  for (const theme of data.themes) {
    const card = el("article", null, "theme");
    card.append(el("h3", theme.theme.replaceAll("_", " ")));
    card.append(el("p", theme.summary));
    const list = el("ul", null, "reasons");
    theme.evidence.forEach((id) => reasons[id] && list.append(reasonLine(reasons[id])));
    card.append(list);
    box.append(card);
  }
  const notes = $("caveats");
  notes.replaceChildren();
  for (const line of [...data.caveats, ...data.notes]) notes.append(el("p", line, "note"));
}

function renderItems(data) {
  const body = $("items").querySelector("tbody");
  body.replaceChildren();
  const ev = data.evidence.items;
  for (const item of data.comparison.items.filter((i) => i.status !== "unchanged")) {
    const tr = el("tr", null, Number(item.change) > 0 ? "up" : Number(item.change) < 0 ? "down" : "");
    const name = el("th", `${item.material} ${item.description}`);
    name.scope = "row";
    if (item.status !== "changed") name.append(el("span", ` (${item.status})`, "small"));
    tr.append(name, el("td", money(item.old_value), "num"), el("td", money(item.new_value), "num"),
      el("td", money(item.change, true), "num change"), el("td", percent(item.share), "num"),
      el("td", money(item.price_effect, true), "num"), el("td", money(item.fx_effect, true), "num"));
    const ids = (ev[item.material]?.reasons || [])
      .map((r) => (r.quality === "usable" ? r.id : `${r.id} (${r.quality.replaceAll("_", " ")})`));
    tr.append(el("td", ids.join(", ") || "none", "small"));
    body.append(tr);
  }
}

function renderFlags(data) {
  const list = $("flags");
  list.replaceChildren();
  const all = [...data.evidence.flags, ...Object.values(data.evidence.items).flatMap((i) => i.flags)];
  if (!all.length) list.append(el("li", "Nothing to check."));
  for (const f of all) {
    const li = el("li");
    li.append(el("strong", FLAG_LABELS[f.kind] || f.kind));
    li.append(el("span", ` ${f.material ? f.material + ": " : ""}${f.message}`));
    if (f.source) li.append(el("span", source(f.source), "source"));
    list.append(li);
  }
}

function renderOutlook(data) {
  const body = $("outlook").querySelector("tbody");
  body.replaceChildren();
  if (!data.evidence.outlook.length) {
    const tr = el("tr");
    const td = el("td", "No quotes after the costing date.");
    td.colSpan = 7;
    tr.append(td);
    body.append(tr);
  }
  for (const o of data.evidence.outlook) {
    const tr = el("tr", null, o.pending ? "pending" : "");
    tr.append(el("td", `${o.material} ${o.description}`), el("td", o.vendor_name), el("td", o.effective),
      el("td", o.old_price ?? "–", "num"), el("td", o.pending ? "no reply yet" : (o.new_price ?? "–"), "num"),
      el("td", o.remark || ""), el("td", source(o.source), "source"));
    body.append(tr);
  }
}

async function showAnswer() {
  const code = $("product").value;
  if (!code) return;
  const ai = $("use-ai").checked ? 1 : 0;
  $("answer").hidden = true;
  setStatus(ai ? "Comparing the BOMs and asking the AI… this can take up to 30 seconds." : "Comparing the BOMs…");
  try {
    const data = await getJson(`/api/answer/${encodeURIComponent(code)}?ai=${ai}`);
    const reasons = Object.fromEntries(Object.values(data.evidence.items).flatMap((i) => i.reasons.map((r) => [r.id, r])));
    const c = data.comparison;
    $("totals-title").textContent = `${c.product} ${c.name}`;
    $("old-total").textContent = money(c.old_total);
    $("new-total").textContent = money(c.new_total);
    $("change").textContent = c.change === null ? "–" : `${money(c.change, true)} MYR`;
    $("fx").textContent = money(c.items.reduce((sum, i) => sum + Number(i.fx_effect), 0), true);
    $("written-by").textContent = data.written_by === "ai"
      ? `Summary written by the AI (${data.model}, prompt ${data.prompt_version}); every quote and number was checked against the files.`
      : "Summary written by the rule-based fallback, without AI.";
    renderThemes(data, reasons);
    renderItems(data);
    renderFlags(data);
    renderOutlook(data);
    $("download").href = `/api/csv/${encodeURIComponent(code)}`;
    $("download").hidden = false;
    $("answer").hidden = false;
    setStatus("");
  } catch (error) {
    setStatus(error.message, true);
  }
}

async function start() {
  try {
    const products = await getJson("/api/products");
    const select = $("product");
    const blank = el("option", "Choose a product…");
    blank.value = "";
    select.replaceChildren(blank);
    for (const p of products) {
      const option = el("option", `${p.code} ${p.name}`);
      option.value = p.code;
      select.append(option);
    }
    select.disabled = false;
    select.addEventListener("change", showAnswer);
    $("use-ai").addEventListener("change", showAnswer);
    if (!products.length) setStatus("No products were found in the SAP files.", true);
  } catch (error) {
    setStatus(error.message, true);
  }
}

start();
