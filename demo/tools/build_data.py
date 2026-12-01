"""Trích dữ liệu cho demo từ kết quả thật đã chạy trên Kaggle (thư mục Code/search_01_develop/results).

  python demo/tools/build_data.py

Ghi ra demo/data/:
  traces.json          vết suy luận Search-o1 thật của TOÀN BỘ 108 câu kiểm tra hỏi đáp đã chấm trong E1
                       (27 câu đầu mỗi bộ, đúng thứ tự tệp chia), dùng cho nút "Bốc ngẫu nhiên";
                       kèm ví dụ in trong Phụ lục B của báo cáo
  hedge_timeline.json  điểm do dự theo từng đoạn của các lượt HedgeGate trên 50 câu GPQA kiểm tra (CHỈ SỐ LIỆU,
                       không có nội dung câu hỏi: tác giả GPQA đề nghị không công bố câu hỏi dưới dạng văn bản)
"""
import json
import os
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
from demo_core import trace_parse as TP  # noqa: E402

NAMES = {"bamboogle": "Bamboogle", "hotpotqa": "HotpotQA", "2wiki": "2WikiMultihopQA", "musique": "MuSiQue",
         "gpqa": "GPQA diamond"}
QA_FILE = {"bamboogle": "bamboogle.json", "hotpotqa": "hotpotqa.json", "2wiki": "2wiki.json", "musique": "musique.json"}
FIRST = {"gpqa": 50, "qa": 27}
# job và tên lượt Search-o1 trên tập kiểm tra của từng bộ hỏi đáp (cùng các job dùng cho bảng E1 của báo cáo)
TEST_RUN = {"bamboogle": ("e1s-qa-bamboogle", "bamboogle.test.searcho1"),
            "hotpotqa": ("e1s-qa-hotpotqa", "hotpotqa.test.searcho1"),
            "2wiki": ("e1v2-2wiki40", "2wiki.test.searcho1"),
            "musique": ("e1s-qa-musique", "musique.test.searcho1")}


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def qa_items(ds):
    data = json.load(open(os.path.join(CODE, "data", "QA_Datasets", QA_FILE[ds]), encoding="utf-8"))
    return {str(x.get("id", i)): x for i, x in enumerate(data)}


def ordered_ids(ds, part, n):
    """n câu đầu của tập chia, đúng thứ tự trong tệp dữ liệu (giống make_tex.first_ids nhưng giữ thứ tự)."""
    path = (os.path.join(CODE, "data", "GPQA", "diamond.json") if ds == "gpqa"
            else os.path.join(CODE, "data", "QA_Datasets", QA_FILE[ds]))
    split = set(str(x) for x in json.load(open(os.path.join(CODE, "data", "splits", f"{ds}_{part}.json"),
                                               encoding="utf-8")))
    data = json.load(open(path, encoding="utf-8"))
    ids = [str(it.get("id", i)) for i, it in enumerate(data)]
    return [i for i in ids if i in split][:n]


def build_traces():
    jobs = ["e1s-qa-bamboogle", "e1s-qa-hotpotqa", "e1s-qa-musique", "e1v2-2wiki40", "e1v2-dev-so1"]
    df = A.load_runs(RES, jobs, verbose=False)
    key = {(r.dataset, r.part, r.tag, str(r.id)): r for r in df.itertuples()}
    items = {ds: qa_items(ds) for ds in QA_FILE}

    def make(ds, part, qid, rec, **extra):
        so, dr = key[(ds, part, "searcho1", qid)], key.get((ds, part, "direct", qid))
        item = items[ds][qid]
        return {"key": f"{ds}-{part}-{qid}", "dataset": ds, "dataset_name": NAMES[ds], "part": part, "id": qid,
                "question": item["Question"], "gold": item["answer"],
                "pred": so.pred, "correct": int(so.correct),
                "direct_pred": dr.pred if dr is not None else None,
                "direct_correct": int(dr.correct) if dr is not None else None,
                "stats": {"gen_tokens": rec["gen_tokens"], "searches": rec["search_count"], "llm_calls": rec["llm_calls"],
                          "refine_tokens": rec["refine_tokens"], "time_sec": round(rec.get("time_sec", 0), 1)},
                "segments": TP.segments(rec["output"], rec.get("searches")), **extra}

    pool, per = [], {}
    for ds in ["bamboogle", "hotpotqa", "2wiki", "musique"]:
        job, run = TEST_RUN[ds]
        recs = {str(r["id"]): r for r in read_jsonl(os.path.join(RES, job, "outputs", run, "records.jsonl"))}
        ids = ordered_ids(ds, "test", FIRST["qa"])
        for pos, qid in enumerate(ids, 1):
            pool.append(make(ds, "test", qid, recs[qid], pos=pos, of=len(ids)))
        sub = [t for t in pool if t["dataset"] == ds]
        per[ds] = {"n": len(sub), "searcho1": sum(t["correct"] for t in sub),
                   "direct": sum(t["direct_correct"] or 0 for t in sub)}
    recs = {str(r["id"]): r for r in read_jsonl(os.path.join(RES, "e1v2-dev-so1", "outputs", "bamboogle.dev.searcho1",
                                                               "records.jsonl"))}
    examples = [make("bamboogle", "dev", "106", recs["106"], note="Ví dụ in trong Phụ lục B của báo cáo")]
    summary = {"n": len(pool), "searcho1": sum(t["correct"] for t in pool),
               "direct": sum(t["direct_correct"] or 0 for t in pool), "per_dataset": per}
    return {"summary": summary, "pool": pool, "examples": examples}


def build_hedge_timeline():
    df = A.load_runs(RES, ["e1v2-gpqa-so1", "e3s-gpqa-base", "e4s-gpqa-hedge", "e4s-gpqa-random"], verbose=False)
    order = ordered_ids("gpqa", "test", FIRST["gpqa"])
    pos = {q: i for i, q in enumerate(order, 1)}
    df = df[(df.part == "test") & (df.dataset == "gpqa") & (df.id.astype(str).isin(pos))]
    corr = {}
    for r in df.itertuples():
        corr.setdefault(str(r.id), {})[r.tag] = int(r.correct)
    tau = json.load(open(os.path.join(OUT, "calibration.json"), encoding="utf-8"))["gpqa"]["hedge"]["tau"]
    rows = []
    for rec in read_jsonl(os.path.join(RES, "e4s-gpqa-hedge", "outputs", "gpqa.test.hedge", "records.jsonl")):
        qid = str(rec["id"])
        if qid not in pos:
            continue
        paras = [{"h": round(p.get("h_epi", 0.0), 1), "fired": bool(p.get("fired")), "self": bool(p.get("followed_by_query")),
                  "answered": bool(p.get("answered"))} for p in rec.get("paragraphs", [])]
        src = [s.get("source") for s in rec.get("searches", [])]
        rows.append({"id": qid, "pos": pos[qid], "paragraphs": paras, "n_trig": rec.get("n_trig", 0),
                     "searches_model": src.count("model"), "searches_trig": src.count("trigger"),
                     "correct": corr[qid]})
    rows.sort(key=lambda r: r["pos"])
    return {"tau": tau, "window": 2, "cooldown": 600, "max_triggers": 3, "n": len(rows),
            "n_fired": sum(1 for r in rows if r["n_trig"] > 0), "rows": rows,
            "note": "Chỉ có số liệu; nội dung câu hỏi GPQA không được đưa vào demo."}


def main():
    os.makedirs(DATA, exist_ok=True)
    tr = build_traces()
    json.dump(tr, open(os.path.join(DATA, "traces.json"), "w", encoding="utf-8"), ensure_ascii=False,
              separators=(",", ":"))
    hl = build_hedge_timeline()
    json.dump(hl, open(os.path.join(DATA, "hedge_timeline.json"), "w", encoding="utf-8"), ensure_ascii=False,
              separators=(",", ":"))
    s = tr["summary"]
    print(f"traces: {s['n']} câu kiểm tra hỏi đáp | Search-o1 đúng {s['searcho1']} | trực tiếp đúng {s['direct']}")
    for ds, v in s["per_dataset"].items():
        print(f"  {ds:10s} {v}")
    print(f"hedge_timeline: {hl['n']} câu GPQA, {hl['n_fired']} câu có ít nhất một lần kích hoạt")


if __name__ == "__main__":
    main()
