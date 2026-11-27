"""Sinh các bảng LaTeX của Chương 5 (E2, E3, E4, chi phí) từ tệp kết quả của analyze.py, không chép số bằng tay.

  python analysis/analyze.py signal --jobs e1v2-dev-so1 e1v2-dev-base --out analysis/out
  python analysis/analyze.py gate --jobs e1v2-dev-so1 --out analysis/out
  python analysis/analyze.py e3 --jobs e3r-gpqa --out analysis/out
  python analysis/analyze.py compare --jobs e1v2-gpqa-so1 e4r-gpqa-hedge e4r-gpqa-random --out analysis/out
  python analysis/make_tex_ch5.py --out_dir analysis/out --tex_dir ../report/So_lieu --direct_acc 0.xx

Mỗi tệp là một môi trường table hoàn chỉnh (chèn bằng \\input). Ô thiếu dữ liệu ghi \\chokq{...}.
Phạm vi thu gọn (26/11/2026): E3 chỉ GPQA dev; E4 chỉ GPQA test với hai nhánh của phép so sánh xác nhận.
"""
import argparse
import csv
import json
import math
import os

FEATS = [("h_epi", "$h_{\\text{epi}}$ (do dự nhận thức)"), ("hvr", "HVR"), ("h_reflect", "$h_{\\text{ref}}$ (phản tư)"),
         ("mean_ent", "Entropy trung bình"), ("mean_nll", "NLL trung bình")]


def ck(w="số"):
    return "\\chokq{" + w + "}"


def f3(x):
    return "--" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{x:.3f}"


def pct(x, d=1):
    return "--" if x is None or (isinstance(x, float) and math.isnan(x)) else f"{100 * x:.{d}f}"


def sgn(x):
    return f"{x:+.1f}".replace("-", "$-$")


def fmt_p(p):
    return "$<$0.001" if p < 0.001 else f"{p:.3f}"


def auc_cell(d):
    if not d or d.get("auroc") is None or (isinstance(d["auroc"], float) and math.isnan(d["auroc"])):
        return ck()
    ci = d.get("ci")
    if ci and all(c is not None for c in ci):
        return f"\\makecell{{{d['auroc']:.2f}\\\\{{[{ci[0]:.2f}, {ci[1]:.2f}]}}}}"
    return f"{d['auroc']:.2f}"


def load_json(p):
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def load_csv(p):
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def num(r, k):
    try:
        v = float(r.get(k, ""))
        return v
    except (TypeError, ValueError):
        return float("nan")


# ------------------------------------------------------------------------------- E2
def signal_table(sig, gate):
    sig = sig or {}

    def h1(scope, feat):
        return sig.get(f"H1_dev_{scope}_{feat}")

    def h3(scope, feat):
        return sig.get(f"H3_dev_{scope}_{feat}")

    rows = []
    has_h1 = any(k.startswith("H1_dev_") for k in sig)

    def cell1(d):   # H1 đã tính nhưng không có đặc trưng này -> "--" thay vì ô chờ
        return "--" if (d is None and has_h1) else auc_cell(d)

    for k, name in FEATS:
        c = [cell1(h1("gpqa", k)), cell1(h1("qa", k)), auc_cell(h3("gpqa", k)), auc_cell(h3("qa", k))]
        rows.append(f"{name} & " + " & ".join(c) + " \\\\")
    rows.append("Độ dài vết (mốc so sánh) & " + auc_cell(h1("gpqa", "words")) + " & " + auc_cell(h1("qa", "words"))
                + " & -- & -- \\\\")
    g = gate or {}
    lr = []
    for grp in ["gpqa", "qa"]:
        x = g.get(grp)
        lr.append(auc_cell({"auroc": x["cv_auroc"], "ci": x.get("cv_auroc_ci")}) if x else ck())
    rows.append("Hồi quy logistic (ngoài fold) & -- & -- & " + " & ".join(lr) + " \\\\")
    npos = []
    for grp in ["gpqa", "qa"]:
        d = h3(grp, "h_epi") or {}
        npos.append(f"{d.get('n_pos', '?')}/{d.get('n_par', '?')}" if d else ck("n"))
    head = ("\\begin{table}[htbp]\n\\centering\n\\footnotesize\n\\setlength{\\tabcolsep}{3pt}\n"
            "\\caption[Độ hợp lệ của tín hiệu do dự (E2)]{Độ hợp lệ của tín hiệu do dự trên tập dev (E2): AUROC và "
            "khoảng tin cậy 95\\% (bootstrap theo câu hỏi). H1: dự đoán câu trả lời sai từ vết suy luận trực tiếp "
            "(mức câu). H3: dự đoán đoạn đứng ngay trước một truy vấn tự phát, trên các đoạn còn kích hoạt được "
            f"(chưa có \\tok{{</think>}} hay đáp án); số đoạn dương / tổng số đoạn: GPQA {npos[0]}, hỏi đáp {npos[1]}.}}\n"
            "\\label{tab:ch5-signal}\n"
            "\\begin{tabularx}{\\linewidth}{@{}>{\\raggedright\\arraybackslash}p{3.9cm}*{4}{>{\\centering\\arraybackslash}X}@{}}\n"
            "\\toprule\n\\textbf{Đặc trưng} & \\makecell{\\textbf{H1}\\\\\\textbf{GPQA}} & \\makecell{\\textbf{H1}\\\\\\textbf{hỏi đáp}} & "
            "\\makecell{\\textbf{H3}\\\\\\textbf{GPQA}} & \\makecell{\\textbf{H3}\\\\\\textbf{hỏi đáp}} \\\\\n\\midrule\n")
    return head + "\n".join(rows) + "\n\\bottomrule\n\\end{tabularx}\n\\end{table}\n"


# ------------------------------------------------------------------------------- E3
def e3_table(res, scope="gpqa"):
    sc = ((res or {}).get("scopes") or {}).get(scope)
    raw = (sc or {}).get("raw")
    bo = (sc or {}).get("backoff")
    nq = raw.get("n_questions") if raw else None

    def cell(c):
        return f"{pct(c[0])}" if c else ck()

    def gain(g):
        return f"\\makecell{{{sgn(100 * g[0])}\\\\{{[{sgn(100 * g[1][0])}, {sgn(100 * g[1][1])}]}}}}" if g else ck()

    if raw:
        cells = raw["cells"]
        r_hi = f"Cao ($h_{{\\text{{epi}}}}$ lớn nhất) & {cell(cells.get('high_cont'))} & {cell(cells.get('high_force'))} & {gain(raw.get('gain_high'))} \\\\"
        r_lo = f"Thấp (dưới trung vị) & {cell(cells.get('low_cont'))} & {cell(cells.get('low_force'))} & {gain(raw.get('gain_low'))} \\\\"
        it = raw.get("interaction")
        d = (f"{sgn(100 * it[0])} [{sgn(100 * it[1][0])}, {sgn(100 * it[1][1])}]; $p$ = {fmt_p(raw.get('perm_p', 1.0))}"
             if it else ck())
    else:
        r_hi = f"Cao ($h_{{\\text{{epi}}}}$ lớn nhất) & {ck()} & {ck()} & {ck()} \\\\"
        r_lo = f"Thấp (dưới trung vị) & {ck()} & {ck()} & {ck()} \\\\"
        d = ck()
    bo_txt = ""
    if bo and bo.get("interaction"):
        it = bo["interaction"]
        bo_txt = (f" Có back-off về đáp án suy luận trực tiếp: $\\Delta$ = {sgn(100 * it[0])} "
                  f"[{sgn(100 * it[1][0])}, {sgn(100 * it[1][1])}] điểm.")
    head = ("\\begin{table}[htbp]\n\\centering\n\\footnotesize\n"
            f"\\caption[Thí nghiệm can thiệp E3]{{Thí nghiệm can thiệp E3 trên {nq if nq else ck('số câu')} câu GPQA dev: "
            "độ đúng (\\%) của từng nhánh, một mẫu mỗi nhánh; hiệu và $\\Delta$ tính theo điểm phần trăm, khoảng tin "
            f"cậy bootstrap theo câu hỏi, $p$ của kiểm định hoán vị đổi dấu.{bo_txt}}}\n\\label{{tab:ch5-e3}}\n"
            "\\begin{tabular}{>{\\raggedright\\arraybackslash}p{4.4cm}>{\\centering\\arraybackslash}p{2.0cm}"
            ">{\\centering\\arraybackslash}p{2.0cm}>{\\centering\\arraybackslash}p{3.4cm}}\n\\toprule\n"
            "\\textbf{Ranh giới} & \\textbf{cont} & \\textbf{force} & \\textbf{force $-$ cont [KTC 95\\%]} \\\\\n\\midrule\n")
    return (head + r_hi + "\n" + r_lo + "\n\\midrule\n"
            + f"\\multicolumn{{3}}{{@{{}}l}}{{Tương tác $\\Delta$ theo~\\eqref{{eq:ch5-interaction}} [KTC 95\\%]}} & {d} \\\\\n"
            + "\\bottomrule\n\\end{tabular}\n\\end{table}\n")


# ------------------------------------------------------------------------------- E4
def e4_table(arms, conf, direct_acc=None):
    a = {r["tag"]: r for r in arms if r.get("group") == "gpqa"}
    fam = [r for r in conf if r.get("group") == "gpqa"]
    ps = [num(r, "mcnemar_p") for r in fam]
    # Holm trên các phép so sánh xác nhận thực sự đã chạy (thu gọn: 2 phép trên GPQA)
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run_max = [None] * len(ps), 0.0
    for rank, i in enumerate(order):
        run_max = max(run_max, (len(ps) - rank) * ps[i])
        adj[i] = min(1.0, run_max)
    by_ref = {r["ref"]: (r, adj[i]) for i, r in enumerate(fam)}

    def row(name, tag, show_trig=True):
        r = a.get(tag)
        if not r:
            return f"{name} & {ck()} & {ck() if show_trig else '--'} & {ck()} & -- & -- \\\\"
        trig = f"{num(r, 'trig_per_q'):.2f}" if show_trig else "--"
        vs_s = vs_r = "--"
        if tag == "hedge":
            for ref, col in [("searcho1", "s"), ("random", "r")]:
                if ref in by_ref:
                    c, ph = by_ref[ref]
                    txt = (f"\\makecell[t]{{{sgn(100 * num(c, 'diff'))}\\\\{{[{sgn(100 * num(c, 'ci_lo'))}, "
                           f"{sgn(100 * num(c, 'ci_hi'))}]}}\\\\$p$ = {fmt_p(num(c, 'mcnemar_p'))}\\\\"
                           f"Holm: {fmt_p(ph)}}}")
                    if col == "s":
                        vs_s = txt
                    else:
                        vs_r = txt
        note = ""   # mọi nhánh được so trên cùng tập câu chung (ghi trong chú thích)
        return (f"{name}{note} & {pct(num(r, 'acc'))} & {trig} & {num(r, 'searches'):.2f} & {vs_s} & {vs_r} \\\\")

    d = f"{pct(direct_acc)}" if direct_acc is not None else ck()
    rows = [f"Suy luận trực tiếp (E1) & {d} & -- & 0 & -- & -- \\\\",
            row("Search-o1 (E1)", "searcho1", show_trig=False),
            row("HedgeGate ($h_{\\text{epi}}$, kèm cổng gần trùng)", "hedge"),
            row("Ngẫu nhiên khớp số lần (kèm cổng)", "random")]
    head = ("\\begin{table}[htbp]\n\\centering\n\\footnotesize\n\\setlength{\\tabcolsep}{3pt}\n"
            "\\caption[Thử nghiệm trực tuyến E4 trên GPQA]{Thử nghiệm trực tuyến E4 trên 50 câu đầu của tập kiểm tra GPQA. "
            "Hiệu tính theo điểm phần trăm trên các câu mà mọi nhánh đều có, kèm KTC 95\\% (bootstrap ghép cặp), "
            "$p$ McNemar chính xác và $p$ sau hiệu chỉnh Holm trên hai phép so sánh xác nhận đã chạy. "
            "Ba đối chứng mô tả (theo chu kỳ, kiểu START, kiểu TrigReason) và nhánh hỏi đáp không chạy vì hạn nộp.}\n"
            "\\label{tab:ch5-e4}\n"
            "\\begin{tabularx}{\\linewidth}{@{}>{\\raggedright\\arraybackslash}p{4.0cm}>{\\centering\\arraybackslash}p{1.1cm}"
            ">{\\centering\\arraybackslash}p{1.3cm}>{\\centering\\arraybackslash}p{1.1cm}*{2}{>{\\centering\\arraybackslash}X}@{}}\n"
            "\\toprule\n\\textbf{Nhánh} & \\makecell{\\textbf{Acc}\\\\\\textbf{(\\%)}} & \\makecell{\\textbf{Kích}\\\\\\textbf{hoạt/câu}} & "
            "\\makecell{\\textbf{Tìm}\\\\\\textbf{/câu}} & \\makecell{\\textbf{So với Search-o1}} & "
            "\\makecell{\\textbf{So với ngẫu nhiên}} \\\\\n\\midrule\n")
    return head + "\n".join(rows) + "\n\\bottomrule\n\\end{tabularx}\n\\end{table}\n"


def cost_table(arms):
    a = {r["tag"]: r for r in arms if r.get("group") == "gpqa"}
    tags = ["searcho1", "hedge", "random"]

    def line(name, f, waste=False):
        cells = []
        for t in tags:
            r = a.get(t)
            if not r:
                cells.append(ck())
            elif waste and t == "searcho1":
                cells.append("--")
            else:
                cells.append(f(r))
        return f"{name} & " + " & ".join(cells) + " \\\\"

    th = lambda x: f"{x:,.0f}".replace(",", "\\,") if not math.isnan(x) else "--"  # noqa: E731
    rows = [
        line("Lần tìm thật sự: tự phát / kích hoạt", lambda r: f"{num(r, 'searches_model'):.2f} / {num(r, 'searches_trig'):.2f}"),
        line("Truy vấn bị chặn: trùng / vượt giới hạn",
             lambda r: f"{num(r, 'blocked_dup'):.2f} / {num(r, 'blocked_limit'):.2f}"),
        line("Token sinh của chuỗi chính", lambda r: th(num(r, "gen_tokens"))),
        line("Token vào Reason-in-Documents", lambda r: th(num(r, "refine_prompt_tokens"))),
        line("Token ra Reason-in-Documents", lambda r: th(num(r, "refine_tokens"))),
        line("Token bị bỏ khi cắt", lambda r: th(num(r, "waste_tokens")), waste=True),
        line("Số lời gọi LLM", lambda r: f"{num(r, 'llm_calls'):.1f}"),
        line("TPC theo~\\eqref{eq:ch5-tpc}", lambda r: th(num(r, "tpc"))),
        line("Năng suất công cụ", lambda r: f3(num(r, "tool_productivity"))),
        line("Thời gian trung vị (giây)", lambda r: f"{num(r, 'time_sec'):.0f}"),
    ]
    head = ("\\begin{table}[htbp]\n\\centering\n\\footnotesize\n\\setlength{\\tabcolsep}{4pt}\n"
            "\\caption{Chi phí trung bình mỗi câu trên 50 câu đầu của tập kiểm tra GPQA (E4)}\n\\label{tab:ch5-cost}\n"
            "\\begin{tabular}{>{\\raggedright\\arraybackslash}p{5.2cm}>{\\centering\\arraybackslash}p{2.4cm}"
            ">{\\centering\\arraybackslash}p{2.4cm}>{\\centering\\arraybackslash}p{2.4cm}}\n\\toprule\n"
            "\\textbf{Chỉ số} & \\textbf{Search-o1} & \\textbf{HedgeGate} & \\makecell{\\textbf{Ngẫu nhiên}\\\\"
            "\\textbf{khớp số lần}} \\\\\n\\midrule\n")
    return head + "\n".join(rows) + "\n\\bottomrule\n\\end{tabular}\n\\end{table}\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out_dir", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"))
    ap.add_argument("--tex_dir", required=True)
    ap.add_argument("--direct_acc", type=float, default=None, help="độ đúng suy luận trực tiếp GPQA test (từ E1)")
    a = ap.parse_args()
    o = a.out_dir
    files = {
        "ch5_signal_table.tex": signal_table(load_json(os.path.join(o, "signal_validity.json")),
                                             load_json(os.path.join(o, "gate_summary.json"))),
        "ch5_e3_table.tex": e3_table(load_json(os.path.join(o, "e3_result.json"))),
        "ch5_e4_table.tex": e4_table(load_csv(os.path.join(o, "e4_arms.csv")),
                                     load_csv(os.path.join(o, "e4_confirmatory.csv")), a.direct_acc),
        "ch5_cost_table.tex": cost_table(load_csv(os.path.join(o, "e4_arms.csv"))),
    }
    os.makedirs(a.tex_dir, exist_ok=True)
    for fn, body in files.items():
        with open(os.path.join(a.tex_dir, fn), "w", encoding="utf-8") as f:
            f.write("% Tệp sinh tự động bởi analysis/make_tex_ch5.py. Không sửa tay.\n" + body)
    print("đã ghi", len(files), "tệp;", sum(b.count("\\chokq") for b in files.values()), "ô \\chokq")


if __name__ == "__main__":
    main()
