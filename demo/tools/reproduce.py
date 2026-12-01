"""Tái hiện số liệu các thí nghiệm của báo cáo từ bản ghi Kaggle, bằng chính mã phân tích của nhóm (chỉ cần CPU).

  python demo/tools/reproduce.py {e1,gate,calibrate,e2,e3,e4} --out THU_MUC

- Tiến trình in ra màn hình; demo đọc từng dòng theo thời gian thực.
- Kết quả có cấu trúc ghi vào THU_MUC/result.json:
    {"exp", "commands", "sections": [{"title", "columns", "rows": [{"label", "cells": [{"v", "r", "ok"} | null]}]}],
     "notes": [...]}
  "v" là số vừa tính lại, "r" là số in trong báo cáo (thư mục report/, bảng sinh tự động trong report/So_lieu
  và Chương 5), "ok" cho biết hai số có trùng nhau sau khi định dạng như báo cáo hay không.
- Phần sinh văn bản của mô hình cần GPU nên không chạy lại ở đây. Mọi số đều tính từ bản ghi đã tải về.
"""
import argparse
import contextlib
import io
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.dirname(HERE)
sys.path.insert(0, DEMO)
from demo_core import paths  # noqa: E402

sys.path.insert(0, os.path.join(paths.CODE, "analysis"))
RESULTS = os.path.join(paths.CODE, "results")

# Các job dùng trong báo cáo (giống analysis/finalize.sh)
E1_JOBS = ["e1v2-dev-so1", "e1v2-dev-base", "e1v2-2wiki40", "e1v2-gpqa-so1", "e3s-gpqa-base",
           "e1s-qa-bamboogle", "e1s-qa-musique", "e1s-qa-hotpotqa"]
DEV_JOBS = ["e1v2-dev-so1", "e1v2-dev-base"]
E3_JOBS, E3_DIRECT = ["e3s-gpqa-base"], ["e1v2-dev-base"]
E4_JOBS = ["e1v2-gpqa-so1", "e4s-gpqa-hedge", "e4s-gpqa-random"]
FIRST = {"gpqa": 50, "qa": 27}

# ---------------------------------------------------------------- số in trong báo cáo
# E1: report/So_lieu/ch4_gpqa_rows.tex, ch4_qa_rows.tex, ch4_trend_rows.tex
R_E1_GPQA = {"direct": "76.0 [64.0, 88.0]", "stdrag": "74.0 [62.0, 86.0]", "searcho1": "68.0 [56.0, 80.0]"}
R_E1_QA = {"hotpotqa": ("22.2", "44.4"), "2wiki": ("22.2", "44.4"), "musique": ("3.7", "33.3"),
           "bamboogle": ("37.0", "44.4")}
R_E1_TREND = ["−8.0 [−22.0, +6.0] · p = 1.000", "−6.0 [−18.0, +6.0] · p = 1.000", "−2.0 [−16.0, +10.0] · p = 1.000",
              "+22.2 [+7.4, +37.0] · p = 0.188", "+22.2 [+3.7, +40.7] · p = 0.352",
              "+29.6 [+14.8, +48.1] · p = 0.055", "+7.4 [−11.1, +25.9] · p = 1.000"]
# E2: report/So_lieu/ch5_signal_table.tex (H1 GPQA, H1 hỏi đáp, H3 GPQA, H3 hỏi đáp)
R_E2 = {"h_epi": ["0.74 [0.59, 0.87]", "0.72 [0.60, 0.83]", "0.80 [0.60, 0.91]", "0.54 [0.48, 0.59]"],
        "hvr": ["0.74 [0.60, 0.87]", "0.66 [0.55, 0.77]", "0.72 [0.51, 0.87]", "0.52 [0.45, 0.58]"],
        "h_reflect": ["0.68 [0.49, 0.85]", "0.76 [0.63, 0.87]", "0.60 [0.33, 0.81]", "0.58 [0.52, 0.64]"],
        "mean_ent": ["0.75 [0.60, 0.88]", "0.66 [0.53, 0.78]", "0.77 [0.67, 0.87]", "0.71 [0.64, 0.78]"],
        "mean_nll": [None, None, "0.77 [0.64, 0.87]", "0.69 [0.64, 0.76]"],
        "words": ["0.69 [0.52, 0.84]", "0.67 [0.54, 0.80]", None, None],
        "lr": [None, None, "0.68 [0.50, 0.91]", "0.91 [0.88, 0.94]"]}
# Hiệu chỉnh: Mục 5.2.3 của báo cáo (tau = 36.4 ứng với phân vị 95; p = 0.0232; hỏi đáp 0.14 lần ở phân vị 70)
R_CAL = {"tau": "36.4", "pct": "95", "p": "0.0232", "qa_trig": "0.14", "qa_pct": "70"}
# E3: report/So_lieu/ch5_e3_table.tex
R_E3 = {"high": ("50.0", "62.5", "+12.5 [−12.5, +37.5]"), "low": ("50.0", "56.2", "+6.2 [−12.5, +25.0]"),
        "delta": "+6.2 [−12.5, +25.0]", "p": "1.000"}
# E4: report/So_lieu/ch5_e4_table.tex và ch5_cost_table.tex (Search-o1, HedgeGate, ngẫu nhiên)
R_E4_ARMS = {"acc": ("68.0", "72.0", "64.0"), "trig": (None, "0.74", "1.14"), "searches": ("0.30", "1.04", "1.18"),
             "llm_calls": ("1.4", "8.2", "8.8"), "refine_in": ("2 014", "6 723", "7 139"),
             "time": ("897", "1879", "1914"), "tpc": ("7 983", "8 506", "10 597")}
R_E4_TESTS = {"searcho1": "+4.0 [−10.0, +18.0] · p = 0.791 · Holm 0.791",
              "random": "+8.0 [+0.0, +18.0] · p = 0.219 · Holm 0.438"}


# ---------------------------------------------------------------- tiện ích
def log(msg=""):
    print(msg, flush=True)


@contextlib.contextmanager
def quiet():
    """Ẩn phần in chi tiết của mã phân tích; demo chỉ hiện các bước chính."""
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        yield buf


def pct(x):
    return f"{100 * x:.1f}"


def sgn(x):
    return f"{x:+.1f}".replace("-", "−")


def p3(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def ci2(d):
    return f"{d['auroc']:.2f} [{d['ci'][0]:.2f}, {d['ci'][1]:.2f}]"


def th(x):
    return f"{x:,.0f}".replace(",", " ")


def cell(v, r):
    if v is None and r is None:
        return None
    return {"v": v if v is not None else "–", "r": r, "ok": (r is not None and v == r)}


def load_runs(jobs, what):
    import analyze as A
    log(f"Đọc bản ghi {what}: {', '.join(jobs)}")
    with quiet():
        df = A.load_runs(RESULTS, jobs, verbose=False)
    log(f"  → {len(df)} dòng (mỗi dòng là một câu hỏi của một phương pháp)")
    return df


# ---------------------------------------------------------------- E1
def run_e1(out):
    import analyze as A
    import make_tex as M
    df = load_runs(E1_JOBS, "E1 (tập kiểm tra và tập dev)")
    df = A.apply_backoff(df)
    df = M.apply_first(df[df.part == "test"], "test", FIRST)
    log(f"Giữ 50 câu đầu của GPQA và 27 câu đầu mỗi bộ hỏi đáp: còn {len(df)} dòng")
    log("Tính độ chính xác và KTC 95% bằng bootstrap (10 000 lần lặp, seed 2026) …")
    sec_gpqa = {"title": "GPQA · độ chính xác (%) và KTC 95%", "columns": ["Tính lại"], "rows": []}
    for m, name in [("direct", "Suy luận trực tiếp"), ("stdrag", "RAG tiêu chuẩn"), ("searcho1", "Search-o1")]:
        s = df[(df.dataset == "gpqa") & (df.tag == m)]
        mean, (lo, hi) = A.boot_ci(s.correct.values)
        sec_gpqa["rows"].append({"label": f"{name} ({len(s)} câu)",
                                 "cells": [cell(f"{pct(mean)} [{pct(lo)}, {pct(hi)}]", R_E1_GPQA[m])]})
    sec_qa = {"title": "Hỏi đáp nhiều bước · EM (%)", "columns": ["Suy luận trực tiếp", "Search-o1"], "rows": []}
    for ds, name in M.QA:
        cells = []
        for j, m in enumerate(["direct", "searcho1"]):
            s = df[(df.dataset == ds) & (df.tag == m)]
            cells.append(cell(pct(s.em.mean()), R_E1_QA[ds][j]))
        sec_qa["rows"].append({"label": name, "cells": cells})
    log("So sánh ghép cặp: bootstrap ghép cặp, McNemar chính xác, Holm trên 7 phép so sánh …")
    res = M.pair_stats(df)
    sec_tr = {"title": "Hiệu ghép cặp (điểm %) [KTC 95%] · p sau hiệu chỉnh Holm", "columns": ["Tính lại"], "rows": []}
    for (ds, b, a), r, rep in zip(M.FAMILY, res[:len(M.FAMILY)], R_E1_TREND):
        v = f"{sgn(100 * r['diff'])} [{sgn(100 * r['ci'][0])}, {sgn(100 * r['ci'][1])}] · p = {p3(r['p_holm'])}"
        sec_tr["rows"].append({"label": f"{M.DS_VI[ds]} · {M.SHORT[b]} − {M.SHORT[a]}", "cells": [cell(v, rep)]})
    return {"sections": [sec_gpqa, sec_qa, sec_tr],
            "commands": ["python analysis/make_tex.py --jobs <8 job E1> --first gpqa=50 qa=27 --tex_dir <thư mục>"],
            "notes": ["Hiệu chỉnh Holm trên 7 phép so sánh đăng ký trước: 3 trên GPQA, 4 trên hỏi đáp."]}


# ---------------------------------------------------------------- huấn luyện bộ cổng hồi quy logistic
def _gate(df, out):
    import analyze as A
    log("Huấn luyện bộ cổng hồi quy logistic cho từng nhóm (GPQA, hỏi đáp) …")
    log("  20 đặc trưng mỗi ranh giới đoạn · chuẩn hóa · chính quy hóa L2 · trọng số lớp cân bằng")
    log("  kiểm định chéo 5 phần chia theo câu hỏi · chọn C trong {0.01, 0.1, 1, 10}")
    with quiet():
        summ = A.cmd_gate(df, out)
    return summ


def run_gate(out):
    df = load_runs(DEV_JOBS, "tập dev (vết Search-o1 và suy luận trực tiếp)")
    summ = _gate(df, out)
    secs = []
    for g, name, rep in [("gpqa", "GPQA", R_E2["lr"][2]), ("qa", "Hỏi đáp", R_E2["lr"][3])]:
        x = summ.get(g)
        if not x:
            continue
        log(f"  {name}: C tốt nhất = {x['C']}, AUROC ngoài phần = {x['cv_auroc']:.3f}")
        rows = [{"label": f"AUROC khi C = {c}", "cells": [cell(f"{float(a):.3f}", None)]}
                for c, a in sorted(x["cv_by_C"].items(), key=lambda kv: float(kv[0]))]
        rows.append({"label": f"Chọn C = {x['C']} · AUROC ngoài phần [KTC 95%]",
                     "cells": [cell(ci2({"auroc": x["cv_auroc"], "ci": x["cv_auroc_ci"]}), rep)]})
        rows.append({"label": "Số đoạn dương / tổng số đoạn", "cells": [cell(f"{x['n_pos']} / {x['n_par']}", None)]})
        rows.append({"label": "5 hệ số lớn nhất (theo trị tuyệt đối)",
                     "cells": [cell(", ".join(f"{c['feature']} {c['coef']:+.2f}" for c in x["top_coef"]), None)]})
        secs.append({"title": f"{name} · {x['n_questions']} câu dev", "columns": ["Kết quả"], "rows": rows})
    return {"sections": secs, "commands": ["python analysis/analyze.py gate --jobs e1v2-dev-so1 e1v2-dev-base"],
            "notes": ["Nhãn tự giám sát: đoạn được gán nhãn 1 nếu ngay sau nó mô hình tự mở thẻ truy vấn.",
                      "Trên GPQA, AUROC của bộ cổng (0.68) thấp hơn h_epi (0.80), nên E4 dùng h_epi."]}


# ---------------------------------------------------------------- hiệu chỉnh ngưỡng
def run_calibrate(out):
    import analyze as A
    df = load_runs(DEV_JOBS, "tập dev")
    _gate(df, out)                       # bộ cổng cần có trước khi hiệu chỉnh biến thể hồi quy logistic
    log("Mô phỏng ngoại tuyến bộ kích hoạt trên vết Search-o1 của tập dev …")
    log("  thử τ ở các phân vị 70–99 của điểm h_epi; mục tiêu: trung bình khoảng 1 lần kích hoạt mỗi câu")
    log("  áp đủ điều kiện: cửa sổ 2 đoạn, chờ 600 token, tối đa 3 lần, chưa viết đáp án (mất khoảng 30 giây)")
    t0 = time.time()
    with quiet():
        res = A.cmd_calibrate(df, out)
    log(f"  xong sau {time.time() - t0:.0f} giây")
    g, q = res["gpqa"], res["qa"]
    sec_g = {"title": f"GPQA · {g['n_questions']} câu dev", "columns": ["Tính lại"], "rows": [
        {"label": "Ngưỡng τ của h_epi (từ trên 1 000 từ)", "cells": [cell(f"{g['hedge']['tau']:.1f}", R_CAL["tau"])]},
        {"label": "Phân vị tương ứng", "cells": [cell(f"{g['hedge']['percentile']:.0f}", R_CAL["pct"])]},
        {"label": "Số lần kích hoạt mô phỏng mỗi câu", "cells": [cell(f"{g['hedge']['sim_triggers_mean']:.2f}", None)]},
        {"label": "Xác suất p của đối chứng ngẫu nhiên", "cells": [cell(f"{g['random_p']:.4f}", R_CAL["p"])]},
        {"label": "Biến thể được chọn", "cells": [cell({"hedge": "h_epi", "lr": "hồi quy logistic"}.get(g["chosen"], g["chosen"]), None)]}]}
    sec_q = {"title": f"Hỏi đáp · {q['n_questions']} câu dev", "columns": ["Tính lại"], "rows": [
        {"label": "Lần kích hoạt mỗi câu của h_epi ở ngưỡng thấp nhất", "cells": [cell(f"{q['hedge']['sim_triggers_mean']:.2f}", R_CAL["qa_trig"])]},
        {"label": "Ngưỡng thấp nhất của lưới (phân vị)", "cells": [cell(f"{q['hedge']['percentile']:.0f}", R_CAL["qa_pct"])]}]}
    return {"sections": [sec_g, sec_q], "commands": ["python analysis/analyze.py calibrate --jobs e1v2-dev-so1 e1v2-dev-base"],
            "notes": ["Trên hỏi đáp, h_epi gần như không kích hoạt, nên E4 chỉ chạy trên GPQA.",
                      "Ngưỡng được cố định trên tập dev trước khi chạy tập kiểm tra."]}


# ---------------------------------------------------------------- E2
def run_e2(out):
    import analyze as A
    df = load_runs(DEV_JOBS, "tập dev")
    log("H1: AUROC mức câu, dự đoán câu trả lời sai từ vết suy luận trực tiếp …")
    log("H3: AUROC mức đoạn, dự đoán đoạn đứng ngay trước một truy vấn tự phát trên vết Search-o1 …")
    log("  KTC 95% bằng bootstrap theo câu hỏi")
    with quiet():
        sig = A.cmd_signal(df, out)
    summ = _gate(df, out)
    feats = [("h_epi", "h_epi (do dự nhận thức)"), ("hvr", "HVR"), ("h_reflect", "h_ref (phản tư)"),
             ("mean_ent", "Entropy trung bình"), ("mean_nll", "NLL trung bình"), ("words", "Độ dài vết (mốc)")]
    sec = {"title": "AUROC [KTC 95%] trên tập dev", "columns": ["H1 GPQA", "H1 hỏi đáp", "H3 GPQA", "H3 hỏi đáp"], "rows": []}
    for k, name in feats:
        cells = []
        for j, key in enumerate([f"H1_dev_gpqa_{k}", f"H1_dev_qa_{k}", f"H3_dev_gpqa_{k}", f"H3_dev_qa_{k}"]):
            d = sig.get(key)
            v = ci2(d) if d and d.get("auroc") is not None and not math.isnan(d["auroc"]) else None
            cells.append(cell(v, R_E2[k][j]))
        sec["rows"].append({"label": name, "cells": cells})
    lr = [None, None] + [cell(ci2({"auroc": summ[g]["cv_auroc"], "ci": summ[g]["cv_auroc_ci"]}), R_E2["lr"][2 + i])
                         for i, g in enumerate(["gpqa", "qa"])]
    sec["rows"].append({"label": "Hồi quy logistic (ngoài phần)", "cells": lr})
    hg, hq = sig.get("H3_dev_gpqa_h_epi", {}), sig.get("H3_dev_qa_h_epi", {})
    return {"sections": [sec], "commands": ["python analysis/analyze.py signal --jobs e1v2-dev-so1 e1v2-dev-base"],
            "notes": [f"Số đoạn dương / tổng số đoạn ở H3: GPQA {hg.get('n_pos')}/{hg.get('n_par')}, "
                      f"hỏi đáp {hq.get('n_pos')}/{hq.get('n_par')}.",
                      "AUROC 0.5 tương đương đoán ngẫu nhiên."]}


# ---------------------------------------------------------------- E3
def run_e3(out):
    import analyze as A
    log(f"Đọc các nhánh rẽ của E3: {', '.join(E3_JOBS)} (đáp án suy luận trực tiếp: {', '.join(E3_DIRECT)})")
    log("Tính độ đúng từng ô, hiệu force − cont và hiệu ứng tương tác Δ …")
    log("  KTC 95% bằng bootstrap theo câu hỏi · p bằng kiểm định hoán vị đổi dấu")
    with quiet():
        res = A.cmd_e3(RESULTS, out, E3_JOBS, None, E3_DIRECT)
    raw = res["scopes"]["gpqa"]["raw"]
    c = raw["cells"]

    def gain(g):
        return f"{sgn(100 * g[0])} [{sgn(100 * g[1][0])}, {sgn(100 * g[1][1])}]"

    sec = {"title": f"{raw['n_questions']} câu GPQA dev · độ đúng (%)", "columns": ["cont", "force", "force − cont [KTC 95%]"],
           "rows": [{"label": "Ranh giới cao (h_epi lớn nhất)", "cells": [cell(pct(c["high_cont"][0]), R_E3["high"][0]),
                     cell(pct(c["high_force"][0]), R_E3["high"][1]), cell(gain(raw["gain_high"]), R_E3["high"][2])]},
                    {"label": "Ranh giới thấp (dưới trung vị)", "cells": [cell(pct(c["low_cont"][0]), R_E3["low"][0]),
                     cell(pct(c["low_force"][0]), R_E3["low"][1]), cell(gain(raw["gain_low"]), R_E3["low"][2])]}]}
    sec2 = {"title": "Hiệu ứng tương tác", "columns": ["Tính lại"], "rows": [
        {"label": "Δ (điểm %) [KTC 95%]", "cells": [cell(gain(raw["interaction"]), R_E3["delta"])]},
        {"label": "p (hoán vị đổi dấu)", "cells": [cell(p3(raw["perm_p"]), R_E3["p"])]}]}
    return {"sections": [sec, sec2], "commands": ["python analysis/analyze.py e3 --jobs e3s-gpqa-base --direct_jobs e1v2-dev-base"],
            "notes": ["Δ = (force − cont) ở ranh giới cao trừ (force − cont) ở ranh giới thấp.",
                      "Mỗi nhánh chỉ có một mẫu, nên E3 mang tính thăm dò."]}


# ---------------------------------------------------------------- E4
def run_e4(out):
    import analyze as A
    df = load_runs(E4_JOBS, "E4 (tập kiểm tra GPQA)")
    log("So ba nhánh trên các câu mà mọi nhánh đều có …")
    log("  bootstrap ghép cặp · McNemar chính xác · Holm trên 2 phép so sánh xác nhận đã chạy")
    with quiet():
        r = A.cmd_compare(df, out)
    arms = {row["tag"]: row for _, row in r["arms"].iterrows() if row["group"] == "gpqa"}
    fam = [row for _, row in r["family"].iterrows() if row["group"] == "gpqa"]
    ps = [float(x["mcnemar_p"]) for x in fam]
    order, adj, run_max = sorted(range(len(ps)), key=lambda i: ps[i]), [None] * len(ps), 0.0
    for rank, i in enumerate(order):                     # Holm trên các phép so sánh đã chạy (như báo cáo)
        run_max = max(run_max, (len(ps) - rank) * ps[i])
        adj[i] = min(1.0, run_max)
    tags = ["searcho1", "hedge", "random"]
    n = int(arms["hedge"]["n"])

    def line(label, key, f):
        return {"label": label, "cells": [cell(f(arms[t]) if not (key == "trig" and t == "searcho1") else None,
                                               R_E4_ARMS[key][i]) for i, t in enumerate(tags)]}

    sec = {"title": f"{n} câu GPQA (tập kiểm tra) · từng nhánh", "columns": ["Search-o1", "HedgeGate", "Ngẫu nhiên"], "rows": [
        line("Độ chính xác (%)", "acc", lambda a: pct(a["acc"])),
        line("Kích hoạt mỗi câu", "trig", lambda a: f"{a['trig_per_q']:.2f}"),
        line("Lần tìm mỗi câu", "searches", lambda a: f"{a['searches']:.2f}"),
        line("Lời gọi mô hình mỗi câu", "llm_calls", lambda a: f"{a['llm_calls']:.1f}"),
        line("Token vào Reason-in-Documents", "refine_in", lambda a: th(a["refine_prompt_tokens"])),
        line("Thời gian trung vị (giây)", "time", lambda a: f"{a['time_sec']:.0f}"),
        line("Token trên mỗi câu đúng (TPC)", "tpc", lambda a: th(a["tpc"]))]}
    tests = []
    for x, ph in zip(fam, adj):
        v = (f"{sgn(100 * x['diff'])} [{sgn(100 * x['ci_lo'])}, {sgn(100 * x['ci_hi'])}] · p = {p3(float(x['mcnemar_p']))}"
             f" · Holm {p3(ph)}")
        name = {"searcho1": "HedgeGate − Search-o1", "random": "HedgeGate − ngẫu nhiên"}[x["ref"]]
        tests.append({"label": name, "cells": [cell(v, R_E4_TESTS[x["ref"]])]})
    sec2 = {"title": "So sánh xác nhận · hiệu (điểm %) [KTC 95%]", "columns": ["Tính lại"], "rows": tests}
    return {"sections": [sec, sec2], "commands": ["python analysis/analyze.py compare --jobs e1v2-gpqa-so1 e4s-gpqa-hedge e4s-gpqa-random"],
            "notes": ["Báo cáo hiệu chỉnh Holm trên 2 phép so sánh đã chạy. Lệnh compare in thêm p theo thiết kế ban đầu 4 phép."]}


RUNNERS = {"e1": run_e1, "gate": run_gate, "calibrate": run_calibrate, "e2": run_e2, "e3": run_e3, "e4": run_e4}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("exp", choices=list(RUNNERS))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    os.chdir(paths.CODE)
    t0 = time.time()
    res = RUNNERS[a.exp](a.out)
    cells = [c for s in res["sections"] for r in s["rows"] for c in r["cells"] if c and c["r"] is not None]
    res.update({"exp": a.exp, "n_checked": len(cells), "n_ok": sum(c["ok"] for c in cells),
                "seconds": round(time.time() - t0, 1)})
    with open(os.path.join(a.out, "result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    log(f"Xong sau {res['seconds']} giây · {res['n_ok']}/{res['n_checked']} số trùng với báo cáo")


if __name__ == "__main__":
    main()
