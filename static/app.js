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
      body: JSON.stringify({ sql }),
    });
    const data = await res.json();
    showResult(data);
    document.dispatchEvent(new CustomEvent("query-done"));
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
