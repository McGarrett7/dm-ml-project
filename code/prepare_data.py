"""Chuẩn bị dữ liệu theo đúng định dạng JSON của notebook gốc `data/data_pre_precess.ipynb`.

Khác bản gốc: (i) tải trực tiếp từ nguồn công khai (không cần tải tay), (ii) xáo phương án GPQA có seed
(bản gốc dùng random.shuffle không seed -> thứ tự A/B/C/D không tái lập được), (iii) tạo sẵn các tập
dev/test cố định (seed 2026) trong data/splits/.

Chạy:  python prepare_data.py --out data --qa_n 40 --qa_dev 10 --gpqa_dev 48
"""
import argparse
import csv
import io
import json
import os
import random
import zipfile

import requests

UA = {"User-Agent": "SearchO1-Reproduction/1.0 (course project)"}
FLASHRAG = "https://huggingface.co/datasets/RUC-NLPIR/FlashRAG_datasets/resolve/main/{name}/{split}.jsonl"
QA = {  # tên trong repo gốc -> (thư mục FlashRAG, split dùng trong bài báo)
    "nq": ("nq", "test"), "triviaqa": ("triviaqa", "test"), "hotpotqa": ("hotpotqa", "dev"),
    "2wiki": ("2wikimultihopqa", "dev"), "musique": ("musique", "dev"), "bamboogle": ("bamboogle", "test"),
}
GPQA_ZIP = "https://github.com/idavidrein/gpqa/raw/main/dataset.zip"
GPQA_PASSWORD = b"deserted-untie-orchid"  # mật khẩu công khai trong README của GPQA (chống rò rỉ vào dữ liệu huấn luyện)
ROWS_API = "https://datasets-server.huggingface.co/rows?dataset={ds}&config=default&split=train&offset={off}&length=100"


def get(url, **kw):
    r = requests.get(url, headers=UA, timeout=120, **kw)
    r.raise_for_status()
    return r


def dump(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)


def prep_qa(out, data_num=500):
    for name, (folder, split) in QA.items():
        lines = get(FLASHRAG.format(name=folder, split=split)).text.splitlines()
        data = []
        for i, line in enumerate(lines[:data_num]):
            d = json.loads(line)
            data.append({"id": i, "Question": d["question"], "answer": d["golden_answers"]})
        dump(data, os.path.join(out, "QA_Datasets", f"{name}.json"))
        print(f"{name}: {len(data)} câu (500 dòng đầu {folder}/{split}, như bài báo)")


def prep_gpqa(out, seed=2026):
    z = zipfile.ZipFile(io.BytesIO(get(GPQA_ZIP).content))
    for split in ["diamond", "main", "extended"]:
        name = [n for n in z.namelist() if n.endswith(f"gpqa_{split}.csv")][0]
        text = z.read(name, pwd=GPQA_PASSWORD).decode("utf-8")
        rows = list(csv.DictReader(io.StringIO(text)))
        data = []
        for idx, row in enumerate(rows):
            answers = [("Correct Answer", row["Correct Answer"]), ("Incorrect Answer 1", row["Incorrect Answer 1"]),
                       ("Incorrect Answer 2", row["Incorrect Answer 2"]), ("Incorrect Answer 3", row["Incorrect Answer 3"])]
            random.Random(f"{seed}-{split}-{idx}").shuffle(answers)  # seed riêng cho từng câu
            letters = ["A", "B", "C", "D"]
            correct = letters[[lab for lab, _ in answers].index("Correct Answer")]
            choices = "\n".join(f"({letters[i]}) {ans.strip()}" for i, (_, ans) in enumerate(answers))
            data.append({"id": idx, "Question": f"{row['Question']} Choices:\n{choices}\n",
                         "Subdomain": row["Subdomain"], "High-level domain": row["High-level domain"],
                         "Correct Answer": row["Correct Answer"], "Correct Choice": correct})
        dump(data, os.path.join(out, "GPQA", f"{split}.json"))
        print(f"gpqa/{split}: {len(data)} câu")


def prep_math(out):
    lines = get("https://huggingface.co/datasets/HuggingFaceH4/MATH-500/resolve/main/test.jsonl").text.splitlines()
    data = []
    for i, line in enumerate(lines):
        d = json.loads(line)
        data.append({"id": i, "Question": d["problem"], "solution": d["solution"], "answer": d["answer"],
                     "subject": d["subject"], "level": d["level"], "unique_id": d["unique_id"]})
    dump(data, os.path.join(out, "MATH500", "test.json"))
    print(f"math500: {len(data)} câu")


def _hf_rows(ds):
    rows, off = [], 0
    while True:
        js = get(ROWS_API.format(ds=ds, off=off)).json()
        batch = [r["row"] for r in js.get("rows", [])]
        rows += batch
        off += len(batch)
        if not batch or off >= js.get("num_rows_total", 0):
            return rows


def prep_aime_amc(out):
    aime = [r for r in _hf_rows("project-numina/aimo-validation-aime") if "2024_AIME" in (r.get("url") or "")]
    dump([{"id": i, "Question": r["problem"], "Solution": r.get("solution", ""), "answer": str(int(r["answer"]))}
          for i, r in enumerate(aime)], os.path.join(out, "AIME", "test.json"))
    amc = [r for r in _hf_rows("project-numina/aimo-validation-amc") if "2023" in (r.get("url") or "")]
    dump([{"id": i, "Question": r["problem"], "answer": str(int(float(r["answer"]))), "url": r["url"]}
          for i, r in enumerate(amc)], os.path.join(out, "AMC", "test.json"))
    print(f"aime24: {len(aime)} câu, amc23: {len(amc)} câu")


def make_splits(out, qa_n, qa_dev, gpqa_dev, seed=2026):
    rng = random.Random(seed)
    splits = {}
    # GPQA diamond: dev/test phân tầng theo lĩnh vực
    gp = json.load(open(os.path.join(out, "GPQA", "diamond.json"), encoding="utf-8"))
    by_dom = {}
    for it in gp:
        by_dom.setdefault(it["High-level domain"], []).append(it["id"])
    dev = []
    for dom, ids in sorted(by_dom.items()):
        ids = sorted(ids)
        rng.shuffle(ids)
        dev += ids[: round(gpqa_dev * len(ids) / len(gp))]
    splits["gpqa_dev"] = sorted(dev)
    splits["gpqa_test"] = sorted(i["id"] for i in gp if i["id"] not in set(dev))
    for name in ["hotpotqa", "2wiki", "musique", "bamboogle", "nq", "triviaqa"]:
        ids = [it["id"] for it in json.load(open(os.path.join(out, "QA_Datasets", f"{name}.json"), encoding="utf-8"))]
        ids = sorted(ids)
        rng.shuffle(ids)
        pick = ids[:qa_n]
        splits[f"{name}_dev"] = sorted(pick[:qa_dev])
        splits[f"{name}_test"] = sorted(pick[qa_dev:])
    for k, v in splits.items():
        dump(v, os.path.join(out, "splits", f"{k}.json"))
    print({k: len(v) for k, v in splits.items()})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data")
    ap.add_argument("--qa_n", type=int, default=40)
    ap.add_argument("--qa_dev", type=int, default=10)
    ap.add_argument("--gpqa_dev", type=int, default=48)
    ap.add_argument("--skip_math", action="store_true")
    a = ap.parse_args()
    prep_qa(a.out)
    prep_gpqa(a.out)
    if not a.skip_math:
        prep_math(a.out)
        prep_aime_amc(a.out)
    make_splits(a.out, a.qa_n, a.qa_dev, a.gpqa_dev)
