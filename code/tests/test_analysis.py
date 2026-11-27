"""Kiểm thử ngoại tuyến cho analysis/analyze.py (không cần GPU, không gọi mạng).

  python tests/test_analysis.py

Dựng một thư mục results/ giả trong thư mục tạm (job / run / records.jsonl / branches.jsonl), dùng id thật của
data/splits và đáp án thật của data/, rồi kiểm tra từng lệnh: nạp dữ liệu (không trộn job, vết cũ), khung theo đoạn,
mô phỏng chính sách, calibrate (giao diện A), gate (giao diện B), signal, fig1 + H2, compare (họ E4) và e3.
"""
import contextlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "analysis"))
import analyze as A  # noqa: E402
import hedge as H  # noqa: E402

FAILS = []
ITEMS = A.load_items()


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def quiet(fn, *args, **kw):
    """Chạy fn, gom stdout (trả về (kết quả, chuỗi in ra))."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        res = fn(*args, **kw)
    return res, buf.getvalue()


def ids_of(ds, part):
    return sorted(A.split_ids(ds, part), key=int)


def answer(ds, qid, correct=True):
    it = ITEMS[(ds, str(qid))]
    if ds == "gpqa":
        lab = it["Correct Choice"]
        return lab if correct else ("A" if lab != "A" else "B")
    if ds in A.MATH_SETS:
        return str(it["answer"]) if correct else "123456789"
    return it["answer"][0] if correct else "zzzz qqqq"


def para(i, **kw):
    """Một dòng đoạn như run_agent ghi (mọi đặc trưng = 0, ghi đè bằng kw)."""
    row = {f: 0.0 for f in H.FEATURE_ORDER}
    row.update({"i": i, "h_proc": 0.0, "para_start": 0.0, "win_hedge_all": 0.0, "tok_n": 50, "followed_by_query": False,
                "fired": False, "score": None, "abs_end": 100 * (i + 1), "answered": False,
                "tok_since_search": 10 ** 6, "para_words": 30})
    row.update(kw)
    return row


def record(ds, qid, correct=True, **kw):
    out = kw.pop("output", None)
    if out is None:
        out = "<think>\nSome reasoning here.\n</think>\n\nThe answer is \\boxed{" + answer(ds, qid, correct) + "}"
    rec = {"id": qid, "output": out, "searches": [], "search_count": 0, "n_trig": 0, "n_trig_fail": 0, "n_skip": 0,
           "gen_tokens": 1000, "refine_tokens": 0, "refine_prompt_tokens": 0, "llm_calls": 1, "waste_tokens": 0,
           "finish": "eos", "fig1": {w: 0 for w in H.FIG1_WORDS}, "paragraphs": [], "time_sec": 1.0}
    rec.update(kw)
    return rec


def write_run(root, job, run, recs, max_tokens=None, fname="records.jsonl"):
    d = os.path.join(root, job, "outputs", run)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, fname), "w", encoding="utf-8") as f:
        for r in recs:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    if max_tokens is not None:
        with open(os.path.join(d, "summary.json"), "w", encoding="utf-8") as f:
            json.dump({"args": {"max_tokens": max_tokens}}, f)


def trace_v2(rng, n=30, n_ans=3, q_at=None, max_tokens=20480, pos_step=(60, 200), sig=1.0):
    """Vết Search-o1 (định dạng mới): vị trí tăng dần, truy vấn tự phát sau đoạn q_at, 3 đoạn cuối đã trả lời.
    Đoạn ngay trước truy vấn có h_epi cao hơn (tín hiệu) với cường độ sig."""
    rows, pos, last = [], 0, None
    for j in range(n):
        pos += int(rng.integers(*pos_step))
        fbq = q_at is not None and j == q_at
        h = float(rng.exponential(8.0)) + (sig * 30.0 if fbq else 0.0)
        rows.append(para(j, rel_pos=round(pos / max_tokens, 4), tok_since_search=(10 ** 6 if last is None else pos - last),
                         h_epi=h, hvr=float(rng.exponential(4.0)), answered=j >= n - n_ans, followed_by_query=fbq,
                         para_start=float(rng.random() < 0.2), win_hedge_all=float(rng.random() < 0.4),
                         mean_ent=float(rng.random()), searches_before=0 if last is None else 1))
        if fbq:
            last = pos + 15
    return rows


# =========================================================================== thống kê
def test_stats():
    print("[1] thống kê: AUROC nhanh, KTC theo cụm, Holm, hoán vị +1, Wilcoxon")
    from sklearn.metrics import roc_auc_score
    rng = np.random.default_rng(0)
    y = rng.integers(0, 2, 300)
    s = np.round(rng.normal(size=300) + 0.5 * y, 1)          # có điểm trùng
    check(abs(A.fast_auc(y, s) - roc_auc_score(y, s)) < 1e-12, "fast_auc = roc_auc_score (kể cả điểm trùng)")
    auc, ci = A.auroc_ci(y, s, B=300)
    check(ci[0] <= auc <= ci[1], f"KTC phân tầng chứa AUROC ({ci})")
    groups = np.repeat(np.arange(30), 10)                    # 30 câu x 10 đoạn, đoạn trong câu giống nhau
    yc = np.repeat(rng.integers(0, 2, 30), 10)
    sc = np.repeat(rng.normal(size=30), 10) + 0.3 * yc + rng.normal(scale=0.01, size=300)
    a1, ci1 = A.auroc_ci(yc, sc, B=500)
    a2, ci2 = A.auroc_ci_cluster(yc, sc, groups, B=500)
    check(abs(a1 - a2) < 1e-12, "cùng AUROC điểm")
    check(ci2[1] - ci2[0] > 1.5 * (ci1[1] - ci1[0]), f"KTC theo cụm rộng hơn hẳn KTC coi đoạn độc lập "
                                                     f"({ci2[1] - ci2[0]:.3f} vs {ci1[1] - ci1[0]:.3f})")
    p = [0.01, 0.04, 0.03, 0.2]
    check(np.allclose(A.holm(p), [0.04, 0.09, 0.09, 0.2]), f"Holm đúng: {A.holm(p)}")
    adj = A._holm_fixed([0.01, np.nan, 0.03, 0.2])
    check(np.isnan(adj[1]) and abs(adj[0] - 0.04) < 1e-12, f"Holm M cố định = 4 khi thiếu một phép: {adj}")
    pp = A.sign_flip_p(np.ones(30))
    check(0 < pp <= 2 / 10001, f"p hoán vị không bao giờ = 0 (+1): {pp}")
    check(A.wilcoxon_p([1, 2, 3], [1, 2, 3]) == 1.0, "Wilcoxon: mọi hiệu = 0 -> p = 1")


# =========================================================================== nạp dữ liệu
def test_load_runs(tmp):
    print("[2] load_runs: không trộn bản ghi giữa job, bỏ pilot, vết cũ, trường thiếu")
    ids = ids_of("gpqa", "test")
    old = [record("gpqa", i, correct=False, output="x <|im_end|>" + H.END_SEARCH_RESULT + " \\boxed{Z}") for i in ids[:40]]
    new = [record("gpqa", i, correct=True) for i in ids[:25]]
    write_run(tmp, "e1-old", "gpqa.test.searcho1", old)
    write_run(tmp, "e1v2-new", "gpqa.test.searcho1", new)
    write_run(tmp, "pilot-x", "gpqa.test.direct", [record("gpqa", i) for i in ids[:5]])
    minimal = {"id": ids[0], "output": "\\boxed{" + answer("gpqa", ids[0]) + "}"}      # bản ghi rất cũ
    write_run(tmp, "e1v2-new", "gpqa.test.direct", [minimal])
    df, log = quiet(A.load_runs, tmp)
    so = df[df.run == "gpqa.test.searcho1"]
    check(len(so) == 25 and set(so.job) == {"e1v2-new"}, f"chỉ dùng run của job sau, không bù bằng job cũ ({len(so)} dòng)")
    check("chỉ dùng bản của e1v2-new" in log, "in thông báo run có ở nhiều job")
    check("pilot-x" not in set(df.job), "mặc định bỏ job pilot-*")
    df2, log2 = quiet(A.load_runs, tmp, ["e1v2-new", "e1-old"])
    so2 = df2[df2.run == "gpqa.test.searcho1"]
    check(len(so2) == 40 and so2.eos_leak.all() and "lỗi EOS" in log2,
          "thứ tự --jobs quyết định job ưu tiên; run lỗi EOS được cảnh báo")
    d = df[df.run == "gpqa.test.direct"]
    check(len(d) == 1 and d.n_trig.iloc[0] == 0 and d.correct.iloc[0] == 1.0, "bản ghi thiếu trường: không lỗi, mặc định 0")
    # vết cũ: không có cờ answered -> suy ra từ </think> / \boxed{ trong đầu ra
    out = "<think>\nAAAA\n\nBBBB\n</think>\n\nCCCC \\boxed{" + answer("gpqa", ids[1]) + "}"
    te = out.find("</think>")
    pars = [para(0, abs_end=11), para(1, abs_end=te), para(2, abs_end=te + 8), para(3, abs_end=len(out))]
    for p in pars:
        p.pop("answered")
    write_run(tmp, "e1v2-new", "gpqa.dev.searcho1", [record("gpqa", ids_of("gpqa", "dev")[0], output=out, paragraphs=pars)])
    df = quiet(A.load_runs, tmp)[0]
    r = df[df.run == "gpqa.dev.searcho1"].iloc[0]
    check([p["answered"] for p in r.paragraphs] == [False, False, True, True] and r.par_format == "v1",
          "answered suy ra đúng cho vết cũ (</think> tính khi đã nằm trọn trước ranh giới)")


def test_paragraph_frame(tmp):
    print("[3] paragraph_frame: eligible, vị trí token theo max_tokens của run, dựng lại vị trí cho vết cũ")
    dev = ids_of("gpqa", "dev")
    pars = [para(0, rel_pos=0.01, tok_since_search=10 ** 6), para(1, rel_pos=0.02, followed_by_query=True),
            para(2, rel_pos=0.05, tok_since_search=300), para(3, rel_pos=0.06, answered=True)]
    write_run(tmp, "jobA", "gpqa.dev.searcho1", [record("gpqa", dev[0], paragraphs=pars)], max_tokens=10000)
    v1 = [para(0, tok_n=100), para(1, tok_n=150, followed_by_query=True), para(2, tok_n=70), para(3, tok_n=110)]
    for p in v1:
        p.pop("answered")
    write_run(tmp, "jobA", "bamboogle.dev.searcho1", [record("bamboogle", ids_of("bamboogle", "dev")[0], paragraphs=v1)])
    df = quiet(A.load_runs, tmp, ["jobA"])[0]
    pf = A.paragraph_frame(df, ("searcho1",), ("dev",), ["gpqa"])
    check(list(pf.eligible) == [True, False, True, False], f"eligible = chưa trả lời và không ngay trước truy vấn: {list(pf.eligible)}")
    check(np.allclose(pf.pos_tok, [100, 200, 500, 600]), f"pos_tok = rel_pos * max_tokens của run (10000): {list(pf.pos_tok)}")
    pb = A.paragraph_frame(df, ("searcho1",), ("dev",), ["bamboogle"])
    # tok_n là tổng cửa sổ 2 đoạn: own = 100, 50, 70 (cửa sổ làm rỗng sau truy vấn), 40
    check(np.allclose(pb.pos_tok, [100, 150, 220, 260]), f"vết cũ: vị trí dựng lại từ tok_n: {list(pb.pos_tok)}")
    check(list(pb.tss[:2]) == [10 ** 6, 10 ** 6] and np.allclose(pb.tss[2:], [70, 110]),
          f"vết cũ: tok_since_search dựng lại tính từ truy vấn: {list(pb.tss)}")


# =========================================================================== mô phỏng
def q_arrays(n, pos, elig=None, fbq=None, tss=None, **cols):
    q = {"group": "g", "dataset": "gpqa", "pos": np.asarray(pos, float),
         "elig": np.ones(n, bool) if elig is None else np.asarray(elig, bool),
         "fbq": np.zeros(n, bool) if fbq is None else np.asarray(fbq, bool),
         "tss": np.full(n, 1e6) if tss is None else np.asarray(tss, float)}
    q.update({k: np.asarray(v, float) for k, v in cols.items()})
    return q


def test_simulation():
    print("[4] mô phỏng: thời gian chờ (tìm thật + kích hoạt mô phỏng), tối đa 3, chu kỳ, START, TrigReason, ngẫu nhiên")
    pos = np.arange(1, 21) * 200.0                                   # 20 ranh giới, cách nhau 200 token
    q = q_arrays(20, pos, s=np.ones(20))
    n = A.sim_counts([q], lambda q: q["s"] >= 1)[0]
    check(n == 3, f"điểm luôn cao: kích hoạt ở 200, 800, 1400 rồi dừng ở max 3 ({n})")
    hits = []
    q2 = q_arrays(20, pos, s=np.ones(20))
    check(A.sim_counts([q2], lambda q: q["s"] >= 1, max_trig=10)[0] == 7, "cooldown 600 do kích hoạt mô phỏng (cách 3 ranh giới)")
    # truy vấn tự phát sau ranh giới 2 (pos 600): tss ghi trong vết đếm lại từ đó
    tss = [1e6, 1e6, 1e6] + [p - 600 for p in pos[3:]]
    q3 = q_arrays(20, pos, fbq=[j == 2 for j in range(20)], tss=tss, s=[0, 0] + [1] * 18)
    c3 = A.sim_counts([q3], lambda q: q["s"] >= 1)[0]
    # ranh giới 2 đứng ngay trước truy vấn -> không đủ điều kiện; sau truy vấn phải chờ 600 token: lần đầu ở pos 1200
    q3b = dict(q3)
    hits = [j for j in range(20) if A.sim_counts([{**q3, "elig": np.array([k == j for k in range(20)]) & q3["elig"]}],
                                                  lambda q: q["s"] >= 1)[0] == 1]
    check(c3 == 3 and hits[0] == 5, f"tìm thật đặt lại thời gian chờ: ranh giới sớm nhất kích hoạt được = 5 ({hits[:3]})")
    q4 = q_arrays(20, pos, elig=[j < 3 for j in range(20)], s=np.ones(20))     # ranh giới 3.. đã trả lời
    check(A.sim_counts([q4], lambda q: q["s"] >= 1)[0] == 1, "đoạn đã trả lời không kích hoạt")
    # chu kỳ: k = 4 ranh giới đủ điều kiện kể từ lần kích hoạt / tìm gần nhất
    q5 = q_arrays(20, pos)
    check(A.sim_counts([q5], interval_k=4, max_trig=10)[0] == 5, "chu kỳ k=4 trên 20 ranh giới cách 200 token: 5 lần")
    q6 = q_arrays(20, np.arange(1, 21) * 50.0)                      # ranh giới dày: cooldown chặn, bộ đếm vẫn tăng
    check(A.sim_counts([q6], interval_k=2, max_trig=10)[0] == 2, "chu kỳ chờ hết thời gian chờ rồi kích hoạt (50 tok/đoạn)")
    q7 = q_arrays(8, pos[:8], fbq=[j == 3 for j in range(8)], elig=[j != 3 for j in range(8)])
    check(A.sim_counts([q7], interval_k=3, max_trig=10, cooldown=0)[0] == 2,
          "chu kỳ đếm lại sau truy vấn tự phát (ranh giới 2 và 6)")
    # START / TrigReason
    q8 = q_arrays(6, pos[:6], ps=[0, 0, 1, 0, 0, 0], wh=[1, 1, 0, 0, 0, 0])
    check(A.sim_counts([q8], lambda q: q["ps"] >= 0.5)[0] == 1, "START kích hoạt ở đoạn có wait/alternatively")
    check(A.sim_counts([q8], lambda q: q["wh"] >= 0.5, full_window=True)[0] == 1, "TrigReason: đoạn 0 (cửa sổ 1 đoạn) không, đoạn 1 có")
    q9 = q_arrays(6, pos[:6], fbq=[j == 1 for j in range(6)], elig=[j != 1 for j in range(6)], wh=[0, 0, 1, 1, 0, 0])
    check(A.sim_counts([q9], lambda q: q["wh"] >= 0.5, full_window=True)[0] == 1 and
          A.sim_counts([{**q9, "wh": np.array([0, 0, 1, 0, 0, 0.0])}], lambda q: q["wh"] >= 0.5, full_window=True)[0] == 0,
          "TrigReason: ngay sau truy vấn cửa sổ chỉ có 1 đoạn -> chưa kích hoạt")
    # ngẫu nhiên: kỳ vọng chính xác = trung bình Monte Carlo có seed
    rng = np.random.default_rng(1)
    qr = q_arrays(40, np.cumsum(rng.integers(30, 300, 40)), elig=rng.random(40) < 0.8)
    for p in (0.0, 1.0, 0.07, 0.3):
        exact = A.random_expect(qr, p)
        mc = A.sim_counts([qr] * 1, lambda q: np.ones(40, bool))[0] if p == 1.0 else None
        sims = []
        r2 = np.random.default_rng(7)
        for _ in range(20000):
            draws = r2.random(40) < p
            sims.append(A.sim_counts([qr], lambda q, d=draws: d)[0])
        ok = abs(exact - np.mean(sims)) < 0.03 and (mc is None or abs(exact - mc) < 1e-12)
        check(ok, f"ngẫu nhiên p={p}: kỳ vọng {exact:.4f} vs Monte Carlo (seed 7) {np.mean(sims):.4f}")
    # luật khối của run_agent (chế độ kích hoạt): chỉ chấm đoạn trong khối 768 token dừng vì đủ độ dài, chưa chứa thẻ mở
    # truy vấn; sau một lần kích hoạt khối đếm lại từ điểm cắt
    def q_from(pos_, fbq_, tss_, ds="gpqa", **cols):
        n_ = len(pos_)
        d_ = pd.DataFrame({"group": "g", "j": range(n_), "dataset": ds, "pos_tok": np.asarray(pos_, float),
                           "tss": np.asarray(tss_, float), "followed_by_query": fbq_,
                           "eligible": [not f for f in fbq_], **cols})
        return A._questions(d_, list(cols))[0]
    pz = np.arange(1, 21) * 100.0                                    # 20 ranh giới cách 100 token, không truy vấn
    qa_ = q_from(pz, [False] * 20, [1e6] * 20, s=np.ones(20))
    c_chunk = A.sim_counts([qa_], lambda q: q["s"] >= 1, max_trig=10)[0]
    c_free = A.sim_counts([qa_], lambda q: q["s"] >= 1, max_trig=10, chunk=0)[0]
    check(c_chunk == 3 and c_free == 4, f"khối cuối (dừng vì EOS) không được chấm: 100, 700, 1300 ({c_chunk}; bỏ luật "
                                        f"khối: {c_free})")
    fq = [j == 4 for j in range(20)]
    tq = [1e6] * 5 + [p - 520 for p in pz[5:]]                       # truy vấn tự phát sau đoạn 4, thẻ đóng ở 520
    qb_ = q_from(pz, fq, tq, s=np.ones(20))
    check(A.n_scorable(qb_) == 7, f"lần gọi ngắn hơn một khối không được chấm; lần gọi sau: 600..1200 ({A.n_scorable(qb_)})")
    check(A.sim_counts([qb_], lambda q: q["s"] >= 1, max_trig=10)[0] == 2, "kích hoạt ở 1200 và 1800 (khối đếm lại từ 1200)")
    check(A.sim_counts([q_from(pz, [False] * 20, [1e6] * 20, s=np.ones(20), searches_before=[5] * 20)],
                       lambda q: q["s"] >= 1)[0] == 0 and
          A.sim_counts([q_from(pz, [False] * 20, [1e6] * 20, s=np.ones(20), searches_before=[4] * 20)],
                       lambda q: q["s"] >= 1)[0] == 1, "giới hạn tìm kiếm của GPQA (5) tính cả lần kích hoạt")
    for p in (0.15, 0.6):
        r2 = np.random.default_rng(3)
        sims = [A.sim_counts([qb_], lambda q, d=r2.random(20) < p: d, max_trig=10)[0] for _ in range(20000)]
        ex = A.random_expect(qb_, p, max_trig=10)
        check(abs(ex - np.mean(sims)) < 0.03, f"ngẫu nhiên + luật khối p={p}: kỳ vọng {ex:.4f} vs Monte Carlo "
                                              f"{np.mean(sims):.4f}")
    qs = [qr, q_arrays(20, pos), q5]
    pm, m = A.match_random_p(qs, 1.2)
    check(abs(m - 1.2) < 1e-3, f"match_random_p khớp trung bình (p={pm}, {m:.4f})")
    k, mk = A.match_interval_k(qs, 1.2)
    all_k = {kk: float(A.sim_counts(qs, interval_k=kk).mean()) for kk in range(1, 45)}
    check(abs(mk - 1.2) == min(abs(v - 1.2) for v in all_k.values()), f"match_interval_k chọn k gần nhất (k={k}, {mk:.3f})")


# =========================================================================== calibrate + gate
def build_dev(tmp, job="e1v2-dev-so1", seed=3):
    rng = np.random.default_rng(seed)
    for ds in ["gpqa"] + A.QA4:
        ids = ids_of(ds, "dev")
        recs = []
        for k, i in enumerate(ids):
            n = int(rng.integers(40, 70)) if ds == "gpqa" else int(rng.integers(8, 16))
            q_at = int(rng.integers(3, n - 4)) if (ds != "gpqa" or k % 3 == 0) else None
            recs.append(record(ds, i, paragraphs=trace_v2(rng, n=n, q_at=q_at, sig=1.0 if ds == "gpqa" else 0.6)))
        write_run(tmp, job, f"{ds}.dev.searcho1", recs)
    # bộ khác (không được gộp vào nhóm qa) và một run cũ (không được trộn)
    write_run(tmp, job, "nq.dev.searcho1",
              [record("nq", i, paragraphs=trace_v2(rng, n=10, q_at=4)) for i in ids_of("nq", "dev")])
    write_run(tmp, "e1-dev", "gpqa.dev.searcho1",
              [record("gpqa", i, paragraphs=trace_v2(rng, n=20, n_ans=19)) for i in ids_of("gpqa", "dev")])


A_KEYS = {"n_questions", "n_boundaries_eligible_mean", "target_triggers", "hedge", "lr", "random_p",
          "random_sim_triggers_mean", "interval_k", "interval_sim_triggers_mean", "start_sim_triggers_mean",
          "trigreason_sim_triggers_mean", "chosen"}


def test_calibrate_gate(tmp):
    print("[5] calibrate / gate: theo nhóm, giao diện A và B, khớp đối chứng, chỉ đoạn chưa trả lời")
    import joblib
    build_dev(tmp)
    out = os.path.join(tmp, "out_cal")
    os.makedirs(out)
    df = quiet(A.load_runs, tmp, ["e1-dev", "e1v2-dev-so1"])[0]
    cal = quiet(A.cmd_calibrate, df, out)[0]
    disk = json.load(open(os.path.join(out, "calibration.json"), encoding="utf-8"))
    check(set(disk) == {"gpqa", "qa", "meta"}, f"khóa cấp 1: {sorted(disk)}")
    check(all(set(disk[g]) == A_KEYS for g in ("gpqa", "qa")), "mỗi nhóm có đúng các khóa của giao diện A")
    check(all(set(disk[g]["hedge"]) == {"score", "tau", "percentile", "sim_triggers_mean"} for g in ("gpqa", "qa")),
          "khóa của hedge")
    check(all(disk[g]["lr"] is None or set(disk[g]["lr"]) == {"tau", "sim_triggers_mean", "gate_file"}
              for g in ("gpqa", "qa")), "khóa của lr")
    check(set(disk["meta"]) == {"cooldown", "max_triggers", "window", "source_jobs"} and disk["meta"]["cooldown"] == 600
          and disk["meta"]["source_jobs"] == ["e1v2-dev-so1"], f"meta: {disk['meta']}")
    check(disk["gpqa"]["n_questions"] == 49 and disk["qa"]["n_questions"] == 80,
          "gpqa = 49 câu dev (không lẫn run cũ e1-dev), qa = 80 câu của đúng bốn bộ (không có nq)")
    for g in ("gpqa", "qa"):
        c = disk[g]
        tgt = (c["lr"] if c["chosen"] == "lr" else c["hedge"])["sim_triggers_mean"]
        check(abs(c["random_sim_triggers_mean"] - tgt) < 1e-3 and 0 < c["random_p"] <= 1,
              f"{g}: ngẫu nhiên khớp biến thể được chọn ({c['random_sim_triggers_mean']:.3f} vs {tgt:.3f}, p={c['random_p']})")
        check(isinstance(c["interval_k"], int) and c["interval_k"] >= 1, f"{g}: interval_k nguyên >= 1 ({c['interval_k']})")
        check(c["score"] if False else c["hedge"]["score"] in ("h_epi", "hvr") and c["chosen"] in ("hedge", "lr"),
              f"{g}: score / chosen hợp lệ ({c['hedge']['score']}, {c['chosen']})")
    # tau = phân vị của điểm trên các đoạn CHƯA trả lời; mô phỏng tại tau khớp số ghi trong file
    pf = A.paragraph_frame(df, ("searcho1",), ("dev",), ["gpqa"])
    c = disk["gpqa"]
    sc = c["hedge"]["score"]
    tau = np.percentile(pf[~pf.answered][sc], c["hedge"]["percentile"])
    check(abs(tau - c["hedge"]["tau"]) < 1e-9, f"tau tính trên đoạn chưa trả lời ({tau:.4f})")
    check(abs(A.simulate_triggers(pf, sc, tau) - c["hedge"]["sim_triggers_mean"]) < 1e-12, "mô phỏng tại tau khớp")
    grid = json.load(open(os.path.join(out, "calibration_detail.json"), encoding="utf-8"))["gpqa"]["grid"][sc]
    best = min(abs(g["sim_triggers_mean"] - 1.0) for g in grid)
    check(abs(abs(c["hedge"]["sim_triggers_mean"] - 1.0) - best) < 1e-12, "tau chọn ở phân vị cho trung bình gần 1 nhất")
    # giao diện B
    for g in ("gpqa", "qa"):
        p = os.path.join(out, f"gate_lr_{g}.joblib")
        if disk[g]["lr"] is None:
            continue
        b = joblib.load(p)
        check(set(b) == {"model", "features", "tau", "C", "cv_auroc", "group"} and b["group"] == g
              and b["features"] == [f for f in H.FEATURE_ORDER if f in b["features"]]
              and disk[g]["lr"]["gate_file"] == f"gate_lr_{g}.joblib" and abs(b["tau"] - disk[g]["lr"]["tau"]) < 1e-12,
              f"gói cổng {g} đúng giao diện B")
        pol = H.TriggerPolicy(H.TriggerConfig(kind="lr", tau=disk[g]["lr"]["tau"], lr_model_path=p))
        row = pf.iloc[0].to_dict()
        s = pol.score({k: row[k] for k in b["features"]}, 0, pol.rng_for("x"))
        check(0.0 <= s <= 1.0, f"TriggerPolicy nạp được gói cổng {g} (điểm {s:.3f})")
    # gate: chỉ đoạn chưa trả lời, GroupKFold theo câu (mỗi câu chỉ ở một fold)
    pfq = A.paragraph_frame(df, ("searcho1",), ("dev",), A.QA4)
    info = A.fit_gate(pfq)
    check(info is not None and info["n_par"] == int((~pfq.answered).sum()) and set(info["oof"].index) ==
          set(pfq[~pfq.answered].index), "cổng học trên đúng các đoạn chưa trả lời (OOF căn theo chỉ số)")
    check(set(info["cv_auroc_by_dataset"]) == set(A.QA4), f"AUROC ngoài túi theo từng bộ: {info['cv_auroc_by_dataset']}")
    summ = quiet(A.cmd_gate, df, out)[0]
    check(set(summ) == {"gpqa", "qa"} and all(summ[g] is None or "cv_auroc" in summ[g] for g in summ),
          "gate_summary theo nhóm")


def test_choice_rules():
    print("[6] quy tắc chọn: hvr hơn h_epi -> hvr; hòa -> h_epi; lr chỉ khi hơn >= 0.02")
    rng = np.random.default_rng(5)
    rows = []
    for q in range(30):
        n = 20
        q_at = int(rng.integers(3, 15))
        for j, p in enumerate(trace_v2(rng, n=n, q_at=q_at, sig=0.0)):
            p.update(hvr=10.0 if j == q_at else float(rng.random()), h_epi=float(rng.random()) * 10)
            rows.append({**p, "dataset": "gpqa", "id": str(q), "group": f"gpqa:{q}", "j": j, "job": "x", "run": "r",
                         "eligible": (not p["answered"]) and (not p["followed_by_query"]),
                         "pos_tok": p["rel_pos"] * 20480, "tss": float(p["tok_since_search"]), "par_format": "v2"})
    pf = pd.DataFrame(rows)
    r, _ = A.calibrate_group(pf, "gpqa")
    check(r["hedge"]["score"] == "hvr" and r["chosen"] == "hedge" and r["lr"] is None, "hvr có AUROC cao hơn -> chọn hvr")
    pf2 = pf.assign(hvr=pf.h_epi)
    r2, d2 = A.calibrate_group(pf2, "gpqa")
    check(r2["hedge"]["score"] == "h_epi", "hòa AUROC -> h_epi")
    best = d2["auroc_scorable"]["h_epi"]
    oof = pd.Series(np.linspace(0.0, 1.0, len(pf2)), index=pf2.index)
    lo = {"oof": oof, "tau": 0.9, "cv_auroc": best + 0.019, "C": 1.0}
    hi = {"oof": oof, "tau": 0.9, "cv_auroc": best + 0.021, "C": 1.0}
    r3, _ = A.calibrate_group(pf2, "gpqa", gate=lo)
    r4, _ = A.calibrate_group(pf2, "gpqa", gate=hi)
    check(r3["chosen"] == "hedge" and r4["chosen"] == "lr", "lr chỉ được chọn khi AUROC ngoài túi hơn >= 0.02")
    check(abs(r4["random_sim_triggers_mean"] - r4["lr"]["sim_triggers_mean"]) < 1e-3,
          "khi chọn lr, đối chứng ngẫu nhiên khớp số lần kích hoạt của lr")


# =========================================================================== signal + fig1
def test_signal_fig1(tmp):
    print("[7] signal: dev / test tách riêng, qa = đúng bốn bộ, H3 chỉ đoạn chưa trả lời; fig1 + H2")
    rng = np.random.default_rng(11)
    job = "e1-sig"
    for part in ("dev", "test"):
        for ds in ["gpqa"] + A.QA4:
            ids = ids_of(ds, part)[:15]
            recs = []
            for k, i in enumerate(ids):
                wrong = k % 3 == 0
                pars = [para(j, h_epi=float(rng.exponential(5.0)) + (10.0 if wrong else 0.0), para_words=40)
                        for j in range(6)]
                fig = {w: int(rng.integers(5, 10)) for w in H.FIG1_WORDS}
                recs.append(record(ds, i, correct=not wrong, paragraphs=pars, fig1=fig))
            write_run(tmp, job, f"{ds}.{part}.direct", recs)
            so = [record(ds, i, paragraphs=trace_v2(rng, n=20, q_at=8), fig1={w: 2 for w in H.FIG1_WORDS}) for i in ids]
            write_run(tmp, job, f"{ds}.{part}.searcho1", so)
    write_run(tmp, job, "aime.dev.direct",          # bộ toán: không được gộp vào nhóm qa của H1
              [record("aime", str(i), correct=False, paragraphs=[para(0, h_epi=99.0)]) for i in range(12)])
    df = quiet(A.load_runs, tmp, [job])[0]
    out = os.path.join(tmp, "out_sig")
    os.makedirs(out)
    res = quiet(A.cmd_signal, df, out)[0]
    check("H1_dev_gpqa_h_epi" in res and "H1_test_gpqa_h_epi" in res and "H3_dev_qa_h_epi" in res
          and "H3_test_qa_h_epi" in res, "khóa tách dev / test và nhóm")
    check(res["H1_dev_qa_h_epi"]["n"] == 60, f"H1 qa chỉ gồm bốn bộ hỏi đáp (60 câu, không có AIME): "
                                             f"{res['H1_dev_qa_h_epi']['n']}")
    check(res["H1_dev_gpqa_h_epi"]["auroc"] > 0.8, "H1: câu sai có mật độ do dự cao -> AUROC cao")
    pf = A.paragraph_frame(df, ("searcho1",), ("dev",), ["gpqa"])
    h3 = res["H3_dev_gpqa_h_epi"]
    check(h3["n_par"] == int((~pf.answered).sum()) and h3["n_questions"] == 15 and len(h3["ci"]) == 2,
          f"H3 chỉ trên đoạn chưa trả lời, KTC theo cụm câu ({h3['n_par']} đoạn)")
    check("H3all_dev_gpqa_h_epi" in res and res["H3all_dev_gpqa_h_epi"]["n_par"] == len(pf), "H3all (mọi đoạn) chỉ để đối chiếu")
    check(set(res["redirect_dev"]) >= {"gpqa", "qa", "hint_compliance_dev"}, "có số liệu cho quy tắc chuyển hướng (dev)")
    ev = pd.read_csv(os.path.join(out, "event_study.csv"))
    check(set(ev.part) == {"dev", "test"} and set(ev.anchors) == {"eligible", "all"}, "event study theo phần / mốc")
    t, h2 = quiet(A.cmd_fig1, df, out)[0]
    check(set(h2) == {"dev", "test"} and h2["dev"]["n_pairs"] == 15, "H2 ghép theo id trong từng phần")
    w = h2["dev"]["words"]["perhaps"]
    check(w["p_greater"] < 0.01 and w["n_direct_higher"] == 15 and "p_greater_holm" in w,
          f"H2: Direct > Search-o1 ở mọi câu -> p một phía nhỏ ({w['p_greater']:.5f})")
    check(os.path.exists(os.path.join(out, "h2_wilcoxon.json")), "ghi h2_wilcoxon.json")


# =========================================================================== compare (E4)
def test_compare(tmp):
    print("[8] compare: họ xác nhận 4 phép (Holm), QA gộp ghép theo (dataset, id), câu chung, nhánh mô tả, bảng nhánh")
    job = "e4-all"
    g = ids_of("gpqa", "test")
    arms = {"searcho1": set(g[:80]), "hedge": set(g[:90]), "random": set(g[:50]), "interval": set(g[:85])}
    for arm, good in arms.items():
        ids = g[:100] if arm == "random" else g
        extra = {"n_trig": 2, "n_trig_fail": 1, "search_count": 3} if arm != "searcho1" else {"search_count": 1}
        write_run(tmp, job, f"gpqa.test.{arm}", [record("gpqa", i, correct=i in good, **extra) for i in ids])
    for ds in A.QA4:
        q = ids_of(ds, "test")
        good = {"searcho1": set(q[:40]), "hedge": set(q[:45] if ds == "bamboogle" else q[:40]), "random": set(q[:30])}
        for arm, gs in good.items():
            extra = {"n_trig": 1, "search_count": 2} if arm != "searcho1" else {"search_count": 1}
            write_run(tmp, job, f"{ds}.test.{arm}", [record(ds, i, correct=i in gs, **extra) for i in q])
    df = quiet(A.load_runs, tmp, [job])[0]
    out = os.path.join(tmp, "out_cmp")
    os.makedirs(out)
    res, log = quiet(A.cmd_compare, df, out)
    fam = res["family"].set_index(["group", "ref"])
    check(len(res["family"]) == 4 and set(res["family"].arm) == {"hedge"}, "đúng 4 phép xác nhận, đều là hedge")
    r = fam.loc[("gpqa", "searcho1")]
    # random chỉ có 100/149 câu -> cả hai phép của GPQA dùng 100 câu có ở mọi nhánh của họ (Search-o1, hedge, random)
    check(r.n == 100 and r.n_arm == 149 and r.gained == 10 and r.lost == 0
          and abs(r.mcnemar_p - 2 * 0.5 ** 10) < 1e-12,
          f"GPQA hedge vs Search-o1: 100 cặp chung, +10/-0, p McNemar chính xác ({r.mcnemar_p:.5f})")
    r = fam.loc[("gpqa", "random")]
    check(r.n == 100 and not r.complete and "random có 100/149" in log, "đối chứng chưa đủ câu: so trên câu chung + cảnh báo")
    check("interval có" not in log and "hedge có" not in log, "chỉ cảnh báo nhánh thật sự thiếu câu")
    r = fam.loc[("qa", "searcho1")]
    check(r.n == 320 and r.gained == 5 and r.lost == 0, f"QA gộp ghép theo (dataset, id): 320 cặp, +5 ({r.n}, {r.gained})")
    p = res["family"].mcnemar_p.to_numpy()
    check(np.allclose(res["family"].mcnemar_p_holm.to_numpy(), A.holm(p)), "Holm chỉ trên 4 phép xác nhận")
    check(abs(fam.loc[("gpqa", "searcho1")]["diff"] - 10 / 100) < 1e-12, "hiệu độ chính xác = hedge - Search-o1")
    desc = res["descriptive"]
    check("interval" in set(desc.arm) and "interval" not in set(res["family"].arm),
          "nhánh chu kỳ chỉ ở bảng mô tả (không vào họ Holm)")
    arms_t = res["arms"].set_index(["group", "tag"])
    h = arms_t.loc[("gpqa", "hedge")]
    check(h.hint_compliance == 0.5 and h.trig_per_q == 2 and h.n == 100 and h.n_own == 149 and h.complete,
          f"bảng nhánh: tuân thủ gợi ý = (n_trig - n_trig_fail) / n_trig = {h.hint_compliance}; "
          f"số liệu trên {h.n} câu có ở mọi nhánh")
    check(arms_t.loc[("gpqa", "interval")].n == 100 and abs(arms_t.loc[("gpqa", "interval")].acc - 0.85) < 1e-12,
          "nhánh mô tả cũng tính trên các câu có ở mọi nhánh")
    check(h.wilcoxon_searches_p < 1e-6 and "wilcoxon_tokens_p" in arms_t.columns, "Wilcoxon số lần tìm / token so với Search-o1")
    check(arms_t.loc[("gpqa", "random")].complete == False, "bảng nhánh đánh dấu run chưa đủ")  # noqa: E712
    check(set(res["rate"]) == {"gpqa", "qa"}, "kiểm tra khớp số lần kích hoạt hedge vs random")
    for fn in ("e4_confirmatory.csv", "e4_arms.csv", "compare_vs_searcho1.csv", "e4_summary.json"):
        check(os.path.exists(os.path.join(out, fn)), f"ghi {fn}")


# =========================================================================== e3
def branch(ds, qid, boundary, condition, sample, correct, valid=True, score_key="h_epi", metric=None, **kw):
    m = metric or {"em": int(correct), "acc": int(correct), "f1": float(correct), "math_equal": int(correct),
                   "is_valid_answer": valid}
    r = {"id": str(qid), "dataset": ds, "boundary": boundary, "condition": condition, "sample": sample,
         "score_key": score_key, "score": 1.0, "para_i": 3, "abs_end": 500, "pred": "A" if valid else "", "metric": m,
         "correct": float(correct), "valid": valid, "gen_tokens": 900, "search_count": 1,
         "n_trig": 1 if condition == "force" else 0, "n_trig_fail": 0, "finish": "eos", "time_sec": 1.0,
         "prefix_tokens": 400, "prefix_searches": 0}
    r.update(kw)
    return r


def test_e3(tmp):
    print("[9] e3: chỉ job được chọn (bỏ pilot, bỏ branches_stale), 4 ô, Delta theo câu trung bình mẫu, back-off, p +1")
    res_dir = os.path.join(tmp, "e3root")
    gq, bq = ids_of("gpqa", "dev")[:10], ids_of("bamboogle", "dev")[:6]
    rows = []
    for i in gq:            # mẫu 0: chỉ high/force đúng; mẫu 1: mọi nhánh sai -> Delta = 0.5
        for s in (0, 1):
            for b, c in A.E3_CELLS:
                rows.append(branch("gpqa", i, b, c, s, correct=(s == 0 and (b, c) == ("high", "force")),
                                   valid=not (i == gq[0] and s == 0 and (b, c) == ("high", "cont"))))
    write_run(res_dir, "e3-dev", "gpqa.dev.e3", rows, fname="branches.jsonl")
    rows = [branch("bamboogle", i, b, c, s, correct=((b, c) == ("low", "force")))
            for i in bq for s in (0, 1) for b, c in A.E3_CELLS]            # Delta = -1
    write_run(res_dir, "e3-dev", "bamboogle.dev.e3", rows, fname="branches.jsonl")
    write_run(res_dir, "e3-dev", "gpqa.dev.e3", [branch("gpqa", i, "high", "cont", 0, True) for i in gq],
              fname="branches_stale.jsonl")
    write_run(res_dir, "pilot-e3", "gpqa.dev.e3", [branch("gpqa", i, b, c, 0, b == "low") for i in gq
                                                    for b, c in A.E3_CELLS], fname="branches.jsonl")
    write_run(res_dir, "e1-dev", "gpqa.dev.direct", [record("gpqa", i, correct=(i == gq[0])) for i in gq])
    out = os.path.join(tmp, "out_e3")
    os.makedirs(out)
    res = quiet(A.cmd_e3, res_dir, out)[0]
    sc = res["scopes"]
    check(res["n_branches"] == 10 * 8 + 6 * 8, f"chỉ đọc branches.jsonl của job không phải pilot ({res['n_branches']} nhánh)")
    check(abs(sc["gpqa"]["raw"]["interaction"][0] - 0.5) < 1e-12 and abs(sc["qa"]["raw"]["interaction"][0] + 1) < 1e-12,
          "Delta theo câu = trung bình các mẫu (gpqa 0.5, qa -1)")
    check(abs(sc["all"]["raw"]["interaction"][0] - (10 * 0.5 - 6) / 16) < 1e-12 and sc["all"]["raw"]["n_questions"] == 16,
          "phạm vi all gộp mọi câu dev, khóa (dataset, id)")
    cells = sc["gpqa"]["raw"]["cells"]
    check(abs(cells["high_force"][0] - 0.5) < 1e-12 and abs(cells["high_cont"][0]) < 1e-12 and len(cells) == 4,
          "bảng 4 ô (ranh giới x nhánh)")
    check(abs(sc["gpqa"]["backoff"]["interaction"][0] - 0.45) < 1e-12,
          "back-off: nhánh không có đáp án lấy đáp án Direct dev (đúng) -> Delta gpqa 0.45")
    p = sc["gpqa"]["raw"]["perm_p"]
    check(0 < p < 0.01, f"p hoán vị đổi dấu có +1, không bằng 0 ({p:.5f})")
    check(os.path.exists(os.path.join(out, "e3_result.json")) and os.path.exists(os.path.join(out, "e3_cells.csv")),
          "ghi e3_result.json và e3_cells.csv")
    # bộ toán chấm bằng math_equal (kể cả khi trường correct của dòng ghi sai)
    write_run(res_dir, "e3-math", "math500.dev.e3",
              [branch("math500", "1", "high", "force", 0, False, metric={"em": 0, "math_equal": 1})],
              fname="branches.jsonl")
    b = A.load_branches(res_dir, ["e3-math"])
    check(b.correct.iloc[0] == 1.0, "bộ toán: correct = math_equal")
    # nhiều score_key / nhiều run cho cùng bộ dữ liệu: báo lỗi thay vì trộn
    write_run(res_dir, "e3-keys", "gpqa.dev.e3", [branch("gpqa", gq[0], "high", "force", 0, True),
                                                  branch("gpqa", gq[0], "high", "force", 0, False, score_key="hvr")],
              fname="branches.jsonl")
    try:
        A.load_branches(res_dir, ["e3-keys"])
        check(False, "nhiều score_key phải báo lỗi")
    except A.AnalysisError:
        check(True, "nhiều score_key -> AnalysisError")
    check(len(A.load_branches(res_dir, ["e3-keys"], score_key="hvr")) == 1, "--score_key lọc đúng")
    write_run(res_dir, "e3-two", "gpqa.dev.e3", [branch("gpqa", gq[0], "high", "force", 0, True)], fname="branches.jsonl")
    write_run(res_dir, "e3-two", "gpqa.branch.h_epi", [branch("gpqa", gq[1], "high", "force", 0, True)],
              fname="branches.jsonl")
    try:
        A.load_branches(res_dir, ["e3-two"])
        check(False, "hai run E3 cho cùng bộ phải báo lỗi")
    except A.AnalysisError:
        check(True, "hai run E3 cho cùng bộ dữ liệu -> AnalysisError")
    # cùng run ở hai job (job chạy tiếp): chỉ dùng file của job sau, dòng cũ (đã chuyển sang stale) không quay lại
    write_run(res_dir, "e3-a", "gpqa.dev.e3", [branch("gpqa", i, "high", "force", 0, False) for i in gq[:4]],
              fname="branches.jsonl")
    write_run(res_dir, "e3-b", "gpqa.dev.e3", [branch("gpqa", i, "high", "force", 0, True) for i in gq[:2]],
              fname="branches.jsonl")
    b, log = quiet(A.load_branches, res_dir, ["e3-a", "e3-b"])
    check(len(b) == 2 and set(b.job) == {"e3-b"} and b.correct.all() and "chỉ dùng bản của e3-b" in log,
          "run có ở nhiều job: chỉ dùng job sau, không trộn")
    # tên run của plans.e3_plans cho khóa điểm khác: '<ds>.dev.e3-<khóa>' (dòng không ghi score_key)
    row = branch("gpqa", gq[0], "high", "force", 0, True)
    row.pop("score_key")
    write_run(res_dir, "e3-hvr", "gpqa.dev.e3-hvr", [row], fname="branches.jsonl")
    write_run(res_dir, "e3-hvr", "gpqa.dev.direct", [record("gpqa", gq[0])])
    check(list(A.load_branches(res_dir, ["e3-hvr"]).score_key) == ["hvr"], "score_key suy từ tên run 'gpqa.dev.e3-hvr'")
    with open(os.path.join(res_dir, "e3-hvr", "outputs", "gpqa.dev.e3-hvr", "records.jsonl"), "w") as f:
        f.write(json.dumps(record("gpqa", gq[0])) + "\n")
    d = quiet(A.load_runs, res_dir, ["e3-hvr"])[0]
    check(set(d.run) == {"gpqa.dev.direct"}, "load_runs bỏ qua run E3 ('e3', 'e3-<khóa>')")


# =========================================================================== thư mục <run>.cfg-<băm> của kernel
def write_sessions(root, job, run, *started):
    """run_args.json tối giản như kernel_template.write_run_args (chỉ phần 'sessions')."""
    with open(os.path.join(root, job, "outputs", run, "run_args.json"), "w", encoding="utf-8") as f:
        json.dump({"run": run, "sessions": [{"started_utc": s, "resume": "fresh"} for s in started]}, f)


def test_cfg_dirs(tmp):
    print("[11] thư mục '<run>.cfg-<băm>' (kernel chạy lại vì khác cấu hình): cùng run, chọn đúng một thư mục")
    root = os.path.join(tmp, "cfgroot")
    ids = ids_of("gpqa", "test")
    # cùng job: bản cũ không có run_args.json (kernel cũ) và bản .cfg (kernel mới) -> dùng bản .cfg, không trộn
    write_run(root, "e4-a", "gpqa.test.hedge", [record("gpqa", i, correct=False) for i in ids[:30]])
    write_run(root, "e4-a", "gpqa.test.hedge.cfg-0123abcd", [record("gpqa", i, correct=True) for i in ids[:10]])
    write_sessions(root, "e4-a", "gpqa.test.hedge.cfg-0123abcd", "2026-12-02T01:00:00Z")
    df, log = quiet(A.load_runs, root)
    h = df[df.tag == "hedge"]
    check(len(h) == 10 and h.correct.all() and set(df.run) == {"gpqa.test.hedge"}
          and "thư mục gpqa.test.hedge.cfg-0123abcd" in log,
          f"cùng job: chọn bản .cfg (phiên mới hơn bản không có run_args.json), tag vẫn là 'hedge' ({len(h)} dòng)")
    # cả hai có run_args.json: phiên bắt đầu muộn nhất thắng
    write_sessions(root, "e4-a", "gpqa.test.hedge", "2026-12-01T00:00:00Z", "2026-12-03T00:00:00Z")
    h = quiet(A.load_runs, root)[0].query("tag == 'hedge'")
    check(len(h) == 30 and not h.correct.any(), f"cùng job: phiên mới nhất theo run_args.json thắng ({len(h)} dòng)")
    # khác job: job đứng sau thắng (quy tắc cũ), dù phiên cũ hơn
    write_run(root, "e4-b", "gpqa.test.hedge", [record("gpqa", i, correct=True) for i in ids[:5]])
    write_sessions(root, "e4-b", "gpqa.test.hedge", "2026-11-30T00:00:00Z")
    h = quiet(A.load_runs, root)[0].query("tag == 'hedge'")
    check(len(h) == 5 and set(h.job) == {"e4-b"}, "khác job: job đứng sau ưu tiên như trước")
    # E3: '<ds>.dev.e3' và '<ds>.dev.e3.cfg-<băm>' trong cùng job không còn bị coi là hai run E3
    gq = ids_of("gpqa", "dev")[:3]
    write_run(root, "e3-x", "gpqa.dev.e3", [branch("gpqa", i, "high", "force", 0, False) for i in gq],
              fname="branches.jsonl")
    write_run(root, "e3-x", "gpqa.dev.e3.cfg-89abcdef", [branch("gpqa", i, "high", "force", 0, True) for i in gq[:2]],
              fname="branches.jsonl")
    write_sessions(root, "e3-x", "gpqa.dev.e3.cfg-89abcdef", "2026-12-02T00:00:00Z")
    try:
        b, log = quiet(A.load_branches, root, ["e3-x"])
        check(len(b) == 2 and b.correct.all() and set(b.run) == {"gpqa.dev.e3"} and set(b.score_key) == {"h_epi"},
              f"E3: chọn bản .cfg, score_key h_epi, không báo 'nhiều run E3' ({len(b)} nhánh)")
    except A.AnalysisError as e:
        check(False, f"E3 .cfg không được báo lỗi nhiều run: {e}")


# =========================================================================== CLI + make_tex
def test_cli(tmp):
    print("[10] dòng lệnh: mọi lệnh chạy được với --jobs; make_tex.py vẫn dùng được load_runs / apply_backoff")
    py = sys.executable
    env = {**os.environ, "PYTHONUTF8": "1"}
    out = os.path.join(tmp, "out_cli")
    for cmd in ("table", "compare"):
        r = subprocess.run([py, os.path.join(ROOT, "analysis", "analyze.py"), cmd, "--results", tmp, "--jobs", "e4-all",
                            "--out", out], capture_output=True, text=True, env=env, encoding="utf-8", errors="replace")
        check(r.returncode == 0, f"analyze.py {cmd} --jobs e4-all (rc={r.returncode}) {r.stderr[-300:]}")
    r = subprocess.run([py, os.path.join(ROOT, "analysis", "analyze.py"), "e3", "--results", os.path.join(tmp, "e3root"),
                        "--jobs", "e3-keys", "--out", out], capture_output=True, text=True, env=env, encoding="utf-8",
                       errors="replace")
    check(r.returncode == 2 and "score_key" in r.stdout, "e3 mơ hồ: thoát mã 2 kèm thông báo")
    r = subprocess.run([py, os.path.join(ROOT, "analysis", "make_tex.py"), "--results", tmp, "--jobs", "e4-all",
                        "--tex_dir", os.path.join(tmp, "tex"), "--summary", os.path.join(tmp, "tex", "s.json")],
                       capture_output=True, text=True, env=env, encoding="utf-8", errors="replace")
    check(r.returncode == 0, f"make_tex.py chạy được ({r.stderr[-300:]})")


if __name__ == "__main__":
    tmp = tempfile.mkdtemp(prefix="test_analysis_")
    try:
        test_stats()
        test_load_runs(tmp)
        test_paragraph_frame(tmp)
        test_simulation()
        test_calibrate_gate(tmp)
        test_choice_rules()
        test_signal_fig1(tmp)
        test_compare(tmp)
        test_e3(tmp)
        test_cfg_dirs(tmp)
        test_cli(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\nKẾT QUẢ:", "đạt" if not FAILS else f"{len(FAILS)} lỗi")
    sys.exit(1 if FAILS else 0)
