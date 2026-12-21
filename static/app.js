// Web SQL Asistan Paneli - istemci tarafı kodu

const $ = (id) => document.getElementById(id);

function escapeHtml(value) {
  if (value === null || value === undefined) return '<span class="null">NULL</span>';
  return String(value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function renderTable(columns, rows) {
  if (!columns.length) return "";
  let html = "<table><thead><tr>";
  columns.forEach((c) => (html += `<th>${escapeHtml(c)}</th>`));
  html += "</tr></thead><tbody>";
  rows.forEach((r) => {
    html += "<tr>";
    r.forEach((v) => (html += `<td>${escapeHtml(v)}</td>`));
    html += "</tr>";
  });
  return html + "</tbody></table>";
}

async function runQuery(sql) {
  sql = sql ?? $("sql").value;
  $("status").className = "muted";
  $("status").textContent = "Çalıştırılıyor...";
  $("result").innerHTML = "";
  try {
    const res = await fetch("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ sql, source: window._querySource || "editor", read_only: $("read-only").checked }),
    });
    const data = await res.json();
    showResult(data);
    document.dispatchEvent(new CustomEvent("query-done", { detail: data }));
  } catch (err) {
    $("status").className = "error";
    $("status").textContent = "Sunucuya bağlanılamadı: " + err;
  }
}

function showResult(data) {
  if (!data.ok) {
    $("status").className = "error";
    $("status").textContent = data.error;
    return;
  }
  $("status").className = "success";
  if (data.columns.length) {
    let msg = `${data.row_count} satır döndü (${data.elapsed_ms} ms)`;
    if (data.truncated) msg += " — ilk 500 satır gösteriliyor";
    $("status").textContent = msg;
  } else {
    $("status").textContent = `${data.message} (${data.elapsed_ms} ms)`;
  }
  if (data.warning) $("status").textContent += " ⚠ " + data.warning;
  $("result").innerHTML = renderTable(data.columns, data.rows);
}

$("run-btn").addEventListener("click", () => runQuery());
$("clear-btn").addEventListener("click", () => { $("sql").value = ""; $("sql").focus(); });
$("sql").addEventListener("keydown", (e) => {
  if (e.ctrlKey && e.key === "Enter") { e.preventDefault(); runQuery(); }
});
document.querySelectorAll("[data-table]").forEach((btn) =>
  btn.addEventListener("click", () => {
    const sql = `SELECT * FROM ${btn.dataset.table} LIMIT 10;`;
    $("sql").value = sql;
    runQuery(sql);
  })
);

// ---- Aşama 4: Sorgu geçmişi ve CSV ----
async function loadHistory() {
  const res = await fetch("/api/history");
  const items = await res.json();
  const ul = $("history");
  if (!items.length) {
    ul.innerHTML = '<li class="muted">Geçmiş boş.</li>';
    return;
  }
  ul.innerHTML = "";
  items.forEach((it) => {
    const li = document.createElement("li");
    li.className = it.basarili ? "ok" : "fail";
    const src = it.kaynak === "asistan" ? " · 🤖 asistan" : "";
    li.innerHTML = `<code></code><span class="muted">${escapeHtml(it.tarih)}${src}</span>`;
    li.querySelector("code").textContent = it.sql;
    li.title = "Editöre yüklemek için tıklayın";
    li.addEventListener("click", () => { $("sql").value = it.sql; $("sql").focus(); });
    ul.appendChild(li);
  });
}

$("history-clear").addEventListener("click", async () => {
  if (!confirm("Tüm sorgu geçmişi silinsin mi?")) return;
  await fetch("/api/history", { method: "DELETE" });
  loadHistory();
});

$("export-form").addEventListener("submit", (e) => {
  const sql = $("sql").value.trim();
  if (!sql) { e.preventDefault(); alert("Önce bir sorgu yazın."); return; }
  $("export-sql").value = sql;
});

document.addEventListener("query-done", loadHistory);
loadHistory();

// ---- Aşama 5: Yapay zeka asistanı ----
let lastError = null;

function assistantMessage(html, cls = "") {
  $("assistant-out").className = "assistant-out " + cls;
  $("assistant-out").innerHTML = html;
}

async function postJson(url, body) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

async function askAssistant() {
  const question = $("question").value.trim();
  if (!question) return;
  assistantMessage("⏳ Asistan düşünüyor...");
  const data = await postJson("/api/assistant/sql", { question });
  if (!data.ok) { assistantMessage(escapeHtml(data.error), "error"); return; }
  assistantMessage(
    `<div class="muted">Oluşturulan sorgu (mod: ${escapeHtml(data.mode)}):</div>
     <pre>${escapeHtml(data.sql)}</pre>`
  );
  $("sql").value = data.sql;
  window._querySource = "asistan";
  await runQuery();
  window._querySource = "editor";
}

$("ask-btn").addEventListener("click", askAssistant);
$("question").addEventListener("keydown", (e) => { if (e.key === "Enter") askAssistant(); });
document.querySelectorAll(".chip").forEach((chip) =>
  chip.addEventListener("click", () => { $("question").value = chip.textContent; askAssistant(); })
);

$("explain-btn").addEventListener("click", async () => {
  const sql = $("sql").value.trim();
  if (!sql) return;
  assistantMessage("⏳ Sorgu açıklanıyor...");
  const data = await postJson("/api/assistant/explain", { sql });
  if (!data.ok) { assistantMessage(escapeHtml(data.error), "error"); return; }
  assistantMessage(
    `<div class="muted">Açıklama (mod: ${escapeHtml(data.mode)}):</div>
     <div class="explain">${escapeHtml(data.text).replace(/\n/g, "<br>")}</div>`
  );
});

$("fix-btn").addEventListener("click", async () => {
  assistantMessage("⏳ Hata inceleniyor...");
  const data = await postJson("/api/assistant/fix", { sql: $("sql").value, error: lastError });
  if (!data.ok) { assistantMessage(escapeHtml(data.error), "error"); return; }
  assistantMessage(`<div class="muted">Önerilen düzeltme:</div><pre>${escapeHtml(data.sql)}</pre>`);
  $("sql").value = data.sql;
  runQuery();
});

document.addEventListener("query-done", (e) => {
  const data = e.detail || {};
  lastError = data.ok ? null : data.error;
  $("fix-btn").hidden = !lastError;
});

// ---- Aşama 6: Salt-okunur mod uyarısı ----
$("read-only").addEventListener("change", (e) => {
  if (!e.target.checked &&
      !confirm("Salt-okunur mod kapatılırsa sorgular veritabanını değiştirebilir. Devam edilsin mi?")) {
    e.target.checked = true;
  }
});
