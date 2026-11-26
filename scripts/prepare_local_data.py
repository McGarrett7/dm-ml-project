# prepare_local_data.py
"""Build evaluation subsets + pooled paragraph corpora for the local retriever (A1).

For each dataset, the corpus is the union (deduplicated by title) of all context
paragraphs over the WHOLE validation split (~7.4k questions for HotpotQA,
~12.6k for 2Wiki), so each question's 2 gold paragraphs must be found among
tens of thousands of paragraphs, not among its own 10.

Output:
  data/QA_Datasets/{name}.json   -> [{"Question", "answer": [str], "supporting_titles", "type", "level", "id"}]
  data/corpus/{name}.jsonl       -> {"id", "title", "text"} per line

Usage:
  python scripts/prepare_local_data.py --n 200 --seed 42
"""
import argparse
import json
import os
import random

from datasets import load_dataset

SOURCES = {
    # HF repo, config, split
    "hotpotqa": ("hotpotqa/hotpot_qa", "distractor", "validation"),
    "2wiki": ("framolfese/2WikiMultihopQA", None, "validation"),
}


def build(name: str, n: int, seed: int, out_root: str):
    repo, config, split = SOURCES[name]
    ds = load_dataset(repo, config, split=split) if config else load_dataset(repo, split=split)

    corpus = {}
    for ex in ds:
        ctx = ex["context"]
        for title, sents in zip(ctx["title"], ctx["sentences"]):
            text = " ".join(s.strip() for s in sents).strip()
            if title not in corpus or len(text) > len(corpus[title]):
                corpus[title] = text

    corpus_dir = os.path.join(out_root, "corpus")
    os.makedirs(corpus_dir, exist_ok=True)
    corpus_path = os.path.join(corpus_dir, f"{name}.jsonl")
    with open(corpus_path, "w", encoding="utf-8") as f:
        for i, (title, text) in enumerate(sorted(corpus.items())):
            f.write(json.dumps({"id": f"{name}-{i}", "title": title, "text": text}, ensure_ascii=False) + "\n")

    idx = list(range(len(ds)))
    random.Random(seed).shuffle(idx)
    items = []
    for i in idx[:n]:
        ex = ds[i]
        items.append({
            "id": ex.get("id", str(i)),
            "Question": ex["question"],
            "answer": [ex["answer"]],
            "supporting_titles": sorted(set(ex["supporting_facts"]["title"])),
            "type": ex.get("type", ""),
            "level": ex.get("level", ""),
        })
    qa_dir = os.path.join(out_root, "QA_Datasets")
    os.makedirs(qa_dir, exist_ok=True)
    with open(os.path.join(qa_dir, f"{name}.json"), "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=2)

    print(f"{name}: {len(ds)} dev questions, corpus {len(corpus)} paragraphs -> {corpus_path}; sampled {len(items)}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", nargs="+", default=["hotpotqa", "2wiki"])
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out_root", default="./data")
    a = ap.parse_args()
    for name in a.datasets:
        build(name, a.n, a.seed, a.out_root)
