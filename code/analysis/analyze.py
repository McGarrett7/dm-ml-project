"""Phân tích kết quả (chạy local, CPU): độ chính xác, chi phí, tín hiệu do dự, cổng LR, hiệu chỉnh, E3, kiểm định.

Dữ liệu vào: results/<job>/outputs/<run>/records.jsonl (tải từ Kaggle bằng kaggle_ops.py pull);
E3: results/<job>/outputs/<dataset>.dev.e3/branches.jsonl.
Tên run: <dataset>.<dev|test>.<tag>, ví dụ gpqa.test.searcho1, bamboogle.dev.direct, gpqa.test.hedge.

Mọi lệnh nhận --jobs (mặc định: mọi job trừ pilot-*). Một run có ở nhiều job thì chỉ dùng bản của job đứng sau
(thứ tự tên, hoặc thứ tự trong --jobs): job chạy tiếp đã chứa cả kết quả của phiên trước, còn job chạy lại (ví dụ
e1v2-* sau khi sửa lỗi EOS) thay hẳn bản cũ. Không bao giờ trộn bản ghi của hai job trong cùng một run. Thư mục
'<run>.cfg-<băm>' (kernel chạy lại từ đầu vì cấu hình khác kết quả dở cũ) là cùng run '<run>': chỉ chọn một thư mục
(job đứng sau; trong cùng job: phiên mới nhất theo run_args.json).

  python analysis/analyze.py table     --out analysis/out   # bảng kết quả + chi phí (kèm số câu kỳ vọng / đủ chưa)
  python analysis/analyze.py fig1      --out analysis/out   # tái hiện Hình 1 (GPQA) + H2: Wilcoxon ghép cặp từng từ
  python analysis/analyze.py signal    --out analysis/out   # H1/H3 tách dev / test, theo nhóm gpqa / qa + event study
  python analysis/analyze.py gate      --out analysis/out   # cổng LR theo nhóm (GroupKFold theo câu hỏi, chỉ dev)
  python analysis/analyze.py calibrate --out analysis/out   # tau / random_p / interval_k theo nhóm -> calibration.json
  python analysis/analyze.py compare   --out analysis/out   # E4: họ kiểm định xác nhận (Holm, M = 4) + bảng từng nhánh
  python analysis/analyze.py e3        --out analysis/out   # E3: bảng 4 ô, Delta, bootstrap theo câu, hoán vị đổi dấu

Nhóm: "gpqa" = GPQA; "qa" = đúng bốn bộ hỏi đáp nhiều bước bamboogle / musique / hotpotqa / 2wiki (AIME, AMC,
MATH500, NQ, TriviaQA không bao giờ bị gộp vào "qa").
Đoạn "đủ điều kiện" (eligible) cho H3, cổng LR và hiệu chỉnh: đoạn chưa trả lời (answered = False: chưa có </think>
hay \\boxed{ trong đầu ra tính tới ranh giới). Vết cũ (trước commit 76015a0) không ghi cờ answered: suy ra từ văn bản.
Mô phỏng hiệu chỉnh (sim_counts / random_expect) chạy lại chính sách trên vết Search-o1 dev, không phản hồi, với cùng
các điều kiện của run_agent._loop: ranh giới chưa trả lời, không đứng ngay trước truy vấn tự phát, nằm trong khối 768
token dừng vì đủ độ dài (một lần mỗi khối), thời gian chờ 600 token (đặt lại bởi lần tìm thật và lần kích hoạt mô
phỏng), tối đa 3 lần, giới hạn tìm kiếm / số lượt của bộ dữ liệu.
"""
import argparse
import functools
import glob
import json
import math
import os
import re
import sys
from collections import defaultdict, deque

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hedge as H  # noqa: E402
from evaluate import evaluate_predictions  # noqa: E402

SEED = 2026
QA4 = ["bamboogle", "musique", "hotpotqa", "2wiki"]          # "bốn bộ hỏi đáp gộp" của đặc tả
GROUPS = {"gpqa": ["gpqa"], "qa": QA4}
MATH_SETS = ("math500", "aime", "amc")
MULTI_QA = QA4                  # run_agent: giới hạn tìm kiếm 10, số lượt 15 (bộ khác: 5 / 10)
CHUNK_TOKENS = 768              # --chunk_tokens mặc định của run_agent: khối sinh của chế độ kích hoạt
_CFG = H.TriggerConfig()
COOLDOWN, MAX_TRIGGERS, WINDOW = int(_CFG.cooldown), int(_CFG.max_triggers), int(_CFG.window)
TARGET_TRIGGERS = 1.0                                           # đặc tả: "gần một lần mỗi câu"
TAU_PERCENTILES = [70, 75, 80, 85, 90, 92.5, 95, 97.5, 99]      # lưới phân vị của đặc tả
LR_MARGIN = 0.02                # chọn biến thể LR chỉ khi AUROC ngoài túi hơn điểm đơn tốt nhất ít nhất chừng này
LR_TAU_PERCENTILE = 90          # đặc tả: ngưỡng của biến thể LR là phân vị 90 của điểm ngoài túi
E4_ARMS = ["hedge", "random", "interval", "start", "trigreason"]
E4_FAMILY = [("gpqa", "hedge", "searcho1"), ("qa", "hedge", "searcho1"),
             ("gpqa", "hedge", "random"), ("qa", "hedge", "random")]   # họ xác nhận, M = 4
H1_FEATS = ["h_epi", "hvr", "h_reflect", "mean_ent"]
H3_FEATS = ["h_epi", "hvr", "para_h_epi", "h_reflect", "mean_ent", "mean_nll", "frac_low"]
HEDGE_FEATS = ["h_epi", "hvr", "h_reflect", "para_h_epi"]      # "đặc trưng do dự" của quy tắc chuyển hướng
REDIRECT_AUROC = 0.55
THINK_END, BOXED = "</think>", "\\boxed{"
EOS_LEAK = "<|im_end|>" + H.END_SEARCH_RESULT                  # dấu vết của lỗi EOS (bản trước 76015a0)
NO_SEARCH_TSS = 10 ** 6
# '<run>.cfg-<băm 8 ký tự>': thư mục kernel_template.plan_resume tạo khi kết quả dở trong prev do cấu hình khác sinh ra
# (không trộn, chạy lại từ đầu); với phân tích đây vẫn là run '<run>' (xem _pick_run_files)
CFG_DIR_RE = re.compile(r"\.cfg-[0-9a-f]{8}$")


class AnalysisError(Exception):
    """Dữ liệu mơ hồ, người dùng phải chọn (ví dụ nhiều run E3 hoặc nhiều score_key cho cùng một bộ dữ liệu)."""


def group_of(ds):
    for g, dss in GROUPS.items():
        if ds in dss:
            return g
    return None


def _f(x):
    """Số thực thuần Python cho JSON (NaN -> None)."""
    if x is None:
        return None
    x = float(x)
    return None if np.isnan(x) else x


# ======================================================================= nạp dữ liệu
def load_items():
    items = {}
    for ds, path in [("gpqa", "data/GPQA/diamond.json"), ("aime", "data/AIME/test.json"), ("amc", "data/AMC/test.json"),
                     ("math500", "data/MATH500/test.json")] + \
            [(d, f"data/QA_Datasets/{d}.json") for d in ["hotpotqa", "2wiki", "musique", "bamboogle", "nq", "triviaqa"]]:
        p = os.path.join(ROOT, path)
        if os.path.exists(p):
            for it in json.load(open(p, encoding="utf-8")):
                items[(ds, str(it["id"]))] = it
    return items


def label_mode(ds, it):
    if ds == "gpqa":
        return it["Correct Choice"], "choose"
    if ds in MATH_SETS:
        return it["answer"], "gen"
    return it["answer"], "qa"


def _job_dirs(results_dir, jobs=None):
    """Thư mục job cần đọc, theo thứ tự ưu tiên tăng dần. Mặc định: mọi job trừ pilot-* (mô hình nền / mã khác)."""
    if jobs:
        dirs = [os.path.join(results_dir, j) for j in jobs]
        for d in dirs:
            if not os.path.isdir(d):
                print(f"[jobs] cảnh báo: không có thư mục {d}")
        return dirs
    return [d for d in sorted(glob.glob(os.path.join(results_dir, "*")))
            if os.path.isdir(d) and not os.path.basename(d).startswith("pilot")]


@functools.lru_cache(maxsize=None)
def split_ids(ds, part):
    """Tập id kỳ vọng của một phần dữ liệu (data/splits/<ds>_<part>.json); None nếu không có file."""
    p = os.path.join(ROOT, "data", "splits", f"{ds}_{part}.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return frozenset(str(x) for x in json.load(f))


def expected_keys(dss, part):
    """Tập khóa (dataset, id) kỳ vọng của nhiều bộ; None nếu thiếu file chia của một bộ."""
    keys = set()
    for ds in dss:
        ids = split_ids(ds, part)
        if ids is None:
            return None
        keys |= {(ds, i) for i in ids}
    return keys


def _default_max_tokens(ds):
    """Như apply_dataset_overrides của run_agent (max_model_len 32768): 31744 cho AIME/AMC, 20480 cho bộ khác."""
    return 31744 if ds in ("aime", "amc") else 20480


def _run_max_tokens(run_dir, ds):
    """Ngân sách token của run (mẫu số của rel_pos): args trong summary.json; run bị dừng giữa chừng (chưa có summary)
    thì tìm --max_tokens trong argv của run_args.json (kernel_template); không có thì lấy mặc định của run_agent."""
    try:
        with open(os.path.join(run_dir, "summary.json"), encoding="utf-8") as f:
            v = (json.load(f).get("args") or {}).get("max_tokens")
        if v:
            return int(v)
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    try:
        with open(os.path.join(run_dir, "run_args.json"), encoding="utf-8") as f:
            argv = [str(x) for x in (json.load(f).get("argv") or [])]
        if "--max_tokens" in argv:
            return int(argv[argv.index("--max_tokens") + 1])
    except (OSError, ValueError, TypeError, AttributeError, IndexError):
        pass
    return _default_max_tokens(ds)


def _answered_at(abs_end, think_end, boxed):
    """Như is_answered() của run_agent tại ranh giới: đầu ra tính tới abs_end đã có </think> hoặc \\boxed{."""
    if abs_end is None or abs_end < 0:
        return False
    return bool((think_end >= 0 and think_end + len(THINK_END) <= abs_end)
                or (boxed >= 0 and boxed + len(BOXED) <= abs_end))


def _is_e3_tag(tag):
    """Run E3 của plans.e3_plans: '<ds>.dev.e3' hoặc '<ds>.dev.e3-<score_key>'."""
    return tag == "e3" or tag.startswith("e3-")


def _score_key_of_run(run):
    """score_key suy từ tên run khi dòng nhánh không ghi: '<ds>.dev.e3-<khóa>' hoặc '<ds>.branch.<khóa>' (tên mặc
    định của run_branch.py); còn lại là h_epi."""
    parts = run.split(".")
    tag = ".".join(parts[2:]) if len(parts) >= 3 else ""
    if tag.startswith("e3-"):
        return tag[3:]
    if ".branch." in run:
        return run.split(".branch.")[-1]
    return "h_epi"


def _last_session(run_dir):
    """Thời điểm (UTC, ISO) bắt đầu phiên gần nhất ghi trong <run_dir>/run_args.json của kernel; '' nếu không có
    (kết quả của kernel cũ, hoặc file hỏng): coi là cũ nhất."""
    try:
        with open(os.path.join(run_dir, "run_args.json"), encoding="utf-8") as f:
            sess = json.load(f).get("sessions") or []
        return max((str(s.get("started_utc") or "") for s in sess if isinstance(s, dict)), default="")
    except (OSError, ValueError, AttributeError, TypeError):
        return ""


def _pick_run_files(results_dir, jobs, fname):
    """Chọn MỘT file <fname> cho mỗi run trong results/<job>/outputs/<thư mục>/<fname>.
    Trả về {run: (job, đường dẫn, [nơi có run này], tên thư mục được chọn)}.

    Thư mục '<run>.cfg-<băm>' (kernel_template.plan_resume: kết quả dở trong prev do cấu hình khác sinh ra nên chạy lại từ
    đầu trong thư mục riêng) là cùng run '<run>': không bao giờ trộn hai thư mục, chỉ chọn một. Ưu tiên: job đứng sau
    (thứ tự của _job_dirs, như trước); trong cùng job (lệnh pull của các phiên khác nhau ghi chung results/<job>/) là thư
    mục có phiên bắt đầu muộn nhất theo run_args.json (không có run_args.json: cũ nhất)."""
    cands = defaultdict(list)
    for rank, jd in enumerate(_job_dirs(results_dir, jobs)):
        job = os.path.basename(jd)
        for p in sorted(glob.glob(os.path.join(jd, "outputs", "*", fname))):
            d = os.path.dirname(p)
            name = os.path.basename(d)
            run = CFG_DIR_RE.sub("", name)
            cands[run].append(((rank, _last_session(d), name != run), job, name, p))
    chosen = {}
    for run, lst in cands.items():
        lst.sort(key=lambda x: x[0])
        _, job, name, p = lst[-1]
        chosen[run] = (job, p, [j if n == run else f"{j}/{n}" for _, j, n, _ in lst], name)
    return chosen


def _chosen_note(run, job, name):
    return f"chỉ dùng bản của {job}" + (f" (thư mục {name})" if name != run else "")


RUN_COLS = ["job", "run", "dataset", "part", "tag", "id", "correct", "em", "f1", "acc", "valid", "pred",
            "searches", "searches_model", "searches_trig", "n_trig", "n_trig_fail", "n_skip", "gen_tokens",
            "refine_tokens", "refine_prompt_tokens", "llm_calls", "waste_tokens", "time_sec", "finish", "domain",
            "fig1", "paragraphs", "par_format", "max_tokens", "think_end", "boxed", "out_len", "eos_leak",
            "has_query_tag", "n_words", "refine_truncated", "n_dup", "n_limit", "n_fresh", "boq_in_think", "boq_total"]


def load_runs(results_dir, jobs=None, verbose=True, select=None):
    """Trả về DataFrame một dòng / (run, câu hỏi), chỉ đọc results/<job>/outputs/<run>/records.jsonl.

    Một run có ở nhiều job: chỉ lấy file của job đứng sau (thứ tự của _job_dirs), không ghép bản ghi giữa các job;
    thư mục '<run>.cfg-<băm>' tính là cùng run (_pick_run_files), cột run luôn là tên không có hậu tố.
    Bản ghi cũ thiếu trường mới không làm hỏng: các trường đếm mặc định 0; cờ 'answered' của từng đoạn (vết trước
    76015a0) được suy ra từ vị trí </think> / \\boxed{ trong đầu ra; par_format = 'v1' (vết cũ, rel_pos và
    tok_since_search là hằng số theo lần gọi) hoặc 'v2'. select(dataset, part, tag) -> bool: chỉ nạp các run này."""
    items = load_items()
    chosen = _pick_run_files(results_dir, jobs, "records.jsonl")
    rows = []
    for run, (job, rec_path, where, dir_name) in sorted(chosen.items()):
        parts = run.split(".")
        if len(parts) < 3:
            continue
        ds, part, tag = parts[0], parts[1], ".".join(parts[2:])
        if _is_e3_tag(tag) or (select is not None and not select(ds, part, tag)):   # E3 (branches.jsonl): lệnh e3
            continue
        if verbose and len(where) > 1:
            print(f"[load_runs] {run} có ở {where}: {_chosen_note(run, job, dir_name)} "
                  f"(không trộn bản ghi giữa các job / cấu hình)")
        max_tok = _run_max_tokens(os.path.dirname(rec_path), ds)
        n_leak = 0
        with open(rec_path, encoding="utf-8") as f:
            lines = f.readlines()
        for line in lines:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:   # dòng ghi dở khi phiên bị ngắt
                continue
            if not isinstance(r, dict) or "id" not in r:
                continue
            it = items.get((ds, str(r["id"])))
            if it is None:
                continue
            lab, mode = label_mode(ds, it)
            out_txt = r.get("output") or ""
            m, pred = evaluate_predictions(out_txt, lab, mode=mode)
            valid = pred != "" and not (ds == "gpqa" and len(pred) > 1)
            searches = r.get("searches") or []
            n_model = sum(1 for s in searches if s.get("source") == "model" and s.get("status") == "ok")
            n_trig_s = sum(1 for s in searches if s.get("source") == "trigger" and s.get("status") == "ok")
            think_end, boxed = out_txt.find(THINK_END), out_txt.find(BOXED)
            raw_pars = r.get("paragraphs") or []
            v2 = any("answered" in p for p in raw_pars)
            pars = []
            for p in raw_pars:
                if "answered" not in p:
                    p = dict(p, answered=_answered_at(p.get("abs_end", -1), think_end, boxed))
                pars.append(p)
            boq_pos = [mm.start() for mm in re.finditer(re.escape(H.BEGIN_SEARCH_QUERY), out_txt)]
            leak = EOS_LEAK in out_txt
            n_leak += leak
            rows.append({
                "job": job, "run": run, "dataset": ds, "part": part, "tag": tag, "id": str(r["id"]),
                "correct": float(m["em"]) if mode != "gen" else float(m["math_equal"]),
                "em": float(m["em"]), "f1": float(m["f1"]), "acc": float(m["acc"]), "valid": bool(valid),
                "pred": pred, "searches": int(r.get("search_count", 0) or 0), "searches_model": n_model,
                "searches_trig": n_trig_s, "n_trig": int(r.get("n_trig", 0) or 0),
                "n_trig_fail": int(r.get("n_trig_fail", 0) or 0), "n_skip": int(r.get("n_skip", 0) or 0),
                "gen_tokens": int(r.get("gen_tokens", 0) or 0), "refine_tokens": int(r.get("refine_tokens", 0) or 0),
                "refine_prompt_tokens": int(r.get("refine_prompt_tokens", 0) or 0),
                "llm_calls": int(r.get("llm_calls", 0) or 0), "waste_tokens": int(r.get("waste_tokens", 0) or 0),
                "time_sec": r.get("time_sec", np.nan), "finish": r.get("finish"),
                "domain": it.get("High-level domain", ""),
                "fig1": r.get("fig1") if isinstance(r.get("fig1"), dict) else H.count_fig1_words(out_txt),
                "paragraphs": pars, "par_format": ("v2" if v2 else "v1") if raw_pars else "",
                "max_tokens": max_tok, "think_end": think_end, "boxed": boxed, "out_len": len(out_txt),
                "eos_leak": bool(leak), "has_query_tag": H.BEGIN_SEARCH_QUERY in out_txt,
                "n_words": H.word_count(H.strip_tool_text(out_txt)), "refine_truncated": r.get("refine_truncated", 0),
                "n_dup": sum(1 for s in searches if s.get("status") == "duplicate"),
                "n_limit": sum(1 for s in searches if s.get("status") == "limit"),
                "n_fresh": sum(1 for s in searches if s.get("status") == "ok" and not s.get("cached")),
                "boq_in_think": sum(1 for p in boq_pos if think_end < 0 or p < think_end),
                "boq_total": len(boq_pos),
            })
        if verbose and n_leak:
            print(f"[load_runs] cảnh báo: {run} (job {job}): {n_leak} câu có '<|im_end|>' trong khối kết quả tìm kiếm "
                  f"(bản lỗi EOS trước 76015a0)")
    if not rows:
        return pd.DataFrame(columns=RUN_COLS)
    df = pd.DataFrame(rows)
    return df.drop_duplicates(["run", "id"], keep="last").reset_index(drop=True)


def apply_backoff(df):
    """Back-off theo id (sửa lỗi ghép theo chỉ số của evaluate.py gốc): câu không có đáp án hợp lệ
    thì dùng đáp án của Direct cùng bộ dữ liệu / cùng phần."""
    out = df.copy()
    if not len(out):
        for col in ["correct", "em", "f1"]:
            out[col + "_bo"] = pd.Series(dtype=float)
        return out
    d = out[out.tag == "direct"]
    keys = list(zip(out.dataset, out.part, out.id))
    use = [(not v) and (t != "direct") for v, t in zip(out.valid, out.tag)]
    for col in ["correct", "em", "f1"]:
        dmap = dict(zip(zip(d.dataset, d.part, d.id), d[col].astype(float)))
        out[col + "_bo"] = [float(dmap.get(k, v)) if u else float(v) for k, v, u in zip(keys, out[col], use)]
    return out


# ------------------------------------------------------------------- khung theo đoạn
def _v1_positions(pars, window=WINDOW):
    """Vết cũ: rel_pos / tok_since_search là hằng số theo lần gọi. Dựng lại vị trí token tại từng ranh giới từ tok_n
    (tổng token của cửa sổ W đoạn, làm rỗng sau mỗi lần tìm): own_k = tok_n_k - tổng own của các đoạn trước trong
    cửa sổ. Trả về (vị trí, số token kể từ lần tìm gần nhất) cho từng đoạn."""
    pos, tss = [], []
    cum, last_search = 0.0, None
    win = deque(maxlen=max(0, window - 1))
    for p in pars:
        tok = float(p.get("tok_n", 0) or 0)
        own = max(0.0, tok - sum(win))
        cum += own
        pos.append(cum)
        tss.append(NO_SEARCH_TSS if last_search is None else min(NO_SEARCH_TSS, cum - last_search))
        win.append(own)
        if p.get("followed_by_query") or p.get("fired"):
            last_search = cum
            win.clear()
    return pos, tss


PF_COLS = ["job", "run", "dataset", "part", "tag", "id", "group", "family", "n_par", "j", "i", "abs_end", "answered",
           "followed_by_query", "fired", "eligible", "pos_tok", "tss", "par_format"] + list(H.FEATURE_ORDER)


def paragraph_frame(df, tags=("searcho1",), parts=("dev",), datasets=None, window=WINDOW):
    """Một dòng / ranh giới đoạn. Cột thêm: answered, eligible (= chưa trả lời và không đứng ngay trước truy vấn tự
    phát: nơi mô phỏng được kích hoạt), pos_tok (vị trí token tại ranh giới = rel_pos * max_tokens), tss (token kể từ
    lần tìm thật gần nhất, đo tại ranh giới), j (thứ tự trong vết). Vết v1: pos_tok / tss / rel_pos /
    tok_since_search được dựng lại từ tok_n (giá trị ghi trong vết là hằng số theo lần gọi, rò nhãn)."""
    if not len(df):
        return pd.DataFrame(columns=PF_COLS)
    sel = df[df.tag.isin(list(tags)) & df.part.isin(list(parts))]
    if datasets is not None:
        sel = sel[sel.dataset.isin(list(datasets))]
    rows = []
    for r in sel.itertuples(index=False):
        pars = r.paragraphs or []
        n = len(pars)
        v1 = r.par_format == "v1"
        if v1:
            v1_pos, v1_tss = _v1_positions(pars, window)
        for j, p in enumerate(pars):
            fbq, ans = bool(p.get("followed_by_query", False)), bool(p.get("answered", False))
            row = {**p, "job": r.job, "run": r.run, "dataset": r.dataset, "part": r.part, "tag": r.tag, "id": r.id,
                   "group": f"{r.dataset}:{r.id}", "family": group_of(r.dataset), "n_par": n, "j": j,
                   "answered": ans, "followed_by_query": fbq, "fired": bool(p.get("fired", False)),
                   "eligible": (not ans) and (not fbq), "par_format": r.par_format}
            if v1:
                row["pos_tok"], row["tss"] = v1_pos[j], float(v1_tss[j])
                row["rel_pos"], row["tok_since_search"] = v1_pos[j] / max(1, r.max_tokens), v1_tss[j]
            else:
                row["pos_tok"] = float(p.get("rel_pos", 0.0) or 0.0) * r.max_tokens
                row["tss"] = float(p.get("tok_since_search", NO_SEARCH_TSS))
            rows.append(row)
    if not rows:
        return pd.DataFrame(columns=PF_COLS)
    return pd.DataFrame(rows)


def _warn_v1(pf, what):
    if len(pf) and (pf.par_format == "v1").any():
        runs = sorted(set(pf[pf.par_format == "v1"].run))
        print(f"[{what}] cảnh báo: vết cũ (v1, trước 76015a0) ở {runs}: vị trí token dựng lại từ tok_n (xấp xỉ)")


# ========================================================================= thống kê
def mcnemar_exact(a, b):
    from scipy.stats import binomtest
    a, b = np.asarray(a).astype(int), np.asarray(b).astype(int)
    n01 = int(((a == 1) & (b == 0)).sum())
    n10 = int(((a == 0) & (b == 1)).sum())
    return (binomtest(n10, n01 + n10, 0.5).pvalue if n01 + n10 else 1.0), n01, n10


def paired_boot(a, b, B=10000, seed=SEED):
    d = np.asarray(b, float) - np.asarray(a, float)
    if len(d) == 0:
        return np.nan, [np.nan, np.nan]
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (B, len(d)))].mean(axis=1)
    return float(d.mean()), np.percentile(bs, [2.5, 97.5]).tolist()


def boot_ci(x, B=10000, seed=SEED):
    x = np.asarray(x, float)
    if len(x) == 0:
        return np.nan, [np.nan, np.nan]
    rng = np.random.default_rng(seed)
    bs = x[rng.integers(0, len(x), (B, len(x)))].mean(axis=1)
    return float(x.mean()), np.percentile(bs, [2.5, 97.5]).tolist()


def holm(pvals):
    pvals = np.asarray(pvals, float)
    order = np.argsort(pvals)
    m = len(pvals)
    adj = np.empty(m)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (m - rank) * pvals[i])
        adj[i] = min(1.0, run)
    return adj.tolist()


def _holm_fixed(pvals):
    """Holm với M cố định = số phép so sánh đăng ký trước: phép chưa có dữ liệu (NaN) được tính như p = 1."""
    p = np.asarray([1.0 if (x is None or np.isnan(x)) else x for x in pvals], float)
    adj = holm(p)
    return [np.nan if (x is None or np.isnan(x)) else a for x, a in zip(pvals, adj)]


def _auc_from_inverse(inv, n_u, y, w):
    """AUROC (trùng điểm tính 1/2) có trọng số; inv = chỉ số giá trị điểm đã sắp tăng (np.unique return_inverse)."""
    pos = np.bincount(inv, weights=w * y, minlength=n_u)
    neg = np.bincount(inv, weights=w * (1.0 - y), minlength=n_u)
    den = pos.sum() * neg.sum()
    if den <= 0:
        return np.nan
    below = np.cumsum(neg) - neg
    return float(np.sum(pos * (below + 0.5 * neg)) / den)


def _prep_auc(y, s):
    y = np.asarray(y, float)
    s = np.nan_to_num(np.asarray(s, float), nan=0.0)
    u, inv = np.unique(s, return_inverse=True)
    return y, inv.ravel(), len(u)


def fast_auc(y, s):
    """Bằng roc_auc_score (Mann-Whitney, trùng điểm tính 1/2), nhanh hơn cho bootstrap. NaN nếu chỉ có một lớp."""
    y, inv, n_u = _prep_auc(y, s)
    if len(y) == 0:
        return np.nan
    return _auc_from_inverse(inv, n_u, y, np.ones(len(y)))


def auroc_ci(y, s, B=2000, seed=SEED):
    """AUROC + KTC 95% bằng bootstrap phân tầng (lấy lại riêng mẫu dương và mẫu âm): dùng cho dữ liệu mức câu (H1)."""
    y, inv, n_u = _prep_auc(y, s)
    pos, neg = np.flatnonzero(y == 1), np.flatnonzero(y == 0)
    if len(pos) == 0 or len(neg) == 0:
        return np.nan, [np.nan, np.nan]
    auc = _auc_from_inverse(inv, n_u, y, np.ones(len(y)))
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(B):
        w = np.zeros(len(y))
        w[pos] = np.bincount(rng.integers(0, len(pos), len(pos)), minlength=len(pos))
        w[neg] = np.bincount(rng.integers(0, len(neg), len(neg)), minlength=len(neg))
        bs.append(_auc_from_inverse(inv, n_u, y, w))
    return float(auc), np.percentile(bs, [2.5, 97.5]).tolist()


def auroc_ci_cluster(y, s, groups, B=2000, seed=SEED):
    """AUROC + KTC 95% bằng bootstrap theo cụm câu hỏi (lấy lại cả câu, giữ mọi đoạn của câu): dùng cho dữ liệu mức
    đoạn (H3, cổng LR), vì các đoạn trong một vết không độc lập (cửa sổ W = 2 còn dùng chung đoạn)."""
    y, inv, n_u = _prep_auc(y, s)
    if len(y) == 0 or y.min() == y.max():
        return np.nan, [np.nan, np.nan]
    auc = _auc_from_inverse(inv, n_u, y, np.ones(len(y)))
    ug, g_inv = np.unique(np.asarray(groups).astype(str), return_inverse=True)
    g_inv = g_inv.ravel()
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(B):
        mult = np.bincount(rng.integers(0, len(ug), len(ug)), minlength=len(ug))
        a = _auc_from_inverse(inv, n_u, y, mult[g_inv].astype(float))
        if not np.isnan(a):
            bs.append(a)
    ci = np.percentile(bs, [2.5, 97.5]).tolist() if bs else [np.nan, np.nan]
    return float(auc), ci


def strat_auc(d, feat, label="followed_by_query", by="dataset"):
    """AUROC trong từng bộ dữ liệu rồi lấy trung bình trọng số n_pos * n_neg (không để khác biệt giữa các bộ thổi phồng
    tín hiệu khi gộp)."""
    num = den = 0.0
    for _, s in d.groupby(by):
        y = s[label].astype(int).to_numpy()
        n1 = int(y.sum())
        n0 = len(y) - n1
        if n1 == 0 or n0 == 0:
            continue
        num += fast_auc(y, s[feat].astype(float).to_numpy()) * n1 * n0
        den += n1 * n0
    return num / den if den else np.nan


def sign_flip_p(x, B=10000, seed=SEED):
    """Giá trị p hai phía của kiểm định hoán vị đổi dấu cho trung bình, có hiệu chỉnh +1 (Phipson & Smyth 2010):
    p = (1 + #{|trung bình hoán vị| >= |trung bình quan sát|}) / (B + 1), nên không bao giờ bằng 0."""
    x = np.asarray(x, float)
    if len(x) == 0:
        return np.nan
    est = abs(x.mean())
    rng = np.random.default_rng(seed)
    perm = np.abs((rng.choice([-1.0, 1.0], size=(B, len(x))) * x).mean(axis=1))
    c = int(np.sum(perm >= est - 1e-12))
    return (c + 1) / (B + 1)


def wilcoxon_p(x, y, alternative="two-sided"):
    """Wilcoxon dấu-hạng ghép cặp; 1.0 khi mọi hiệu bằng 0, NaN khi không có cặp."""
    from scipy.stats import wilcoxon
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) == 0:
        return np.nan
    if not np.any(x - y != 0):
        return 1.0
    return float(wilcoxon(x, y, alternative=alternative).pvalue)


# ========================================================================== lệnh: bảng
def arm_stats(s):
    """Các chỉ số của một nhánh (một tập câu): độ đúng có / không back-off, kích hoạt, tìm kiếm, chi phí."""
    n = len(s)
    nan = float("nan")
    if n == 0:
        return {"n": 0}
    nt, nf, ns = float(s.n_trig.sum()), float(s.n_trig_fail.sum()), float(s.searches.sum())
    acc = float(s.correct.mean())
    gen, ref = float(s.gen_tokens.mean()), float(s.refine_tokens.mean())
    return {
        "n": int(n), "acc": acc, "acc_bo": float(s.correct_bo.mean()), "em": float(s.em.mean()),
        "em_bo": float(s.em_bo.mean()), "f1": float(s.f1.mean()), "f1_bo": float(s.f1_bo.mean()),
        "valid": float(s.valid.mean()), "tag_rate": float(s.has_query_tag.mean()),
        "trig_per_q": float(s.n_trig.mean()), "trig_fail_per_q": float(s.n_trig_fail.mean()),
        "hint_compliance": (nt - nf) / nt if nt else nan,          # (n_trig - n_trig_fail) / n_trig
        "searches": float(s.searches.mean()), "searches_model": float(s.searches_model.mean()),
        "searches_trig": float(s.searches_trig.mean()), "blocked_dup": float(s.n_dup.mean()),
        "gate_skips": float(s.n_skip.mean()), "blocked_limit": float(s.n_limit.mean()),
        "gen_tokens": gen, "refine_prompt_tokens": float(s.refine_prompt_tokens.mean()), "refine_tokens": ref,
        "waste_tokens": float(s.waste_tokens.mean()), "llm_calls": float(s.llm_calls.mean()),
        "time_sec": float(pd.to_numeric(s.time_sec, errors="coerce").median()),
        "tpc": (gen + ref) / acc if acc else nan,                     # token trên mỗi câu đúng
        "tool_productivity": float(s.correct.sum()) / ns if ns else nan,
        "finish": json.dumps({str(k): int(v) for k, v in s.finish.value_counts().items()}, ensure_ascii=False),
    }


def _coverage(s, dss, part):
    """(n_expected, complete): số câu kỳ vọng của phần dữ liệu và run đã đủ chưa (mọi id kỳ vọng đều có)."""
    exp = expected_keys(dss, part)
    if exp is None:
        return None, None
    have = set(zip(s.dataset, s.id))
    return len(exp), bool(exp <= have)


def cmd_table(df, out):
    if not len(df):
        print("chưa có dữ liệu")
        return pd.DataFrame()
    df = apply_backoff(df)
    rows = []
    for (ds, part, tag), s in df.groupby(["dataset", "part", "tag"]):
        exp, comp = _coverage(s, [ds], part)
        rows.append({"dataset": ds, "part": part, "tag": tag, "n_expected": exp, "complete": comp, **arm_stats(s)})
    for (part, tag), s in df[df.dataset.isin(QA4)].groupby(["part", "tag"]):   # hỏi đáp gộp (bốn bộ)
        exp, comp = _coverage(s, QA4, part)
        rows.append({"dataset": "qa4", "part": part, "tag": tag, "n_expected": exp, "complete": comp,
                     "datasets": "+".join(d for d in QA4 if d in set(s.dataset)), **arm_stats(s)})
    tab = pd.DataFrame(rows)
    tab.to_csv(os.path.join(out, "table_main.csv"), index=False)
    show = ["dataset", "part", "tag", "n", "n_expected", "complete", "acc", "acc_bo", "f1", "trig_per_q",
            "hint_compliance", "searches", "gen_tokens", "refine_tokens", "waste_tokens", "time_sec"]
    print(tab[[c for c in show if c in tab]].round(3).to_string())
    for r in rows:
        if r["complete"] is not None and not r["complete"]:
            print(f"[table] cảnh báo: {r['dataset']}.{r['part']}.{r['tag']} chưa đủ câu: {r['n']}/{r['n_expected']}")
    gp = df[df.dataset == "gpqa"]
    if len(gp):
        dom = gp.groupby(["part", "tag", "domain"]).correct.mean().unstack().round(3)
        dom.to_csv(os.path.join(out, "table_gpqa_domain.csv"))
        print(dom)
    return tab


# ====================================================================== lệnh: Hình 1 + H2
def h2_wilcoxon(df):
    """H2: trên cùng các câu GPQA (ghép theo id, từng phần dev / test), số lần xuất hiện của mỗi từ trong Hình 1 ở
    Search-o1 thấp hơn ở suy luận trực tiếp: Wilcoxon dấu-hạng ghép cặp, một phía (Direct > Search-o1), từng từ;
    kèm p hai phía và p Holm trên bốn từ."""
    res = {}
    gp = df[df.dataset == "gpqa"] if len(df) else df
    for part in (sorted(set(gp.part)) if len(gp) else []):
        d = gp[(gp.part == part) & (gp.tag == "direct")].set_index("id")
        s = gp[(gp.part == part) & (gp.tag == "searcho1")].set_index("id")
        ids = sorted(set(d.index) & set(s.index))
        if not ids:
            continue
        words = {}
        for w in H.FIG1_WORDS:
            x = np.array([(d.at[i, "fig1"] or {}).get(w, 0) for i in ids], float)
            z = np.array([(s.at[i, "fig1"] or {}).get(w, 0) for i in ids], float)
            words[w] = {"mean_direct": float(x.mean()), "mean_searcho1": float(z.mean()),
                        "median_diff": float(np.median(x - z)), "n_direct_higher": int((x > z).sum()),
                        "n_searcho1_higher": int((z > x).sum()),
                        "p_greater": wilcoxon_p(x, z, "greater"), "p_two_sided": wilcoxon_p(x, z)}
        for w, pa in zip(H.FIG1_WORDS, holm([words[w]["p_greater"] for w in H.FIG1_WORDS])):
            words[w]["p_greater_holm"] = pa
        res[part] = {"n_pairs": len(ids), "n_direct": int(len(d)), "n_searcho1": int(len(s)), "words": words}
    return res


def cmd_fig1(df, out):
    gp = df[df.dataset == "gpqa"] if len(df) else df
    rows = []
    for (part, tag), sub in (gp.groupby(["part", "tag"]) if len(gp) else []):
        cnt = pd.DataFrame([dict(f or {}) for f in sub.fig1]).reindex(columns=H.FIG1_WORDS).fillna(0)
        rows.append({"part": part, "tag": tag, "n": len(sub), **cnt.mean().round(2).to_dict()})
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(out, "fig1_replication.csv"), index=False)
    if len(t):
        print(t.to_string())
    h2 = h2_wilcoxon(df)
    with open(os.path.join(out, "h2_wilcoxon.json"), "w", encoding="utf-8") as f:
        json.dump(h2, f, ensure_ascii=False, indent=2)
    for part, v in h2.items():
        print(f"H2 ({part}, {v['n_pairs']} cặp): " + ", ".join(
            f"{w}: {x['mean_direct']:.1f} vs {x['mean_searcho1']:.1f}, p = {x['p_greater']:.4f}"
            for w, x in v["words"].items()))
    if not len(t):
        return t, h2
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    part = "test" if "test" in set(t.part) else sorted(set(t.part))[0]
    tp = t[t.part == part]
    order = [x for x in ["direct", "stdrag", "searcho1"] if x in set(tp.tag)]
    names = {"direct": "Suy luận trực tiếp", "stdrag": "RAG tiêu chuẩn", "searcho1": "Search-o1"}
    words = H.FIG1_WORDS
    fig, ax = plt.subplots(figsize=(6.4, 3.4))
    w = 0.8 / max(1, len(order))
    for k, tag in enumerate(order):
        vals = [float(tp.loc[tp.tag == tag, wd].values[0]) for wd in words]
        bars = ax.bar(np.arange(len(words)) + k * w, vals, w, label=names.get(tag, tag))
        ax.bar_label(bars, fmt="%.1f", fontsize=7)
    ax.set_xticks(np.arange(len(words)) + w * (len(order) - 1) / 2, words)
    ax.set_ylabel(f"Số lần xuất hiện trung bình / đầu ra ({part})")
    ax.legend(frameon=False, fontsize=8)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(os.path.join(out, "fig1_replication.pdf"))
    fig.savefig(os.path.join(out, "fig1_replication.png"), dpi=200)
    plt.close(fig)
    return t, h2


# ================================================================ lệnh: tín hiệu (E2)
def _event_study(pg, part, scope, offsets=range(-5, 6)):
    """Mật độ do dự trung bình (para_h_epi) của các đoạn ở vị trí -5..+5 quanh mỗi truy vấn tự phát. anchors =
    'eligible': chỉ các truy vấn mà đoạn nhãn chưa trả lời (nơi HedgeGate được áp dụng); 'all': mọi truy vấn."""
    rows = []
    for anchors in ("eligible", "all"):
        ev = defaultdict(list)
        for _, g in pg.groupby("group"):
            g = g.sort_values("j")
            vals = g.para_h_epi.astype(float).fillna(0).to_numpy()
            mask = g.followed_by_query.to_numpy(bool)
            if anchors == "eligible":
                mask = mask & ~g.answered.to_numpy(bool)
            for qi in np.flatnonzero(mask):
                for k in offsets:
                    if 0 <= qi + k < len(g):
                        ev[k].append(vals[qi + k])
        for k in offsets:
            rows.append({"part": part, "scope": scope, "anchors": anchors, "offset": k,
                         "mean_para_h_epi": float(np.mean(ev[k])) if ev[k] else np.nan, "n": len(ev[k])})
    return rows


def _redirect_rule(res, df):
    """Quy tắc chuyển hướng (chỉ đọc số dev): đặc trưng do dự tốt nhất có AUROC <= 0.55 cho cả hai nhãn, hoặc tuân thủ
    gợi ý < 50%. Ở đây chỉ báo số liệu; quyết định ghi trong báo cáo."""
    def best(prefix, scope, key="auroc"):
        v = []
        for feat in HEDGE_FEATS:
            auc = (res.get(f"{prefix}_dev_{scope}_{feat}") or {}).get(key)
            if auc is not None and not np.isnan(auc):
                v.append((auc, feat))
        return max(v) if v else None

    out = {}
    for scope in GROUPS:
        b1, b3 = best("H1", scope), best("H3", scope)
        b3w = best("H3", scope, "auroc_within_dataset")      # trong từng bộ (nhóm qa gộp bốn bộ có tỉ lệ nhãn khác nhau)
        out[scope] = {"best_H1": [b1[1], b1[0]] if b1 else None, "best_H3": [b3[1], b3[0]] if b3 else None,
                      "best_H3_within_dataset": [b3w[1], b3w[0]] if b3w else None,
                      "both_le_0.55": (bool(b1[0] <= REDIRECT_AUROC and b3[0] <= REDIRECT_AUROC) if b1 and b3 else None)}
    trig = df[(df.part == "dev") & (df.n_trig > 0)] if len(df) else df
    out["hint_compliance_dev"] = {run: _f((s.n_trig.sum() - s.n_trig_fail.sum()) / s.n_trig.sum())
                                  for run, s in (trig.groupby("run") if len(trig) else [])}
    return out


def cmd_signal(df, out):
    """E2. H1: mật độ do dự (trung bình theo đoạn) trong vết Direct dự đoán câu sai? H3: đặc trưng của ranh giới dự
    đoán đoạn kế tiếp là truy vấn tự phát? Tách riêng dev và test (quy tắc chuyển hướng và A1 chỉ đọc khóa *_dev_*),
    riêng nhóm gpqa và qa (bốn bộ hỏi đáp). H3 chỉ trên đoạn chưa trả lời, KTC bootstrap theo cụm câu hỏi; kèm AUROC
    trong từng bộ (auroc_within_dataset). Khóa H3all_* (mọi đoạn, kể cả sau </think>) chỉ để đối chiếu."""
    res, ev_rows = {}, []
    for part in ("dev", "test"):
        d = df[(df.tag == "direct") & (df.part == part)] if len(df) else df
        for scope, dss in GROUPS.items():
            sub = d[d.dataset.isin(dss)] if len(d) else d
            if len(sub) < 10:
                continue
            y = (1 - sub.correct.to_numpy(float)).astype(int)        # 1 = câu sai
            for feat in H1_FEATS:
                s = [float(np.mean([p.get(feat, 0) or 0 for p in pars])) if pars else 0.0 for pars in sub.paragraphs]
                auc, ci = auroc_ci(y, s)
                res[f"H1_{part}_{scope}_{feat}"] = {"auroc": _f(auc), "ci": [_f(c) for c in ci], "n": int(len(sub)),
                                                    "n_wrong": int(y.sum())}
            words = [max(1, sum(p.get("para_words", 0) or 0 for p in pars)) for pars in sub.paragraphs]
            auc, ci = auroc_ci(y, words)
            res[f"H1_{part}_{scope}_words"] = {"auroc": _f(auc), "ci": [_f(c) for c in ci], "n": int(len(sub)),
                                               "n_wrong": int(y.sum())}
        pf = paragraph_frame(df, ("searcho1",), (part,))
        _warn_v1(pf, "signal")
        for scope, dss in GROUPS.items():
            pg = pf[pf.dataset.isin(dss)] if len(pf) else pf
            if not len(pg):
                continue
            el = pg[~pg.answered.astype(bool)]
            n_pos = int(el.followed_by_query.sum())
            if n_pos == 0 or n_pos == len(el):
                print(f"[signal] {part}/{scope}: không đủ hai lớp trong các đoạn chưa trả lời ({n_pos}/{len(el)})")
            else:
                yl = el.followed_by_query.astype(int).to_numpy()
                ya = pg.followed_by_query.astype(int).to_numpy()
                for feat in H3_FEATS:
                    if feat not in el:
                        continue
                    auc, ci = auroc_ci_cluster(yl, el[feat].astype(float).to_numpy(), el.group.to_numpy())
                    res[f"H3_{part}_{scope}_{feat}"] = {
                        "auroc": _f(auc), "ci": [_f(c) for c in ci], "auroc_within_dataset": _f(strat_auc(el, feat)),
                        "n_par": int(len(el)), "n_pos": n_pos, "n_questions": int(el.group.nunique())}
                    res[f"H3all_{part}_{scope}_{feat}"] = {
                        "auroc": _f(fast_auc(ya, pg[feat].astype(float).to_numpy())), "n_par": int(len(pg)),
                        "n_pos": int(ya.sum())}
            ev_rows += _event_study(pg, part, scope)
    res["redirect_dev"] = _redirect_rule(res, df)
    with open(os.path.join(out, "signal_validity.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    evt = pd.DataFrame(ev_rows)
    evt.to_csv(os.path.join(out, "event_study.csv"), index=False)
    for k, v in res.items():
        print(k, v)
    if len(evt):
        print(evt[evt.anchors == "eligible"].round(2).to_string())
    return res


# ======================================================================= lệnh: cổng LR
def fit_gate(pf_g, Cs=(0.01, 0.1, 1.0, 10.0), n_splits=5):
    """Cổng LR cho một nhóm: chỉ các đoạn chưa trả lời của vết Search-o1 dev; GroupKFold theo câu hỏi; chọn C theo AUROC
    ngoài túi; mô hình cuối học trên toàn bộ. tau (tham khảo) = phân vị 90 của điểm ngoài túi. None nếu không đủ dữ liệu
    (một lớp, hoặc dưới 2 câu hỏi)."""
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if not len(pf_g):
        return None
    d = pf_g[~pf_g.answered.astype(bool)]
    feats = [f for f in H.FEATURE_ORDER if f in d.columns]
    X = d[feats].apply(pd.to_numeric, errors="coerce").fillna(0).to_numpy(float)
    y = d.followed_by_query.astype(int).to_numpy()
    groups = d.group.astype(str).to_numpy()
    n_groups = len(np.unique(groups))
    if len(y) == 0 or y.sum() == 0 or y.sum() == len(y) or n_groups < 2:
        return None
    k = min(n_splits, n_groups)

    def make(C):
        return make_pipeline(StandardScaler(), LogisticRegression(C=C, class_weight="balanced", max_iter=2000))

    best, by_c = None, {}
    for C in Cs:
        oof = np.zeros(len(y))
        for tr, te in GroupKFold(n_splits=k).split(X, y, groups):
            if len(np.unique(y[tr])) < 2:      # phần huấn luyện chỉ có một lớp: dự đoán bằng tỉ lệ lớp
                oof[te] = y[tr].mean()
                continue
            oof[te] = make(C).fit(X[tr], y[tr]).predict_proba(X[te])[:, 1]
        auc = fast_auc(y, oof)
        by_c[str(C)] = _f(auc)
        if best is None or auc > best[1]:
            best = (C, auc, oof)
    C, auc, oof = best
    model = make(C).fit(X, y)
    _, ci = auroc_ci_cluster(y, oof, groups)
    by_ds = {}
    for ds in sorted(set(d.dataset)):
        msk = (d.dataset == ds).to_numpy()
        by_ds[ds] = _f(fast_auc(y[msk], oof[msk]))
    coef = pd.DataFrame({"feature": feats, "coef": model[-1].coef_[0]}).sort_values("coef", key=abs, ascending=False)
    return {"model": model, "features": feats, "tau": float(np.percentile(oof, LR_TAU_PERCENTILE)), "C": float(C),
            "cv_auroc": float(auc), "cv_auroc_ci": [_f(c) for c in ci], "cv_auroc_by_dataset": by_ds,
            "cv_by_C": by_c, "oof": pd.Series(oof, index=d.index), "coef": coef, "n_par": int(len(y)),
            "n_pos": int(y.sum()), "n_questions": int(n_groups)}


def _save_gate(info, group, out):
    """Gói cổng (định dạng B): analysis/out/gate_lr_<nhóm>.joblib. Lúc chạy, ngưỡng của lr luôn là --tau."""
    import joblib
    path = os.path.join(out, f"gate_lr_{group}.joblib")
    joblib.dump({"model": info["model"], "features": list(info["features"]), "tau": float(info["tau"]),
                 "C": float(info["C"]), "cv_auroc": float(info["cv_auroc"]), "group": group}, path)
    info["coef"].to_csv(os.path.join(out, f"gate_coefficients_{group}.csv"), index=False)
    return path


def _gate_summary(info):
    return {k: info[k] for k in ("C", "cv_auroc", "cv_auroc_ci", "cv_auroc_by_dataset", "cv_by_C", "n_par", "n_pos",
                                 "n_questions")} | {"tau_p90": info["tau"],
                                                    "top_coef": info["coef"].head(5).to_dict("records")}


def cmd_gate(df, out):
    """Cổng LR riêng cho từng nhóm (gpqa / qa): dự đoán đoạn kế tiếp mở truy vấn tự phát, chỉ dùng dev."""
    summ = {}
    for g, dss in GROUPS.items():
        pf_g = paragraph_frame(df, ("searcho1",), ("dev",), dss)
        _warn_v1(pf_g, "gate")
        info = fit_gate(pf_g)
        if info is None:
            print(f"[gate] {g}: không đủ dữ liệu (cần đoạn chưa trả lời có cả hai lớp, >= 2 câu)")
            summ[g] = None
            continue
        path = _save_gate(info, g, out)
        summ[g] = _gate_summary(info)
        print(f"[gate] {g}: C={info['C']}, AUROC ngoài túi {info['cv_auroc']:.3f} {summ[g]['cv_auroc_ci']} "
              f"({info['n_pos']}/{info['n_par']} đoạn dương, {info['n_questions']} câu) -> {path}")
        print(info["coef"].round(3).head(10).to_string())
    with open(os.path.join(out, "gate_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summ, f, ensure_ascii=False, indent=2, default=_f)
    return summ


# ======================================================================= mô phỏng chính sách
def limits_of(ds):
    """(giới hạn tìm kiếm, số lượt tối đa) như apply_dataset_overrides của run_agent: 10 / 15 cho hỏi đáp nhiều bước,
    5 / 10 cho bộ khác (GPQA, NQ, TriviaQA, toán)."""
    return (10, 15) if ds in MULTI_QA else (5, 10)


def _questions(pf, cols=()):
    """Mảng theo câu hỏi (theo thứ tự đoạn trong vết) cho mô phỏng. Ngoài cờ / vị trí còn có:
      seg0: vị trí token bắt đầu lần gọi hiện tại của vết (ngay sau thẻ đóng của truy vấn tự phát gần nhất, = pos - tss;
            0 khi chưa tìm lần nào);
      lim:  vị trí cuối cùng mà một khối dừng vì đủ độ dài còn được chấm trong lần gọi đó: vị trí đoạn đứng trước truy
            vấn tự phát kế tiếp (khối chứa thẻ mở truy vấn thì mô hình đang viết dở truy vấn, không chấm), hoặc ngay
            trước cuối vết ở lần gọi cuối (khối cuối dừng vì EOS);
      sb / nqb: số lần tìm thật / số truy vấn tự phát trước ranh giới (điều kiện (ii) và (vii))."""
    qs = []
    if not len(pf):
        return qs
    d = pf.sort_values(["group", "j"], kind="stable")
    for g, s in d.groupby("group", sort=True):
        pos, tss = s.pos_tok.to_numpy(float), s.tss.to_numpy(float)
        fbq = s.followed_by_query.to_numpy(bool)
        n = len(pos)
        lim, nxt = np.empty(n), None
        for j in range(n - 1, -1, -1):
            if fbq[j]:
                nxt = pos[j]
            lim[j] = nxt if nxt is not None else pos[-1] - 0.5
        nqb = np.concatenate([[0], np.cumsum(fbq)[:-1]]).astype(float) if n else np.zeros(0)
        sb = pd.to_numeric(s["searches_before"], errors="coerce").to_numpy(float) if "searches_before" in s else nqb
        ds = s.dataset.iloc[0]
        ms, mt = limits_of(ds)
        q = {"group": g, "dataset": ds, "elig": s.eligible.to_numpy(bool), "fbq": fbq, "pos": pos, "tss": tss,
             "seg0": np.where(tss < NO_SEARCH_TSS, pos - tss, 0.0), "lim": lim, "nqb": nqb,
             "sb": np.where(np.isnan(sb), nqb, sb), "max_search": ms, "max_turn": mt}
        for c in cols:
            if c in s:
                q[c] = pd.to_numeric(s[c], errors="coerce").to_numpy(float)
        qs.append(q)
    return qs


def _scorable(q, j, last_pos, chunk):
    """Ranh giới j có được chấm trực tuyến không (run_agent._loop, chế độ kích hoạt): chưa trả lời, không đứng ngay trước
    truy vấn tự phát, và (chunk > 0, q có 'lim') nằm trong một khối `chunk` token dừng vì đủ độ dài mà chưa chứa thẻ mở
    truy vấn. Khối đếm từ đầu lần gọi (seg0), hoặc từ lần kích hoạt mô phỏng gần nhất nếu nó nằm sau seg0 (sau khi kích
    hoạt, vòng lặp sinh lại từ điểm cắt), nên mỗi khối kích hoạt nhiều nhất một lần."""
    if not q["elig"][j] or q["fbq"][j]:
        return False
    if not chunk or "lim" not in q:
        return True
    cs = q["seg0"][j]
    if last_pos is not None and last_pos >= cs:
        cs = last_pos
    m = max(1, math.ceil((q["pos"][j] - cs) / chunk - 1e-9))
    return cs + chunk * m <= q["lim"][j]


def _room(q, j, n, last_pos, cooldown, max_trig):
    """Điều kiện (ii)-(iv), (vii) tại ranh giới j khi đã kích hoạt n lần (mỗi lần coi như một lần tìm thành công)."""
    if n >= max_trig or q["tss"][j] < cooldown or (last_pos is not None and q["pos"][j] - last_pos < cooldown):
        return False
    if "sb" in q and q["sb"][j] + n >= q.get("max_search", 10 ** 9):
        return False
    return not ("nqb" in q and q["nqb"][j] + n >= q.get("max_turn", 10 ** 9))


def sim_counts(qs, fire=None, *, interval_k=None, full_window=False, cooldown=COOLDOWN, max_trig=MAX_TRIGGERS,
               window=WINDOW, chunk=None):
    """Mô phỏng ngoại tuyến (không phản hồi) một chính sách tất định trên vết Search-o1, trả về số lần kích hoạt mỗi câu.

    Ranh giới đủ điều kiện: answered = False và không đứng ngay trước truy vấn tự phát (cột eligible), và nằm trong một
    khối dừng vì đủ độ dài (_scorable; chunk=None -> CHUNK_TOKENS, 0 -> bỏ luật khối). Thời gian chờ: số token kể từ sự
    kiện gần nhất >= cooldown, trong đó cả lần tìm thật (tok_since_search ghi trong vết) lẫn lần kích hoạt mô phỏng trước
    đó (khoảng cách vị trí token pos_tok) đều đặt lại bộ đếm. Tối đa max_trig lần mỗi câu; số lần tìm thật cộng số lần
    kích hoạt dưới giới hạn tìm kiếm, số truy vấn tự phát cộng số lần kích hoạt dưới số lượt tối đa.
      fire(q) -> mảng bool: ngưỡng (hedge / hvr / lr: điểm >= tau), START (para_start = 1), TrigReason (win_hedge_all = 1,
        với full_window=True: cửa sổ phải đủ W đoạn kể từ lần tìm thật hoặc lần kích hoạt mô phỏng gần nhất);
      interval_k: kích hoạt khi số ranh giới được chấm kể từ lần kích hoạt hoặc lần tìm thật gần nhất đạt k."""
    chunk = CHUNK_TOKENS if chunk is None else chunk
    out = np.zeros(len(qs))
    for qi, q in enumerate(qs):
        hit = None if fire is None else np.asarray(fire(q), bool)
        fbq = q["fbq"]
        n, last_pos, last_reset, c = 0, None, -1, 0
        for j in range(len(fbq)):
            if _scorable(q, j, last_pos, chunk):
                c += 1
                if _room(q, j, n, last_pos, cooldown, max_trig):
                    if interval_k is not None:
                        ok = c >= interval_k
                    else:
                        ok = bool(hit[j]) and (not full_window or j - last_reset >= window)
                    if ok:
                        n, last_pos, last_reset, c = n + 1, q["pos"][j], j, 0
            if fbq[j]:          # truy vấn tự phát sau đoạn này: cửa sổ và bộ đếm chu kỳ đặt lại
                last_reset, c = j, 0
        out[qi] = n
    return out


def n_scorable(q, chunk=None):
    """Số ranh giới được chấm khi không có lần kích hoạt nào (đếm tĩnh, cho báo cáo)."""
    chunk = CHUNK_TOKENS if chunk is None else chunk
    return int(sum(_scorable(q, j, None, chunk) for j in range(len(q["fbq"]))))


def random_expect(q, p, cooldown=COOLDOWN, max_trig=MAX_TRIGGERS, chunk=None):
    """Kỳ vọng chính xác số lần kích hoạt của đối chứng ngẫu nhiên (xác suất p tại mỗi ranh giới được chấm), bằng quy
    hoạch động trên trạng thái (số lần đã kích hoạt, chỉ số lần kích hoạt gần nhất còn ảnh hưởng tới thời gian chờ / điểm
    bắt đầu khối): bằng trung bình của vô hạn lần gieo (không phụ thuộc seed) và là hàm trơn theo p (chia đôi được)."""
    chunk = CHUNK_TOKENS if chunk is None else chunk
    states = {(0, -1): 1.0}
    pos, seg0 = q["pos"], q.get("seg0")
    for j in range(len(q["fbq"])):
        new = defaultdict(float)
        for (n, f), pr in states.items():
            if f >= 0 and seg0 is not None and pos[f] < seg0[j]:
                f = -1                  # đã có lần tìm thật sau lần kích hoạt: tss quyết định thời gian chờ và khối
            lp = pos[f] if f >= 0 else None
            if n < max_trig and _scorable(q, j, lp, chunk) and _room(q, j, n, lp, cooldown, max_trig):
                new[(n + 1, j if n + 1 < max_trig else -1)] += pr * p
                new[(n, f)] += pr * (1.0 - p)
            else:
                new[(n, f if n < max_trig else -1)] += pr
        states = new
    return float(sum(n * pr for (n, _), pr in states.items()))


def random_mean(qs, p, cooldown=COOLDOWN, max_trig=MAX_TRIGGERS, chunk=None):
    return float(np.mean([random_expect(q, p, cooldown, max_trig, chunk) for q in qs])) if qs else 0.0


def match_random_p(qs, target, cooldown=COOLDOWN, max_trig=MAX_TRIGGERS, iters=30, chunk=None):
    """p sao cho kỳ vọng số lần kích hoạt mỗi câu của đối chứng ngẫu nhiên bằng target (chia đôi trên [0, 1])."""
    if not qs or target <= 0:
        return 0.0, 0.0
    top = random_mean(qs, 1.0, cooldown, max_trig, chunk)
    if top <= target:
        return 1.0, top
    lo, hi = 0.0, 1.0
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if random_mean(qs, mid, cooldown, max_trig, chunk) < target:
            lo = mid
        else:
            hi = mid
    p = round(0.5 * (lo + hi), 6)
    return p, random_mean(qs, p, cooldown, max_trig, chunk)


def match_interval_k(qs, target, cooldown=COOLDOWN, max_trig=MAX_TRIGGERS, chunk=None):
    """k (quét 1..max số ranh giới đủ điều kiện + 1) cho trung bình số lần kích hoạt gần target nhất (hòa: k nhỏ hơn)."""
    if not qs:
        return 1, 0.0
    kmax = int(max(q["elig"].sum() for q in qs)) + 1
    best = None
    for k in range(1, kmax + 1):
        m = float(sim_counts(qs, interval_k=k, cooldown=cooldown, max_trig=max_trig, chunk=chunk).mean())
        if best is None or abs(m - target) < abs(best[1] - target) - 1e-12:
            best = (k, m)
    return best


def simulate_triggers(pf, score_col, tau, cooldown=COOLDOWN, max_trig=MAX_TRIGGERS, chunk=None):
    """Trung bình số lần kích hoạt mỗi câu của chính sách ngưỡng (score_col >= tau) trên khung đoạn pf."""
    qs = _questions(pf, [score_col])
    return float(sim_counts(qs, lambda q: q[score_col] >= tau, cooldown=cooldown, max_trig=max_trig,
                            chunk=chunk).mean()) if qs else 0.0


# ======================================================================= lệnh: hiệu chỉnh
def calibrate_group(pf_g, group, gate=None, target=TARGET_TRIGGERS, cooldown=COOLDOWN, max_trig=MAX_TRIGGERS,
                    window=WINDOW, chunk=CHUNK_TOKENS):
    """Hiệu chỉnh cho một nhóm (vết Search-o1 dev). Trả về (mục của calibration.json theo giao diện A, chi tiết).

    - hedge: điểm h_epi hay hvr theo AUROC (nhãn tự giám sát, đoạn chưa trả lời; hòa -> h_epi); tau ở lưới phân vị của
      đặc tả (tính trên các đoạn chưa trả lời) cho trung bình mô phỏng gần target nhất (hòa: phân vị nhỏ hơn).
    - lr: tau = phân vị 90 của điểm ngoài túi (đặc tả), mô phỏng bằng điểm ngoài túi; chọn lr chỉ khi AUROC ngoài túi
      hơn điểm đơn tốt nhất ít nhất LR_MARGIN.
    - random_p / interval_k: khớp trung bình mô phỏng với biến thể được chọn của cùng nhóm.
    - start / trigreason: chỉ báo trung bình mô phỏng.
    Mọi nhánh dùng chung một bộ mô phỏng (sim_counts / random_expect) với cùng luật đủ điều kiện, khối, thời gian chờ."""
    pf_g = pf_g.copy()
    pf_g["_lr"] = gate["oof"].reindex(pf_g.index).astype(float) if gate is not None else np.nan
    scor = pf_g[~pf_g.answered.astype(bool)]
    y = scor.followed_by_query.astype(int).to_numpy()
    auc = {c: fast_auc(y, scor[c].astype(float).to_numpy()) if len(y) else np.nan for c in ("h_epi", "hvr")}
    score = "hvr" if auc["hvr"] > auc["h_epi"] else "h_epi"      # NaN so sánh = False -> h_epi
    qs = _questions(pf_g, ["h_epi", "hvr", "para_start", "win_hedge_all", "_lr"])
    kw = {"cooldown": cooldown, "max_trig": max_trig, "window": window, "chunk": chunk}

    grids = {}
    for c in ("h_epi", "hvr"):
        vals = scor[c].astype(float).fillna(0).to_numpy()
        grids[c] = []
        for pq in TAU_PERCENTILES:
            tau = float(np.percentile(vals, pq)) if len(vals) else np.nan
            m = float(sim_counts(qs, lambda q, c=c, tau=tau: q[c] >= tau, **kw).mean()) if qs else 0.0
            grids[c].append({"percentile": pq, "tau": tau, "sim_triggers_mean": m})
    best = None
    for g in grids[score]:
        if best is None or abs(g["sim_triggers_mean"] - target) < abs(best["sim_triggers_mean"] - target) - 1e-12:
            best = g
    hedge = {"score": score, "tau": best["tau"], "percentile": float(best["percentile"]),
             "sim_triggers_mean": best["sim_triggers_mean"]}
    counts = {"hedge": sim_counts(qs, lambda q: q[score] >= hedge["tau"], **kw)}

    singles = [v for v in (auc["h_epi"], auc["hvr"]) if not np.isnan(v)]
    best_single = max(singles) if singles else np.nan
    lr = None
    if gate is not None:
        counts["lr"] = sim_counts(qs, lambda q: q["_lr"] >= gate["tau"], **kw)
        lr = {"tau": float(gate["tau"]), "sim_triggers_mean": float(counts["lr"].mean()),
              "gate_file": f"gate_lr_{group}.joblib"}
    chosen = "lr" if (lr is not None and not np.isnan(best_single)
                      and gate["cv_auroc"] - best_single >= LR_MARGIN - 1e-12) else "hedge"
    target_m = (lr if chosen == "lr" else hedge)["sim_triggers_mean"]
    if target_m <= 0:
        print(f"[calibrate] cảnh báo: {group}: biến thể được chọn không kích hoạt lần nào trong mô phỏng")
    rp, rm = match_random_p(qs, target_m, cooldown, max_trig, chunk=chunk)
    ik, im = match_interval_k(qs, target_m, cooldown, max_trig, chunk=chunk)
    counts["interval"] = sim_counts(qs, interval_k=ik, **kw)
    counts["start"] = sim_counts(qs, lambda q: q["para_start"] >= 0.5, **kw)
    counts["trigreason"] = sim_counts(qs, lambda q: q["win_hedge_all"] >= 0.5, full_window=True, **kw)
    counts["random"] = np.array([random_expect(q, rp, cooldown, max_trig, chunk) for q in qs])
    res = {"n_questions": len(qs), "n_boundaries_eligible_mean": float(np.mean([q["elig"].sum() for q in qs])),
           "target_triggers": float(target), "hedge": hedge, "lr": lr,
           "random_p": float(rp), "random_sim_triggers_mean": float(rm),
           "interval_k": int(ik), "interval_sim_triggers_mean": float(im),
           "start_sim_triggers_mean": float(counts["start"].mean()),
           "trigreason_sim_triggers_mean": float(counts["trigreason"].mean()), "chosen": chosen}
    ds_of = np.array([q["dataset"] for q in qs])
    detail = {
        "auroc_scorable": {k: _f(v) for k, v in auc.items()},
        "auroc_within_dataset": {c: _f(strat_auc(scor, c)) for c in ("h_epi", "hvr")} if len(scor) else {},
        "lr_cv_auroc": _f(gate["cv_auroc"]) if gate else None, "lr_C": gate["C"] if gate else None,
        "lr_margin_needed": LR_MARGIN, "n_par": int(len(pf_g)), "n_par_scorable": int(len(scor)),
        "n_pos_scorable": int(y.sum()), "n_pos_all": int(pf_g.followed_by_query.sum()),
        "n_boundaries_eligible": int(sum(q["elig"].sum() for q in qs)),
        "n_boundaries_scorable_mean": float(np.mean([n_scorable(q, chunk) for q in qs])) if qs else 0.0,
        "chunk_tokens": int(chunk or 0), "grid": grids,
        "par_format": {str(k): int(v) for k, v in pf_g.drop_duplicates("group").par_format.value_counts().items()},
        "per_dataset": {ds: {"n_questions": int((ds_of == ds).sum()),
                             **{arm: float(c[ds_of == ds].mean()) for arm, c in counts.items()}}
                        for ds in sorted(set(ds_of))},
    }
    return res, detail


def cmd_calibrate(df, out, target=TARGET_TRIGGERS):
    """Hiệu chỉnh riêng từng nhóm trên vết Search-o1 dev -> calibration.json (giao diện A), calibration_detail.json,
    gate_lr_<nhóm>.joblib (giao diện B, cùng mô hình với lệnh gate)."""
    res, detail, jobs_used = {}, {}, set()
    for g, dss in GROUPS.items():
        pf_g = paragraph_frame(df, ("searcho1",), ("dev",), dss)
        if not len(pf_g):
            print(f"[calibrate] cảnh báo: nhóm {g} không có vết Search-o1 dev: ghi null")
            res[g] = None
            continue
        _warn_v1(pf_g, "calibrate")
        jobs_used |= set(pf_g.job)
        gate = fit_gate(pf_g)
        if gate is not None:
            _save_gate(gate, g, out)
        res[g], detail[g] = calibrate_group(pf_g, g, gate=gate, target=target)
    res["meta"] = {"cooldown": COOLDOWN, "max_triggers": MAX_TRIGGERS, "window": WINDOW,
                   "source_jobs": sorted(jobs_used)}
    with open(os.path.join(out, "calibration.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out, "calibration_detail.json"), "w", encoding="utf-8") as f:
        json.dump(detail, f, ensure_ascii=False, indent=2, default=_f)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return res


# ========================================================================= lệnh: E4
FAMILY_TAGS = ["searcho1", "hedge", "random"]          # các nhánh của họ xác nhận (E4_FAMILY)


def _keys_of(t, dss, tag):
    s = t[(t.tag == tag) & t.dataset.isin(dss)]
    return set(zip(s.dataset, s.id))


def common_keys(t, dss, tags, part="test"):
    """Khóa (dataset, id) có ở MỌI nhánh trong `tags` có mặt (nhánh chưa có dòng nào thì bỏ qua), giao với tập kỳ vọng
    của data/splits. Trả về (tập khóa, danh sách nhánh có mặt). Id của các bộ QA trùng nhau nên luôn ghép theo cặp
    (dataset, id), không bao giờ theo id."""
    sets, present = [], []
    for tag in tags:
        k = _keys_of(t, dss, tag)
        if k:
            sets.append(k)
            present.append(tag)
    common = set.intersection(*sets) if sets else set()
    exp = expected_keys(dss, part)
    if exp is not None:
        common &= exp
    return common, present


def _rows_on(t, dss, tag, keys):
    """Các dòng của một nhánh trên đúng tập khóa `keys`, theo thứ tự khóa (để ghép cặp giữa các nhánh)."""
    s = t[(t.tag == tag) & t.dataset.isin(dss)]
    idx = dict(zip(zip(s.dataset, s.id), s.index))
    ks = sorted(k for k in keys if k in idx)
    return s.loc[[idx[k] for k in ks]], ks


def _pair_rows(t, dss, arm, ref, keys=None, exp_keys=None):
    """Các dòng của hai nhánh trên cùng tập câu, ghép theo khóa (dataset, id). keys: chỉ dùng các khóa này (ví dụ tập
    câu có ở mọi nhánh); mặc định là giao của hai nhánh (và của exp_keys nếu có)."""
    ka, kb = _keys_of(t, dss, arm), _keys_of(t, dss, ref)
    common = ka & kb
    if keys is not None:
        common &= set(keys)
    if exp_keys is not None:
        common &= exp_keys
    a_rows, ks = _rows_on(t, dss, arm, common)
    r_rows, _ = _rows_on(t, dss, ref, common)
    return a_rows, r_rows, ks, len(ka), len(kb)


def coverage_warnings(t, dss, label, tags, part="test"):
    """Cảnh báo cho mỗi nhánh chưa đủ câu so với data/splits (run bị dừng giữa chừng / câu lỗi bị bỏ qua)."""
    exp = expected_keys(dss, part)
    msgs = []
    if exp is None:
        return msgs
    for tag in tags:
        k = _keys_of(t, dss, tag) & exp
        if k and len(k) < len(exp):
            msgs.append(f"[compare] cảnh báo: {label}: {tag} có {len(k)}/{len(exp)} câu (run chưa đủ) -> chỉ dùng các "
                        f"câu có ở mọi nhánh")
    return msgs


def paired_compare(t, dss, arm, ref, label, keys=None, part="test"):
    """So sánh ghép cặp nhánh `arm` với `ref` trên tập câu `keys` (mặc định: câu có ở cả hai nhánh): McNemar chính
    xác + bootstrap ghép cặp (có và không có back-off), hiệu F1, Wilcoxon số lần tìm / token / số lần kích hoạt."""
    exp = expected_keys(dss, part)
    a_rows, r_rows, common, n_arm, n_ref = _pair_rows(t, dss, arm, ref, keys, exp)
    n_exp = len(exp) if exp is not None else None
    res = {"group": label, "arm": arm, "ref": ref, "n": len(common), "n_expected": n_exp, "n_arm": n_arm,
           "n_ref": n_ref, "complete": bool(n_exp is not None and len(common) == n_exp)}
    if not common:
        return res
    for suf, col in (("", "correct"), ("_bo", "correct_bo")):
        a, b = r_rows[col].to_numpy(float), a_rows[col].to_numpy(float)
        p, n01, n10 = mcnemar_exact(a, b)
        diff, ci = paired_boot(a, b)
        res.update({f"acc_ref{suf}": float(a.mean()), f"acc_arm{suf}": float(b.mean()), f"diff{suf}": diff,
                    f"ci_lo{suf}": ci[0], f"ci_hi{suf}": ci[1], f"mcnemar_p{suf}": float(p),
                    f"lost{suf}": n01, f"gained{suf}": n10})
    fd, fci = paired_boot(r_rows.f1.to_numpy(float), a_rows.f1.to_numpy(float))
    res.update({"f1_ref": float(r_rows.f1.mean()), "f1_arm": float(a_rows.f1.mean()), "f1_diff": fd,
                "f1_ci_lo": fci[0], "f1_ci_hi": fci[1]})
    res.update(_cost_tests(a_rows, r_rows))
    return res


def _cost_tests(a_rows, r_rows):
    """H6: Wilcoxon dấu-hạng ghép cặp cho số lần tìm, token (sinh + tinh lọc ra), token tinh lọc (vào + ra), số lần
    kích hoạt."""
    out = {}
    for name, f in (("searches", lambda s: s.searches), ("tokens", lambda s: s.gen_tokens + s.refine_tokens),
                    ("refine_total", lambda s: s.refine_prompt_tokens + s.refine_tokens),
                    ("n_trig", lambda s: s.n_trig)):
        x, y = f(a_rows).to_numpy(float), f(r_rows).to_numpy(float)
        out.update({f"{name}_arm": float(x.mean()), f"{name}_ref": float(y.mean()),
                    f"wilcoxon_{name}_p": wilcoxon_p(x, y)})
    return out


def cmd_compare(df, out, base_tag="searcho1"):
    """E4 trên tập test.

    Họ kiểm định xác nhận (đăng ký trước, M = 4, Holm): HedgeGate ('hedge') với Search-o1 và với đối chứng ngẫu nhiên,
    mỗi cặp trên GPQA và trên bốn bộ hỏi đáp gộp (ghép theo (dataset, id)). Trong mỗi nhóm, cả hai phép dùng cùng một
    tập câu: các câu có ở mọi nhánh của họ (Search-o1, hedge, random). Phép chưa có dữ liệu vẫn được tính trong M = 4
    (p = 1). Các nhánh còn lại (interval, start, trigreason, ...) chỉ mô tả (p không hiệu chỉnh), trên các câu có ở mọi
    nhánh E4 của nhóm. Bảng từng nhánh: kích hoạt thực tế / câu, tuân thủ gợi ý, token bỏ, token vào tinh lọc, số lần
    tìm, token sinh, Acc / EM / F1 (có và không back-off), Wilcoxon số lần tìm và token so với Search-o1 (H6).
    Run chưa đủ câu (so với data/splits) được cảnh báo và đánh dấu complete = False."""
    if not len(df):
        print("chưa có dữ liệu")
        return {}
    df = apply_backoff(df)
    t = df[df.part == "test"]
    fam_tags = [base_tag if x == "searcho1" else x for x in FAMILY_TAGS]
    e4_tags = [base_tag] + [x for x in E4_ARMS if x != base_tag]
    scopes = [(g, dss) for g, dss in GROUPS.items()] + [(ds, [ds]) for ds in QA4]
    warnings = []
    for label, dss in GROUPS.items():
        warnings += coverage_warnings(t, dss, label, sorted(set(t[t.dataset.isin(dss)].tag)) if len(t) else [])
    for msg in warnings:
        print(msg)

    # ---- họ xác nhận
    fam, fam_keys = [], {}
    for g in GROUPS:
        fam_keys[g], _ = common_keys(t, GROUPS[g], fam_tags)
    for g, arm, ref in E4_FAMILY:
        ref = base_tag if ref == "searcho1" else ref
        fam.append(paired_compare(t, GROUPS[g], arm, ref, g, keys=fam_keys[g]))
    for suf in ("", "_bo"):
        adj = _holm_fixed([r.get(f"mcnemar_p{suf}", np.nan) for r in fam])
        for r, pa in zip(fam, adj):
            r[f"mcnemar_p{suf}_holm"] = pa
    for r in fam:
        if r["n"] == 0:
            msg = f"[compare] cảnh báo: phép xác nhận {r['group']}: {r['arm']} vs {r['ref']} chưa có dữ liệu (tính p = 1)"
            print(msg)
            warnings.append(msg)
    fam_t = pd.DataFrame(fam)
    fam_t.to_csv(os.path.join(out, "e4_confirmatory.csv"), index=False)

    # ---- mô tả: bảng từng nhánh + mọi nhánh khác so với Search-o1 (theo nhóm và theo từng bộ), p không hiệu chỉnh.
    # Nhánh E4 (Search-o1 + các nhánh kích hoạt): trên các câu có ở mọi nhánh E4 của phạm vi; nhánh khác (direct,
    # stdrag, ...): trên các câu đó nếu có, không thì trên mọi câu của nó (on_common = False).
    desc, arms = [], []
    for label, dss in scopes:
        sub = t[t.dataset.isin(dss)]
        if not len(sub):
            continue
        keys, present = common_keys(t, dss, e4_tags)
        for tag in sorted(set(sub.tag)):
            own = sub[sub.tag == tag]
            exp, comp = _coverage(own, dss, "test")
            in_e4 = tag in present
            k_tag = keys if in_e4 else (keys or _keys_of(t, dss, tag))
            rows, ks = _rows_on(t, dss, tag, k_tag)
            row = {"group": label, "tag": tag, "on_common": bool(in_e4), "n_common": len(keys), "n_own": int(len(own)),
                   "n_expected": exp, "complete": comp, **arm_stats(rows)}
            if tag != base_tag and len(rows):
                a_rows, r_rows, common, _, _ = _pair_rows(t, dss, tag, base_tag, set(ks))
                row["n_paired_base"] = len(common)
                if common:
                    row.update({k: v for k, v in _cost_tests(a_rows, r_rows).items() if k.startswith("wilcoxon")})
                    desc.append(paired_compare(t, dss, tag, base_tag, label, keys=set(ks)))
            arms.append(row)
    desc_t = pd.DataFrame(desc)
    desc_t.to_csv(os.path.join(out, "compare_vs_searcho1.csv"), index=False)
    arms_t = pd.DataFrame(arms)
    arms_t.to_csv(os.path.join(out, "e4_arms.csv"), index=False)

    # ---- đối chứng ngẫu nhiên có khớp số lần kích hoạt thực tế không (đọc trước H5)
    rate = {}
    for g, dss in GROUPS.items():
        a_rows, r_rows, common, _, _ = _pair_rows(t, dss, "hedge", "random", fam_keys[g])
        if common:
            rate[g] = {"n": len(common), "trig_hedge": float(a_rows.n_trig.mean()),
                       "trig_random": float(r_rows.n_trig.mean()),
                       "wilcoxon_p": wilcoxon_p(a_rows.n_trig.to_numpy(float), r_rows.n_trig.to_numpy(float))}
    summary = {"family": fam_t.to_dict("records"), "rate_match_hedge_vs_random": rate, "warnings": warnings}
    with open(os.path.join(out, "e4_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2, default=_f)
    show = ["group", "arm", "ref", "n", "n_expected", "acc_ref", "acc_arm", "diff", "ci_lo", "ci_hi", "mcnemar_p",
            "mcnemar_p_holm", "diff_bo", "mcnemar_p_bo_holm"]
    print("Họ kiểm định xác nhận (Holm, M = 4):")
    print(fam_t[[c for c in show if c in fam_t]].round(4).to_string())
    if len(arms_t):
        cols = ["group", "tag", "n", "n_own", "n_expected", "acc", "acc_bo", "f1", "trig_per_q", "hint_compliance",
                "searches", "gen_tokens", "refine_prompt_tokens", "waste_tokens", "wilcoxon_searches_p",
                "wilcoxon_tokens_p"]
        print(arms_t[[c for c in cols if c in arms_t]].round(3).to_string())
    if rate:
        print("Khớp số lần kích hoạt (hedge vs random):", rate)
    return {"family": fam_t, "descriptive": desc_t, "arms": arms_t, "rate": rate, "warnings": warnings}


# ========================================================================= lệnh: E3
def load_branches(results_dir, jobs=None, score_key=None, verbose=True):
    """Đọc outputs/<run>/branches.jsonl của các job được chọn (mặc định: mọi job trừ pilot-*). Không đọc
    branches_stale.jsonl. Như load_runs, một run có ở nhiều job thì chỉ dùng file của job đứng sau (job chạy tiếp đã
    nạp lại các nhánh xong của phiên trước; dòng cũ đã bị chuyển sang branches_stale.jsonl không được đưa trở lại);
    '<ds>.dev.e3.cfg-<băm>' là cùng run '<ds>.dev.e3' (_pick_run_files), không phải run E3 thứ hai. Bỏ trùng theo
    (dataset, id, boundary, condition, sample, score_key) trong file. Lỗi (AnalysisError) nếu có nhiều score_key mà
    không chỉ rõ --score_key, hoặc một bộ dữ liệu có nhiều run."""
    chosen = _pick_run_files(results_dir, jobs, "branches.jsonl")
    rows = []
    for run, (job, p, where, dir_name) in sorted(chosen.items()):
        if verbose and len(where) > 1:
            print(f"[e3] {run} có ở {where}: {_chosen_note(run, job, dir_name)} (không trộn nhánh giữa các job / cấu hình)")
        with open(p, encoding="utf-8") as f:
            lines = f.readlines()
        for line in lines:
            if not line.strip():
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if not isinstance(r, dict) or "id" not in r or "boundary" not in r or "condition" not in r:
                continue
            ds = r.get("dataset") or run.split(".")[0]
            sk = r.get("score_key") or _score_key_of_run(run)
            m = r.get("metric") if isinstance(r.get("metric"), dict) else {}
            if m:   # cùng quy tắc với load_runs: math_equal cho bộ toán, em cho bộ khác
                correct = float(m.get("math_equal", 0)) if ds in MATH_SETS else float(m.get("em", 0))
            else:
                correct = float(r.get("correct", 0) or 0)
            pred = r.get("pred") or ""
            valid = bool(r["valid"]) if "valid" in r else (pred != "" and not (ds == "gpqa" and len(pred) > 1))
            rows.append({"job": job, "run": run, "dataset": ds, "id": str(r["id"]), "boundary": r["boundary"],
                         "condition": r["condition"], "sample": int(r.get("sample", 0) or 0), "score_key": sk,
                         "score": r.get("score"), "correct": correct, "valid": valid,
                         "gen_tokens": float(r.get("gen_tokens", 0) or 0),
                         "branch_tokens": float(r.get("gen_tokens", 0) or 0) - float(r.get("prefix_tokens", 0) or 0),
                         "search_count": float(r.get("search_count", 0) or 0),
                         "branch_searches": float(r.get("search_count", 0) or 0)
                         - float(r.get("prefix_searches", 0) or 0),
                         "n_trig": int(r.get("n_trig", 0) or 0), "n_trig_fail": int(r.get("n_trig_fail", 0) or 0),
                         "finish": r.get("finish")})
    b = pd.DataFrame(rows)
    if not len(b):
        return b
    keys = sorted(set(b.score_key))
    if score_key is not None:
        b = b[b.score_key == score_key]
    elif len(keys) > 1:
        raise AnalysisError(f"có nhánh E3 với nhiều score_key {keys}: chọn một bằng --score_key")
    multi = b.groupby("dataset").run.nunique()
    if (multi > 1).any():
        bad = {ds: sorted(set(b[b.dataset == ds].run)) for ds in multi[multi > 1].index}
        raise AnalysisError(f"một bộ dữ liệu có nhiều run E3 {bad}: chọn job bằng --jobs")
    return b.drop_duplicates(["dataset", "id", "boundary", "condition", "sample", "score_key"],
                             keep="last").reset_index(drop=True)


E3_CELLS = [("high", "cont"), ("high", "force"), ("low", "cont"), ("low", "force")]


def e3_estimates(b, col="correct"):
    """Ô (ranh giới x nhánh) của từng câu = trung bình các mẫu; chỉ dùng câu đủ cả 4 ô. Delta theo câu =
    (force - cont)_cao - (force - cont)_thấp; KTC bootstrap theo câu; p hoán vị đổi dấu (+1)."""
    cell = b.groupby(["dataset", "id", "boundary", "condition"])[col].mean().unstack(["boundary", "condition"])
    for c in E3_CELLS:
        if c not in cell.columns:
            cell[c] = np.nan
    full = cell[E3_CELLS].dropna()
    res = {"n_questions": int(len(full)), "n_incomplete": int(len(cell) - len(full))}
    if not len(full):
        return res
    gain_hi = (full[("high", "force")] - full[("high", "cont")]).to_numpy(float)
    gain_lo = (full[("low", "force")] - full[("low", "cont")]).to_numpy(float)
    inter = gain_hi - gain_lo
    est, ci = boot_ci(inter)
    res.update({"cells": {f"{bd}_{cd}": boot_ci(full[(bd, cd)].to_numpy(float)) for bd, cd in E3_CELLS},
                "gain_high": boot_ci(gain_hi), "gain_low": boot_ci(gain_lo), "interaction": [est, ci],
                "perm_p": sign_flip_p(inter)})
    return res


def cmd_e3(results_dir, out, jobs=None, score_key=None, direct_jobs=None):
    """E3: chỉ đọc branches.jsonl của các job được chọn. Số liệu có và không có back-off về đáp án Direct dev (nhánh
    không có đáp án hợp lệ). Bộ toán chấm bằng math_equal. Phạm vi: 'all' (mọi câu dev), 'gpqa', 'qa'."""
    b = load_branches(results_dir, jobs, score_key)
    if not len(b):
        print("chưa có branches.jsonl")
        return {}
    d = load_runs(results_dir, direct_jobs, verbose=False, select=lambda ds, part, tag: tag == "direct" and part == "dev")
    dmap = dict(zip(zip(d.dataset, d.id), d.correct.astype(float))) if len(d) else {}
    inval = ~b.valid.astype(bool)
    found = [(ds, i) in dmap for ds, i in zip(b.dataset, b.id)]
    b["correct_bo"] = [dmap.get((ds, i), c) if bad else c
                       for ds, i, c, bad in zip(b.dataset, b.id, b.correct, inval)]
    n_inval = int(inval.sum())
    n_no_direct = int(sum(1 for bad, ok in zip(inval, found) if bad and not ok))
    if n_inval and n_no_direct:
        print(f"[e3] cảnh báo: {n_no_direct}/{n_inval} nhánh không có đáp án hợp lệ nhưng không tìm thấy câu Direct dev "
              f"tương ứng để back-off (dùng --direct_jobs)")
    res = {"score_key": sorted(set(b.score_key))[0], "runs": sorted(set(zip(b.job, b.run))),
           "n_branches": int(len(b)), "samples": sorted(int(x) for x in set(b["sample"])),
           "backoff": {"n_invalid": n_inval, "n_without_direct": n_no_direct, "n_direct_dev": len(dmap)},
           "scopes": {}}
    cell_rows = []
    for scope, dss in [("all", None)] + list(GROUPS.items()):
        s = b if dss is None else b[b.dataset.isin(dss)]
        if not len(s):
            continue
        res["scopes"][scope] = {"raw": e3_estimates(s, "correct"), "backoff": e3_estimates(s, "correct_bo")}
        for bd, cd in E3_CELLS:
            c = s[(s.boundary == bd) & (s.condition == cd)]
            nt = float(c.n_trig.sum())
            cell_rows.append({"scope": scope, "boundary": bd, "condition": cd, "n_branches": int(len(c)),
                              "acc": float(c.correct.mean()) if len(c) else np.nan,
                              "acc_bo": float(c.correct_bo.mean()) if len(c) else np.nan,
                              "valid": float(c.valid.mean()) if len(c) else np.nan,
                              "branch_tokens": float(c.branch_tokens.mean()) if len(c) else np.nan,
                              "branch_searches": float(c.branch_searches.mean()) if len(c) else np.nan,
                              "hint_compliance": (nt - float(c.n_trig_fail.sum())) / nt if nt else np.nan})
    allr = res["scopes"].get("all", {}).get("raw", {})
    res.update({k: allr.get(k) for k in ("n_questions", "gain_high", "gain_low", "interaction", "perm_p")})
    with open(os.path.join(out, "e3_result.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=2, default=_f)
    cells = pd.DataFrame(cell_rows)
    cells.to_csv(os.path.join(out, "e3_cells.csv"), index=False)
    print(cells.round(3).to_string())
    for scope, v in res["scopes"].items():
        for var in ("raw", "backoff"):
            e = v[var]
            if e.get("n_questions"):
                print(f"E3 {scope} ({var}): {e['n_questions']} câu, Delta = {e['interaction'][0]:+.3f} "
                      f"[{e['interaction'][1][0]:+.3f}, {e['interaction'][1][1]:+.3f}], p hoán vị = {e['perm_p']:.4f}")
    return res


# ============================================================================== main
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["table", "fig1", "signal", "gate", "calibrate", "compare", "e3"])
    ap.add_argument("--results", default=os.path.join(ROOT, "results"))
    ap.add_argument("--out", default=os.path.join(HERE, "out"))
    ap.add_argument("--jobs", nargs="*", help="chỉ đọc các job này, job sau ưu tiên hơn (mặc định: mọi job trừ pilot-*)")
    ap.add_argument("--score_key", default=None, help="e3: chỉ dùng nhánh có score_key này (bắt buộc nếu có nhiều)")
    ap.add_argument("--direct_jobs", nargs="*", default=None,
                    help="e3: job chứa run Direct dev để back-off (mặc định: mọi job trừ pilot-*)")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    try:
        if a.cmd == "e3":
            cmd_e3(a.results, a.out, a.jobs, a.score_key, a.direct_jobs)
        else:
            df = load_runs(a.results, a.jobs)
            print(f"{len(df)} dòng, runs: {sorted(set(df.run)) if len(df) else []}")
            {"table": cmd_table, "fig1": cmd_fig1, "signal": cmd_signal, "gate": cmd_gate,
             "calibrate": cmd_calibrate, "compare": cmd_compare}[a.cmd](df, a.out)
    except AnalysisError as e:
        print(f"lỗi: {e}")
        sys.exit(2)
