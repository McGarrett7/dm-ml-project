"""Kế hoạch các job Kaggle. Mỗi job = 1 phiên GPU T4x2 (<= 12 giờ), chạy tuần tự nhiều run.

Quy ước backend tìm kiếm: GPQA (và toán) dùng Serper (Google); các bộ QA gốc Wikipedia dùng MediaWiki API.
Trong mọi phép so sánh, các phương pháp trên cùng một bộ dữ liệu dùng chung một backend.

Job có thể khai báo "requires": danh sách file phẳng phải có trong dataset searcho1-prev (vết nguồn, bộ đệm tìm kiếm,
mô hình cổng). `kaggle_ops.py push` kiểm tra danh sách này trước khi đẩy, kernel kiểm tra lại sau khi nạp prev.
"""
import json
import math
import os
import sys

# Ghim bản đã chạy ở pilot và E1 để mọi nhánh so sánh dùng cùng một engine; các bản sau chỉ là dự phòng.
VLLM_SPECS = ["vllm==0.34.0", "vllm", "vllm==0.11.0"]
MODELS = {
    "qwen3-8b": {"model": "Qwen/Qwen3-8B-AWQ", "tokenizer": "Qwen/Qwen3-8B", "tp": 2, "max_model_len": 32768,
                 "gpu_mem": 0.92, "max_num_seqs": 32},
    "qwen3-14b": {"model": "Qwen/Qwen3-14B-AWQ", "tokenizer": "Qwen/Qwen3-14B", "tp": 2, "max_model_len": 32768,
                  "gpu_mem": 0.92, "max_num_seqs": 24},
    "qwen3-4b": {"model": "Qwen/Qwen3-4B-AWQ", "tokenizer": "Qwen/Qwen3-4B", "tp": 2, "max_model_len": 32768,
                 "gpu_mem": 0.92, "max_num_seqs": 48},
}
QA_WIKI = ["hotpotqa", "2wiki", "musique", "bamboogle"]


def engine_for(dataset):
    return "wikipedia" if dataset in QA_WIKI + ["nq", "triviaqa"] else "serper"


def split_of(dataset):
    return "diamond" if dataset == "gpqa" else "test"


def run(dataset, part, method, tag=None, extra=None, subset=None, concurrency=16):
    """part: 'dev' | 'test'; method: direct | stdrag | searcho1 (+ extra args cho HedgeGate)."""
    name = f"{dataset}.{part}.{tag or method}"
    args = ["--method", method, "--dataset", dataset, "--split", split_of(dataset),
            "--ids_file", f"data/splits/{dataset}_{part}.json", "--search_engine", engine_for(dataset),
            "--model_family", "qwen3", "--concurrency", str(concurrency), "--max_inflight", str(2 * concurrency),
            "--collect_logprobs", "5", "--seed", "0"]
    if subset:
        args += ["--subset_num", str(subset)]
    if extra:
        args += extra
    return {"name": name, "args": args}


def job(model_key, runs, time_budget_min=680, requires=None, est_hours=None):
    """requires: file phẳng cần có trong dataset searcho1-prev; est_hours: ước lượng giờ GPU (chỉ để in ra).
    Hai khóa này chỉ xuất hiện khi được truyền, nên kế hoạch của các job cũ giữ nguyên."""
    j = {"server": MODELS[model_key], "vllm_specs": VLLM_SPECS, "runs": runs, "time_budget_min": time_budget_min}
    if requires:
        j["requires"] = list(dict.fromkeys(requires))   # bỏ trùng, giữ thứ tự
    if est_hours is not None:
        j["est_hours"] = round(float(est_hours), 2)
    return j


HEDGE = ["--trigger", "hedge", "--gate", "dup"]

PLANS = {
    # ---- Pilot: so sánh backbone 8B và 14B (thông lượng, tỉ lệ tuân thủ thẻ tìm kiếm, độ chính xác sơ bộ)
    "pilot-8b": lambda: job("qwen3-8b", [
        run("gpqa", "dev", "direct", subset=12), run("gpqa", "dev", "searcho1", subset=12),
        run("bamboogle", "dev", "searcho1", subset=12),
        run("gpqa", "dev", "searcho1", tag="hedge", extra=HEDGE, subset=12),
    ], time_budget_min=300),
    "pilot-4b": lambda: job("qwen3-4b", [
        run("gpqa", "dev", "direct", subset=12), run("gpqa", "dev", "searcho1", subset=12),
        run("bamboogle", "dev", "searcho1", subset=12),
        run("gpqa", "dev", "searcho1", tag="hedge", extra=HEDGE, subset=12),
    ], time_budget_min=300),
    "pilot-14b": lambda: job("qwen3-14b", [
        run("gpqa", "dev", "direct", subset=12), run("gpqa", "dev", "searcho1", subset=12),
        run("bamboogle", "dev", "searcho1", subset=12),
        run("gpqa", "dev", "searcho1", tag="hedge", extra=HEDGE, subset=12),
    ], time_budget_min=300),
}


def main_plans(model_key):
    """Các job chính (E1 tái hiện + vết suy luận dev cho HedgeGate). Gọi sau khi chọn backbone ở pilot."""
    return {
        # E1 trên GPQA (dev + test): Direct, Standard RAG, Search-o1
        "e1-gpqa": job(model_key, [
            run("gpqa", "dev", "direct"), run("gpqa", "dev", "searcho1"),
            run("gpqa", "test", "direct"), run("gpqa", "test", "searcho1"), run("gpqa", "test", "stdrag"),
        ]),
        # E1 trên QA nhiều bước (dev + test): Direct, Search-o1
        "e1-qa-a": job(model_key, [
            run(d, p, m) for d in ["bamboogle", "musique"] for p in ["dev", "test"] for m in ["direct", "searcho1"]
        ]),
        "e1-qa-b": job(model_key, [
            run(d, p, m) for d in ["hotpotqa", "2wiki"] for p in ["dev", "test"] for m in ["direct", "searcho1"]
        ]),
    }


# Kế hoạch E4 cũ (hedge_plans: thiếu đối chứng START/TrigReason, một bộ tham số cho cả GPQA lẫn QA) đã được thay bằng
# e4_plans() ở cuối file, đọc tham số riêng từng nhóm từ analysis/out/calibration.json.


# ---- E1 (đã chọn backbone sau pilot: Qwen3-14B-AWQ). Tách dev riêng để có vết suy luận sớm cho hiệu chỉnh/E3.
QA4 = ["bamboogle", "musique", "hotpotqa", "2wiki"]


def e1_plans(model_key, conc=24):
    return {
        "e1-dev": job(model_key,
                      [run("gpqa", "dev", m, concurrency=conc) for m in ["searcho1", "direct", "stdrag"]]
                      + [run(d, "dev", m, concurrency=conc) for d in QA4 for m in ["searcho1", "direct"]]),
        "e1-gpqa-test": job(model_key, [run("gpqa", "test", m, concurrency=conc) for m in ["searcho1", "direct", "stdrag"]]),
        "e1-qa-test": job(model_key, [run(d, "test", m, concurrency=conc) for d in QA4 for m in ["searcho1", "direct"]]
                          + [run("bamboogle", "test", "stdrag", concurrency=conc)]),
    }


for _k, _v in e1_plans("qwen3-14b").items():
    PLANS[_k] = (lambda v=_v: v)


# ---- E1 chạy lại (26/11/2026) sau khi sửa lỗi token <|im_end|> lọt vào khối kết quả tìm kiếm (skip_special_tokens)
# và lỗi ghi đặc trưng theo đoạn. Job e1-gpqa-test cũ được giữ: run direct và stdrag của nó không bị ảnh hưởng,
# run searcho1 của nó (có lỗi) chỉ dùng để đo tác động của lỗi; bản searcho1 đúng chạy ở e1v2-gpqa-so1.
def e1v2_plans(model_key, conc=24):
    so1 = lambda d, p: run(d, p, "searcho1", concurrency=conc)  # noqa: E731
    return {
        "e1v2-dev-so1": job(model_key, [so1("gpqa", "dev")] + [so1(d, "dev") for d in QA4]),
        "e1v2-qa-test": job(model_key, [run(d, "test", m, concurrency=conc) for d in QA4 for m in ["searcho1", "direct"]]
                            + [run("bamboogle", "test", "stdrag", concurrency=conc)]),
        "e1v2-gpqa-so1": job(model_key, [so1("gpqa", "test")]),
        "e1v2-dev-base": job(model_key, [run("gpqa", "dev", m, concurrency=conc) for m in ["direct", "stdrag"]]
                             + [run(d, "dev", "direct", concurrency=conc) for d in QA4]),
    }


for _k, _v in e1v2_plans("qwen3-14b").items():
    PLANS[_k] = (lambda v=_v: v)

# Thu gọn theo hạn nộp (26/11/2026): 2WikiMultihopQA chỉ chạy 40 câu đầu của tập kiểm tra, ở job riêng chạy song song.
PLANS["e1v2-2wiki40"] = lambda: job("qwen3-14b", [run("2wiki", "test", m, subset=40, concurrency=24)
                                                   for m in ["searcho1", "direct"]])


def e4r_plans(model_key=None, calib_path=None):
    """E4 thu gọn: chỉ GPQA, mỗi nhánh của phép so sánh xác nhận (hedge, random) là một job để chạy song song."""
    out = {}
    for arm in ["hedge", "random"]:
        built = e4_plans(model_key or DEFAULT_MODEL, calib_path, groups=("gpqa",), arms=[arm])
        for i, (k, v) in enumerate(built.items()):
            out[f"e4r-gpqa-{arm}" + (f"-{i}" if i else "")] = v
    return out


# ---- E3 và E4 (HedgeGate). Mô hình nền chính, file hiệu chỉnh mặc định (do `analyze.py calibrate` ghi ra).
DEFAULT_MODEL = "qwen3-14b"
DEFAULT_CALIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             "analysis", "out", "calibration.json")


def cache_files(engine):
    """Bộ đệm tìm kiếm của một backend trong dataset searcho1-prev (để các nhánh dùng chung bộ đệm với E1)."""
    return [f"cache__{engine}__search_cache.json", f"cache__{engine}__url_cache.json"]


# ---- E3: thí nghiệm can thiệp rẽ nhánh trên vết Search-o1 dev của E1 (scripts/run_branch.py)
E3_SETS = ["gpqa"] + QA4


def e3_plans(model_key, score_key="h_epi", samples=1, max_q=None, conc=24):
    """Một job 'e3-dev', mỗi bộ dev một run '<ds>.dev.e3' ('<ds>.dev.e3-<score_key>' nếu điểm khác h_epi, như tên
    mặc định của run_branch.py). Tham số sinh giống hệt run Search-o1 dev của E1 (cùng hàm run(), cùng concurrency);
    chỉ thêm tham số của run_branch. max_q: tối đa số câu mỗi bộ (--max_questions của run_branch: chọn cố định theo
    seed trong các câu có cặp ranh giới). Vết nguồn prev/<ds>.dev.searcho1/records.jsonl và bộ đệm tìm kiếm của E1
    phải có trong dataset searcho1-prev (khóa 'requires')."""
    tag = "e3" if score_key == "h_epi" else f"e3-{score_key}"
    runs, req = [], []
    for d in E3_SETS:
        extra = ["--trigger", "none", "--source_records", f"prev/{d}.dev.searcho1/records.jsonl",
                 "--score_key", score_key, "--samples", str(int(samples))]
        if max_q:
            extra += ["--max_questions", str(int(max_q))]
        r = run(d, "dev", "searcho1", tag=tag, extra=extra, concurrency=conc)
        r["script"] = "scripts/run_branch.py"
        runs.append(r)
        req += [f"prev__{d}.dev.searcho1__records.jsonl"] + cache_files(engine_for(d))
    return {"e3-dev": job(model_key, runs, requires=req)}


for _k, _v in e3_plans(DEFAULT_MODEL).items():
    PLANS[_k] = (lambda v=_v: v)


def _e3r_gpqa():
    """E3 thu gọn (hạn nộp): chỉ GPQA dev."""
    j = e3_plans(DEFAULT_MODEL)["e3-dev"]
    j["runs"] = [r for r in j["runs"] if r["name"].startswith("gpqa.")]
    j["requires"] = ["prev__gpqa.dev.searcho1__records.jsonl"] + cache_files("serper")
    return j


PLANS["e3r-gpqa"] = _e3r_gpqa


# ---- E4: thử nghiệm trực tuyến trên tập test. Nhánh Search-o1 là run E1 '<ds>.test.searcho1' (không chạy lại).
E4_ARMS = ("hedge", "random", "interval", "start", "trigreason")
E4_GROUP_SETS = {"gpqa": ["gpqa"], "qa": QA4}
E4_MAX_JOB_HOURS = 9.0     # mỗi job <= 9 giờ ước lượng: còn dư cho cài vLLM và sai số trong phiên 12 giờ (680 phút)
QA_TEST_N = 80
# Ước lượng giờ GPU của một run E4 với Qwen3-14B-AWQ trên T4x2: GPQA = 149 câu test, QA = một bộ 80 câu test.
# Các nhánh kiểu HedgeGate (hedge, random, interval, trigreason) cùng một mức; START kích hoạt dày hơn nên lâu hơn.
# Giờ của START trên QA chưa đo: suy theo cùng tỉ lệ 4/3 như trên GPQA.
E4_HOURS = {"gpqa": {"default": 3.0, "start": 4.0}, "qa": {"default": 2.5, "start": 2.5 * 4.0 / 3.0}}


def _num(x):
    """Số thực -> chuỗi dòng lệnh (repr đầy đủ để argparse đọc lại đúng giá trị đã hiệu chỉnh)."""
    x = float(x)
    if not math.isfinite(x):
        raise ValueError(f"giá trị không hữu hạn: {x}")
    return repr(x)


def load_calibration(path=None):
    with open(path or DEFAULT_CALIB, "r", encoding="utf-8") as f:
        return json.load(f)


def e4_arm_args(group, cal):
    """Tham số dòng lệnh của từng nhánh E4 cho một nhóm ('gpqa' | 'qa') theo calibration.json.
    Trả về {nhánh: (args, requires)}. Nhánh 'hedge' là biến thể 'chosen' của nhóm: hedge với điểm h_epi
    (--trigger hedge) hoặc hvr (--trigger hvr), hay cổng LR (--trigger lr, file prev/gate_lr_<nhóm>.joblib).
    --tau luôn ghi rõ (ngưỡng đã hiệu chỉnh; với lr ngưỡng luôn lấy từ --tau). Các đối chứng không dùng tau
    (ngưỡng cố định 0.5) nhưng vẫn ghi rõ để không nhánh nào dựa vào giá trị mặc định của run_agent.py."""
    c = cal.get(group)
    if not isinstance(c, dict):
        raise ValueError(f"calibration.json không có nhóm '{group}'")
    meta = cal.get("meta") or {}
    chosen = c.get("chosen")
    if chosen == "hedge":
        h = c.get("hedge") or {}
        trig = {"h_epi": "hedge", "hvr": "hvr"}.get(h.get("score"))
        if trig is None:
            raise ValueError(f"{group}: hedge.score phải là 'h_epi' hoặc 'hvr', không phải {h.get('score')!r}")
        tau, main, req = h.get("tau"), ["--trigger", trig], []
    elif chosen == "lr":
        lr = c.get("lr")
        if not isinstance(lr, dict):
            raise ValueError(f"{group}: chosen = 'lr' nhưng mục 'lr' rỗng")
        gate = os.path.basename(lr.get("gate_file") or f"gate_lr_{group}.joblib")
        tau, main, req = lr.get("tau"), ["--trigger", "lr", "--lr_model", f"prev/{gate}"], [f"gate__{gate}"]
    else:
        raise ValueError(f"{group}: chosen phải là 'hedge' hoặc 'lr', không phải {chosen!r}")
    if tau is None:
        raise ValueError(f"{group}: thiếu tau của biến thể '{chosen}'")
    if chosen == "lr" and not 0.0 < float(tau) < 1.0:
        # TriggerPolicy (hedge.py) từ chối khi khởi tạo Agent, tức sau khi đã tốn thời gian cài vLLM: báo ngay ở đây
        raise ValueError(f"{group}: tau của cổng LR là ngưỡng xác suất, phải trong (0, 1), đang là {tau}")
    p, k = float(c["random_p"]), float(c["interval_k"])
    if not 0.0 < p <= 1.0:
        raise ValueError(f"{group}: random_p = {p} ngoài (0, 1]")
    if k < 1 or not k.is_integer():
        raise ValueError(f"{group}: interval_k = {c['interval_k']!r} phải là số nguyên >= 1")
    common = ["--tau", _num(tau), "--gate", "dup", "--window", str(int(meta.get("window", 2))),
              "--cooldown", str(int(meta.get("cooldown", 600))), "--max_triggers", str(int(meta.get("max_triggers", 3)))]
    return {"hedge": (main + common, req),
            "random": (["--trigger", "random", "--random_p", _num(p)] + common, []),
            "interval": (["--trigger", "interval", "--interval_k", str(int(k))] + common, []),
            "start": (["--trigger", "start"] + common, []),
            "trigreason": (["--trigger", "trigreason"] + common, [])}


def _split_hours(units, cap=E4_MAX_JOB_HOURS):
    """Chia các run (giữ thứ tự) thành ít job nhất, số run mỗi job gần đều nhau, mỗi job <= cap giờ ước lượng.
    units: danh sách (run, giờ, requires)."""
    total = sum(u[1] for u in units)
    n = max(1, math.ceil(total / cap - 1e-9))
    while True:
        size = math.ceil(len(units) / n)
        parts = [units[i:i + size] for i in range(0, len(units), size)]
        if size == 1 or all(sum(u[1] for u in p) <= cap + 1e-9 for p in parts):
            return parts
        n += 1


def e4_plans(model_key, calib_path=None, groups=("gpqa", "qa"), arms=None, qa_subset=None, conc=24):
    """E4: HedgeGate (biến thể tốt nhất trên dev của từng nhóm) và bốn đối chứng random / interval / start / trigreason,
    tất cả kèm cổng gần trùng; tham số riêng cho GPQA và cho QA lấy từ calibration.json. Run '<ds>.test.<nhánh>'.
    GPQA và QA ở các job riêng, mỗi job <= 9 giờ ước lượng (E4_HOURS): GPQA -> 'e4-gpqa-a', 'e4-gpqa-b', ...
    (hedge và random, hai nhánh của phép so sánh xác nhận, đứng đầu job đầu tiên); QA -> 'e4-qa-<nhánh>-<i>'.
    qa_subset: chỉ chạy qa_subset câu đầu của mỗi bộ QA (--subset_num). Job cần bộ đệm tìm kiếm của E1 (và file cổng
    LR nếu nhóm chọn 'lr') trong dataset searcho1-prev (khóa 'requires')."""
    cal = load_calibration(calib_path)
    arms = list(E4_ARMS if arms is None else arms)
    bad = [x for x in arms if x not in E4_ARMS]
    if bad or not arms:
        raise ValueError(f"nhánh E4 không hợp lệ: {bad or arms}; chọn trong {E4_ARMS}")
    if qa_subset is not None and int(qa_subset) < 1:
        raise ValueError(f"qa_subset = {qa_subset} phải >= 1")
    out = {}
    for g in groups:
        if g not in E4_GROUP_SETS:
            raise ValueError(f"nhóm E4 không hợp lệ: {g!r}; chọn trong {tuple(E4_GROUP_SETS)}")
        spec = e4_arm_args(g, cal)
        subset = int(qa_subset) if (g == "qa" and qa_subset) else None
        scale = min(subset, QA_TEST_N) / QA_TEST_N if subset else 1.0

        def unit(arm, d):
            args, req = spec[arm]
            r = run(d, "test", "searcho1", tag=arm, extra=list(args), subset=subset, concurrency=conc)
            hours = E4_HOURS[g].get(arm, E4_HOURS[g]["default"]) * scale
            return r, hours, list(req) + cache_files(engine_for(d))

        if g == "gpqa":
            parts = _split_hours([unit(a, d) for a in arms for d in E4_GROUP_SETS[g]])
            batches = [(f"e4-gpqa-{chr(ord('a') + i)}", p) for i, p in enumerate(parts)]
        else:
            batches = []
            for a in arms:
                parts = _split_hours([unit(a, d) for d in E4_GROUP_SETS[g]])
                batches += [(f"e4-qa-{a}-{i}", p) for i, p in enumerate(parts, 1)]
        for name, part in batches:
            out[name] = job(model_key, [u[0] for u in part], requires=[x for u in part for x in u[2]],
                            est_hours=sum(u[1] for u in part))
    return out


def register_e4(plans, calib_path=None, model_key=DEFAULT_MODEL, qa_subset=None):
    """Thêm các job E4 vào `plans` khi đã có calibration.json; chưa có file thì không đăng ký. File lỗi hay thiếu
    một nhóm chỉ in cảnh báo (bỏ nhóm đó), để import plans.py không bao giờ hỏng. Trả về tên các job đã thêm."""
    calib_path = calib_path or DEFAULT_CALIB
    added = []
    if not os.path.exists(calib_path):
        return added
    for g in E4_GROUP_SETS:
        try:
            built = e4_plans(model_key, calib_path, groups=(g,), qa_subset=qa_subset)
        except Exception as e:  # noqa: BLE001 — mọi lỗi của file hiệu chỉnh chỉ được báo, không làm hỏng import
            print(f"[plans] chưa đăng ký job E4 nhóm {g} ({calib_path}): {e!r}", file=sys.stderr)
            continue
        for k, v in built.items():
            plans[k] = (lambda v=v: v)
            added.append(k)
    return added


register_e4(PLANS)


# Đăng ký E4 thu gọn (chỉ GPQA, mỗi nhánh một job) khi đã có calibration.json; lỗi chỉ in cảnh báo.
try:
    if os.path.exists(DEFAULT_CALIB):
        for _k, _v in e4r_plans().items():
            PLANS[_k] = (lambda v=_v: v)
except Exception as _e:  # noqa: BLE001
    print(f"[plans] chưa đăng ký e4r: {_e!r}", file=sys.stderr)


# ---- Thu gọn còn 1/3 số câu (26/11/2026 19:45, theo yêu cầu): GPQA test 50 câu đầu, mỗi bộ hỏi đáp 27 câu đầu,
# E3 16 câu GPQA dev. Mỗi job một việc để chạy song song trên 6 phiên GPU (3 tài khoản x 2).
GPQA_SUB, QA_SUB, E3_SUB = 50, 27, 16


def _with_subset(j, n):
    for r in j["runs"]:
        r["args"] = r["args"] + ["--subset_num", str(n)]
    return j


def _e4s(arm):
    built = e4_plans(DEFAULT_MODEL, None, groups=("gpqa",), arms=[arm])
    j = list(built.values())[0]
    return _with_subset(j, GPQA_SUB)


def _e3s_gpqa_base():
    j = e3_plans(DEFAULT_MODEL, max_q=E3_SUB)["e3-dev"]
    j["runs"] = [r for r in j["runs"] if r["name"].startswith("gpqa.")]
    j["runs"] += [run("gpqa", "test", m, subset=GPQA_SUB, concurrency=25) for m in ["direct", "stdrag"]]
    j["requires"] = ["prev__gpqa.dev.searcho1__records.jsonl"] + cache_files("serper")
    return j


PLANS["e3s-gpqa-base"] = _e3s_gpqa_base
for _d in ["bamboogle", "musique", "hotpotqa"]:
    PLANS[f"e1s-qa-{_d}"] = (lambda d=_d: job(DEFAULT_MODEL, [run(d, "test", m, subset=QA_SUB, concurrency=QA_SUB)
                                                               for m in ["searcho1", "direct"]]))
try:
    if os.path.exists(DEFAULT_CALIB):
        for _arm in ["hedge", "random"]:
            PLANS[f"e4s-gpqa-{_arm}"] = (lambda a=_arm: _e4s(a))
except Exception as _e:  # noqa: BLE001
    print(f"[plans] chưa đăng ký e4s: {_e!r}", file=sys.stderr)
