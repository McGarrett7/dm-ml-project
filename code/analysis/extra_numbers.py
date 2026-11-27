"""Các số phụ cho phần văn bản của báo cáo (không nằm trong bảng). In ra JSON và ghi analysis/out/extra_numbers.json."""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import analyze as A  # noqa: E402
import make_tex as M  # noqa: E402

RES = os.path.join(A.ROOT, "results")
E1 = ["e1v2-dev-so1", "e1v2-dev-base", "e1v2-2wiki40", "e1v2-gpqa-so1", "e3s-gpqa-base",
      "e1s-qa-bamboogle", "e1s-qa-musique", "e1s-qa-hotpotqa"]


def r3(x):
    return round(float(x), 3)


def main():
    df = A.apply_backoff(A.load_runs(RES, E1, verbose=False))
    test = M.apply_first(df[df.part == "test"], "test", {"gpqa": 50, "qa": 27})
    dev = df[df.part == "dev"]
    out = {"test": {}, "dev": {}}
    for part, d in [("test", test), ("dev", dev)]:
        for (ds, tag), s in d.groupby(["dataset", "tag"]):
            rec = {"n": int(len(s)), "acc": r3(s.correct.mean()), "acc_bo": r3(s.correct_bo.mean()),
                   "valid": r3(s.valid.mean()), "finish": s.finish.value_counts().to_dict(),
                   "gen_tokens": r3(s.gen_tokens.mean())}
            if tag == "searcho1":
                n_s = s.searches.sum()
                rec.update({"tag_rate": r3(s.has_query_tag.mean()), "searches": r3(s.searches.mean()),
                            "refine_tokens": r3(s.refine_tokens.mean()),
                            "refine_prompt_per_search": r3(s.refine_prompt_tokens.sum() / n_s) if n_s else None,
                            "boq_in_think": int(s.boq_in_think.sum()), "boq_total": int(s.boq_total.sum()),
                            "dup": int(s.n_dup.sum()), "limit": int(s.n_limit.sum()),
                            "refine_truncated": int(s.refine_truncated.sum())})
            out[part][f"{ds}.{tag}"] = rec
    # giờ GPU theo job (dòng cuối kernel.log) và số truy vấn Serper khác nhau (khóa bộ đệm)
    mins, keys = {}, set()
    for jd in sorted(glob.glob(os.path.join(RES, "*"))):
        p = os.path.join(jd, "logs", "kernel.log")
        if os.path.exists(p):
            m = re.findall(r"^\[\s*([\d.]+) min\]", open(p, encoding="utf-8", errors="replace").read(), re.M)
            if m:
                mins[os.path.basename(jd)] = float(m[-1])
        c = os.path.join(jd, "cache", "serper", "search_cache.json")
        if os.path.exists(c):
            try:
                keys |= set(json.load(open(c, encoding="utf-8")).keys())
            except ValueError:
                pass
    out["job_minutes"] = mins
    out["gpu_hours_measured"] = round(sum(mins.values()) / 60, 1)
    out["serper_unique_queries"] = len(keys)
    json.dump(out, open(os.path.join(HERE, "out", "extra_numbers.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
