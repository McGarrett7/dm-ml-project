# analyze_runs.py
"""Aggregate run_stats.json files: accuracy/cost table (A2), error taxonomy (A3),
faithfulness + win/loss of NLI verification (B2).

Usage:
  python scripts/analyze_runs.py --runs outputs/runs.baselines/hotpotqa.* \
      --corpus data/corpus/hotpotqa.jsonl --out analysis/hotpotqa \
      --compare outputs/.../hotpotqa.qwen3-4b.search_o1.rid.log outputs/.../hotpotqa.qwen3-4b.search_o1.rid.nli
"""
import argparse
import csv
import json
import os
import random
import re
import string
from collections import Counter

import numpy as np


def norm(s: str) -> str:
    s = (s or "").lower()
    s = "".join(ch for ch in s if ch not in set(string.punctuation))
    s = re.sub(r"\b(a|an|the)\b", " ", s)
    return " ".join(s.split())


def load(run_dir):
    with open(os.path.join(run_dir, "run_stats.json"), encoding="utf-8") as f:
        return json.load(f)


def info_text(search):
    """Information actually inserted into the reasoning chain for one search."""
    return search.get("verified_info", search.get("refined_info", ""))


# ---------------------------------------------------------------- A2
def summarize(run_dir):
    st = load(run_dir)
    pq = st["per_question"]
    m = lambda k: float(np.mean([q["metrics"][k] for q in pq])) * 100
    n = len(pq)
    row = {
        "run": os.path.basename(run_dir.rstrip("/\\")),
        "n": n,
        "EM": m("em"), "F1": m("f1"), "Acc": m("acc"),
        "searches/q": np.mean([q["search_count"] for q in pq]),
        "gen_tok/q": np.mean([q["gen_tokens"] for q in pq]),
        "refine_in_tok/q": np.mean([q["refine_prompt_tokens"] for q in pq]),
        "refine_out_tok/q": np.mean([q["refine_output_tokens"] for q in pq]),
        "total_tok/q": np.mean([q["gen_tokens"] + q["refine_prompt_tokens"] + q["refine_output_tokens"] for q in pq]),
        "sec/q": st["total_time_s"] / n,
        "no_answer%": 100 * np.mean([not q["pred_answer"] for q in pq]),
    }
    for k, v in st.get("timers_s", {}).items():
        row[f"t_{k}%"] = 100 * v / st["total_time_s"] if st["total_time_s"] else 0
    # B2 faithfulness (only when the run used --verify log/filter/drop)
    nli = [s["nli"] for q in pq for s in q["searches"] if s.get("nli") and not s["nli"].get("skipped")]
    if nli:
        tot = sum(d["n_sent"] for d in nli)
        row["supported_sent%"] = 100 * sum(d["n_supported"] for d in nli) / max(tot, 1)
        row["fully_supported_info%"] = 100 * np.mean([d["n_supported"] == d["n_sent"] for d in nli])
        row["changed_info%"] = 100 * np.mean([d["changed"] for d in nli])
    return row


# ---------------------------------------------------------------- A3
def categorize(q, corpus):
    """Heuristic error category for a wrong answer (acc == 0)."""
    if not q["pred_answer"]:
        return "E1_no_answer"
    if q["search_count"] == 0:
        return "E2_no_search"
    gold_titles = set(q.get("supporting_titles") or [])
    got_titles = {t for s in q["searches"] for t in s["titles"]}
    if gold_titles and not gold_titles <= got_titles:
        return "E3_retrieval_miss" if not gold_titles & got_titles else "E3b_retrieval_partial"
    golds = [norm(a) for a in q["answer"]]
    if any(g in ("yes", "no") for g in golds):
        return "E5_reasoning"  # literal answer check is meaningless for yes/no
    in_docs = any(g and g in norm(corpus.get(t, "")) for t in got_titles for g in golds)
    in_info = any(g and g in norm(info_text(s)) for s in q["searches"] for g in golds)
    if in_docs and not in_info:
        return "E4_refine_loss"
    return "E5_reasoning"


def error_analysis(run_dir, corpus, out_dir, n_manual, seed):
    pq = load(run_dir)["per_question"]
    wrong = [q for q in pq if q["metrics"]["acc"] == 0]
    cats = Counter(categorize(q, corpus) for q in wrong)
    random.Random(seed).shuffle(wrong)
    run_name = os.path.basename(run_dir.rstrip("/\\"))
    path = os.path.join(out_dir, f"manual_{run_name}.csv")
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["idx", "question", "gold", "pred", "auto_category", "queries", "inserted_info", "manual_category", "note"])
        for q in wrong[:n_manual]:
            w.writerow([q["idx"], q["question_text"], " | ".join(q["answer"]), q["pred_answer"], categorize(q, corpus),
                        " || ".join(s["query"] for s in q["searches"]),
                        " || ".join(info_text(s)[:400] for s in q["searches"]), "", ""])
    return len(pq), len(wrong), cats, path


# ---------------------------------------------------------------- B2 win/loss
def compare(base_dir, new_dir):
    a = {q["idx"]: q for q in load(base_dir)["per_question"]}
    b = {q["idx"]: q for q in load(new_dir)["per_question"]}
    common = sorted(set(a) & set(b))
    win = sum(a[i]["metrics"]["acc"] == 0 and b[i]["metrics"]["acc"] == 1 for i in common)
    loss = sum(a[i]["metrics"]["acc"] == 1 and b[i]["metrics"]["acc"] == 0 for i in common)
    # McNemar exact (binomial) two-sided p-value
    from math import comb
    n = win + loss
    p = min(1.0, 2 * sum(comb(n, k) for k in range(0, min(win, loss) + 1)) / 2 ** n) if n else 1.0
    return {"n": len(common), "win": win, "loss": loss, "tie": len(common) - win - loss, "mcnemar_p": p}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--corpus", default=None)
    ap.add_argument("--out", default="analysis")
    ap.add_argument("--errors_for", nargs="*", default=None, help="runs to run A3 on (default: all with searches)")
    ap.add_argument("--compare", nargs=2, default=None, metavar=("BASE", "NEW"))
    ap.add_argument("--n_manual", type=int, default=30)
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    runs = [r for r in a.runs if os.path.exists(os.path.join(r, "run_stats.json"))]
    rows = [summarize(r) for r in runs]
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with open(os.path.join(a.out, "summary.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    print("\n== A2: accuracy / cost ==")
    for r in rows:
        print({k: (round(v, 2) if isinstance(v, float) else v) for k, v in r.items()})

    corpus = {}
    if a.corpus:
        with open(a.corpus, encoding="utf-8") as f:
            for line in f:
                d = json.loads(line)
                corpus[d["title"]] = d["text"]
    targets = a.errors_for if a.errors_for is not None else [r for r in runs if "direct" not in r]
    print("\n== A3: error categories (wrong = acc 0) ==")
    err_rows = []
    for r in targets:
        n, nw, cats, path = error_analysis(r, corpus, a.out, a.n_manual, a.seed)
        print(os.path.basename(r.rstrip("/\\")), f"wrong {nw}/{n}", dict(sorted(cats.items())), "->", path)
        err_rows.append({"run": os.path.basename(r.rstrip("/\\")), "n": n, "wrong": nw, **cats})
    if err_rows:
        keys = list(dict.fromkeys(k for r in err_rows for k in r))
        with open(os.path.join(a.out, "errors.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys, restval=0)
            w.writeheader()
            w.writerows(err_rows)

    if a.compare:
        res = compare(*a.compare)
        print("\n== B2: per-question win/loss (acc) ==", res)
        with open(os.path.join(a.out, "compare.json"), "w", encoding="utf-8") as f:
            json.dump({"base": a.compare[0], "new": a.compare[1], **res}, f, indent=2)


if __name__ == "__main__":
    main()
