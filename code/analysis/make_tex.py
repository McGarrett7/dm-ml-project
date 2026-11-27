"""Sinh các bảng LaTeX của Chương 4 trực tiếp từ kết quả E1, để không phải chép số bằng tay.

  python analysis/make_tex.py --jobs e1-dev e1-gpqa-test e1-qa-test \
      --tex_dir "../report/So_lieu" --summary analysis/out/ch4_summary.json

Ô chưa có dữ liệu được ghi là \\chokq{...}, nên báo cáo luôn biên dịch được.
Mỗi tệp chỉ chứa các dòng của bảng; môi trường table và tiêu đề cột nằm trong Chương 4.
Run chưa đủ số câu (bị dừng giữa chừng) được đánh dấu bằng chỉ số n=... ngay sau tên phương pháp.
"""
import argparse
import glob
import json
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402
import hedge as H  # noqa: E402  (analyze đã thêm scripts/ vào sys.path)

METHOD_VI = {"direct": "Trực tiếp", "stdrag": "RAG tiêu chuẩn", "searcho1": "Search-o1"}
SHORT = {"direct": "Trực tiếp", "stdrag": "RAG", "searcho1": "Search-o1"}
DOMAINS = [("Physics", "Vật lý"), ("Chemistry", "Hóa học"), ("Biology", "Sinh học")]
QA = [("hotpotqa", "HotpotQA"), ("2wiki", "2Wiki"), ("musique", "MuSiQue"), ("bamboogle", "Bamboogle")]
DS_VI = {"gpqa": "GPQA", **dict(QA)}
# Số của bài báo (QwQ-32B-Preview), Bảng 1 và Bảng 2 của Li et al. (2025): độ chính xác GPQA; (EM, F1) hỏi đáp
PAPER_GPQA = {"direct": 58.1, "stdrag": 58.6, "searcho1": 63.6}
PAPER_QA = {"hotpotqa": {"direct": (25.4, 33.3), "stdrag": (34.2, 46.4), "searcho1": (45.2, 57.3)},
            "2wiki": {"direct": (34.4, 40.9), "stdrag": (35.6, 46.2), "searcho1": (58.0, 71.4)},
            "musique": {"direct": (9.0, 18.9), "stdrag": (10.6, 20.2), "searcho1": (16.6, 28.2)},
            "bamboogle": {"direct": (38.4, 53.7), "stdrag": (55.2, 67.4), "searcho1": (56.0, 67.8)}}
# Họ phép so sánh đặt trước (hiệu chỉnh Holm chung); EXTRA chỉ để tham khảo, p không hiệu chỉnh
FAMILY = [("gpqa", "searcho1", "direct"), ("gpqa", "searcho1", "stdrag"), ("gpqa", "stdrag", "direct"),
          ("hotpotqa", "searcho1", "direct"), ("2wiki", "searcho1", "direct"), ("musique", "searcho1", "direct"),
          ("bamboogle", "searcho1", "direct")]
EXTRA = [("bamboogle", "searcho1", "stdrag"), ("bamboogle", "stdrag", "direct")]
N_EXPECTED = {"gpqa": {"test": 149, "dev": 49}, "qa": {"test": 80, "dev": 20}}
EMPTY_COLS = ["dataset", "part", "tag", "id", "correct", "correct_bo", "em", "em_bo", "f1", "domain", "valid",
              "has_query_tag", "searches", "refine_tokens", "gen_tokens", "time_sec", "fig1", "n_words", "finish"]


def first_ids(ds, part, n):
    """Tập id mà run với --subset_num n chọn: các câu của tệp dữ liệu (đúng thứ tự tệp) có trong tệp chia, lấy n câu đầu."""
    path = (os.path.join(A.ROOT, "data", "GPQA", "diamond.json") if ds == "gpqa"
            else os.path.join(A.ROOT, "data", "QA_Datasets", f"{ds}.json"))
    split = set(str(x) for x in json.load(open(os.path.join(A.ROOT, "data", "splits", f"{ds}_{part}.json"),
                                               encoding="utf-8")))
    data = json.load(open(path, encoding="utf-8"))
    ids = [str(it.get("id", i)) for i, it in enumerate(data)]
    return set([i for i in ids if i in split][:n])


def apply_first(df, part, first):
    """Giữ đúng n câu đầu của mỗi bộ dữ liệu (first = {'gpqa': 50, 'qa': 27}) để mọi phương pháp so trên cùng tập câu."""
    if not first or not len(df):
        return df
    keep = []
    for ds in set(df.dataset):
        n = first.get("gpqa" if ds == "gpqa" else "qa")
        if n:
            ids = first_ids(ds, part, n)
            keep.append(df[(df.dataset == ds) & (df.part == part) & (df.id.isin(ids))])
        else:
            keep.append(df[(df.dataset == ds) & (df.part == part)])
    out = pd.concat(keep) if keep else df.iloc[0:0]
    return out


def ck(what):
    return "\\chokq{" + what + "}"


def pct(x, d=1):
    return f"{100 * x:.{d}f}"


def thousands(x):
    return f"{x:,.0f}".replace(",", "\\,")


def sgn(x):
    """Số có dấu, dấu trừ kiểu toán học."""
    return f"{x:+.1f}".replace("-", "$-$")


def fmt_p(p):
    return "$<$0.001" if p < 0.001 else f"{p:.3f}"


def paper_value(ds, m):
    return PAPER_GPQA[m] if ds == "gpqa" else PAPER_QA[ds][m][0]


def n_note(ds, part, n):
    exp = N_EXPECTED["gpqa" if ds == "gpqa" else "qa"][part]
    return "" if n in (0, exp) else f"$^{{n={n}}}$"


def sel(df, ds, m):
    return df[(df.dataset == ds) & (df.tag == m)]


def methods_for(df, ds):
    """Thứ tự của bài báo; RAG tiêu chuẩn chỉ có ở GPQA và Bamboogle."""
    ms = ["direct", "stdrag", "searcho1"]
    return [m for m in ms if m != "stdrag" or ds == "gpqa" or len(sel(df, ds, m))]


def multirow(k, n, name):
    return f"\\multirow{{{n}}}{{*}}{{{name}}}" if k == 0 else ""


# ----------------------------------------------------------------------------- bảng
def gpqa_rows(df, part):
    t = df[df.dataset == "gpqa"]
    lines = []
    for i, m in enumerate(["direct", "stdrag", "searcho1"]):
        s = t[t.tag == m]
        if i:
            lines.append("\\addlinespace")
        if len(s) == 0:
            cells = [ck("\\%")] * 3 + [ck("\\% [KTC]"), "--" if m == "direct" else ck("\\%")]
        else:
            cells = []
            for en, _ in DOMAINS:
                d = s[s.domain == en]
                cells.append(pct(d.correct.mean()) if len(d) else "--")
            mean, (lo, hi) = A.boot_ci(s.correct.values)
            cells.append(f"\\makecell{{{pct(mean)}\\\\{{[{pct(lo)}, {pct(hi)}]}}}}")
            cells.append("--" if m == "direct" else pct(s.correct_bo.mean()))
        lines.append(f"{METHOD_VI[m]}{n_note('gpqa', part, len(s))} & " + " & ".join(cells)
                     + f" & {PAPER_GPQA[m]:.1f} \\\\")
    return "\n".join(lines)


def qa_rows(df, part):
    lines = []
    for k, (ds, name) in enumerate(QA):
        ms = methods_for(df, ds)
        if k:
            lines.append("\\addlinespace")
        for j, m in enumerate(ms):
            s = sel(df, ds, m)
            if len(s):
                em, f1 = pct(s.em.mean()), pct(s.f1.mean())
                bo = "--" if m == "direct" else pct(s.em_bo.mean())
            else:
                em, f1, bo = ck("EM"), ck("F1"), ("--" if m == "direct" else ck("EM"))
            pe, pf = PAPER_QA[ds][m]
            lines.append(f"{multirow(j, len(ms), name)} & {METHOD_VI[m]}{n_note(ds, part, len(s))} & {em} & {f1} & {bo}"
                         f" & {pe:.1f} & {pf:.1f} \\\\")
    return "\n".join(lines)


def cost_rows(df, part):
    lines = []
    for k, ds in enumerate(["gpqa"] + [d for d, _ in QA]):
        ms = methods_for(df, ds)
        if k:
            lines.append("\\addlinespace")
        for j, m in enumerate(ms):
            s = sel(df, ds, m)
            have = len(s) > 0
            if m == "searcho1":
                rate = (pct(s.has_query_tag.mean(), 0) + "\\%") if have else ck("\\%")
                n_s = f"{s.searches.mean():.2f}" if have else ck("lần")
                rid = thousands(s.refine_tokens.mean()) if have else ck("token")
            else:
                rate, n_s, rid = "--", ("0" if m == "direct" else "1"), "--"
            gen = thousands(s.gen_tokens.mean()) if have else ck("token")
            tm = f"{s.time_sec.median():.0f}" if have else ck("giây")
            lines.append(f"{multirow(j, len(ms), DS_VI[ds])} & {METHOD_VI[m]}{n_note(ds, part, len(s))} & {rate} & {n_s}"
                         f" & {gen} & {rid} & {tm} \\\\")
    return "\n".join(lines)


def pair_stats(df):
    res = []
    for ds, b, a in FAMILY + EXTRA:
        x = sel(df, ds, a).set_index("id").correct
        y = sel(df, ds, b).set_index("id").correct
        ids = x.index.intersection(y.index)
        if len(ids) == 0:
            res.append(None)
            continue
        diff, ci = A.paired_boot(x[ids].values, y[ids].values)
        p, n01, n10 = A.mcnemar_exact(x[ids].values, y[ids].values)
        res.append({"dataset": ds, "b": b, "a": a, "n": int(len(ids)), "diff": diff, "ci": ci, "p": p,
                    "a_only": n01, "b_only": n10})
    fam = [r for r in res[:len(FAMILY)] if r]
    for r, pa in zip(fam, A.holm([r["p"] for r in fam]) if fam else []):
        r["p_holm"] = pa
    return res


def trend_rows(res):
    lines = []
    for i, ((ds, b, a), r) in enumerate(zip(FAMILY + EXTRA, res)):
        if i == len(FAMILY) and any(res[len(FAMILY):]):
            lines.append("\\midrule\n\\multicolumn{6}{@{}l}{\\textit{Ngoài họ kiểm định, chỉ để tham khảo"
                         " (giá trị $p$ chưa hiệu chỉnh)}} \\\\")
        if (ds, b, a) in EXTRA and r is None:
            continue
        paper_diff = paper_value(ds, b) - paper_value(ds, a)
        if r is None:
            cells = [ck("hiệu [KTC]"), ck("p"), ck("có/không")]
        else:
            d, lo, hi = 100 * r["diff"], 100 * r["ci"][0], 100 * r["ci"][1]
            same = "có" if d != 0 and np.sign(d) == np.sign(paper_diff) else "không"
            cells = [f"\\makecell{{{sgn(d)}\\\\{{[{sgn(lo)}, {sgn(hi)}]}}}}", fmt_p(r.get("p_holm", r["p"])), same]
        lines.append(f"{DS_VI[ds]} & {SHORT[b]} $-$ {SHORT[a]} & {sgn(paper_diff)} & " + " & ".join(cells) + " \\\\")
    return "\n".join(lines)


def fig1_stats(df):
    t = df[df.dataset == "gpqa"]
    out = {}
    for m in ["direct", "stdrag", "searcho1"]:
        s = t[t.tag == m]
        if not len(s):
            continue
        cnt = {w: np.array([f.get(w, 0) for f in s.fig1], float) for w in H.FIG1_WORDS}
        words = float(s.n_words.sum())
        out[m] = {"n": int(len(s)), "mean_words": float(s.n_words.mean()),
                  "per_output": {w: float(c.mean()) for w, c in cnt.items()},
                  "per_1000w": {w: (1000 * float(c.sum()) / words if words else np.nan) for w, c in cnt.items()}}
    return out


def fig1_rows(stats, key, what):
    lines = []
    for m in ["direct", "stdrag", "searcho1"]:
        if m in stats:
            cells = [f"{stats[m][key][w]:.{1 if key == 'per_output' else 2}f}" for w in H.FIG1_WORDS]
        else:
            cells = [ck(what)] * 4
        lines.append(f"{METHOD_VI[m]} & " + " & ".join(cells) + " \\\\")
    return "\n".join(lines)


# --------------------------------------------------------------------------- hình 1
# Số của bài báo (Hình 1, QwQ-32B-Preview, GPQA diamond 198 câu): số lần trung bình mỗi đầu ra
PAPER_FIG1 = {"direct": [30.4, 27.1, 7.8, 2.8], "stdrag": [26.4, 21.6, 9.3, 3.2], "searcho1": [15.8, 11.9, 8.2, 2.6]}
# Ba ô đầu của bảng màu phân loại (đã kiểm bằng validate_palette.js, all-pairs, nền trắng)
FIG_COLORS = {"direct": "#257de0", "stdrag": "#f47230", "searcho1": "#00b894"}
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def _rounded_bar(ax, x0, w, h, color, r_pt=2.5):
    """Cột bo 4 góc trên (bán kính r_pt điểm ảnh in), đáy vuông, mọc từ đường gốc 0."""
    from matplotlib.patches import PathPatch
    from matplotlib.path import Path
    if h <= 0:
        return
    fig = ax.figure
    bb = ax.get_window_extent().transformed(fig.dpi_scale_trans.inverted())
    rx = r_pt / 72 * (ax.get_xlim()[1] - ax.get_xlim()[0]) / bb.width
    ry = r_pt / 72 * (ax.get_ylim()[1] - ax.get_ylim()[0]) / bb.height
    rx, ry = min(rx, w / 2), min(ry, h)
    k = 0.5523  # xấp xỉ cung phần tư elip bằng Bezier bậc ba
    x1 = x0 + w
    verts = [(x0, 0), (x0, h - ry),
             (x0, h - ry + k * ry), (x0 + rx - k * rx, h), (x0 + rx, h),
             (x1 - rx, h),
             (x1 - rx + k * rx, h), (x1, h - ry + k * ry), (x1, h - ry),
             (x1, 0), (x0, 0)]
    codes = [Path.MOVETO, Path.LINETO, Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.LINETO,
             Path.CURVE4, Path.CURVE4, Path.CURVE4, Path.LINETO, Path.CLOSEPOLY]
    ax.add_patch(PathPatch(Path(verts, codes), facecolor=color, edgecolor="none", linewidth=0))


def fig1_chart(stats, n_label, out_base):
    """Hai khung cùng trục tung: (a) số của bài báo, (b) số của nhóm. Giá trị cụ thể nằm ở Bảng tab:ch4-fig1."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": AXIS,
                         "xtick.color": INK2, "ytick.color": INK2, "axes.labelcolor": INK2})
    words = H.FIG1_WORDS
    ours = {m: [stats[m]["per_output"][w] for w in words] for m in ["direct", "stdrag", "searcho1"] if m in stats}
    panels = [("(a) Bài báo: QwQ-32B-Preview, 198 câu", PAPER_FIG1), (f"(b) Nhóm: Qwen3-14B, {n_label}", ours)]
    ymax = max(max(v) for _, d in panels for v in d.values()) * 1.12
    fig, axes = plt.subplots(1, 2, figsize=(6.3, 2.7), sharey=True)
    bw, step = 0.24, 0.265           # bề rộng cột và bước: khe trắng giữa hai cột liền nhau
    for ax, (title, data) in zip(axes, panels):
        ax.set_xlim(-0.5, len(words) - 0.5)
        ax.set_ylim(0, ymax)
        ax.set_title(title, fontsize=8.5, color=INK, loc="left")
        ax.yaxis.grid(True, color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        for sp in ["top", "right", "left"]:
            ax.spines[sp].set_visible(False)
        ax.tick_params(axis="both", length=0)
        ax.set_xticks(range(len(words)), [w for w in words], fontstyle="italic", color=INK)
        for k, m in enumerate(["direct", "stdrag", "searcho1"]):   # vị trí cố định theo phương pháp
            for i, v in enumerate(data.get(m, [])):
                x0 = i + (k - 1) * step - bw / 2
                _rounded_bar(ax, x0, bw, v, FIG_COLORS[m])
    axes[0].set_ylabel("Số lần trung bình mỗi đầu ra")
    handles = [Patch(facecolor=FIG_COLORS[m], label=METHOD_VI[m].replace("Trực tiếp", "Suy luận trực tiếp"))
               for m in ["direct", "stdrag", "searcho1"]]
    fig.legend(handles=handles, loc="upper center", ncol=3, frameon=False, fontsize=8, labelcolor=INK,
               handlelength=1.0, handleheight=0.8, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(out_base + ".pdf")
    fig.savefig(out_base + ".png", dpi=200)
    plt.close(fig)


# --------------------------------------------------------------------------- tóm tắt
def job_minutes(results_dir, jobs):
    """Thời gian mỗi phiên Kaggle (phút), lấy từ dòng cuối của logs/kernel.log."""
    out = {}
    for j in jobs:
        p = os.path.join(results_dir, j, "logs", "kernel.log")
        if os.path.exists(p):
            mins = re.findall(r"^\[\s*([\d.]+) min\]", open(p, encoding="utf-8", errors="replace").read(), re.M)
            if mins:
                out[j] = float(mins[-1])
    return out


def vllm_versions(results_dir, jobs):
    """Phiên bản vLLM / PyTorch thực sự cài được ở mỗi job (dòng kiểm tra trong logs/kernel.log)."""
    out = {}
    for j in jobs:
        p = os.path.join(results_dir, j, "logs", "kernel.log")
        if os.path.exists(p):
            m = re.search(r"\] (\d+\.\d+\.\d+\S*) (\d+\.\d+\.\d+\S*) True", open(p, encoding="utf-8", errors="replace").read())
            if m:
                out[j] = {"vllm": m.group(1), "torch": m.group(2)}
    return out


def serper_queries(results_dir, jobs):
    """Số truy vấn Serper khác nhau đã gửi (khóa trong cache tìm kiếm của từng job)."""
    keys = set()
    for j in jobs:
        for p in glob.glob(os.path.join(results_dir, j, "cache", "serper", "search_cache.json")):
            try:
                keys |= set(json.load(open(p, encoding="utf-8")).keys())
            except (OSError, ValueError):
                pass
    return len(keys)


def summary(df_all, df, res, fig1, results_dir, jobs):
    runs = {}
    for (ds, part, tag), s in df_all.groupby(["dataset", "part", "tag"]):
        so = tag != "direct"
        runs[f"{ds}.{part}.{tag}"] = {
            "n": int(len(s)), "acc_or_em": float(s.correct.mean()), "f1": float(s.f1.mean()),
            "acc_backoff": float(s.correct_bo.mean()), "valid": float(s.valid.mean()),
            "finish": s.finish.value_counts().to_dict(), "tag_rate": float(s.has_query_tag.mean()),
            "searches": float(s.searches.mean()), "gen_tokens": float(s.gen_tokens.mean()),
            "refine_tokens": float(s.refine_tokens.mean()), "time_med": float(s.time_sec.median()),
            "boq_in_think": int(s.boq_in_think.sum()), "boq_total": int(s.boq_total.sum()),
            "dup": int(s.n_dup.sum()), "limit": int(s.n_limit.sum()), "refine_truncated": int(s.refine_truncated.sum()),
            "has_search_features": so,
        }
    mins = job_minutes(results_dir, jobs)
    return {"runs": runs, "pairs": res, "fig1": fig1, "job_minutes": mins, "versions": vllm_versions(results_dir, jobs),
            "gpu_hours_total": round(sum(mins.values()) / 60, 2), "serper_queries": serper_queries(results_dir, jobs)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=os.path.join(A.ROOT, "results"))
    ap.add_argument("--jobs", nargs="*", default=None, help="mặc định: mọi job trừ pilot-*")
    ap.add_argument("--part", default="test", help="phần dữ liệu cho bảng (test; dev chỉ để thử)")
    ap.add_argument("--tex_dir", required=True)
    ap.add_argument("--summary", default=os.path.join(HERE, "out", "ch4_summary.json"))
    ap.add_argument("--fig_dir", default=None, help="thư mục ghi hình tái hiện Hình 1 (vd. ../report/Hinhve)")
    ap.add_argument("--first", nargs="*", default=None, help="chỉ giữ n câu đầu mỗi bộ, vd. gpqa=50 qa=27")
    a = ap.parse_args()
    jobs = a.jobs or [os.path.basename(d) for d in A._job_dirs(a.results)]
    df_all = A.load_runs(a.results, jobs)
    os.makedirs(a.tex_dir, exist_ok=True)
    os.makedirs(os.path.dirname(a.summary), exist_ok=True)
    if len(df_all):
        df_all = A.apply_backoff(df_all)
    else:
        print("chưa có kết quả nào: mọi ô sẽ là \\chokq")
        df_all = pd.DataFrame(columns=EMPTY_COLS)
    df = df_all[df_all.part == a.part]
    if a.first:
        first = {k: int(v) for k, v in (x.split("=") for x in a.first)}
        df = apply_first(df, a.part, first)
        N_EXPECTED["gpqa"][a.part] = first.get("gpqa", N_EXPECTED["gpqa"][a.part])
        N_EXPECTED["qa"][a.part] = first.get("qa", N_EXPECTED["qa"][a.part])
        print(f"chỉ giữ các câu đầu: {first}; còn {len(df)} dòng")
    res = pair_stats(df) if len(df) else [None] * (len(FAMILY) + len(EXTRA))
    fig1 = fig1_stats(df) if len(df) else {}
    files = {
        "ch4_gpqa_rows.tex": gpqa_rows(df, a.part),
        "ch4_qa_rows.tex": qa_rows(df, a.part),
        "ch4_cost_rows.tex": cost_rows(df, a.part),
        "ch4_trend_rows.tex": trend_rows(res),
        "ch4_fig1_count_rows.tex": fig1_rows(fig1, "per_output", "số lần"),
        "ch4_fig1_density_rows.tex": fig1_rows(fig1, "per_1000w", "mật độ"),
    }
    head = f"% Tệp sinh tự động bởi analysis/make_tex.py (jobs: {', '.join(jobs) or 'chưa có'}; phần: {a.part}). Không sửa tay.\n"
    for fn, body in files.items():
        with open(os.path.join(a.tex_dir, fn), "w", encoding="utf-8") as f:
            f.write(head + body + "\n")
    if len(df_all):
        js = summary(df_all, df, res, fig1, a.results, jobs)
        with open(a.summary, "w", encoding="utf-8") as f:
            json.dump(js, f, ensure_ascii=False, indent=1, default=float)
    if fig1 and a.fig_dir:
        n = max(v["n"] for v in fig1.values())
        os.makedirs(a.fig_dir, exist_ok=True)
        fig1_chart(fig1, f"{n} câu {a.part}", os.path.join(a.fig_dir, "ch4_fig1_replication"))
        print("đã vẽ", os.path.join(a.fig_dir, "ch4_fig1_replication.pdf"))
    n_ck = sum(body.count("\\chokq") for body in files.values())
    print(f"đã ghi {len(files)} tệp vào {a.tex_dir}; còn {n_ck} ô \\chokq")


if __name__ == "__main__":
    main()
