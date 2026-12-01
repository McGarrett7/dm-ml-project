/* Demo tái hiện thí nghiệm Search-o1 · HedgeGate — giao diện (JavaScript thuần, không thư viện ngoài) */
"use strict";
const $ = (s, el = document) => el.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const el = (tag, cls = "", html = "") => { const e = document.createElement(tag); if (cls) e.className = cls; e.innerHTML = html; return e; };
const getJSON = (u, opt) => fetch(u, opt).then((r) => r.json());
// Đáp án trích từ \boxed{…} còn ký hiệu LaTeX (\ , \text{…}); chỉ làm gọn khi hiển thị, không đổi cách chấm
const pretty = (s) => (s === null || s === undefined ? "–" : String(s).replace(/\\text\{([^{}]*)\}/g, "$1").replace(/\\[ ,;]/g, " ").replace(/\s+/g, " ").trim());
const fmt = (x, d = 1) => (x === null || x === undefined || Number.isNaN(+x) ? "–" : (+x).toFixed(d));
// Bốc ngẫu nhiên đều trong [0, n): dùng bộ sinh số ngẫu nhiên của trình duyệt, không có seed cố định
const rnd = (n) => { try { const a = new Uint32Array(1); crypto.getRandomValues(a); return a[0] % n; } catch (e) { return Math.floor(Math.random() * n); } };
let TRACES = null;
const loadTraces = () => (TRACES = TRACES || getJSON("/api/traces"));
// ?draw=1: tự bấm "Bốc ngẫu nhiên" khi mở bước (xem trước khi quay hoặc kiểm tra)
const AUTODRAW = new URLSearchParams(location.search).has("draw");

let STEPS = [], cur = 0;

/* ------------------------------------------------------------------ khởi động và điều hướng */
async function boot() {
  const data = await getJSON("/api/steps");
  STEPS = data.steps;
  $("#appTitle").textContent = data.title;
  $("#appSub").textContent = data.subtitle;
  const nav = $("#nav");
  STEPS.forEach((s, i) => {
    const b = el("button", "", `<span class="n">${i}</span><span>${esc(s.nav)}</span>`);
    b.addEventListener("click", () => go(i));
    nav.appendChild(b);
  });
  getJSON("/api/info").then((r) => {
    const st = $("#status");
    st.textContent = r.code_available ? "Đã nối với mã nguồn" : "Không thấy mã nguồn";
    st.classList.toggle("bad", !r.code_available);
  });
  const fromHash = STEPS.findIndex((s) => "#" + s.id === location.hash);
  go(fromHash >= 0 ? fromHash : 0);
}

function go(i) {
  cur = Math.max(0, Math.min(STEPS.length - 1, i));
  [...$("#nav").children].forEach((b, j) => b.classList.toggle("active", j === cur));
  history.replaceState(null, "", location.search + "#" + STEPS[cur].id);
  autoUsed = false;
  renderStep(STEPS[cur]);
  $("#main").scrollTop = 0; window.scrollTo(0, 0);
}

document.addEventListener("keydown", (e) => {
  if (["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) return;
  if (e.key === "ArrowRight") go(cur + 1);
  if (e.key === "ArrowLeft") go(cur - 1);
});

function renderStep(s) {
  const page = $("#page");
  page.innerHTML = `<h1>${esc(s.title)}</h1><p class="lead">${esc(s.lead)}</p>${s.ref ? `<div class="ref">${esc(s.ref)}</div>` : '<div class="ref"></div>'}`;
  s.blocks.forEach((b) => page.appendChild(BLOCKS[b.type](b)));
  const pager = el("div", "pager");
  const prev = STEPS[cur - 1], next = STEPS[cur + 1];
  pager.appendChild(prev ? button(`← ${prev.nav}`, () => go(cur - 1)) : el("span"));
  pager.appendChild(next ? button(`${next.nav} →`, () => go(cur + 1), "btn primary") : el("span"));
  page.appendChild(pager);
}

function button(text, onClick, cls = "btn") {
  const b = el("button", cls); b.textContent = text; b.addEventListener("click", onClick); return b;
}
function card(title, cls = "") {
  const c = el("section", "block " + cls);
  if (title) c.appendChild(el("h2", "", esc(title)));
  return c;
}

/* ------------------------------------------------------------------ các loại khối nội dung */
const BLOCKS = {
  list(b) { const c = card(b.title, b.style || ""); c.appendChild(el("ul", "plain", b.items.map((x) => `<li>${esc(x)}</li>`).join(""))); return c; },
  steps(b) { const c = card(b.title); c.appendChild(el("ol", "steps", b.items.map((x) => `<li>${esc(x)}</li>`).join(""))); return c; },
  note(b) { const c = card(b.title, "note"); c.appendChild(el("p", "", esc(b.text))); return c; },
  params(b) {
    const c = card(b.title);
    c.appendChild(el("table", "params", b.rows.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join("")));
    return c;
  },
  table(b) {
    const c = card(b.title);
    c.appendChild(el("table", "", `<tr>${b.columns.map((x) => `<th>${esc(x)}</th>`).join("")}</tr>` +
      b.rows.map((r) => `<tr>${r.map((x, i) => `<td>${i === 0 ? `<b>${esc(x)}</b>` : esc(x)}</td>`).join("")}</tr>`).join("")));
    return c;
  },
  code(b) {
    const c = card(b.title);
    c.appendChild(el("pre", "code", esc(b.lines.join("\n"))));
    if (b.note) c.appendChild(el("p", "small muted", esc(b.note)));
    return c;
  },
  repro: reproBlock,
  trace: traceBlock,
  signal: signalBlock,
  timeline: timelineBlock,
  live: liveBlock,
};

/* ------------------------------------------------------------------ luồng log (Server-Sent Events) */
function stream(url, logBox, onDone, onEnd) {
  logBox.innerHTML = ""; logBox.hidden = false;
  const add = (t, cls = "") => { const d = el("div", cls); d.textContent = t; logBox.appendChild(d); logBox.scrollTop = logBox.scrollHeight; };
  const es = new EventSource(url);
  let finished = false;
  es.addEventListener("log", (e) => {
    const line = JSON.parse(e.data);
    const last = logBox.lastChild;
    if (/Fetching URLs:\s+\d+%/.test(line) && last && /Fetching URLs/.test(last.textContent)) last.textContent = line; else add(line);
  });
  es.addEventListener("fail", (e) => { finished = true; es.close(); add("LỖI: " + JSON.parse(e.data), "err"); onEnd(false); });
  es.addEventListener("done", (e) => { finished = true; es.close(); onDone(JSON.parse(e.data)); onEnd(true); });
  es.onerror = () => { if (!finished) { es.close(); add("Mất kết nối với máy chủ demo.", "err"); onEnd(false); } };
}

/* ------------------------------------------------------------------ khối tái hiện */
function reproBlock(b) {
  const c = el("section", "block repro");
  const head = el("div", "head", `<div><h2>${esc(b.title)}</h2><p class="desc">${esc(b.desc || "")}</p></div><div class="spacer"></div>`);
  const btn = button(b.button || "Tái hiện", () => run(), "btn primary");
  head.appendChild(btn); c.appendChild(head);
  const log = el("div", "log"); log.hidden = true; c.appendChild(log);
  const out = el("div"); c.appendChild(out);
  function run() {
    btn.disabled = true; btn.textContent = "Đang chạy…"; out.innerHTML = "";
    stream("/api/repro?exp=" + encodeURIComponent(b.exp), log, (res) => renderRepro(res, out),
      () => { btn.disabled = false; btn.textContent = b.button || "Tái hiện"; });
  }
  // ?auto=1: tự bấm nút tái hiện đầu tiên của bước (dùng khi chuẩn bị quay hoặc kiểm tra)
  if (AUTO && !autoUsed) { autoUsed = true; setTimeout(run, 300); }
  return c;
}
const AUTO = new URLSearchParams(location.search).has("auto");
let autoUsed = false;

function renderRepro(res, out) {
  const okAll = res.n_checked > 0 && res.n_ok === res.n_checked;
  out.appendChild(el("div", "summary " + (res.n_checked ? (okAll ? "ok" : "bad") : ""),
    res.n_checked ? `${okAll ? "✓" : "✗"} ${res.n_ok}/${res.n_checked} số vừa tính trùng với số trong báo cáo · ${res.seconds} giây`
      : `Xong sau ${res.seconds} giây`));
  res.sections.forEach((s) => {
    const sec = el("div", "sec", `<h3>${esc(s.title)}</h3>`);
    const single = s.columns.length === 1 && s.rows.some((r) => r.cells[0] && r.cells[0].r !== null);
    let html = `<table><tr><th></th>${s.columns.map((x) => `<th class="num">${esc(x)}</th>`).join("")}${single ? '<th class="num">Trong báo cáo</th>' : ""}</tr>`;
    s.rows.forEach((r) => {
      html += `<tr><td>${esc(r.label)}</td>`;
      r.cells.forEach((cel) => {
        if (!cel) { html += '<td class="num muted">–</td>'; return; }
        if (cel.r === null) { html += `<td class="num val">${esc(cel.v)}</td>`; return; }
        html += cel.ok ? `<td class="num val">${esc(cel.v)}<span class="chk">✓</span></td>`
          : `<td class="num val miss">${esc(cel.v)}${single ? "" : `<span class="rep">báo cáo: ${esc(cel.r)}</span>`}</td>`;
      });
      if (single) { const c0 = r.cells[0]; html += `<td class="num muted">${c0 && c0.r !== null ? esc(c0.r) : ""}</td>`; }
      html += "</tr>";
    });
    sec.innerHTML += html + "</table>";
    out.appendChild(sec);
  });
  const foot = el("div", "foot");
  foot.innerHTML = (res.notes || []).map((n) => `<div>${esc(n)}</div>`).join("") +
    (res.commands || []).map((x) => `<div>Lệnh tương đương trong mã nguồn: <code>${esc(x)}</code></div>`).join("");
  out.appendChild(foot);
}

/* ------------------------------------------------------------------ xem một chuỗi suy luận */
const TOK = { boq: "&lt;|begin_search_query|&gt;", eoq: "&lt;|end_search_query|&gt;", bor: "&lt;|begin_search_result|&gt;", eor: "&lt;|end_search_result|&gt;" };
function segEl(seg) {
  const t = seg.type;
  if (t === "think_end") return el("div", "seg end", "— mô hình đóng khối suy nghĩ &lt;/think&gt; —");
  if (t === "think" || t === "text") {
    const e = el("div", "seg " + t, `<div class="lbl">${t === "think" ? "Suy nghĩ" : "Viết tiếp sau &lt;/think&gt;"}</div>`);
    e.appendChild(document.createTextNode(seg.text)); return e;
  }
  if (t === "hint") return el("div", "seg hint", `<div class="lbl">HedgeGate chèn câu gợi ý</div>${esc(seg.text)}`);
  if (t === "query") return el("div", "seg query", `<div class="lbl">${seg.source === "hedgegate" ? "Truy vấn viết sau gợi ý của HedgeGate" : "Mô hình tự viết truy vấn"}</div><span class="tok">${TOK.boq}</span> <b>${esc(seg.text)}</b> <span class="tok">${TOK.eoq}</span>`);
  if (t === "result") return el("div", "seg result", `<div class="lbl">Tìm kiếm → tải 10 trang → Reason-in-Documents tinh lọc, chèn lại vào chuỗi</div><span class="tok">${TOK.bor}</span>\n${esc(seg.text)}\n<span class="tok">${TOK.eor}</span>`);
  if (t === "answer") return el("div", "seg answer", `<div class="lbl">Đáp án cuối</div>${esc(seg.text)}`);
  return el("div", "seg", esc(seg.text));
}

function traceBlock(b) {
  const c = card(b.title, "trace");
  const bar = el("div", "row");
  const bDraw = button("Bốc ngẫu nhiên", () => draw(), "btn primary");
  const sel = el("select");
  const bNext = button("Bước tiếp", () => next());
  const bAll = button("Hiện hết", () => { if (T) while (idx < T.segments.length) next(true); });
  const bReset = button("Làm lại", () => { if (T) show(T, drawn); });
  const prog = el("span", "small muted");
  bar.append(bDraw, sel, bNext, bAll, bReset, prog);
  c.appendChild(bar);
  const info = el("div", "draw"); info.hidden = true;
  const q = el("div", "q"); const gold = el("div", "small muted"); const box = el("div"); const verdict = el("div", "verdict");
  const ctx = el("p", "small muted"); ctx.style.margin = "14px 0 0";
  c.append(info, q, gold, box, verdict, ctx);
  let D = null, ALL = [], T = null, idx = 0, drawn = false;
  loadTraces().then((d) => {
    D = d; ALL = [...d.pool, ...d.examples];
    const groups = {};
    d.pool.forEach((t, i) => { (groups[t.dataset_name] = groups[t.dataset_name] || []).push(`<option value="${i}">${esc(t.dataset_name)} · câu ${t.pos}/${t.of} (mã ${esc(t.id)})</option>`); });
    sel.innerHTML = '<option value="" disabled selected>hoặc tự chọn một câu…</option>' +
      Object.entries(groups).map(([k, v]) => `<optgroup label="${esc(k)} · tập kiểm tra">${v.join("")}</optgroup>`).join("") +
      `<optgroup label="Ví dụ trong báo cáo">${d.examples.map((t, j) => `<option value="${d.pool.length + j}">${esc(t.dataset_name)} · tập dev, mã ${esc(t.id)}</option>`).join("")}</optgroup>`;
    const s = d.summary;
    ctx.textContent = `Bộ bốc thăm gồm ${s.n} câu kiểm tra của bốn bộ hỏi đáp, đúng các câu đã chấm ở E1. ` +
      `Trên cả ${s.n} câu, Search-o1 đúng ${s.searcho1} câu (${fmt((100 * s.searcho1) / s.n)}%), suy luận trực tiếp đúng ${s.direct} câu (${fmt((100 * s.direct) / s.n)}%).`;
    q.innerHTML = `<span class="muted" style="font-weight:400">Bấm "Bốc ngẫu nhiên" để máy chọn một câu bất kỳ trong ${s.n} câu kiểm tra.</span>`;
    upd();
    if (AUTODRAW) { draw(); while (idx < T.segments.length) next(true); }
  });
  sel.addEventListener("change", () => show(ALL[+sel.value], false));
  function draw() { if (!D) return; const i = rnd(D.pool.length); sel.value = String(i); show(D.pool[i], true); }
  function show(t, isDraw) {
    T = t; idx = 0; drawn = isDraw; box.innerHTML = ""; verdict.innerHTML = ""; info.hidden = false;
    info.innerHTML = t.part === "test"
      ? `${isDraw ? "<b>Bốc ngẫu nhiên:</b> " : ""}câu ${t.pos}/${t.of} của ${esc(t.dataset_name)}, tập kiểm tra (mã ${esc(t.id)})` +
        (isDraw ? `<span class="muted"> · máy chọn đều trong ${D.pool.length} câu, chưa ai xem trước kết quả</span>` : "")
      : `${esc(t.dataset_name)}, tập dev (mã ${esc(t.id)}) · ${esc(t.note || "")}`;
    q.textContent = t.question; gold.textContent = "Đáp án đúng: " + (t.gold || []).join(" / "); upd();
  }
  function upd() {
    prog.textContent = T ? `bước ${idx}/${T.segments.length}` : "";
    bNext.disabled = bAll.disabled = !T || idx >= T.segments.length; bReset.disabled = !T;
    bNext.className = T ? "btn primary" : "btn";
  }
  function next(quietScroll = false) {
    if (!T || idx >= T.segments.length) return;
    const e = segEl(T.segments[idx++]); box.appendChild(e);
    if (!quietScroll) e.scrollIntoView({ behavior: "smooth", block: "nearest" });
    upd();
    if (idx >= T.segments.length) {
      const s = T.stats || {};
      verdict.innerHTML = `Search-o1 trả lời <b>${esc(pretty(T.pred))}</b> → ${T.correct ? '<span class="yes">đúng</span>' : '<span class="no">sai</span>'}. ` +
        (T.direct_correct === null || T.direct_correct === undefined ? "" :
          `Suy luận trực tiếp trả lời <b>${esc(pretty(T.direct_pred))}</b> → ${T.direct_correct ? '<span class="yes">đúng</span>' : '<span class="no">sai</span>'}. `) +
        `<span class="small muted">${s.searches ?? "–"} lần tìm · ${s.gen_tokens ?? "–"} token chuỗi chính. Chấm bằng EM: đáp án phải trùng đáp án đúng sau khi chuẩn hóa.</span>`;
    }
  }
  return c;
}

/* ------------------------------------------------------------------ thử tín hiệu do dự */
function signalBlock(b) {
  const c = card(b.title);
  const bar = el("div", "row");
  const sel = el("select"); const tau = el("input"); tau.type = "number"; tau.step = "0.01"; tau.value = "36.36";
  bar.append(sel, el("span", "small muted", "τ ="), tau);
  const bRun = button("Phân tích", () => run(), "btn primary"); bar.appendChild(bRun);
  const ta = el("textarea"); ta.style.marginTop = "10px";
  const out = el("div");
  c.append(bar, ta, out);
  let P = [];
  getJSON("/api/signal/presets").then((d) => {
    P = d; sel.innerHTML = P.map((p, i) => `<option value="${i}">Đoạn mẫu ${i + 1}: ${esc(p.name)}</option>`).join("");
    sel.value = 1; ta.value = P[1].text; run();
  });
  sel.addEventListener("change", () => { ta.value = P[+sel.value].text; run(); });
  const mark = (text, spans) => {
    let s = "", last = 0;
    spans.forEach((m) => { s += esc(text.slice(last, m.start)) + `<span class="mk ${m.cls}">${esc(text.slice(m.start, m.end))}</span>`; last = m.end; });
    return s + esc(text.slice(last));
  };
  async function run() {
    const r = await getJSON("/api/signal", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: ta.value, tau: +tau.value, window: 2, cooldown: 600 }) });
    if (r.error) { out.innerHTML = `<p class="no">${esc(r.error)}</p>`; return; }
    const maxH = Math.max(r.tau * 2, ...r.paragraphs.map((p) => p.h_epi), 1);
    out.innerHTML = `<p class="small muted" style="margin:12px 0 0">Màu cam: do dự nhận thức · xanh: kiểm tra · xám: phản tư. Vạch đen trên thanh là ngưỡng τ.</p>` +
      r.paragraphs.map((p) => `<div class="para"><div class="txt">${mark(p.text, p.spans)}</div>
        <div class="row" style="margin-top:6px"><span class="small">Đoạn ${p.i + 1} · h_epi = <b>${fmt(p.h_epi)}</b></span>
        <div class="bar"><i class="${p.fire ? "hot" : ""}" style="width:${Math.min(100, (100 * p.h_epi) / maxH)}%"></i><b style="left:${(100 * r.tau) / maxH}%"></b></div>
        ${p.fire ? '<span class="fire">kích hoạt tìm kiếm</span>' : `<span class="small muted">không kích hoạt${p.reasons.length ? " (" + esc(p.reasons.join("; ")) + ")" : ""}</span>`}</div></div>`).join("") +
      `<p class="small" style="margin-top:10px"><b>${r.n_trig} lần kích hoạt.</b> ${r.n_trig ? "Tại đó, hệ thống chèn: <i>" + esc(r.hint) + "</i> rồi để mô hình viết truy vấn." : ""}</p>`;
  }
  bRun.addEventListener("click", run);
  return c;
}

/* ------------------------------------------------------------------ điểm do dự theo đoạn (E4, chỉ số liệu) */
function timelineBlock(b) {
  const c = card(b.title);
  const bar = el("div", "row"); const sel = el("select");
  const bDraw = button("Bốc ngẫu nhiên", () => draw(), "btn primary");
  bar.append(bDraw, sel);
  const info = el("span", "small muted"); bar.appendChild(info);
  const drawInfo = el("div", "draw"); drawInfo.hidden = true;
  const chart = el("div"); chart.style.marginTop = "10px";
  const legend = el("div", "legend", '<span><i style="background:#b7bfcd"></i>h_epi dưới τ</span><span><i style="background:#a96500"></i>h_epi từ τ trở lên</span><span><i style="background:#c2372b"></i>HedgeGate kích hoạt</span><span><i style="background:#2f5bd3;border-radius:50%"></i>mô hình tự tìm</span><span><i style="background:#eef0f4"></i>sau khi có đáp án</span>');
  const arms = el("p", "small"); arms.style.marginTop = "8px";
  const ctx = el("p", "small muted");
  c.append(bar, drawInfo, chart, legend, arms, ctx);
  let D = null;
  getJSON("/api/timeline").then((d) => {
    D = d;
    sel.innerHTML = '<option value="" disabled selected>hoặc tự chọn một câu…</option>' +
      D.rows.map((r, i) => `<option value="${i}">Câu ${r.pos}/${D.n} (mã ${esc(r.id)})</option>`).join("");
    chart.innerHTML = `<p class="small muted" style="margin:6px 0">Bấm "Bốc ngẫu nhiên" để máy chọn một câu bất kỳ trong ${D.n} câu GPQA kiểm tra.</p>`;
    ctx.textContent = `Trên ${D.n} câu, HedgeGate kích hoạt ít nhất một lần ở ${D.n_fired} câu. Chỉ hiển thị số liệu: câu hỏi GPQA không được in ra theo đề nghị của tác giả bộ dữ liệu.`;
    if (AUTODRAW) draw();
  });
  sel.addEventListener("change", () => show(+sel.value, false));
  function draw() { if (!D) return; const i = rnd(D.rows.length); sel.value = String(i); show(i, true); }
  function show(i, isDraw) {
    const r = D.rows[i];
    drawInfo.hidden = false;
    drawInfo.innerHTML = `${isDraw ? "<b>Bốc ngẫu nhiên:</b> " : ""}câu ${r.pos}/${D.n} của tập kiểm tra GPQA (mã ${esc(r.id)}) · HedgeGate kích hoạt <b>${r.n_trig}</b> lần · mô hình tự tìm ${r.searches_model} lần` +
      (isDraw ? `<span class="muted"> · máy chọn đều trong ${D.n} câu</span>` : "");
    chart.innerHTML = svg(r, D.tau);
    info.textContent = `${r.paragraphs.length} đoạn · τ = ${fmt(D.tau, 2)}`;
    const name = { direct: "Suy luận trực tiếp", searcho1: "Search-o1", hedge: "HedgeGate", random: "Ngẫu nhiên" };
    arms.innerHTML = Object.keys(name).filter((k) => k in r.correct).map((k) => `${name[k]}: ${r.correct[k] ? '<span class="yes">đúng</span>' : '<span class="no">sai</span>'}`).join(" · ");
  }
  function svg(r, tau) {
    const P = r.paragraphs, W = 860, H = 260, L = 40, R = 10, T = 16, B = 28, n = Math.max(P.length, 1);
    const maxY = Math.max(tau * 1.6, ...P.map((p) => p.h)) * 1.08;
    const x = (i) => L + ((W - L - R) * (i + 0.5)) / n, y = (v) => T + (H - T - B) * (1 - v / maxY), bw = Math.max(1.5, ((W - L - R) / n) * 0.7);
    let s = `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Điểm do dự theo đoạn">`;
    const ans = P.findIndex((p) => p.answered);
    if (ans >= 0) s += `<rect x="${x(ans) - bw}" y="${T}" width="${W - R - x(ans) + bw}" height="${H - T - B}" fill="#eef0f4"/>`;
    [0, 0.5, 1].forEach((f) => { const v = maxY * f; s += `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" stroke="#edf0f4"/><text x="${L - 6}" y="${y(v) + 4}" font-size="11" text-anchor="end" fill="#677084">${v.toFixed(0)}</text>`; });
    P.forEach((p, i) => { s += `<rect x="${x(i) - bw / 2}" y="${y(p.h)}" width="${bw}" height="${Math.max(0, y(0) - y(p.h))}" fill="${p.h >= tau ? "#a96500" : "#b7bfcd"}"/>`; });
    s += `<line x1="${L}" x2="${W - R}" y1="${y(tau)}" y2="${y(tau)}" stroke="#1d2330" stroke-dasharray="6 4"/><text x="${W - R}" y="${y(tau) - 5}" font-size="12" text-anchor="end" fill="#1d2330">τ = ${tau.toFixed(2)}</text>`;
    P.forEach((p, i) => {
      if (p.fired) s += `<line x1="${x(i)}" x2="${x(i)}" y1="${T}" y2="${y(0)}" stroke="#c2372b" stroke-width="1.5"/>`;
      if (p.self) s += `<circle cx="${x(i)}" cy="${Math.max(T + 6, y(p.h) - 8)}" r="5" fill="#2f5bd3"/>`;
    });
    s += `<line x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}" stroke="#9aa1b5"/><text x="${(L + W - R) / 2}" y="${H - 6}" font-size="12" text-anchor="middle" fill="#677084">Thứ tự đoạn trong chuỗi suy luận</text></svg>`;
    return s;
  }
  return c;
}

/* ------------------------------------------------------------------ chạy thử bộ điều phối */
function liveBlock(b) {
  const c = card(b.title);
  c.appendChild(el("div", "opts", `
    <label>Phương pháp</label><div class="row"><label><input type="radio" name="meth" value="searcho1" checked> Search-o1</label><label><input type="radio" name="meth" value="hedgegate"> HedgeGate</label></div>
    <label>Mô hình</label><div class="row"><label><input type="radio" name="be" value="mock" checked> Mô hình giả lập</label><label><input type="radio" name="be" value="vllm"> Máy chủ vLLM</label><input type="text" id="apiBase" placeholder="http://host:8000/v1" style="max-width:260px"></div>
    <label>Câu hỏi</label><div class="row" style="flex-wrap:nowrap"><input type="text" id="cq" placeholder="Để trống: câu đầu tiên của Bamboogle (tập dev)"><span id="drawSlot"></span></div>
    <label>Đáp án đúng</label><input type="text" id="cg" placeholder="Chỉ cần khi tự nhập câu hỏi">`));
  const drawNote = el("div", "draw"); drawNote.hidden = true; drawNote.style.margin = "0 0 14px"; c.appendChild(drawNote);
  const drawQ = () => loadTraces().then((d) => {
    const t = d.pool[rnd(d.pool.length)];
    $("#cq", c).value = t.question; $("#cg", c).value = (t.gold || [""])[0];
    drawNote.hidden = false;
    drawNote.innerHTML = `<b>Bốc ngẫu nhiên:</b> câu ${t.pos}/${t.of} của ${esc(t.dataset_name)}, tập kiểm tra (mã ${esc(t.id)}). ` +
      `Trên Kaggle, Search-o1 với Qwen3-14B đã trả lời <b>${esc(pretty(t.pred))}</b> → ${t.correct ? '<span class="yes">đúng</span>' : '<span class="no">sai</span>'}, sau ${t.stats.searches} lần tìm.`;
  });
  // Đặt nút cạnh ô câu hỏi (phần tử đã gắn vào thẻ c, nên tìm theo c thay vì document)
  c.querySelector("#drawSlot").appendChild(button("Câu kiểm tra ngẫu nhiên", drawQ));
  if (AUTODRAW) drawQ();
  const bar = el("div", "row"); const bRun = button("Chạy", () => run(), "btn primary"); const state = el("span", "small muted");
  bar.append(bRun, state); c.appendChild(bar);
  const log = el("div", "log"); log.hidden = true; c.appendChild(log);
  const out = el("div"); c.appendChild(out);
  function run() {
    const meth = $("input[name=meth]:checked", c).value, be = $("input[name=be]:checked", c).value;
    const qs = new URLSearchParams({ method: meth, backend: be, api_base: $("#apiBase", c).value, question: $("#cq", c).value, gold: $("#cg", c).value });
    bRun.disabled = true; state.textContent = "Đang chạy…"; out.innerHTML = "";
    const t0 = performance.now();
    stream("/api/run?" + qs.toString(), log, (d) => {
      state.textContent = `Xong sau ${((performance.now() - t0) / 1000).toFixed(1)} giây · kết quả lưu ở demo/${d.run_dir}`;
      d.traces.forEach((t) => {
        const s = t.stats || {};
        out.appendChild(el("p", "", `<b>${esc(t.question)}</b><br><span class="small muted">${s.searches ?? 0} lần tìm · HedgeGate kích hoạt ${s.n_trig ?? 0} lần · ${s.llm_calls ?? "–"} lời gọi mô hình · đáp án: ${esc(pretty(t.pred))}</span>`));
        t.segments.forEach((seg) => out.appendChild(segEl(seg)));
      });
    }, (ok) => { bRun.disabled = false; if (!ok) state.textContent = "Có lỗi, xem log ở trên."; });
  }
  return c;
}

boot();
