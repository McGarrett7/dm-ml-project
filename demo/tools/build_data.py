"""Trích dữ liệu cho demo từ kết quả thật đã chạy trên Kaggle (thư mục Code/search_01_develop/results).

  python demo/tools/build_data.py

Ghi ra demo/data/:
  traces.json          vết suy luận Search-o1 thật trên các bộ hỏi đáp (để phát lại từng bước)
  hedge_timeline.json  điểm do dự theo từng đoạn của các lượt HedgeGate trên GPQA (CHỈ SỐ LIỆU, không có
                       nội dung câu hỏi: tác giả GPQA đề nghị không công bố câu hỏi dưới dạng văn bản)
  results.json         số liệu tổng hợp cho tab Kết quả (cùng bộ lọc "các câu đầu" với báo cáo)
"""
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DEMO = os.path.dirname(HERE)
CODE = os.environ.get("SEARCHO1_CODE", os.path.join(os.path.dirname(DEMO), "Code", "search_01_develop"))
RES = os.path.join(CODE, "results")
OUT = os.path.join(CODE, "analysis", "out")
DATA = os.path.join(DEMO, "data")
sys.path.insert(0, os.path.join(CODE, "analysis"))
sys.path.insert(0, os.path.join(CODE, "scripts"))
sys.path.insert(0, DEMO)
import analyze as A  # noqa: E402
import make_tex as M  # noqa: E402
from demo_core import trace_parse as TP  # noqa: E402

NAMES = {"bamboogle": "Bamboogle", "hotpotqa": "HotpotQA", "2wiki": "2WikiMultihopQA", "musique": "MuSiQue",
         "gpqa": "GPQA diamond"}
QA_FILE = {"bamboogle": "bamboogle.json", "hotpotqa": "hotpotqa.json", "2wiki": "2wiki.json", "musique": "musique.json"}


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def qa_items(ds):
    data = json.load(open(os.path.join(CODE, "data", "QA_Datasets", QA_FILE[ds]), encoding="utf-8"))
    return {str(x.get("id", i)): x for i, x in enumerate(data)}


def segments(rec):
    """Tách đầu ra thành các bước (dùng chung bộ tách với tab Chạy trực tiếp)."""
    return TP.segments(rec["output"], rec.get("searches"))


def build_traces():
    jobs = ["e1s-qa-bamboogle", "e1s-qa-hotpotqa", "e1s-qa-musique", "e1v2-2wiki40", "e1v2-dev-so1"]
    df = A.load_runs(RES, jobs, verbose=False)
    test = M.apply_first(df[df.part == "test"], "test", {"gpqa": 50, "qa": 27})
    key = {(r.dataset, r.part, r.tag, str(r.id)): r for r in df.itertuples()}
    picks = []
    # 1) Ví dụ của Phụ lục C: Bamboogle câu 106, tập dev
    picks.append(("bamboogle", "dev", "106", "e1v2-dev-so1", "bamboogle.dev.searcho1", "Ví dụ trong Phụ lục C"))
    # 2) Tập kiểm tra: ưu tiên câu Search-o1 đúng mà suy luận trực tiếp sai; thêm một câu Search-o1 sai
    run_of = {"bamboogle": ("e1s-qa-bamboogle", "bamboogle.test.searcho1"), "hotpotqa": ("e1s-qa-hotpotqa", "hotpotqa.test.searcho1"),
              "musique": ("e1s-qa-musique", "musique.test.searcho1"), "2wiki": ("e1v2-2wiki40", "2wiki.test.searcho1")}
    for ds in ["hotpotqa", "musique", "2wiki", "bamboogle"]:
        so = test[(test.dataset == ds) & (test.tag == "searcho1")]
        dr = {str(r.id): r for r in test[(test.dataset == ds) & (test.tag == "direct")].itertuples()}
        good = [r for r in so.itertuples() if r.correct == 1 and r.searches >= 2 and str(r.id) in dr and dr[str(r.id)].correct == 0]
        good.sort(key=lambda r: (r.out_len, str(r.id)))
        for r in good[:2]:
            picks.append((ds, "test", str(r.id), *run_of[ds], "Search-o1 đúng, suy luận trực tiếp sai"))
        bad = [r for r in so.itertuples() if r.correct == 0 and r.searches >= 1]
        bad.sort(key=lambda r: (r.out_len, str(r.id)))
        if ds in ("hotpotqa", "bamboogle") and bad:
            picks.append((ds, "test", str(bad[0].id), *run_of[ds], "Search-o1 vẫn sai (ví dụ thất bại)"))
    items = {ds: qa_items(ds) for ds in QA_FILE}
    traces = []
    for ds, part, qid, job, run, note in picks:
        recs = {str(r["id"]): r for r in read_jsonl(os.path.join(RES, job, "outputs", run, "records.jsonl"))}
        rec = recs[qid]
        so = key.get((ds, part, "searcho1", qid))
        dr = key.get((ds, part, "direct", qid))
        item = items[ds][qid]
        traces.append({
            "key": f"{ds}-{part}-{qid}", "dataset": ds, "dataset_name": NAMES[ds], "part": part, "id": qid, "note": note,
            "question": item["Question"], "gold": item["answer"],
            "pred": getattr(so, "pred", None), "correct": float(getattr(so, "correct", 0) or 0),
            "direct_pred": getattr(dr, "pred", None) if dr is not None else None,
            "direct_correct": float(dr.correct) if dr is not None else None,
            "stats": {"gen_tokens": rec["gen_tokens"], "searches": rec["search_count"], "llm_calls": rec["llm_calls"],
                      "refine_tokens": rec["refine_tokens"], "time_sec": round(rec.get("time_sec", 0), 1)},
            "segments": segments(rec),
            "paragraph_h_epi": [round(p.get("h_epi", 0.0), 1) for p in rec.get("paragraphs", [])],
        })
    return traces


def build_hedge_timeline():
    df = A.load_runs(RES, ["e1v2-gpqa-so1", "e3s-gpqa-base", "e4s-gpqa-hedge", "e4s-gpqa-random"], verbose=False)
    df = M.apply_first(df[(df.part == "test") & (df.dataset == "gpqa")], "test", {"gpqa": 50, "qa": 27})
    corr = {}
    for r in df.itertuples():
        corr.setdefault(str(r.id), {})[r.tag] = int(r.correct)
    dom = {str(r.id): r.domain for r in df.itertuples()}
    tau = json.load(open(os.path.join(OUT, "calibration.json"), encoding="utf-8"))["gpqa"]["hedge"]["tau"]
    rows = []
    for rec in read_jsonl(os.path.join(RES, "e4s-gpqa-hedge", "outputs", "gpqa.test.hedge", "records.jsonl")):
        qid = str(rec["id"])
        if qid not in corr:
            continue
        paras = [{"h": round(p.get("h_epi", 0.0), 1), "fired": bool(p.get("fired")), "self": bool(p.get("followed_by_query")),
                  "answered": bool(p.get("answered"))} for p in rec.get("paragraphs", [])]
        src = [s.get("source") for s in rec.get("searches", [])]
        rows.append({"id": qid, "domain": dom.get(qid), "paragraphs": paras, "n_trig": rec.get("n_trig", 0),
                     "searches_model": src.count("model"), "searches_trig": src.count("trigger"),
                     "correct": corr[qid]})
    rows.sort(key=lambda r: (-r["n_trig"], r["id"]))
    return {"tau": tau, "window": 2, "cooldown": 600, "max_triggers": 3, "rows": rows,
            "note": "Chỉ có số liệu; nội dung câu hỏi GPQA không được đưa vào demo."}


def build_results():
    jobs = ["e1v2-dev-so1", "e1v2-dev-base", "e1v2-2wiki40", "e1v2-gpqa-so1", "e3s-gpqa-base",
            "e1s-qa-bamboogle", "e1s-qa-musique", "e1s-qa-hotpotqa"]
    df = A.load_runs(RES, jobs, verbose=False)
    df = M.apply_first(df[df.part == "test"], "test", {"gpqa": 50, "qa": 27})
    e1 = []
    paper = {"gpqa": (58.1, 58.6, 63.6), "hotpotqa": (25.4, 34.2, 45.2), "2wiki": (34.4, 35.6, 58.0),
             "musique": (9.0, 10.6, 16.6), "bamboogle": (38.4, 55.2, 56.0)}
    for ds in ["gpqa", "hotpotqa", "2wiki", "musique", "bamboogle"]:
        row = {"dataset": NAMES[ds], "n": int((df[(df.dataset == ds) & (df.tag == "searcho1")]).shape[0]),
               "paper_direct": paper[ds][0], "paper_stdrag": paper[ds][1], "paper_searcho1": paper[ds][2]}
        for tag in ["direct", "stdrag", "searcho1"]:
            s = df[(df.dataset == ds) & (df.tag == tag)]
            row[tag] = round(100 * float(s.correct.mean()), 1) if len(s) else None
            row[tag + "_searches"] = round(float(s.searches.mean()), 2) if len(s) else None
        e1.append(row)
    sig = json.load(open(os.path.join(OUT, "signal_validity.json"), encoding="utf-8"))
    e2 = []
    for feat, name in [("h_epi", "Mật độ do dự nhận thức"), ("hvr", "HVR"), ("h_reflect", "Phản tư"), ("mean_ent", "Entropy trung bình")]:
        r = {"feature": name}
        for h in ["H1", "H3"]:
            for g in ["gpqa", "qa"]:
                v = sig.get(f"{h}_dev_{g}_{feat}")
                r[f"{h}_{g}"] = [round(v["auroc"], 2), round(v["ci"][0], 2), round(v["ci"][1], 2)] if v else None
        e2.append(r)
    e3 = json.load(open(os.path.join(OUT, "e3_result.json"), encoding="utf-8"))["scopes"]["gpqa"]["raw"]
    arms = {r["tag"]: r for r in csv.DictReader(open(os.path.join(OUT, "e4_arms.csv"), encoding="utf-8")) if r["group"] == "gpqa"}
    conf = [r for r in csv.DictReader(open(os.path.join(OUT, "e4_confirmatory.csv"), encoding="utf-8")) if r["group"] == "gpqa"]
    f = lambda x: round(float(x), 3) if x not in ("", None) else None  # noqa: E731
    e4 = {"arms": [{"tag": t, "name": n, "acc": f(arms[t]["acc"]), "searches": f(arms[t]["searches"]),
                    "trig": f(arms[t]["trig_per_q"]), "gen_tokens": f(arms[t]["gen_tokens"]),
                    "refine_prompt_tokens": f(arms[t]["refine_prompt_tokens"]), "time_sec": f(arms[t]["time_sec"])}
                   for t, n in [("searcho1", "Search-o1"), ("hedge", "HedgeGate"), ("random", "Ngẫu nhiên")] if t in arms],
          "tests": [{"arm": r["arm"], "ref": r["ref"], "diff": f(r["diff"]), "ci": [f(r["ci_lo"]), f(r["ci_hi"])],
                     "p": f(r["mcnemar_p"]), "p_holm": f(r["mcnemar_p_holm"])} for r in conf]}
    return {"e1": e1, "e2": e2, "e3": {"n": e3["n_questions"], "gain_high": e3["gain_high"], "gain_low": e3["gain_low"],
                                       "interaction": e3["interaction"], "perm_p": e3["perm_p"]}, "e4": e4,
            "setup": {"model": "Qwen3-14B-AWQ", "hardware": "Kaggle, 2 × NVIDIA T4", "gpqa_n": 50, "qa_n": 27}}


def main():
    os.makedirs(DATA, exist_ok=True)
    tr = build_traces()
    json.dump(tr, open(os.path.join(DATA, "traces.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    hl = build_hedge_timeline()
    json.dump(hl, open(os.path.join(DATA, "hedge_timeline.json"), "w", encoding="utf-8"), ensure_ascii=False,
              separators=(",", ":"))
    rs = build_results()
    json.dump(rs, open(os.path.join(DATA, "results.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"traces: {len(tr)} | hedge_timeline: {len(hl['rows'])} câu GPQA | results: E1 {len(rs['e1'])} bộ")
    for t in tr:
        print(f"  {t['key']:22s} tìm={t['stats']['searches']} đúng={t['correct']} trực_tiếp_đúng={t['direct_correct']} | {t['note']}")


if __name__ == "__main__":
    main()
