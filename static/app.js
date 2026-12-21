// =========================================================
// Web SQL Asistan Paneli - istemci tarafı kodu (Aşama 8)
// =========================================================
const $ = (id) => document.getElementById(id);
const state = { columns: [], rows: [], sortCol: null, sortAsc: true, view: "table", lastError: null };

// ---------- Yardımcılar ----------
function esc(value) {
  return String(value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}
function cell(value) {
  return value === null || value === undefined ? '<span class="null">NULL</span>' : esc(value);
}
function toast(msg, type = "") {
  const t = document.createElement("div");
  t.className = "toast " + type;
  t.textContent = msg;
  $("toasts").appendChild(t);
  setTimeout(() => t.remove(), 3200);
}
async function api(url, body, method = "POST") {
  const opt = { method, headers: { "Content-Type": "application/json" } };
  if (body !== undefined) opt.body = JSON.stringify(body);
  const res = await fetch(url, opt);
  return res.json();
}
const isNum = (v) => typeof v === "number";

// ---------- Kenar çubuğu sekmeleri ----------
document.querySelectorAll(".side-tab").forEach((tab) =>
  tab.addEventListener("click", () => {
    document.querySelectorAll(".side-tab").forEach((t) => t.classList.remove("active"));
    document.querySelectorAll(".side-panel").forEach((p) => p.classList.remove("active"));
    tab.classList.add("active");
    $(tab.dataset.panel).classList.add("active");
  })
);

// ---------- SQL sözdizimi renklendirme ----------
const KEYWORDS = ["SELECT","FROM","WHERE","AND","OR","NOT","IN","IS","NULL","LIKE","BETWEEN",
  "JOIN","LEFT","RIGHT","INNER","OUTER","CROSS","ON","AS","GROUP","BY","ORDER","HAVING","LIMIT",
  "OFFSET","ASC","DESC","DISTINCT","UNION","ALL","CASE","WHEN","THEN","ELSE","END","WITH",
  "INSERT","INTO","VALUES","UPDATE","SET","DELETE","CREATE","TABLE","DROP","ALTER","OVER",
  "PARTITION","EXISTS","PRIMARY","KEY","REFERENCES","DEFAULT"];
const FUNCS = ["COUNT","AVG","SUM","MIN","MAX","ROUND","UPPER","LOWER","LENGTH","SUBSTR",
  "COALESCE","RANK","ROW_NUMBER","DENSE_RANK","ABS","DATE","IFNULL","CAST","TRIM"];
let TABLES = [];

function highlightSQL(code) {
  const re = /(--[^\n]*)|('(?:[^']|'')*')|\b(\d+(?:\.\d+)?)\b|\b([A-Za-z_çğıöşüÇĞİÖŞÜ][\wçğıöşüÇĞİÖŞÜ]*)\b/g;
  let out = "", last = 0, m;
  while ((m = re.exec(code))) {
    out += esc(code.slice(last, m.index));
    const [tok, com, str, num, word] = m;
    if (com) out += `<span class="tok-com">${esc(com)}</span>`;
    else if (str) out += `<span class="tok-str">${esc(str)}</span>`;
    else if (num) out += `<span class="tok-num">${num}</span>`;
    else {
      const up = word.toUpperCase();
      if (KEYWORDS.includes(up)) out += `<span class="tok-kw">${esc(word)}</span>`;
      else if (FUNCS.includes(up)) out += `<span class="tok-fn">${esc(word)}</span>`;
      else if (TABLES.includes(word)) out += `<span class="tok-tbl">${esc(word)}</span>`;
      else out += esc(word);
    }
    last = m.index + tok.length;
  }
  return out + esc(code.slice(last)) + "\n";
}

function refreshEditor() {
  const code = $("sql").value;
  $("highlight").innerHTML = highlightSQL(code);
  const lines = code.split("\n").length;
  $("gutter").textContent = Array.from({ length: lines }, (_, i) => i + 1).join("\n");
  syncScroll();
}
function syncScroll() {
  $("highlight").scrollTop = $("sql").scrollTop;
  $("highlight").scrollLeft = $("sql").scrollLeft;
  $("gutter").scrollTop = $("sql").scrollTop;
}
function setSQL(sql) { $("sql").value = sql; refreshEditor(); }

$("sql").addEventListener("input", refreshEditor);
$("sql").addEventListener("scroll", syncScroll);
$("sql").addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key === "Enter") { e.preventDefault(); runQuery(); }
  if (e.key === "Tab") {  // Tab tuşu ile girinti
    e.preventDefault();
    const t = e.target, s = t.selectionStart;
    t.setRangeText("  ", s, t.selectionEnd, "end");
    refreshEditor();
  }
});

function insertAtCursor(text) {
  const t = $("sql");
  t.setRangeText(text, t.selectionStart, t.selectionEnd, "end");
  t.focus();
  refreshEditor();
}

// ---------- SQL biçimlendirme ----------
function formatSQL(sql) {
  let s = sql.replace(/\s+/g, " ").trim();
  KEYWORDS.concat(FUNCS).forEach((k) => {
    s = s.replace(new RegExp(`\\b${k}\\b(?=(?:[^']*'[^']*')*[^']*$)`, "gi"), k);
  });
  const breaks = ["FROM", "WHERE", "GROUP BY", "ORDER BY", "HAVING", "LIMIT",
    "LEFT JOIN", "INNER JOIN", "CROSS JOIN", "UNION"];
  breaks.forEach((k) => { s = s.replace(new RegExp(`\\s+${k}\\b`, "g"), `\n${k}`); });
  s = s.replace(/(?<!LEFT|INNER|CROSS)\s+JOIN\b/g, "\nJOIN");
  s = s.replace(/\s+(AND|OR)\b/g, "\n  $1");
  s = s.replace(/\s+(WHEN|ELSE)\b/g, "\n    $1");
  return s;
}
$("format-btn").addEventListener("click", () => {
  if (!$("sql").value.trim()) return;
  setSQL(formatSQL($("sql").value));
  toast("Sorgu biçimlendirildi");
});

// ---------- Sorgu çalıştırma ----------
async function runQuery(source = "editor") {
  const sql = $("sql").value;
  if (!sql.trim()) { toast("Önce bir sorgu yazın", "err"); return; }
  $("run-btn").disabled = true;
  $("status").className = "status";
  $("status").textContent = "⏳ Çalıştırılıyor...";
  try {
    const data = await api("/api/query", { sql, source, read_only: $("read-only").checked });
    showResult(data);
    loadHistory();
    loadStats();
  } catch (err) {
    $("status").className = "status error";
    $("status").textContent = "Sunucuya bağlanılamadı: " + err;
  } finally {
    $("run-btn").disabled = false;
  }
}

function showResult(data) {
  state.lastError = data.ok ? null : data.error;
  $("fix-btn").hidden = !state.lastError;
  if (!data.ok) {
    $("status").className = "status error";
    $("status").textContent = "✖ " + data.error;
    state.columns = []; state.rows = [];
    renderResults();
    return;
  }
  $("status").className = "status success";
  let msg;
  if (data.columns.length) {
    msg = `✔ ${data.row_count} satır · ${data.elapsed_ms} ms`;
    if (data.truncated) msg += " · ilk 500 satır gösteriliyor";
  } else {
    msg = `✔ ${data.message} · ${data.elapsed_ms} ms`;
    refreshSchema();
  }
  $("status").innerHTML = esc(msg) + (data.warning ? ` <span class="warn-text">⚠ ${esc(data.warning)}</span>` : "");
  state.columns = data.columns;
  state.rows = data.rows;
  state.sortCol = null;
  $("filter").value = "";
  renderResults();
}

function visibleRows() {
  let rows = state.rows;
  const f = $("filter").value.trim().toLocaleLowerCase("tr");
  if (f) rows = rows.filter((r) => r.some((v) => v !== null && String(v).toLocaleLowerCase("tr").includes(f)));
  if (state.sortCol !== null) {
    const i = state.sortCol, dir = state.sortAsc ? 1 : -1;
    rows = [...rows].sort((a, b) => {
      if (a[i] === b[i]) return 0;
      if (a[i] === null) return 1;
      if (b[i] === null) return -1;
      return (isNum(a[i]) && isNum(b[i]) ? a[i] - b[i] : String(a[i]).localeCompare(String(b[i]), "tr")) * dir;
    });
  }
  return rows;
}

function renderResults() {
  renderTable();
  renderChart();
}

function renderTable() {
  if (!state.columns.length) { $("result").innerHTML = ""; return; }
  const rows = visibleRows();
  const f = $("filter").value.trim();
  const mark = (html) => {
    if (!f) return html;
    const re = new RegExp(`(${f.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")})`, "gi");
    return html.replace(/>([^<]+)</g, (m, txt) => ">" + txt.replace(re, "<mark>$1</mark>") + "<");
  };
  let html = "<table><thead><tr>";
  state.columns.forEach((c, i) => {
    const arrow = state.sortCol === i ? `<span class="arrow">${state.sortAsc ? "▲" : "▼"}</span>` : "";
    html += `<th data-i="${i}">${esc(c)}${arrow}</th>`;
  });
  html += "</tr></thead><tbody>";
  rows.forEach((r) => {
    html += "<tr>" + r.map((v) => `<td class="${isNum(v) ? "num" : ""}">${cell(v)}</td>`).join("") + "</tr>";
  });
  if (!rows.length) html += `<tr><td colspan="${state.columns.length}" class="null">Eşleşen satır yok</td></tr>`;
  $("result").innerHTML = mark(html + "</tbody></table>");
  $("result").hidden = state.view !== "table";
  $("result").querySelectorAll("th").forEach((th) =>
    th.addEventListener("click", () => {
      const i = Number(th.dataset.i);
      state.sortAsc = state.sortCol === i ? !state.sortAsc : true;
      state.sortCol = i;
      renderResults();
    })
  );
}

// ---------- Grafik ----------
function renderChart() {
  const box = $("chart");
  box.hidden = state.view !== "chart";
  if (!state.columns.length) { box.innerHTML = '<div class="chart-empty">Grafik için önce bir sorgu çalıştırın.</div>'; return; }
  const rows = visibleRows().slice(0, 30);
  const numIdx = state.columns.map((_, i) => i).filter((i) => rows.length && rows.every((r) => r[i] === null || isNum(r[i])));
  const valueIdx = numIdx.filter((i) => !/^id$|_id$/i.test(state.columns[i]))[0];
  if (valueIdx === undefined) {
    box.innerHTML = '<div class="chart-empty">Bu sonuçta grafiği çizilecek sayısal bir sütun yok.<br>' +
      'Örn: "Bölümlere göre not ortalaması" sorusunu deneyin.</div>';
    return;
  }
  const labelIdxs = state.columns.map((_, i) => i).filter((i) => !numIdx.includes(i));
  const label = (r) => labelIdxs.length ? labelIdxs.slice(0, 2).map((i) => r[i]).join(" · ") : r[0];
  const max = Math.max(...rows.map((r) => r[valueIdx] || 0), 1);
  let html = `<div class="chart-title">${esc(state.columns[valueIdx])}` +
    (state.rows.length > 30 ? " (ilk 30 satır)" : "") + "</div>";
  rows.forEach((r) => {
    const pct = Math.max(0, (r[valueIdx] || 0) / max * 100);
    html += `<div class="bar-row"><div class="bar-label" title="${esc(label(r))}">${esc(label(r))}</div>` +
      `<div class="bar-track"><div class="bar" data-w="${pct}"></div></div>` +
      `<div class="bar-value">${cell(r[valueIdx])}</div></div>`;
  });
  box.innerHTML = html;
  requestAnimationFrame(() => box.querySelectorAll(".bar").forEach((b) => (b.style.width = b.dataset.w + "%")));
}

document.querySelectorAll(".tab").forEach((tab) =>
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.view = tab.dataset.view;
    renderResults();
  })
);
$("filter").addEventListener("input", renderResults);

$("copy-btn").addEventListener("click", async () => {
  if (!state.columns.length) { toast("Kopyalanacak sonuç yok", "err"); return; }
  const text = [state.columns, ...visibleRows()].map((r) => r.map((v) => v ?? "").join("\t")).join("\n");
  try { await navigator.clipboard.writeText(text); toast("Sonuç panoya kopyalandı (Excel'e yapıştırabilirsiniz)", "ok"); }
  catch { toast("Panoya kopyalanamadı", "err"); }
});

$("export-form").addEventListener("submit", (e) => {
  const sql = $("sql").value.trim();
  if (!sql) { e.preventDefault(); toast("Önce bir sorgu yazın", "err"); return; }
  $("export-sql").value = sql;
});

$("run-btn").addEventListener("click", () => runQuery());
$("clear-btn").addEventListener("click", () => { setSQL(""); $("sql").focus(); });

// ---------- Yapay zeka asistanı ----------
function aiOut(html, cls = "") {
  const box = $("assistant-out");
  box.hidden = false;
  box.className = "ai-out " + cls;
  box.innerHTML = html;
}

async function askAssistant(question) {
  question = (question ?? $("question").value).trim();
  if (!question) { $("question").focus(); return; }
  $("question").value = question;
  $("ask-btn").disabled = true;
  aiOut('<div class="ai-meta">⏳ Asistan düşünüyor...</div>');
  try {
    const data = await api("/api/assistant/sql", { question });
    if (!data.ok) { aiOut(esc(data.error), "error"); return; }
    aiOut(`<div class="ai-meta"><span><b>${esc(data.description || "Oluşturulan sorgu")}</b></span>` +
      `<span class="mode-pill">${esc(data.mode)}</span></div><pre>${highlightSQL(data.sql)}</pre>`);
    setSQL(data.sql);
    await runQuery("asistan");
  } finally {
    $("ask-btn").disabled = false;
  }
}
$("ask-btn").addEventListener("click", () => askAssistant());
$("question").addEventListener("keydown", (e) => { if (e.key === "Enter") askAssistant(); });

$("explain-btn").addEventListener("click", async () => {
  const sql = $("sql").value.trim();
  if (!sql) { toast("Açıklanacak sorgu yok", "err"); return; }
  aiOut('<div class="ai-meta">⏳ Sorgu açıklanıyor...</div>');
  const data = await api("/api/assistant/explain", { sql });
  if (!data.ok) { aiOut(esc(data.error), "error"); return; }
  aiOut(`<div class="ai-meta"><b>💡 Sorgu açıklaması</b><span class="mode-pill">${esc(data.mode)}</span></div>` +
    `<div class="explain">${esc(data.text)}</div>`);
});

$("fix-btn").addEventListener("click", async () => {
  aiOut('<div class="ai-meta">⏳ Hata inceleniyor...</div>');
  const data = await api("/api/assistant/fix", { sql: $("sql").value, error: state.lastError });
  if (!data.ok) { aiOut(esc(data.error), "error"); return; }
  aiOut(`<div class="ai-meta"><b>🛠 Önerilen düzeltme</b><span class="mode-pill">${esc(data.mode)}</span></div>` +
    `<pre>${highlightSQL(data.sql)}</pre>`);
  setSQL(data.sql);
  runQuery();
});

async function loadExamples() {
  const list = await api("/api/examples", undefined, "GET");
  $("examples").innerHTML = "";
  list.forEach((q) => {
    const b = document.createElement("button");
    b.className = "chip";
    b.textContent = q;
    b.addEventListener("click", () => askAssistant(q));
    $("examples").appendChild(b);
  });
}

// ---------- Şema ----------
function bindSchema() {
  TABLES = [...document.querySelectorAll(".tbl")].map((t) => t.dataset.name);
  document.querySelectorAll(".tbl-preview").forEach((btn) =>
    btn.addEventListener("click", () => { setSQL(`SELECT *\nFROM ${btn.dataset.table}\nLIMIT 10;`); runQuery(); })
  );
  document.querySelectorAll(".col").forEach((li) =>
    li.addEventListener("click", () => insertAtCursor(li.dataset.col))
  );
  refreshEditor();
}

async function refreshSchema() {
  const schema = await api("/api/schema", undefined, "GET");
  $("schema-list").innerHTML = schema.map((t) => `
    <details class="tbl" data-name="${esc(t.name)}" open>
      <summary><span class="tbl-icon">▦</span><span class="tbl-name">${esc(t.name)}</span>
        <span class="tbl-count">${t.row_count}</span></summary>
      <ul>${t.columns.map((c) => `
        <li class="col" data-col="${esc(c.name)}" title="Editöre eklemek için tıklayın">
          <span class="col-name">${c.pk ? "🔑 " : c.fk ? "🔗 " : ""}${esc(c.name)}</span>
          <span class="col-type">${esc(c.type)}</span>
          ${c.fk ? `<span class="col-fk">→ ${esc(c.fk)}</span>` : ""}
        </li>`).join("")}</ul>
      <button class="tbl-preview" data-table="${esc(t.name)}">İlk 10 satırı göster →</button>
    </details>`).join("");
  bindSchema();
  filterSchema();
}

function filterSchema() {
  const f = $("schema-search").value.trim().toLocaleLowerCase("tr");
  document.querySelectorAll(".tbl").forEach((t) => {
    const cols = [...t.querySelectorAll(".col")];
    const tableHit = t.dataset.name.includes(f);
    let anyCol = false;
    cols.forEach((c) => {
      const hit = !f || tableHit || c.dataset.col.includes(f);
      c.style.display = hit ? "" : "none";
      anyCol = anyCol || c.dataset.col.includes(f);
    });
    t.style.display = !f || tableHit || anyCol ? "" : "none";
  });
}
$("schema-search").addEventListener("input", filterSchema);

// ---------- Kütüphane ----------
async function loadLibrary() {
  const lib = await api("/api/library", undefined, "GET");
  const box = $("library-list");
  box.innerHTML = "";
  lib.forEach((cat) => {
    const div = document.createElement("div");
    div.className = "lib-cat";
    div.innerHTML = `<h4>${esc(cat.kategori)}</h4>`;
    cat.sorgular.forEach((q) => {
      const b = document.createElement("button");
      b.className = "lib-item";
      b.textContent = q.baslik;
      b.title = q.sql;
      b.addEventListener("click", () => {
        setSQL(q.sql);
        if (cat.kategori.startsWith("Veri") && $("read-only").checked) {
          toast("Bu sorgu veriyi değiştirir: çalıştırmak için salt-okunur modu kapatın");
        } else {
          runQuery();
        }
      });
      div.appendChild(b);
    });
    box.appendChild(div);
  });
}

// ---------- Geçmiş ----------
async function loadHistory() {
  const items = await api("/api/history", undefined, "GET");
  const ul = $("history");
  if (!items.length) { ul.innerHTML = '<li class="empty">Henüz sorgu çalıştırılmadı.</li>'; return; }
  ul.innerHTML = "";
  items.forEach((it) => {
    const li = document.createElement("li");
    li.className = it.basarili ? "" : "fail";
    const src = it.kaynak === "asistan" ? "✨ asistan" : "✎ editör";
    const rows = it.basarili && it.satir_sayisi !== null ? ` · ${it.satir_sayisi} satır` : "";
    li.innerHTML = `<code></code><div class="meta">${esc(it.tarih.slice(11, 16))} · ${src}${rows}</div>`;
    li.querySelector("code").textContent = it.sql.replace(/\s+/g, " ");
    li.title = it.sql;
    li.addEventListener("click", () => setSQL(it.sql));
    ul.appendChild(li);
  });
}
$("history-clear").addEventListener("click", async () => {
  if (!confirm("Tüm sorgu geçmişi silinsin mi?")) return;
  await api("/api/history", undefined, "DELETE");
  loadHistory(); loadStats();
  toast("Geçmiş temizlendi", "ok");
});

// ---------- İstatistikler ----------
async function loadStats() {
  const s = await api("/api/stats", undefined, "GET");
  $("st-tables").textContent = s.table_count;
  $("st-rows").textContent = s.total_rows.toLocaleString("tr");
  $("st-queries").textContent = s.query_count;
  $("st-success").textContent = s.success_rate === null ? "–" : "%" + s.success_rate;
  const badge = $("ai-badge");
  if (s.ai_mode === "claude") { badge.className = "badge claude"; badge.textContent = "● Claude bağlı"; }
  else { badge.className = "badge offline"; badge.textContent = "● Çevrimdışı asistan"; badge.title = "Claude API bulunamadı; kural tabanlı asistan kullanılıyor"; }
}

// ---------- Ayarlar ----------
$("read-only").addEventListener("change", (e) => {
  if (!e.target.checked &&
      !confirm("Salt-okunur mod kapatılırsa sorgular veritabanını değiştirebilir. Devam edilsin mi?")) {
    e.target.checked = true;
    return;
  }
  toast(e.target.checked ? "🔒 Salt-okunur mod açık" : "⚠ Salt-okunur mod kapalı: yazma sorguları çalışır");
});

function applyThemeLabel() {
  const dark = document.documentElement.dataset.theme === "dark";
  $("theme-btn").textContent = dark ? "☀️ Açık tema" : "🌙 Koyu tema";
}
$("theme-btn").addEventListener("click", () => {
  const dark = document.documentElement.dataset.theme === "dark";
  if (dark) delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme = "dark";
  localStorage.setItem("tema", dark ? "acik" : "koyu");
  applyThemeLabel();
});

$("reset-btn").addEventListener("click", async () => {
  if (!confirm("Örnek veritabanı ilk haline döndürülsün mü? Yaptığınız veri değişiklikleri silinir.")) return;
  const r = await api("/api/reset");
  toast(r.message, "ok");
  refreshSchema(); loadStats();
});

// Klavye kısayolu: / tuşu ile asistana odaklan
document.addEventListener("keydown", (e) => {
  if (e.key === "/" && !["INPUT", "TEXTAREA"].includes(document.activeElement.tagName)) {
    e.preventDefault(); $("question").focus();
  }
});

// ---------- Başlangıç ----------
applyThemeLabel();
bindSchema();
loadExamples();
loadLibrary();
loadHistory();
loadStats();
renderResults();
