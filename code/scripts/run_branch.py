"""E3 — thí nghiệm can thiệp (interventional branching) cho HedgeGate.

Câu hỏi: ép một lần tìm kiếm tại ranh giới đoạn có điểm do dự CAO có lợi hơn ép tại ranh giới điểm THẤP không?
Từ vết Search-o1 trên tập dev (--trigger none, --gate none), mỗi câu chọn 2 ranh giới đoạn hợp lệ: không đứng ngay
trước một truy vấn tự phát, chưa trả lời (answered = False), nằm trong 70% đầu của đầu ra và trước </think>, dài ít
nhất 5 từ (và không nằm giữa một cặp thẻ truy vấn):
  high = đoạn có điểm cao nhất (hòa điểm: chọn ngẫu nhiên có seed);
  low  = một đoạn ngẫu nhiên (seed + id) trong các đoạn có điểm < trung vị; nếu không có đoạn nào (>= một nửa số
         đoạn cùng điểm thấp nhất) thì trong các đoạn có điểm thấp nhất. low luôn có điểm thấp hơn high: câu mà mọi
         ranh giới cùng điểm bị bỏ (không có tương phản).
Với mỗi ranh giới sinh tiếp 2 nhánh từ đúng tiền tố của vết nguồn (prompt gốc rec["prompt"] + rec["output"][:abs_end],
gồm cả các khối kết quả tìm kiếm trước đó): cont (sinh tiếp như Search-o1, mô hình vẫn có thể tự tìm) và force (gợi ý
+ <|begin_search_query|> như một lần kích hoạt, rồi chạy tiếp như Search-o1). Mỗi nhánh dùng phần ngân sách token còn
lại của câu (ngân sách trừ số token mô hình đã sinh trong tiền tố) và bắt đầu với đúng số lần tìm đã thực hiện trong
tiền tố (truy vấn bị chặn vì trùng / vượt giới hạn không tính).
Kết quả: độ đúng cuối cùng của từng nhánh -> hiệu ứng tương tác (force-cont)_high - (force-cont)_low
(analysis/analyze.py e3).

Đầu ra trong --out_dir: branches.jsonl (một dòng / nhánh; chạy lại cùng --out_dir thì chỉ chạy các nhánh còn thiếu),
summary.json. Tiến độ in theo định dạng "[run] k/n xong | ..." của run_agent.py (kernel Kaggle chuyển ra log trực tiếp).

Chạy: python scripts/run_branch.py --source_records prev/gpqa.dev.searcho1/records.jsonl --method searcho1 \
        --dataset gpqa --split diamond --ids_file data/splits/gpqa_dev.json --tokenizer Qwen/Qwen3-14B \
        [các tham số khác như run_agent.py] [--score_key h_epi] [--samples 1] \
        [--qids_file ids.json] [--max_questions 40]
"""
import argparse
import asyncio
import copy
import hashlib
import json
import os
import random
import re
import statistics
import sys
import time
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_agent as RA  # noqa: E402
from evaluate import evaluate_predictions  # noqa: E402

BOQ, EOQ, BOR, EOR = RA.BOQ, RA.EOQ, RA.BOR, RA.EOR
MAX_FRAC = 0.7       # ranh giới phải nằm trong 70% đầu của đầu ra
MIN_WORDS = 5
CONDITIONS = ("cont", "force")
LIMIT_MSG = "The maximum search limit is exceeded"
DUP_MSG = "You have searched this query"
# Khối do bộ điều phối chèn ngay sau thẻ đóng truy vấn (run_agent.Agent._handle_query):
#   tìm thật:                "\n\n" + BOR + thông tin + EOR + "\n\n"
#   trùng / vượt giới hạn:   "\n" + BOR + "\n<thông điệp>\n" + EOR + "\n"
BLOCK_RE = re.compile(re.escape(EOQ) + r"(\n\n?)" + re.escape(BOR) + r"(.*?)" + re.escape(EOR), re.S)
QUERY_RE = re.compile(re.escape(BOQ) + r"(.*?)" + re.escape(EOQ), re.S)
ROW_KEYS = ("id", "dataset", "boundary", "condition", "sample", "score_key", "score", "para_i", "abs_end", "pred",
            "metric", "correct", "valid", "gen_tokens", "search_count", "n_trig", "n_trig_fail", "finish", "time_sec")


# ====================================================================== chọn ranh giới
def is_answered(text):
    """Như Agent._loop: chuỗi đã có </think> hoặc \\boxed{ (mô hình đã trả lời)."""
    return ("</think>" in text) or ("\\boxed{" in text)


def eligible_boundaries(rec, max_frac=MAX_FRAC):
    """Các ranh giới đoạn của vết nguồn được phép rẽ nhánh."""
    out = rec["output"]
    limit = int(len(out) * max_frac)
    think_end = out.find("</think>")
    if think_end >= 0:
        limit = min(limit, think_end)
    cands = []
    for p in rec.get("paragraphs") or []:
        end = p.get("abs_end", -1)
        if p.get("followed_by_query") or not 0 < end <= limit or p.get("para_words", 0) < MIN_WORDS:
            continue
        prefix = out[:end]
        answered = p.get("answered")
        if answered is None:      # vết cũ chưa ghi cờ answered: suy ra từ văn bản trước ranh giới
            answered = is_answered(prefix)
        if answered or prefix.rfind(BOQ) > prefix.rfind(EOQ):   # đã trả lời / ranh giới nằm giữa một truy vấn
            continue
        cands.append(p)
    return cands


def choose_boundaries(rec, score_key, seed, max_frac=MAX_FRAC):
    """Chọn ranh giới high / low cho một vết. Trả về (picks, info); picks = [] nếu bỏ câu (lý do ở info["reason"]).

    Cố định theo (seed, id): chạy lại hay chạy tiếp ở phiên sau đều ra đúng các ranh giới cũ (random.Random với seed
    là chuỗi không phụ thuộc PYTHONHASHSEED)."""
    cands = eligible_boundaries(rec, max_frac)
    info = {"n_cands": len(cands)}
    if len(cands) < 2:
        info["reason"] = "ít hơn 2 ranh giới hợp lệ"
        return [], info
    scores = [float(p[score_key]) for p in cands]       # khóa điểm sai -> KeyError ngay khi lập kế hoạch
    top, med = max(scores), statistics.median(scores)   # trung vị thật (n chẵn: trung bình hai giá trị giữa)
    info["median"] = med
    lows = [p for p, s in zip(cands, scores) if s < med]
    if not lows:   # >= một nửa số ranh giới cùng điểm thấp nhất: chọn trong các ranh giới có điểm thấp nhất
        bottom = min(scores)
        lows = [p for p, s in zip(cands, scores) if s == bottom and s < top]
    if not lows:
        info["reason"] = "không có tương phản (mọi ranh giới cùng điểm)"
        return [], info
    highs = [p for p, s in zip(cands, scores) if s == top]
    hi = random.Random(f"{seed}-{rec['id']}-high").choice(highs)
    lo = random.Random(f"{seed}-{rec['id']}").choice(lows)
    return [("high", hi), ("low", lo)], info


def pick_boundaries(rec, score_key, seed, max_frac=MAX_FRAC):
    return choose_boundaries(rec, score_key, seed, max_frac)[0]


# ================================================================ trạng thái tại ranh giới
def prefix_state(rec, abs_end):
    """Trạng thái của vết nguồn tại ranh giới abs_end.

    out_init  — tiền tố nguyên văn rec["output"][:abs_end] (gồm cả các khối kết quả trước đó), nối sau rec["prompt"];
    executed  — các truy vấn đã THỰC SỰ được tìm trong tiền tố (khối kết quả thật), đúng danh sách `executed` của lượt
                nguồn lúc đó; truy vấn bị chặn vì trùng / vượt giới hạn không tính;
    n_queries — số truy vấn đã xử lý trong tiền tố (kể cả bị chặn);
    gen_text  — tiền tố đã bỏ các khối do bộ điều phối chèn (kể cả dòng trống bao quanh), tức phần mô hình đã sinh;
                số token của nó là gen_init (ngân sách còn lại của câu tính tiếp từ đó).
    """
    out_init = rec["output"][:abs_end]
    parts, executed, last, n_q = [], [], 0, 0
    for m in BLOCK_RE.finditer(out_init):
        lead, body = m.group(1), m.group(2).strip()
        turn = out_init[last:m.start() + len(EOQ)]    # văn bản của lượt, như out[ins_end:] trong Agent._loop
        found = QUERY_RE.findall(turn)
        n_q += 1
        if not body.startswith((LIMIT_MSG, DUP_MSG)):
            executed.append(found[-1].strip() if found else "")
        parts.append(turn)
        last = m.end() + (len(lead) if out_init.startswith(lead, m.end()) else 0)
    parts.append(out_init[last:])
    return {"out_init": out_init, "executed": executed, "n_queries": n_q, "gen_text": "".join(parts)}


# ===================================================================== chấm điểm, nạp dữ liệu
def score_output(dataset, out, item):
    """Chấm như analysis/analyze.py load_runs: correct = math_equal (bộ toán) hoặc em; valid = có đáp án
    (GPQA: đúng một chữ cái)."""
    label, mode = RA.live_label(dataset, item)
    metric, pred = evaluate_predictions(out, label, mode=mode)
    correct = float(metric["math_equal"]) if mode == "gen" else float(metric["em"])
    valid = pred != "" and not (dataset == "gpqa" and len(pred) > 1)
    return {"pred": pred, "metric": metric, "correct": correct, "valid": bool(valid)}


def load_sources(path, a, items):
    """Đọc vết nguồn (giữ bản sau cùng của mỗi id). Chỉ nhận vết Search-o1 (trigger none, gate none) của đúng bộ dữ liệu
    và có trong tập câu hỏi (--ids_file)."""
    recs, skip = {}, defaultdict(int)
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except Exception:
                skip["dòng hỏng"] += 1
                continue
            r["id"] = str(r.get("id"))
            if r.get("dataset", a.dataset) != a.dataset:
                skip["khác bộ dữ liệu"] += 1
            elif (r.get("method", "searcho1"), r.get("trigger", "none"), r.get("gate", "none")) \
                    != ("searcho1", "none", "none"):
                skip["không phải vết Search-o1 thường"] += 1
            elif r["id"] not in items:
                skip["ngoài tập câu hỏi"] += 1
            elif not r.get("output") or not r.get("prompt"):
                skip["thiếu output/prompt"] += 1
            else:
                recs[r["id"]] = r
    return list(recs.values()), dict(skip)


def subsample(ids, n, seed):
    """n câu cố định theo seed: xếp theo sha256("e3-<seed>-<id>"). Không lấy n câu đầu tệp vì tệp vết ghi theo thứ tự
    câu chạy xong (thiên về câu nhanh)."""
    return sorted(ids, key=lambda q: hashlib.sha256(f"e3-{seed}-{q}".encode("utf-8")).hexdigest())[:max(0, n)]


def complete_row(r, a, score_key):
    """Bổ sung các trường của giao diện (D) cho dòng ghi bởi bản cũ của script (chạy tiếp). True nếu có sửa."""
    n0 = len(r)
    r.setdefault("dataset", a.dataset)
    r.setdefault("score_key", score_key)
    if "correct" not in r and isinstance(r.get("metric"), dict):
        m = r["metric"]
        key = "math_equal" if a.dataset in ("math500", "aime", "amc") else "em"
        r["correct"] = float(m.get(key, 0))
    if "valid" not in r and "pred" in r:
        r["valid"] = r["pred"] != "" and not (a.dataset == "gpqa" and len(r["pred"]) > 1)
    return len(r) != n0


def load_existing(path, a, score_key, src_ids, picks_all):
    """Đọc branches.jsonl đã có để chạy tiếp. Bỏ dòng hỏng (ghi dở khi phiên trước bị ngắt) và chuyển các dòng không còn
    khớp ranh giới đang chọn (khác khóa điểm, hoặc luật chọn / vết nguồn đã đổi) sang branches_stale.jsonl, để một ô
    (câu, ranh giới) không trộn hai thiết kế. Trả về (rows, n_stale, n_bad)."""
    if not os.path.exists(path):
        return [], 0, 0
    with open(path, encoding="utf-8") as f:
        raw = f.read()
    rows, stale, bad, fixed = [], [], 0, False
    for line in raw.splitlines():
        if not line.strip():
            continue
        try:
            r = json.loads(line)
            rid = str(r["id"])
        except Exception:
            bad += 1
            continue
        pk = {b: p for b, p in picks_all.get(rid, [])}
        if r.get("score_key", score_key) != score_key or (
                rid in src_ids and (r.get("boundary") not in pk or pk[r["boundary"]]["i"] != r.get("para_i"))):
            stale.append(r)
        else:
            fixed |= complete_row(r, a, score_key)
            rows.append(r)
    if bad or stale or fixed or not raw.endswith("\n"):
        if stale:
            with open(os.path.join(os.path.dirname(path), "branches_stale.jsonl"), "a", encoding="utf-8") as f:
                for r in stale:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, path)
    return rows, len(stale), bad


def summarize(rows):
    """Tóm tắt thô để theo dõi (phân tích chính thức: analysis/analyze.py e3): trên các câu đủ 4 ô (mỗi ô lấy trung bình
    các mẫu), độ đúng trung bình từng ô và Δ = (force-cont)_high - (force-cont)_low trung bình theo câu."""
    cell = defaultdict(list)
    for r in rows:
        cell[(str(r["id"]), r["boundary"], r["condition"])].append(float(r.get("correct", 0.0)))
    per_q = defaultdict(dict)
    for (q, b, c), v in cell.items():
        per_q[q][(b, c)] = sum(v) / len(v)
    want = {(b, c) for b in ("high", "low") for c in CONDITIONS}
    full = [d for d in per_q.values() if want <= set(d)]
    res = {"n_questions": len(full)}
    if full:
        for b, c in sorted(want):
            res[f"acc_{b}_{c}"] = round(sum(d[(b, c)] for d in full) / len(full), 4)
        deltas = [(d[("high", "force")] - d[("high", "cont")]) - (d[("low", "force")] - d[("low", "cont")])
                  for d in full]
        res["delta"] = round(sum(deltas) / len(deltas), 4)
    return res


# ============================================================================== chạy
async def amain(a, extra, tok=None, llm=None, ret=None):
    """tok / llm / ret: truyền vào khi kiểm thử (mặc định tạo như run_agent.py)."""
    t_start = time.time()
    if tok is None:
        from transformers import AutoTokenizer
        tok = AutoTokenizer.from_pretrained(a.tokenizer, trust_remote_code=True)
    if llm is None:
        llm = {"vllm": RA.VLLMClient, "llamacpp": RA.LlamaCppClient, "mock": RA.MockLLM}[a.backend](a, tok)
    if ret is None:
        ret = RA.Retriever(a)
    await llm.start()
    agent = RA.Agent(a, llm, tok, ret)
    items = {str(it["id"]): it for it in RA.load_data(a)}
    src, src_skip = load_sources(extra.source_records, a, items)
    by_id = {r["id"]: r for r in src}

    # ---- chọn ranh giới cho mọi vết, rồi chọn tập câu (--qids_file, --max_questions)
    picks_all, info_all, not_picked = {}, {}, defaultdict(int)
    for rec in src:
        picks, info = choose_boundaries(rec, extra.score_key, a.seed)
        info_all[rec["id"]] = info
        if picks:
            picks_all[rec["id"]] = picks
        else:
            not_picked[info["reason"]] += 1
    ids = [r["id"] for r in src if r["id"] in picks_all]
    if extra.qids_file:
        with open(extra.qids_file, encoding="utf-8") as f:
            keep = {str(x) for x in json.load(f)}
        ids = [i for i in ids if i in keep]
    if extra.max_questions is not None and len(ids) > extra.max_questions:
        chosen = set(subsample(ids, extra.max_questions, a.seed))
        ids = [i for i in ids if i in chosen]

    n_prompt_diff = sum(1 for i in ids if by_id[i]["prompt"] != agent.chat(RA.search_instruction(a)
                                                                            + RA.task_prompt(a, items[i])))
    os.makedirs(a.out_dir, exist_ok=True)
    path = os.path.join(a.out_dir, "branches.jsonl")
    rows, n_stale, n_bad = load_existing(path, a, extra.score_key, set(by_id), picks_all)
    done = {(str(r["id"]), r.get("boundary"), r.get("condition"), int(r.get("sample", 0))) for r in rows}

    # ---- danh sách nhánh cần chạy; trạng thái tiền tố tính một lần cho mỗi (câu, ranh giới)
    jobs, mismatch = [], []
    for rid in ids:
        rec = by_id[rid]
        for btype, par in picks_all[rid]:
            todo = [(c, s) for c in CONDITIONS for s in range(extra.samples) if (rid, btype, c, s) not in done]
            if not todo:
                continue
            st = prefix_state(rec, par["abs_end"])
            st["n0"] = llm.count(st["gen_text"])
            if "searches_before" in par and par["searches_before"] != len(st["executed"]):
                # đối chiếu với số lần tìm 'ok' mà vết nguồn ghi tại ranh giới
                mismatch.append(f"câu {rid} ({btype}): {len(st['executed'])} lần tìm trong tiền tố, "
                                f"vết nguồn ghi {par['searches_before']}")
            jobs += [(rec, btype, par, st, c, s) for c, s in todo]
    q_todo = {j[0]["id"] for j in jobs}
    n_mismatch = len(mismatch)

    skipped = ", ".join(f"{k}: {v}" for k, v in {**src_skip, **not_picked}.items()) or "không"
    print(f"[run] {a.run_name}: E3 rẽ nhánh từ {extra.source_records} | {len(src)} vết hợp lệ, {len(picks_all)} câu có "
          f"cặp ranh giới (bỏ: {skipped}) | chọn {len(ids)} câu x 2 ranh giới x 2 nhánh x {extra.samples} mẫu "
          f"| khóa điểm {extra.score_key}", flush=True)
    for note in getattr(extra, "notes", []):
        print(f"[run] ghi chú: {note}", flush=True)
    if n_prompt_diff:
        print(f"[run] cảnh báo: {n_prompt_diff}/{len(ids)} vết có prompt khác prompt dựng lại với tham số hiện tại "
              f"(nhánh vẫn dùng đúng prompt của vết nguồn)", flush=True)
    if n_stale or n_bad:
        print(f"[run] cảnh báo: bỏ {n_bad} dòng hỏng, chuyển {n_stale} dòng không còn khớp ranh giới sang "
              f"branches_stale.jsonl", flush=True)
    for m in mismatch[:5]:
        print(f"[run] cảnh báo: {m}", flush=True)
    if n_mismatch > 5:
        print(f"[run] cảnh báo: ... tổng {n_mismatch} ranh giới lệch số lần tìm", flush=True)
    # dòng theo định dạng của run_agent.py (kaggle/progress.py đọc dòng này); đơn vị ở đây là câu hỏi
    print(f"[run] {a.run_name}: {len(ids)} câu, đã xong {len(ids) - len(q_todo)}, còn {len(q_todo)} "
          f"({len(jobs)} nhánh cần chạy, {len(rows)} nhánh đã có)", flush=True)

    sem = asyncio.Semaphore(a.concurrency)
    agents = {0: agent}

    def agent_for(s):   # mỗi lần lấy mẫu một seed riêng (seed + 1000*s), không sửa tham số dùng chung
        if s not in agents:
            a2 = copy.copy(a)
            a2.seed = a.seed + 1000 * s
            agents[s] = RA.Agent(a2, llm, tok, ret)
        return agents[s]

    live = {"n": 0, "err": 0, "searches": 0, "cells": defaultdict(lambda: [0.0, 0])}

    def cells_str():
        def f(b, c):
            s, n = live["cells"][(b, c)]
            return f"{s / n:.2f}" if n else "-"
        return f"đúng cao c/f {f('high', 'cont')}/{f('high', 'force')}, thấp c/f {f('low', 'cont')}/{f('low', 'force')}"

    fout = open(path, "a", encoding="utf-8")

    async def one(rec, btype, par, st, cond, s):
        async with sem:
            r = {"id": rec["id"], "gen_tokens": 0, "llm_calls": 0, "search_count": 0, "n_trig": 0, "n_trig_fail": 0,
                 "n_skip": 0, "waste_tokens": 0, "refine_calls": 0, "refine_tokens": 0, "refine_prompt_tokens": 0,
                 "refine_truncated": 0, "searches": [], "paragraphs": [], "finish": None}
            t0 = time.time()
            try:
                out = await agent_for(s)._loop(rec["prompt"], r, f"{rec['id']}-{btype}-{cond}-{s}",
                                               out_init=st["out_init"], force_first=(cond == "force"),
                                               gen_init=st["n0"], executed_init=st["executed"])
                scored = score_output(a.dataset, out, items[rec["id"]])
            except Exception as e:
                live["err"] += 1
                print(f"[run] lỗi ở nhánh {rec['id']} {btype} {cond} mẫu {s}: {e!r}", flush=True)
                return
            # Agent._loop (force_first) chỉ tăng n_trig khi mô hình viết được truy vấn, còn ở E4 n_trig đếm mọi lần
            # kích hoạt (kể cả thất bại). Ghi theo nghĩa của E4 (trigger none: không có lần kích hoạt nào khác) để
            # tỉ lệ tuân thủ gợi ý (n_trig - n_trig_fail) / n_trig tính như nhau ở E3 và E4.
            row = {"id": rec["id"], "dataset": a.dataset, "boundary": btype, "condition": cond, "sample": s,
                   "score_key": extra.score_key, "score": par[extra.score_key], "para_i": par["i"],
                   "abs_end": par["abs_end"], **scored,
                   "gen_tokens": r["gen_tokens"], "search_count": r["search_count"],
                   "n_trig": r["n_trig"] + r["n_trig_fail"], "n_trig_fail": r["n_trig_fail"],
                   "finish": r["finish"], "time_sec": round(time.time() - t0, 1),
                   # phụ: phần của tiền tố (chi phí riêng của nhánh = tổng - tiền tố) và chẩn đoán
                   "prefix_tokens": st["n0"], "prefix_searches": len(st["executed"]),
                   "prefix_queries": st["n_queries"], "llm_calls": r["llm_calls"], "n_skip": r["n_skip"],
                   "waste_tokens": r["waste_tokens"], "refine_calls": r["refine_calls"],
                   "refine_tokens": r["refine_tokens"], "refine_prompt_tokens": r["refine_prompt_tokens"],
                   "refine_truncated": r["refine_truncated"], "searches": r["searches"],
                   "output_tail": out[len(st["out_init"]):]}    # đầu ra đầy đủ = tiền tố của vết nguồn + output_tail
            fout.write(json.dumps(row, ensure_ascii=False) + "\n")
            fout.flush()
            live["n"] += 1
            live["searches"] += r["search_count"] - len(st["executed"])
            cell = live["cells"][(btype, cond)]
            cell[0] += row["correct"]
            cell[1] += 1
            # đúng định dạng "[run] k/n xong | ..." của run_agent.py (đơn vị ở đây là nhánh)
            tag = f"{btype}/{cond}" + (f" mẫu {s}" if extra.samples > 1 else "")
            print(f"[run] {live['n']}/{len(jobs)} xong | nhánh {rec['id']} {tag} | {cells_str()} | tìm thêm "
                  f"{live['searches'] / live['n']:.2f} | {(time.time() - t_start) / 60:.1f} phút", flush=True)

    await asyncio.gather(*(one(*j) for j in jobs))
    fout.close()
    await llm.close()
    ret.save(force=True)

    all_rows, _, _ = load_existing(path, a, extra.score_key, set(by_id), picks_all)
    id_set = set(ids)
    sel_rows = [r for r in all_rows if str(r["id"]) in id_set]
    raw = summarize(sel_rows)
    total = time.time() - t_start
    summary = {"run_name": a.run_name, "source_records": extra.source_records, "score_key": extra.score_key,
               "samples": extra.samples, "n_source": len(src), "source_skipped": src_skip,
               "n_picked": len(picks_all), "not_picked": dict(not_picked), "n_selected": len(ids),
               "n_rows": len(sel_rows), "n_rows_file": len(all_rows), "n_new": live["n"], "n_errors": live["err"],
               "n_stale_moved": n_stale, "n_bad_lines": n_bad, "n_prefix_count_mismatch": n_mismatch,
               "n_prompt_diff": n_prompt_diff, "raw": raw,
               "picks": {i: {"n_cands": info_all[i]["n_cands"], "median": info_all[i].get("median"),
                             **{b: {"i": p["i"], "abs_end": p["abs_end"], "score": p[extra.score_key]}
                                for b, p in picks_all[i]}} for i in ids},
               "args": vars(a), "extra": vars(extra), "llm_usage": getattr(llm, "usage", None),
               "search": {k: getattr(ret, k, None) for k in ("n_new_search", "n_cache_hit", "n_new_fetch")},
               "wall_time_sec": round(total, 1)}
    with open(os.path.join(a.out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    delta = f"{raw['delta']:+.3f}" if "delta" in raw else "-"
    print(f"[run] xong {a.run_name} trong {total / 60:.1f} phút | {live['n']} nhánh mới, {live['err']} lỗi | "
          f"{len(sel_rows)} nhánh, {raw['n_questions']} câu đủ 4 ô | Δ thô {delta}", flush=True)


def parse(argv=None):
    """Tách tham số riêng của E3, phần còn lại là tham số của run_agent.py."""
    ex = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    ex.add_argument("--source_records", required=True, help="records.jsonl của lượt Search-o1 trên dev")
    ex.add_argument("--score_key", default="h_epi", help="đặc trưng đoạn dùng làm điểm do dự")
    ex.add_argument("--samples", type=int, default=1, help="số mẫu mỗi nhánh (seed + 1000*mẫu)")
    ex.add_argument("--qids_file", default=None, help="JSON list id câu dùng cho E3 (lọc thêm sau --ids_file)")
    ex.add_argument("--max_questions", type=int, default=None,
                    help="tối đa N câu, chọn cố định theo --seed trong các câu có cặp ranh giới")
    extra, rest = ex.parse_known_args(argv)
    a = RA.parse_args(rest)
    RA.apply_dataset_overrides(a)
    if a.method != "searcho1":
        raise SystemExit("[run] lỗi: E3 rẽ nhánh từ vết Search-o1, cần --method searcho1")
    # sau điểm rẽ cả hai nhánh chạy như Search-o1 thường (như vết nguồn của E1): không kích hoạt, không cổng chặn;
    # đặc trưng đoạn của nhánh không được ghi nên không xin logprobs
    extra.notes = []
    for k, v in (("trigger", "none"), ("gate", "none"), ("collect_logprobs", 0)):
        if getattr(a, k) != v:
            extra.notes.append(f"--{k} {getattr(a, k)} -> {v} (E3: nhánh chạy như Search-o1)")
            setattr(a, k, v)
    if a.run_name is None:
        a.run_name = f"{a.dataset}.dev.e3" + ("" if extra.score_key == "h_epi" else f"-{extra.score_key}")
    if a.out_dir is None:
        a.out_dir = os.path.join("outputs", a.run_name)
    if ".test." in os.path.basename(os.path.dirname(os.path.abspath(extra.source_records))):
        extra.notes.append("CẢNH BÁO: vết nguồn có vẻ là tập test; E3 thiết kế cho vết dev")
    return a, extra


def main(argv=None):
    a, extra = parse(argv)
    asyncio.run(amain(a, extra))


if __name__ == "__main__":
    main()
