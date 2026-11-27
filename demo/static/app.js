/* Demo Search-o1 và HedgeGate · giao diện (JavaScript thuần, không thư viện ngoài) */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const h = (tag, attrs = {}, html = "") => { const e = document.createElement(tag); Object.entries(attrs).forEach(([k, v]) => (k === "class" ? (e.className = v) : e.setAttribute(k, v))); e.innerHTML = html; return e; };
const getJSON = (u, opt) => fetch(u, opt).then((r) => r.json());
/* Làm tròn "chẵn gần nhất" như Python (báo cáo sinh số bằng Python): 6.25 -> 6.2 */
function roundHalfEven(v, d) {
  const m = Math.pow(10, d), x = v * m, f = Math.floor(x), diff = x - f, eps = 1e-9;
  const r = diff > 0.5 + eps ? f + 1 : diff < 0.5 - eps ? f : (f % 2 === 0 ? f : f + 1);
  return (r / m).toFixed(d);
}
const fmt = (x, d = 1) => (x === null || x === undefined ? "–" : roundHalfEven(Number(x), d));
const DOMAIN_VI = { Physics: "Vật lý", Chemistry: "Hóa học", Biology: "Sinh học" };
const BOQ = "&lt;|begin_search_query|&gt;", EOQ = "&lt;|end_search_query|&gt;", BOR = "&lt;|begin_search_result|&gt;", EOR = "&lt;|end_search_result|&gt;";

/* ------------------------------------------------------------------ điều hướng */
const TABS = ["t1", "t2", "t3", "t4", "t5"];
const loaded = {};
function showTab(id) {
  $$("#nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === id));
  $$("section.tab").forEach((s) => s.classList.toggle("active", s.id === id));
  history.replaceState(null, "", "#" + id);
  if (!loaded[id]) { loaded[id] = true; ({ t1: initT1, t2: initT2, t3: initT3, t4: initT4, t5: initT5 })[id](); }
}
$$("#nav button").forEach((b) => b.addEventListener("click", () => showTab(b.dataset.tab)));
document.addEventListener("keydown", (e) => {
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
  if (/^[1-5]$/.test(e.key)) showTab(TABS[+e.key - 1]);
  if ($("#t1").classList.contains("active")) {
    if (e.code === "Space") { e.preventDefault(); togglePlay(); }
    if (e.key === "ArrowRight") nextStep();
    if (e.key === "r" || e.key === "R") resetTrace();
  }
});

/* ------------------------------------------------------------------ vẽ một bước của vết suy luận */
function boxedHTML(text) {
  return esc(text).replace(/\\boxed\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}/g, '<span class="boxed">$1</span>');
}
function stepEl(seg, opts = {}) {
  const t = seg.type;
  if (t === "think_end") return h("div", { class: "divider" }, "<span>&lt;/think&gt; · mô hình đóng khối suy nghĩ</span>");
  if (t === "think") return h("div", { class: "step think" }, `<div class="lbl">Suy nghĩ (trong khối &lt;think&gt;)</div><div class="body"></div>`);
  if (t === "text") return h("div", { class: "step text" }, `<div class="lbl">Mô hình viết tiếp sau &lt;/think&gt;</div><div class="body"></div>`);
  if (t === "hint") return h("div", { class: "step hint" }, `<div class="lbl">⚑ HedgeGate chèn câu gợi ý</div><div class="body">${esc(seg.text)}</div>`);
  if (t === "query") {
    const hg = seg.source === "hedgegate";
    const e = h("div", { class: "step query" + (hg ? " hg" : "") },
      `<div class="lbl">🔍 ${hg ? "Truy vấn mô hình viết sau gợi ý của HedgeGate" : "Truy vấn do mô hình tự viết"}${seg.inside_think === false ? ' <span class="badge">viết sau &lt;/think&gt;</span>' : ""}</div>
       <div><span class="tok">${BOQ}</span> <span class="qtext">${esc(seg.text)}</span> <span class="tok">${EOQ}</span></div>
       ${opts.noLive ? "" : '<div class="row" style="margin-top:6px"><button class="btn small livebtn">Tìm thử ngay trên Wikipedia</button><span class="small muted">gọi thật MediaWiki API</span></div><div class="livehits"></div>'}`);
    const b = $(".livebtn", e);
    if (b) b.addEventListener("click", async () => {
      b.disabled = true; b.textContent = "Đang tìm…";
      const r = await getJSON("/api/search?n=3&q=" + encodeURIComponent(seg.text)).catch((err) => ({ error: String(err) }));
      b.textContent = "Tìm lại"; b.disabled = false;
      $(".livehits", e).innerHTML = r.error ? `<span class="no">${esc(r.error)}</span>` :
        (r.results || []).map((x) => `<div class="hit"><a href="${esc(x.url)}" target="_blank">${esc(x.name)}</a> · <span class="muted">${esc(x.snippet)}</span></div>`).join("") || "<i>Không có kết quả</i>";
    });
    return e;
  }
  if (t === "result") return h("div", { class: "step result" },
    `<div class="lbl">📄 Tri thức đã tinh lọc (Reason-in-Documents) được chèn lại vào chuỗi</div>
     <div class="body"><span class="tok res">${BOR}</span>\n${esc(seg.text)}\n<span class="tok res">${EOR}</span></div>`);
  if (t === "answer") return h("div", { class: "step answer" }, `<div class="lbl">✔ Đáp án cuối</div><div class="body">${boxedHTML(seg.text)}</div>`);
  return h("div", { class: "step" }, esc(seg.text));
}
function fillBody(el, seg) { const b = $(".body", el); if (b && (seg.type === "think" || seg.type === "text")) b.textContent = seg.text; }

/* ------------------------------------------------------------------ TAB 1: phát lại */
let TRACES = [], cur = null, idx = 0, playing = false, timer = null;
async function initT1() {
  TRACES = await getJSON("/api/traces");
  const list = $("#traceList");
  TRACES.forEach((t, i) => {
    const okBadge = t.correct ? '<span class="badge green">đúng</span>' : '<span class="badge red">sai</span>';
    const it = h("div", { class: "item" }, `<div class="row"><span class="badge teal">${esc(t.dataset_name)}</span><span class="small muted">${t.part === "dev" ? "dev" : "kiểm tra"} #${esc(t.id)}</span>${okBadge}</div><div class="q">${esc(t.question)}</div>`);
    it.addEventListener("click", () => selectTrace(i));
    list.appendChild(it);
  });
  $("#btnPlay").addEventListener("click", togglePlay);
  $("#btnNext").addEventListener("click", nextStep);
  $("#btnAll").addEventListener("click", showAll);
  $("#btnReset").addEventListener("click", resetTrace);
  const pq = new URLSearchParams(location.search);
  selectTrace(Math.min(TRACES.length - 1, Math.max(0, +(pq.get("trace") || 0))));
  if (pq.get("all") === "1") showAll();      // ?all=1: hiện ngay toàn bộ các bước (xem nhanh khi chuẩn bị quay)
}
function selectTrace(i) {
  stop(); cur = TRACES[i]; idx = 0;
  $$("#traceList .item").forEach((e, j) => e.classList.toggle("active", j === i));
  const gold = (cur.gold || []).join(" / ");
  $("#qcard").innerHTML = `<div class="row"><span class="badge teal">${esc(cur.dataset_name)}</span><span class="badge">${cur.part === "dev" ? "tập dev" : "tập kiểm tra"} · câu ${esc(cur.id)}</span><span class="badge indigo">${esc(cur.note)}</span></div>
    <div class="question">${esc(cur.question)}</div><div class="small muted">Đáp án đúng: <b class="ok">${esc(gold)}</b></div>`;
  $("#steps").innerHTML = ""; $("#verdict").innerHTML = ""; updateProg();
}
function updateProg() { if (cur) $("#prog").textContent = `Bước ${idx}/${cur.segments.length}`; }
function stop() { playing = false; finishTyping(); clearTimeout(timer); $("#btnPlay").textContent = "▶ Phát"; }
function togglePlay() { if (playing) stop(); else { playing = true; $("#btnPlay").textContent = "⏸ Tạm dừng"; loop(); } }
function resetTrace() { const i = TRACES.indexOf(cur); selectTrace(i < 0 ? 0 : i); }
function speed() { return +$("#speed").value; }
function loop() { if (!playing) return; if (idx >= cur.segments.length) { stop(); return; } nextStep(true); }
let typing = null;     // bước đang hiện chữ dần: {el, text}
function finishTyping() { if (typing) { clearTimeout(timer); typing.el.textContent = typing.text; typing = null; } }
function nextStep(auto = false) {
  if (!auto) finishTyping();
  if (!cur || idx >= cur.segments.length) return;
  const seg = cur.segments[idx++]; updateProg();
  const box = $("#steps");
  const go = () => {
    const el = stepEl(seg); box.appendChild(el); el.scrollIntoView({ behavior: "smooth", block: "nearest" });
    const done = () => { if (idx >= cur.segments.length) renderVerdict(cur, $("#verdict")); if (auto && playing) timer = setTimeout(loop, 650 / speed()); };
    if (seg.type === "think" || seg.type === "text") typeText($(".body", el), seg.text, done); else done();
  };
  if (seg.type === "result") {          // hiệu ứng: tìm kiếm -> tải trang -> tinh lọc
    const s = h("div", { class: "step searching" }, "⏳ Gửi truy vấn tới công cụ tìm kiếm → tải 10 trang → Reason-in-Documents đọc và tinh lọc…");
    box.appendChild(s); s.scrollIntoView({ behavior: "smooth", block: "nearest" });
    timer = setTimeout(() => { s.remove(); go(); }, 1100 / speed());
  } else go();
}
function typeText(el, text, done) {
  const total = Math.min(2600, 500 + text.length * 2) / speed(), stepMs = 30, n = Math.max(1, Math.ceil(total / stepMs));
  let k = 0;
  typing = { el, text };
  const tick = () => {
    if (!typing || typing.el !== el) return;            // đã bị hiện trọn hoặc đổi câu
    k++; el.textContent = text.slice(0, Math.ceil((text.length * k) / n)); el.scrollTop = el.scrollHeight;
    if (k < n) timer = setTimeout(tick, stepMs); else { el.textContent = text; typing = null; done(); }
  };
  tick();
}
function showAll() {
  stop(); const box = $("#steps"); box.innerHTML = "";
  cur.segments.forEach((seg) => { const el = stepEl(seg); fillBody(el, seg); box.appendChild(el); });
  idx = cur.segments.length; updateProg(); renderVerdict(cur, $("#verdict"));
}
function renderVerdict(t, target) {
  const so = t.correct ? '<span class="ok">✓ đúng</span>' : '<span class="no">✗ sai</span>';
  const dr = t.direct_correct === null || t.direct_correct === undefined ? '<span class="muted">không chạy trên câu này</span>' : t.direct_correct ? '<span class="ok">✓ đúng</span>' : '<span class="no">✗ sai</span>';
  const s = t.stats || {};
  target.innerHTML = `<div class="verdict">
    <div class="v"><div class="t">Đáp án đúng</div><div class="a">${esc((t.gold || []).join(" / "))}</div></div>
    <div class="v"><div class="t">Search-o1</div><div class="a">${esc(t.pred ?? "–")} ${so}</div></div>
    <div class="v"><div class="t">Suy luận trực tiếp (không tìm kiếm)</div><div class="a">${esc(t.direct_pred ?? "–")} ${dr}</div></div></div>
    <div class="stats"><span>Token chuỗi chính <b>${s.gen_tokens ?? "–"}</b></span><span>Số lần tìm <b>${s.searches ?? "–"}</b></span>
    <span>Lời gọi mô hình <b>${s.llm_calls ?? "–"}</b></span><span>Token Reason-in-Documents sinh <b>${s.refine_tokens ?? "–"}</b></span>
    <span>Thời gian xử lý câu trên Kaggle <b>${s.time_sec ?? "–"} giây</b> (chạy song song cùng các câu khác)</span></div>
    <p class="small muted" style="margin-top:6px">Chấm bằng khớp chính xác (EM) của mã gốc: đáp án phải trùng một đáp án đúng sau khi bỏ chữ hoa, dấu câu và mạo từ.</p>`;
}

/* ------------------------------------------------------------------ TAB 2: tín hiệu do dự */
async function initT2() {
  const presets = await getJSON("/api/signal/presets");
  presets.forEach((p, i) => { const b = h("button", { class: "btn" }, (i + 1) + ". " + esc(p.name)); b.addEventListener("click", () => { $("#sigText").value = p.text; runSignal(); }); $("#presets").appendChild(b); });
  $("#sigText").value = presets[1].text;
  [["tau", "tauV"], ["win", "winV"], ["cool", "coolV"]].forEach(([a, b]) => $("#" + a).addEventListener("input", () => { $("#" + b).textContent = $("#" + a).value; runSignalDebounced(); }));
  $("#btnSig").addEventListener("click", runSignal);
  $("#sigText").addEventListener("input", runSignalDebounced);
  runSignal();
}
let sigT = null;
function runSignalDebounced() { clearTimeout(sigT); sigT = setTimeout(runSignal, 350); }
function markText(text, spans) {
  let out = "", last = 0;
  spans.forEach((s) => { out += esc(text.slice(last, s.start)) + `<span class="mk ${s.cls}">${esc(text.slice(s.start, s.end))}</span>`; last = s.end; });
  return out + esc(text.slice(last));
}
async function runSignal() {
  const body = { text: $("#sigText").value, tau: +$("#tau").value, window: +$("#win").value, cooldown: +$("#cool").value };
  const r = await getJSON("/api/signal", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (r.error) { $("#sigOut").innerHTML = `<div class="notice">${esc(r.error)}</div>`; return; }
  const maxH = Math.max(150, r.tau * 2, ...r.paragraphs.map((p) => p.h_epi));
  const cards = r.paragraphs.map((p) => {
    const w = Math.min(100, (100 * p.h_epi) / maxH), tw = (100 * r.tau) / maxH;
    const dec = p.fire ? `<span class="badge orange">KÍCH HOẠT</span> Dừng ở cuối đoạn này và chèn gợi ý tìm kiếm.`
      : `<span class="badge">không kích hoạt</span> <span class="muted">${esc(p.reasons.join("; "))}</span>`;
    return `<div class="card pcard"><div class="row small muted"><b>Đoạn ${p.i + 1}</b> · ${p.words} từ · cửa sổ ${p.window_words} từ ·
        kiểm tra ${fmt(p.h_verify)} · phản tư ${fmt(p.h_reflect)} · HVR ${fmt(p.hvr, 2)}</div>
      <div class="ptext">${markText(p.text, p.spans)}</div>
      <div class="meter"><span>h_epi</span><div class="bar"><div class="fill ${p.h_epi >= r.tau ? "hot" : ""}" style="width:${w}%"></div><div class="tau" style="left:${tw}%" title="τ"></div></div><b>${fmt(p.h_epi)} / τ ${fmt(r.tau, 2)}</b></div>
      <div class="decision">${dec}</div>
      ${p.fire ? `<div class="inserted"><b>Văn bản được chèn:</b> ${esc(r.hint)} <span class="tok">${BOQ}</span> <i class="muted">→ mô hình tự viết truy vấn, rồi vòng lặp Search-o1 tiếp tục</i></div>` : ""}</div>`;
  }).join("");
  $("#sigOut").innerHTML = `<div class="row" style="margin-bottom:10px"><b>Kết quả:</b> <span class="badge ${r.n_trig ? "orange" : ""}">${r.n_trig} lần kích hoạt</span>
     <span class="small muted">Mô phỏng: sau mỗi lần kích hoạt coi như vừa tìm kiếm xong; số token ước lượng bằng 1.3 × số từ.</span></div>` + cards;
}

/* ------------------------------------------------------------------ TAB 3: HedgeGate trên GPQA (chỉ số liệu) */
let TL = null;
async function initT3() {
  TL = await getJSON("/api/timeline");
  const rows = TL.rows, n = rows.length;
  const nAny = rows.filter((r) => r.n_trig > 0).length, nTrig = rows.reduce((a, r) => a + r.n_trig, 0);
  const acc = (tag) => (100 * rows.filter((r) => r.correct[tag] === 1).length) / rows.filter((r) => tag in r.correct).length;
  $("#kpis").innerHTML = [[n, "câu GPQA (tập kiểm tra)"], [nAny, "câu có ít nhất một lần kích hoạt"], [(nTrig / n).toFixed(2), "lần kích hoạt trung bình mỗi câu"],
    [`${fmt(acc("hedge"), 0)}% / ${fmt(acc("searcho1"), 0)}%`, "độ chính xác HedgeGate / Search-o1"]].map(([v, l]) => `<div class="kpi"><div class="n">${v}</div><div class="l">${l}</div></div>`).join("");
  rows.forEach((r, i) => {
    const ok = r.correct.hedge === 1;
    const b = h("button", {}, `#${esc(r.id)} · ${r.n_trig}⚑<span class="dot" style="background:${ok ? "#1f9d55" : "#d64545"}"></span>`);
    b.addEventListener("click", () => selectQ(i)); $("#qchips").appendChild(b);
  });
  selectQ(0);
}
function selectQ(i) {
  const r = TL.rows[i];
  $$("#qchips button").forEach((b, j) => b.classList.toggle("active", j === i));
  $("#tlChart").innerHTML = timelineSVG(r, TL.tau);
  $("#tlTitle").textContent = `GPQA câu ${r.id}` + (r.domain ? ` · ${DOMAIN_VI[r.domain] || r.domain}` : "");
  const arms = [["direct", "Suy luận trực tiếp"], ["stdrag", "RAG tiêu chuẩn"], ["searcho1", "Search-o1"], ["hedge", "HedgeGate"], ["random", "Kích hoạt ngẫu nhiên"]];
  $("#tlArms").innerHTML = arms.filter(([k]) => k in r.correct).map(([k, name]) => `<div class="arm"><span>${name}</span>${r.correct[k] ? '<b class="ok">✓ đúng</b>' : '<b class="no">✗ sai</b>'}</div>`).join("");
  $("#tlNote").innerHTML = `${r.paragraphs.length} đoạn · HedgeGate kích hoạt <b>${r.n_trig}</b> lần · mô hình tự tìm <b>${r.searches_model}</b> lần.<br>Ngưỡng τ = ${fmt(TL.tau, 2)}, cửa sổ ${TL.window} đoạn, thời gian chờ ${TL.cooldown} token, tối đa ${TL.max_triggers} lần.`;
}
function timelineSVG(r, tau) {
  const P = r.paragraphs, W = 900, H = 300, L = 46, R = 14, T = 22, B = 34;
  const n = Math.max(P.length, 1), maxY = Math.max(tau * 1.6, ...P.map((p) => p.h)) * 1.08;
  const x = (i) => L + ((W - L - R) * (i + 0.5)) / n, y = (v) => T + (H - T - B) * (1 - v / maxY), bw = Math.max(1.5, ((W - L - R) / n) * 0.72);
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Điểm do dự theo đoạn">`;
  const firstAns = P.findIndex((p) => p.answered);
  if (firstAns >= 0) s += `<rect x="${x(firstAns) - bw}" y="${T}" width="${W - R - x(firstAns) + bw}" height="${H - T - B}" fill="#eef0f5"/>`;
  [0, 0.25, 0.5, 0.75, 1].forEach((f) => { const v = maxY * f; s += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#eceef4"/><text x="${L - 6}" y="${y(v) + 4}" font-size="11" text-anchor="end" fill="#6b7280">${v.toFixed(0)}</text>`; });
  P.forEach((p, i) => { s += `<rect x="${x(i) - bw / 2}" y="${y(p.h)}" width="${bw}" height="${Math.max(0, y(0) - y(p.h))}" fill="${p.h >= tau ? "#e08a12" : "#b8bfce"}"/>`; });
  s += `<line x1="${L}" x2="${W - R}" y1="${y(tau)}" y2="${y(tau)}" stroke="#1e2240" stroke-dasharray="6 4" stroke-width="1.4"/><text x="${W - R}" y="${y(tau) - 6}" font-size="12" text-anchor="end" fill="#1e2240">τ = ${tau.toFixed(2)}</text>`;
  P.forEach((p, i) => {
    if (p.fired) s += `<line x1="${x(i)}" x2="${x(i)}" y1="${T}" y2="${y(0)}" stroke="#d64545" stroke-dasharray="3 3"/><path d="M${x(i) - 7},${T - 2} L${x(i) + 7},${T - 2} L${x(i)},${T + 10} Z" fill="#d64545"/>`;
    if (p.self) s += `<circle cx="${x(i)}" cy="${y(p.h) - 8}" r="5" fill="#4f5bd5"/>`;
  });
  s += `<line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="#9aa1b5"/><text x="${(L + W - R) / 2}" y="${H - 8}" font-size="12" text-anchor="middle" fill="#6b7280">Thứ tự đoạn trong chuỗi suy luận (1 → ${P.length})</text>`;
  s += `<text x="12" y="${(T + H - B) / 2}" font-size="12" fill="#6b7280" transform="rotate(-90 12 ${(T + H - B) / 2})" text-anchor="middle">h_epi (trên 1000 từ)</text></svg>`;
  return s;
}

/* ------------------------------------------------------------------ TAB 4: chạy trực tiếp */
function initT4() {
  $("#btnSearch").addEventListener("click", doSearch);
  $("#sq").addEventListener("keydown", (e) => { if (e.key === "Enter") doSearch(); });
  $("#btnRun").addEventListener("click", doRun);
  $$("input[name=be]").forEach((r) => r.addEventListener("change", () => { $("#mockNote").style.display = r.value === "mock" && r.checked ? "" : "none"; }));
}
async function doSearch() {
  const q = $("#sq").value.trim(); if (!q) return;
  $("#hits").innerHTML = '<span class="muted">Đang gọi MediaWiki API…</span>';
  const t0 = performance.now();
  const r = await getJSON(`/api/search?n=5&ctx=${$("#sqCtx").checked ? 1 : 0}&q=` + encodeURIComponent(q)).catch((e) => ({ error: String(e) }));
  if (r.error) { $("#hits").innerHTML = `<div class="notice">${esc(r.error)}</div>`; return; }
  const ms = performance.now() - t0;
  let html = `<div class="small muted">${r.results.length} kết quả trong ${(ms / 1000).toFixed(1)} giây</div>` +
    r.results.map((x, i) => `<div class="hit"><b>${i + 1}.</b> <a href="${esc(x.url)}" target="_blank">${esc(x.name)}</a><div class="u">${esc(x.url)}</div><div class="small">${esc(x.snippet)}</div></div>`).join("");
  if (r.context) html += `<details open style="margin-top:8px"><summary>Đoạn ngữ cảnh quanh đoạn trích (${esc(r.context.url)})</summary><pre class="json" style="white-space:pre-wrap">${esc(r.context.text || r.context.error)}</pre></details>`;
  html += `<details style="margin-top:6px"><summary>Phản hồi gốc theo định dạng Bing (JSON)</summary><pre class="json">${esc(JSON.stringify(r.bing_shape, null, 1))}</pre></details>`;
  $("#hits").innerHTML = html;
}
function doRun() {
  const meth = $("input[name=meth]:checked").value, be = $("input[name=be]:checked").value;
  const qs = new URLSearchParams({ method: meth, backend: be, n: $("#runN").value, api_base: $("#apiBase").value, question: $("#cq").value, gold: $("#cg").value });
  const con = $("#console"); con.innerHTML = ""; $("#liveTraces").innerHTML = "";
  $("#btnRun").disabled = true; $("#runState").textContent = "Đang chạy…";
  const t0 = performance.now();
  const es = new EventSource("/api/run?" + qs.toString());
  const add = (txt, cls = "") => { const d = h("div", { class: cls }); d.textContent = txt; con.appendChild(d); con.scrollTop = con.scrollHeight; };
  es.addEventListener("log", (e) => { const line = JSON.parse(e.data); if (/Fetching URLs:\s+\d+%/.test(line) && con.lastChild && /Fetching URLs/.test(con.lastChild.textContent)) con.lastChild.textContent = line; else add(line); });
  es.addEventListener("fail", (e) => { add("LỖI: " + JSON.parse(e.data), "err"); es.close(); $("#btnRun").disabled = false; $("#runState").textContent = "Lỗi"; });
  es.addEventListener("done", (e) => {
    const d = JSON.parse(e.data); es.close();
    add(`Xong sau ${((performance.now() - t0) / 1000).toFixed(1)} giây. Kết quả lưu ở demo/${d.run_dir}`, "ok");
    $("#btnRun").disabled = false; $("#runState").textContent = "Xong";
    const box = $("#liveTraces");
    d.traces.forEach((t) => {
      const c = h("div", { class: "card", style: "margin-bottom:14px" }, `<div class="row"><span class="badge ${be === "mock" ? "" : "teal"}">${be === "mock" ? "mô hình giả lập" : "vLLM"}</span><span class="badge ${meth === "hedgegate" ? "orange" : "indigo"}">${meth === "hedgegate" ? "HedgeGate" : "Search-o1"}</span>
        <b>${esc(t.question)}</b></div><div class="stats"><span>Số lần tìm <b>${t.stats.searches}</b></span><span>HedgeGate kích hoạt <b>${t.stats.n_trig ?? 0}</b></span><span>Lời gọi mô hình <b>${t.stats.llm_calls}</b></span><span>Đáp án <b>${esc(t.pred ?? "–")}</b></span><span>Thời gian <b>${t.stats.time_sec} giây</b></span></div><div class="steps" style="margin-top:10px"></div>`);
      t.segments.forEach((seg) => { const el = stepEl(seg, { noLive: true }); fillBody(el, seg); $(".steps", c).appendChild(el); });
      box.appendChild(c);
    });
  });
  es.onerror = () => { if ($("#btnRun").disabled) { add("Mất kết nối với máy chủ demo.", "err"); es.close(); $("#btnRun").disabled = false; } };
}

/* ------------------------------------------------------------------ TAB 5: kết quả */
function barChart({ cats, series, yMax = 100, height = 300, width = 900, unit = "" }) {
  const L = 40, R = 10, T = 16, B = 44, W = width, H = height, gw = (W - L - R) / cats.length, bw = Math.min(34, (gw * 0.78) / series.length);
  const y = (v) => T + (H - T - B) * (1 - v / yMax);
  let s = `<svg viewBox="0 0 ${W} ${H}" width="100%">`;
  [0, 0.25, 0.5, 0.75, 1].forEach((f) => { const v = yMax * f; s += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#eceef4"/><text x="${L - 6}" y="${y(v) + 4}" font-size="11" text-anchor="end" fill="#6b7280">${v.toFixed(0)}</text>`; });
  cats.forEach((c, i) => {
    const x0 = L + gw * i + (gw - bw * series.length) / 2;
    series.forEach((se, j) => { const v = se.values[i]; if (v === null || v === undefined) return;
      s += `<rect x="${x0 + j * bw + 1}" y="${y(v)}" width="${bw - 2}" height="${y(0) - y(v)}" rx="2" fill="${se.color}"/><text x="${x0 + j * bw + bw / 2}" y="${y(v) - 4}" font-size="10.5" text-anchor="middle" fill="#3a4166">${v.toFixed(1)}${unit}</text>`; });
    s += `<text x="${L + gw * i + gw / 2}" y="${H - 18}" font-size="12.5" text-anchor="middle" fill="#1e2240" font-weight="600">${esc(c)}</text>`;
  });
  s += `<line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="#9aa1b5"/></svg>`;
  s += `<div class="chartleg">${series.map((se) => `<span><i style="background:${se.color}"></i>${esc(se.name)}</span>`).join("")}</div>`;
  return s;
}
async function initT5() {
  const R = await getJSON("/api/results");
  const cats = R.e1.map((r) => `${r.dataset} (${r.n})`);
  $("#e1Chart").innerHTML = barChart({ cats, series: [
    { name: "Bài báo · suy luận trực tiếp (QwQ-32B)", color: "#dfe2ea", values: R.e1.map((r) => r.paper_direct) },
    { name: "Bài báo · Search-o1", color: "#a8dcd4", values: R.e1.map((r) => r.paper_searcho1) },
    { name: "Nhóm · suy luận trực tiếp (Qwen3-14B)", color: "#8a94a6", values: R.e1.map((r) => r.direct) },
    { name: "Nhóm · Search-o1", color: "#0e9f8e", values: R.e1.map((r) => r.searcho1) },
    { name: "Nhóm · RAG tiêu chuẩn (chỉ GPQA)", color: "#e08a12", values: R.e1.map((r) => r.stdrag) } ] });
  const ci = (v) => (v ? `<b>${v[0].toFixed(2)}</b> <span class="muted small">[${v[1].toFixed(2)}; ${v[2].toFixed(2)}]</span>` : "–");
  $("#e2").innerHTML = `<table class="tbl"><tr><th>Đặc trưng</th><th>H1 GPQA<br><span class="small">dự đoán câu sai</span></th><th>H1 hỏi đáp</th><th>H3 GPQA<br><span class="small">báo trước lần tự tìm</span></th><th>H3 hỏi đáp</th></tr>` +
    R.e2.map((r) => `<tr><td>${esc(r.feature)}</td><td>${ci(r.H1_gpqa)}</td><td>${ci(r.H1_qa)}</td><td>${ci(r.H3_gpqa)}</td><td>${ci(r.H3_qa)}</td></tr>`).join("") +
    `</table><p class="small muted">AUROC 0.5 là đoán ngẫu nhiên. Tín hiệu rõ trên GPQA (H3 = 0.80) nhưng gần như không có trên hỏi đáp (0.54).</p>`;
  const e3 = R.e3, pct = (v) => (v >= 0 ? "+" : "") + fmt(100 * v, 1);
  $("#e3").innerHTML = `<div class="row"><div><div class="big">${pct(e3.interaction[0])}</div><div class="small muted">điểm phần trăm (Δ tương tác)</div></div>
    <div class="small" style="margin-left:18px">KTC 95%: [${pct(e3.interaction[1][0])}; ${pct(e3.interaction[1][1])}]<br>p (hoán vị đổi dấu) = ${e3.perm_p.toFixed(3)}<br>${e3.n} câu GPQA dev</div></div>
    <table class="tbl" style="margin-top:10px"><tr><th>Ranh giới</th><th>Lợi ích của việc ép tìm (force − cont)</th></tr>
    <tr><td>Do dự cao nhất</td><td>${pct(e3.gain_high[0])} [${pct(e3.gain_high[1][0])}; ${pct(e3.gain_high[1][1])}]</td></tr>
    <tr><td>Do dự thấp (dưới trung vị)</td><td>${pct(e3.gain_low[0])} [${pct(e3.gain_low[1][0])}; ${pct(e3.gain_low[1][1])}]</td></tr></table>
    <p class="small muted">Cùng chiều giả thuyết (ép tìm ở chỗ do dự cao có lợi hơn), nhưng khoảng tin cậy chứa 0: chưa có ý nghĩa thống kê.</p>`;
  const A = R.e4.arms;
  $("#e4Chart").innerHTML = barChart({ cats: A.map((a) => a.name), series: [{ name: "Độ chính xác (%)", color: "#0e9f8e", values: A.map((a) => 100 * a.acc) }], height: 260, width: 560 });
  const nameOf = { searcho1: "Search-o1", random: "ngẫu nhiên", hedge: "HedgeGate" };
  $("#e4Tbl").innerHTML = `<table class="tbl"><tr><th>Nhánh</th><th>Lần tìm/câu</th><th>Kích hoạt/câu</th><th>Token chuỗi chính</th><th>Thời gian trung vị (giây)</th></tr>` +
    A.map((a) => `<tr><td>${esc(a.name)}</td><td>${fmt(a.searches, 2)}</td><td>${fmt(a.trig, 2)}</td><td>${fmt(a.gen_tokens, 0)}</td><td>${fmt(a.time_sec, 0)}</td></tr>`).join("") + `</table>
    <table class="tbl" style="margin-top:12px"><tr><th>So sánh</th><th>Hiệu (điểm %)</th><th>KTC 95%</th><th>p McNemar (Holm)</th></tr>` +
    R.e4.tests.map((t) => `<tr><td>HedgeGate − ${nameOf[t.ref] || t.ref}</td><td>${pct(t.diff)}</td><td>[${pct(t.ci[0])}; ${pct(t.ci[1])}]</td><td>${fmt(t.p_holm, 3)}</td></tr>`).join("") +
    `</table><p class="small muted">HedgeGate đúng chiều giả thuyết nhưng chưa có ý nghĩa thống kê với 50 câu.</p>`;
}

/* ------------------------------------------------------------------ khởi động */
showTab(TABS.includes(location.hash.slice(1)) ? location.hash.slice(1) : "t1");
