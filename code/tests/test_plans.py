"""Kiểm thử offline cho kế hoạch job Kaggle (kaggle/plans.py), lệnh prev / push (kaggle/kaggle_ops.py) và các hàm hỗ
trợ của kernel (kaggle/kernel_template.py): job E3 / E4, khóa "requires", chạy tiếp từ phiên trước (records.jsonl,
branches.jsonl của E3) và nguồn gốc kết quả (run_args.json).

  python tests/test_plans.py

Không gọi Kaggle (hàm kaggle() và account_env() được thay bằng bản giả), không mở kaggle.json / keys.json, không cần
mạng. Mọi file tạm nằm trong một thư mục tempfile, xóa khi xong.
"""
import argparse
import ast
import contextlib
import copy
import glob
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "kaggle"))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import plans as P  # noqa: E402
import kaggle_ops as K  # noqa: E402
import run_agent as RA  # noqa: E402

FAILS = []
TMP = tempfile.mkdtemp(prefix="test_plans_")
QA4 = ["bamboogle", "musique", "hotpotqa", "2wiki"]
E3_DS = ["gpqa"] + QA4
E4_ONLY_FLAGS = {"--trigger", "--tau", "--gate", "--window", "--cooldown", "--max_triggers", "--random_p",
                 "--interval_k", "--lr_model"}


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def raises(fn, exc=Exception):
    try:
        fn()
    except exc as e:  # noqa: BLE001
        return e
    return None


def argval(args, flag):
    return args[args.index(flag) + 1] if flag in args else None


def strip_flags(args, flags):
    """Bỏ các cặp '--cờ giá_trị' trong `flags` khỏi danh sách tham số."""
    out, i = [], 0
    while i < len(args):
        if args[i] in flags:
            i += 2
            continue
        out.append(args[i])
        i += 1
    return out


def parse_agent(args):
    try:
        a = RA.parse_args(list(args) + ["--tokenizer", "x"])
        RA.apply_dataset_overrides(a)
        return a
    except SystemExit:
        return None


def policy_error(a, lr_path=None):
    """Lỗi (nếu có) khi dựng TriggerPolicy thật của hedge.py từ tham số đã phân tích, như Agent.__init__ làm."""
    import hedge as H
    try:
        cfg = H.TriggerConfig(kind=a.trigger, tau=a.tau, window=a.window, cooldown=a.cooldown,
                              max_triggers=a.max_triggers, random_p=a.random_p, interval_k=a.interval_k, seed=a.seed,
                              lr_model_path=lr_path or a.lr_model)
        pol = H.TriggerPolicy(cfg)
        return None if pol.cfg.tau == a.tau else f"tau {pol.cfg.tau} != --tau {a.tau}"
    except Exception as e:  # noqa: BLE001
        return repr(e)


def lr_gate_file(path):
    """Gói cổng LR nhỏ theo định dạng (B): {"model", "features", "tau", "C", "cv_auroc", "group"}."""
    import joblib
    import numpy as np
    import hedge as H
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    rng = np.random.default_rng(0)
    X = rng.normal(size=(60, len(H.FEATURE_ORDER)))
    y = (X[:, 0] > 0).astype(int)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=500)).fit(X, y)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    joblib.dump({"model": model, "features": list(H.FEATURE_ORDER), "tau": 0.71, "C": 1.0, "cv_auroc": 0.6,
                 "group": "qa"}, path)
    return path


def parse_branch(args):
    """Phân tích tham số một run E3 đúng như run_branch.py (parse() nếu có, nếu không thì như bản gốc)."""
    import run_branch as RB
    argv = list(args) + ["--tokenizer", "x"]
    try:
        if hasattr(RB, "parse"):
            return RB.parse(argv)
        ex = argparse.ArgumentParser(add_help=False)
        ex.add_argument("--source_records", required=True)
        ex.add_argument("--score_key", default="h_epi")
        ex.add_argument("--samples", type=int, default=1)
        extra, rest = ex.parse_known_args(argv)
        return RA.parse_args(rest), extra
    except SystemExit:
        return None, None


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def calibration(**changes):
    """calibration.json mẫu theo định dạng (A); changes: {"qa.chosen": "lr", ...} (đường dẫn khóa bằng dấu chấm)."""
    cal = {"gpqa": {"n_questions": 49, "n_boundaries_eligible_mean": 30.5, "target_triggers": 1.0,
                    "hedge": {"score": "h_epi", "tau": 12.5, "percentile": 90.0, "sim_triggers_mean": 1.02},
                    "lr": None, "random_p": 0.0331, "random_sim_triggers_mean": 1.01, "interval_k": 21,
                    "interval_sim_triggers_mean": 0.98, "start_sim_triggers_mean": 2.4,
                    "trigreason_sim_triggers_mean": 1.3, "chosen": "hedge"},
           "qa": {"n_questions": 80, "n_boundaries_eligible_mean": 5.1, "target_triggers": 1.0,
                  "hedge": {"score": "hvr", "tau": 3.25, "percentile": 85.0, "sim_triggers_mean": 0.97},
                  "lr": {"tau": 0.71, "sim_triggers_mean": 1.0, "gate_file": "gate_lr_qa.joblib"},
                  "random_p": 0.2, "random_sim_triggers_mean": 0.99, "interval_k": 4,
                  "interval_sim_triggers_mean": 1.0, "start_sim_triggers_mean": 1.5,
                  "trigreason_sim_triggers_mean": 0.8, "chosen": "hedge"},
           "meta": {"cooldown": 600, "max_triggers": 3, "window": 2, "source_jobs": ["e1v2-dev-so1"]}}
    for path, v in changes.items():
        node, keys = cal, path.split(".")
        for k in keys[:-1]:
            node = node[k]
        if v is KeyError:
            node.pop(keys[-1], None)
        else:
            node[keys[-1]] = v
    return cal


def calib_file(name, cal):
    return write(os.path.join(TMP, "calib", name), json.dumps(cal))


def kernel_helpers():
    """Lấy các hàm hỗ trợ (và hằng số) từ kernel_template.py bằng ast: phần còn lại của kernel chạy ngay khi import
    (giải mã bundle, cài vLLM) nên không import được."""
    with open(os.path.join(ROOT, "kaggle", "kernel_template.py"), encoding="utf-8") as f:
        tree = ast.parse(f.read())
    funcs = {"load_prev", "missing_requires", "tree_sha256", "read_json", "run_provenance", "config_args", "prov_value",
             "prov_diff", "prov_fingerprint", "plan_resume", "restore_partial", "write_run_args"}
    consts = {"RESUME_FILES", "CORE_KEYS", "PROV_KEYS", "SCOPE_FLAGS"}
    ns = {"os": os, "json": json, "glob": glob, "shutil": shutil, "hashlib": hashlib, "time": time}
    for node in tree.body:
        if (isinstance(node, ast.FunctionDef) and node.name in funcs) or (
                isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id in consts for t in node.targets)):
            exec(compile(ast.Module(body=[node], type_ignores=[]), "kernel_template.py", "exec"), ns)
    missing = (funcs | consts) - set(ns)
    if missing:
        raise RuntimeError(f"kernel_template.py thiếu {sorted(missing)}")
    return ns


KN = kernel_helpers()
SRV = P.MODELS["qwen3-14b"]
KPLAN = {"vllm_version": "0.34.0", "torch_version": "2.8.0", "vllm_installed": "vllm==0.34.0",
         "bundle": {"git_head": "abc123", "git_dirty": False}, "job": "e4-gpqa-a"}


# =============================================================================== plans.py
def test_old_plans_unchanged():
    print("[1] các job cũ (pilot, e1, e1v2, main_plans) giữ nguyên so với commit 76015a0")
    r = subprocess.run(["git", "-C", ROOT, "show", "76015a0:kaggle/plans.py"], capture_output=True)
    if r.returncode != 0:
        print("  (bỏ qua: không đọc được git)")
        return
    ns = {"__name__": "plans_76015a0", "__file__": os.path.join(ROOT, "kaggle", "plans_76015a0.py")}
    exec(compile(r.stdout.decode("utf-8"), "plans_76015a0.py", "exec"), ns)
    old = ns["PLANS"]
    same = [k for k in old if k in P.PLANS and P.PLANS[k]() == old[k]()]
    check(len(same) == len(old) and len(old) >= 10, f"{len(same)}/{len(old)} job cũ giống hệt")
    check(P.main_plans("qwen3-14b") == ns["main_plans"]("qwen3-14b"), "main_plans giống hệt")
    new = set(P.PLANS) - set(old)
    # job thu gọn theo hạn nộp (26/11/2026), gồm bản 1/3 số câu dùng cho báo cáo
    allowed_extra = {"e1v2-2wiki40", "e3r-gpqa", "e3s-gpqa-base",
                     "e1s-qa-bamboogle", "e1s-qa-musique", "e1s-qa-hotpotqa"}
    check(all(k == "e3-dev" or k.startswith("e4") or k in allowed_extra for k in new),
          f"chỉ thêm e3-dev / e3r / e3s / e1s-qa-* / e1v2-2wiki40 / e4*: {sorted(new)}")
    check(not hasattr(P, "hedge_plans"), "hedge_plans cũ (thiếu START/TrigReason, chung tham số) đã bỏ")


def test_e3_plan():
    print("[2] E3: job e3-dev, mỗi bộ dev một run run_branch.py, tham số sinh như E1, khai báo requires")
    check("e3-dev" in P.PLANS, "e3-dev đã đăng ký")
    j = P.PLANS["e3-dev"]()
    check([r["name"] for r in j["runs"]] == [f"{d}.dev.e3" for d in E3_DS], f"tên run: {[r['name'] for r in j['runs']]}")
    e1 = {r["name"]: r for r in P.e1v2_plans("qwen3-14b")["e1v2-dev-so1"]["runs"]}
    for r in j["runs"]:
        d = r["name"].split(".")[0]
        args = r["args"]
        ok = (r.get("script") == "scripts/run_branch.py" and argval(args, "--trigger") == "none"
              and argval(args, "--source_records") == f"prev/{d}.dev.searcho1/records.jsonl"
              and argval(args, "--score_key") == "h_epi" and argval(args, "--samples") == "1")
        check(ok, f"{d}: script run_branch.py, --trigger none, --source_records prev/{d}.dev.searcho1/records.jsonl")
        base = strip_flags(args, {"--trigger", "--source_records", "--score_key", "--samples", "--max_questions"})
        check(base == e1[f"{d}.dev.searcho1"]["args"], f"{d}: tham số sinh giống hệt run Search-o1 dev của E1")
        a, extra = parse_branch(args)
        check(a is not None and a.dataset == d and a.method == "searcho1" and extra.samples == 1
              and extra.source_records == f"prev/{d}.dev.searcho1/records.jsonl", f"{d}: run_branch đọc được tham số")
    want = {f"prev__{d}.dev.searcho1__records.jsonl" for d in E3_DS} | set(P.cache_files("serper")) \
        | set(P.cache_files("wikipedia"))
    check(set(j["requires"]) == want and len(j["requires"]) == len(want), "requires = vết nguồn 5 bộ + bộ đệm serper/wikipedia")
    j4 = P.e3_plans("qwen3-14b", samples=4, max_q=40)["e3-dev"]
    check(all(argval(r["args"], "--samples") == "4" and argval(r["args"], "--max_questions") == "40"
              and "--subset_num" not in r["args"] for r in j4["runs"]), "samples=4, max_q=40 -> --samples 4 --max_questions 40")
    jh = P.e3_plans("qwen3-14b", score_key="hvr")["e3-dev"]
    check([r["name"] for r in jh["runs"]][0] == "gpqa.dev.e3-hvr", "điểm khác h_epi: tên run '<ds>.dev.e3-<điểm>'")


def e1_test_args():
    """Tham số run Search-o1 test của E1 (bản sửa lỗi e1v2) theo tên run."""
    pl = P.e1v2_plans("qwen3-14b")
    return {r["name"]: r["args"] for k in ("e1v2-gpqa-so1", "e1v2-qa-test") for r in pl[k]["runs"]}


def test_e4_plans():
    print("[3] E4: đủ 5 nhánh x 5 bộ, tham số riêng GPQA / QA từ calibration.json, job <= 9 giờ, requires")
    path = calib_file("calibration.json", calibration())
    pl = P.e4_plans("qwen3-14b", path)
    want_jobs = {"e4-gpqa-a", "e4-gpqa-b"} | {f"e4-qa-{a}-{i}" for a in P.E4_ARMS for i in (1, 2)}
    check(set(pl) == want_jobs, f"tên job: {sorted(pl)}")
    runs = [(jn, r) for jn, j in pl.items() for r in j["runs"]]
    names = [r["name"] for _, r in runs]
    want_runs = {f"{d}.test.{a}" for d in E3_DS for a in ("hedge", "random", "interval", "start", "trigreason")}
    check(len(names) == len(set(names)) and set(names) == want_runs, f"25 run, mỗi (bộ, nhánh) đúng một lần ({len(names)})")
    check([r["name"] for r in pl["e4-gpqa-a"]["runs"]][:2] == ["gpqa.test.hedge", "gpqa.test.random"],
          "hai nhánh của phép so sánh xác nhận (hedge, random) đứng đầu job GPQA đầu tiên")
    for jn, j in pl.items():
        grp = {"gpqa" if r["name"].startswith("gpqa.") else "qa" for r in j["runs"]}
        check(j["est_hours"] <= P.E4_MAX_JOB_HOURS and j["time_budget_min"] == 680 and len(grp) == 1
              and jn.startswith("e4-gpqa" if grp == {"gpqa"} else "e4-qa"),
              f"{jn}: {j['est_hours']} giờ, một nhóm ({grp}), {len(j['runs'])} run")
        eng = "serper" if grp == {"gpqa"} else "wikipedia"
        check(j["requires"] == P.cache_files(eng), f"{jn}: requires = bộ đệm {eng} của E1")
    base = e1_test_args()
    bad = []
    for jn, r in runs:
        ds, _, arm = r["name"].split(".")
        g = "gpqa" if ds == "gpqa" else "qa"
        a = parse_agent(r["args"])
        if a is None:
            bad.append(f"{r['name']}: run_agent không đọc được tham số")
            continue
        trig = {"hedge": "hedge" if g == "gpqa" else "hvr"}.get(arm, arm)
        exp = {"method": "searcho1", "gate": "dup", "trigger": trig, "tau": 12.5 if g == "gpqa" else 3.25,
               "window": 2, "cooldown": 600, "max_triggers": 3, "subset_num": -1,
               "search_engine": "serper" if g == "gpqa" else "wikipedia",
               "split": "diamond" if g == "gpqa" else "test", "ids_file": f"data/splits/{ds}_test.json"}
        if arm == "random":
            exp["random_p"] = 0.0331 if g == "gpqa" else 0.2
        if arm == "interval":
            exp["interval_k"] = 21 if g == "gpqa" else 4
        for k, v in exp.items():
            if getattr(a, k) != v:
                bad.append(f"{r['name']}: {k}={getattr(a, k)!r} (cần {v!r})")
        if "--tau" not in r["args"]:
            bad.append(f"{r['name']}: thiếu --tau")
        if strip_flags(r["args"], E4_ONLY_FLAGS) != base[f"{ds}.test.searcho1"]:
            bad.append(f"{r['name']}: khác run Search-o1 E1 ở chỗ khác trigger / cổng")
        err = policy_error(a)
        if err:
            bad.append(f"{r['name']}: TriggerPolicy từ chối ({err})")
    check(not bad, "tham số từng run (trigger theo biến thể chọn, tau ghi rõ, p / k theo nhóm, cổng dup, chỉ khác E1 "
                   "ở trigger và cổng, TriggerPolicy dựng được)" + (": " + "; ".join(bad[:6]) if bad else ""))


def test_e4_lr_subset_arms():
    print("[4] E4: nhóm chọn cổng LR, tập con QA, chọn nhánh")
    path = calib_file("calib_lr.json", calibration(**{"qa.chosen": "lr"}))
    pl = P.e4_plans("qwen3-14b", path, qa_subset=40)
    qa_jobs = sorted(k for k in pl if k.startswith("e4-qa"))
    check(qa_jobs == sorted(f"e4-qa-{a}-1" for a in P.E4_ARMS), f"qa_subset=40: mỗi nhánh một job QA ({qa_jobs})")
    hed = pl["e4-qa-hedge-1"]
    check([r["name"] for r in hed["runs"]] == [f"{d}.test.hedge" for d in QA4], "e4-qa-hedge-1 có cả 4 bộ QA")
    a = parse_agent(hed["runs"][0]["args"])
    check(a is not None and a.trigger == "lr" and a.lr_model == "prev/gate_lr_qa.joblib" and a.tau == 0.71,
          "nhánh hedge của QA = --trigger lr --lr_model prev/gate_lr_qa.joblib --tau 0.71 (tau ghi rõ)")
    err = policy_error(a, lr_gate_file(os.path.join(TMP, "gate4", "gate_lr_qa.joblib")))
    check(err is None, f"TriggerPolicy nạp được cổng LR (định dạng B) với --tau của plan ({err})")
    check("gate__gate_lr_qa.joblib" in hed["requires"], "job có nhánh LR cần gate__gate_lr_qa.joblib trong prev")
    check(all("gate__gate_lr_qa.joblib" not in pl[k]["requires"] for k in qa_jobs if k != "e4-qa-hedge-1"),
          "job không có nhánh LR không cần file cổng")
    qa_runs = [r for k in qa_jobs for r in pl[k]["runs"]]
    gp_runs = [r for k in pl if k.startswith("e4-gpqa") for r in pl[k]["runs"]]
    check(all(argval(r["args"], "--subset_num") == "40" for r in qa_runs), "mọi run QA có --subset_num 40")
    check(all("--subset_num" not in r["args"] for r in gp_runs), "GPQA luôn chạy đủ 149 câu")
    check(pl["e4-qa-hedge-1"]["est_hours"] == 5.0 and pl["e4-qa-start-1"]["est_hours"] == 6.67,
          f"ước lượng giờ co theo tập con ({pl['e4-qa-hedge-1']['est_hours']}, {pl['e4-qa-start-1']['est_hours']})")
    a_rand = parse_agent(pl["e4-qa-random-1"]["runs"][0]["args"])
    check(a_rand is not None and a_rand.trigger == "random" and a_rand.random_p == 0.2 and a_rand.tau == 0.71,
          "đối chứng random của QA: p của QA, --tau ghi rõ")
    two = P.e4_plans("qwen3-14b", path, groups=("gpqa",), arms=("hedge", "random"))
    check(list(two) == ["e4-gpqa-a"] and [r["name"] for r in two["e4-gpqa-a"]["runs"]]
          == ["gpqa.test.hedge", "gpqa.test.random"], "arms=(hedge, random), groups=(gpqa,): một job hai run")
    h = P.e4_plans("qwen3-14b", path, groups=("gpqa",))["e4-gpqa-a"]["runs"][0]
    check(argval(h["args"], "--trigger") == "hedge" and argval(h["args"], "--tau") == "12.5",
          "GPQA vẫn dùng biến thể của chính nó (h_epi, tau 12.5)")


def test_e4_invalid():
    print("[5] E4: calibration.json sai định dạng bị từ chối")
    cases = {"chosen lr nhưng lr rỗng": calibration(**{"gpqa.chosen": "lr"}),
             "score không phải h_epi/hvr": calibration(**{"gpqa.hedge": {"score": "entropy", "tau": 1.0}}),
             "random_p = 0": calibration(**{"qa.random_p": 0.0}),
             "interval_k không nguyên": calibration(**{"qa.interval_k": 2.5}),
             "thiếu nhóm qa": calibration(**{"qa": KeyError}),
             "thiếu tau": calibration(**{"gpqa.hedge": {"score": "h_epi"}}),
             "tau của LR ngoài (0, 1)": calibration(**{"qa.chosen": "lr", "qa.lr.tau": 3.25})}
    for i, (name, cal) in enumerate(cases.items()):
        path = calib_file(f"bad{i}.json", cal)
        e = raises(lambda: P.e4_plans("qwen3-14b", path), (ValueError, KeyError))
        check(e is not None, f"{name}: báo lỗi ({e!r})"[:150])
    path = calib_file("ok.json", calibration())
    check(raises(lambda: P.e4_plans("qwen3-14b", path, arms=("lr",)), ValueError) is not None, "nhánh lạ bị từ chối")
    check(raises(lambda: P.e4_plans("qwen3-14b", path, groups=("math",)), ValueError) is not None, "nhóm lạ bị từ chối")


def test_register_e4():
    print("[6] đăng ký E4: chỉ khi có calibration.json; file lỗi không làm hỏng import")
    d = {}
    check(P.register_e4(d, os.path.join(TMP, "khong_co.json")) == [] and d == {}, "không có file: không đăng ký")
    path = calib_file("reg.json", calibration())
    added = P.register_e4(d, path)
    check(set(added) == set(P.e4_plans("qwen3-14b", path)) and all(callable(d[k]) for k in added),
          f"có file: đăng ký {len(added)} job")
    check(d["e4-gpqa-a"]() == P.e4_plans("qwen3-14b", path)["e4-gpqa-a"], "job đăng ký = e4_plans()")
    broken = write(os.path.join(TMP, "calib", "broken.json"), "{not json")
    err = io.StringIO()
    d2 = {}
    with contextlib.redirect_stderr(err):
        added2 = P.register_e4(d2, broken)
    check(added2 == [] and d2 == {} and "E4" in err.getvalue(), "file hỏng: không đăng ký, chỉ in cảnh báo")
    part = calib_file("part.json", calibration(**{"qa": KeyError}))
    with contextlib.redirect_stderr(io.StringIO()):
        added3 = P.register_e4({}, part)
    check(added3 and all(k.startswith("e4-gpqa") for k in added3), f"thiếu nhóm qa: vẫn đăng ký GPQA ({added3})")
    if not os.path.exists(P.DEFAULT_CALIB):
        check(not any(k.startswith("e4-") for k in P.PLANS), "repo chưa có calibration.json: PLANS không có e4-*")


# ============================================================================ kaggle_ops.py
class FakeKaggle:
    def __init__(self, fail_on=None):
        self.calls, self.fail_on = [], fail_on

    def __call__(self, env, *args, check=True):
        self.calls.append(args)
        if self.fail_on and self.fail_on in args:
            raise SystemExit("kaggle lỗi (giả lập)")
        return 0, ""


@contextlib.contextmanager
def patched_ops(build, results, fake):
    saved = {k: getattr(K, k) for k in ("BUILD", "RESULTS", "JOBS_FILE", "account_env", "kaggle", "_dataset_exists")}
    K.BUILD, K.RESULTS, K.JOBS_FILE = build, results, os.path.join(results, "jobs.json")
    K.account_env = lambda name: ("user", {})
    K.kaggle = fake
    K._dataset_exists = lambda env, ref: False
    try:
        yield
    finally:
        for k, v in saved.items():
            setattr(K, k, v)


def ns(**kw):
    base = dict(account="acc", job=None, plan_json=None, cache_seed=None, with_prev=False, calib=None, qa_subset=None,
                resume_ignore=None, runs=None, caches=None, gate=None, from_jobs=None, message=None)
    base.update(kw)
    return argparse.Namespace(**base)


def test_get_plan():
    print("[7] kaggle_ops.get_plan: e3-dev, E4 với --calib / --qa_subset")
    check(K.get_plan("e3-dev", ns()) == P.PLANS["e3-dev"](), "e3-dev lấy từ PLANS")
    path = calib_file("gp.json", calibration())
    check(K.get_plan("e4-qa-hedge-1", ns(calib=path)) == P.e4_plans("qwen3-14b", path)["e4-qa-hedge-1"],
          "--calib: dựng E4 từ file chỉ định")
    j = K.get_plan("e4-qa-hedge-1", ns(calib=path, qa_subset=20))
    check(len(j["runs"]) == 4 and argval(j["runs"][0]["args"], "--subset_num") == "20", "--qa_subset 20: 4 bộ x 20 câu")
    e = raises(lambda: K.get_plan("e4-qa-hedge-2", ns(calib=path, qa_subset=20)), SystemExit)
    check(e is not None and "e4-qa-hedge-1" in str(e), "job không tồn tại với tham số đó: báo danh sách job")
    part = calib_file("gp_part.json", calibration(**{"qa": KeyError}))
    j = K.get_plan("e4-gpqa-a", ns(calib=part))
    check([r["name"] for r in j["runs"]] == ["gpqa.test.hedge", "gpqa.test.random", "gpqa.test.interval"],
          "file hiệu chỉnh chỉ có nhóm gpqa: vẫn dựng được e4-gpqa-a")
    e = raises(lambda: K.get_plan("e4-qa-hedge-1", ns(calib=part)), SystemExit)
    check(e is not None and "qa" in str(e), f"job QA với file thiếu nhóm qa: dừng với lý do rõ ràng ({e})"[:160])
    e = raises(lambda: K.get_plan("e4-gpqa-a", ns(calib=os.path.join(TMP, "khong_co.json"))), SystemExit)
    check(e is not None and "calibrate" in str(e), "--calib trỏ tới file không có: hướng dẫn chạy calibrate")
    if not os.path.exists(P.DEFAULT_CALIB):
        e = raises(lambda: K.get_plan("e4-gpqa-a", ns()), SystemExit)
        check(e is not None and "calibrate" in str(e), "chưa có calibration.json: hướng dẫn chạy calibrate")
    j = K.get_plan("e3-dev-s4", ns(e3_samples=4, e3_max_q=8))
    check(j == P.e3_plans("qwen3-14b", samples=4, max_q=8)["e3-dev"]
          and [r["name"] for r in j["runs"]] == [f"{d}.dev.e3" for d in E3_DS],
          "e3-dev-s4 --e3_samples 4 --e3_max_q 8: cùng tên run <ds>.dev.e3, --samples 4 --max_questions 8")
    check(K.get_plan("e3-dev", ns(e3_score_key="hvr"))["runs"][0]["name"] == "gpqa.dev.e3-hvr", "--e3_score_key hvr")
    check(raises(lambda: K.get_plan("e3-dev-s4", ns()), SystemExit) is not None
          and raises(lambda: K.get_plan("e3-dev", ns(e3_samples=0)), SystemExit) is not None,
          "job e3-* lạ không kèm tham số / --e3_samples 0: báo lỗi")


def make_results(results):
    """Cây results/ giả: run trùng tên ở pilot (mới nhất) và ở job E1, kết quả E3, biến thể cấu hình, bộ đệm."""
    t = time.time()

    def rec(job, run, fn, text, age):
        p = write(os.path.join(results, job, "outputs", run, fn), text)
        os.utime(p, (t - age, t - age))
        return p
    rec("pilot-4b", "gpqa.dev.searcho1", "records.jsonl", '{"id": "pilot"}\n', 10)
    rec("e1-dev", "gpqa.dev.searcho1", "records.jsonl", '{"id": "e1-cu"}\n', 300)
    rec("e1v2-dev-so1", "gpqa.dev.searcho1", "records.jsonl", '{"id": "e1v2"}\n', 100)
    for d in QA4:
        rec("e1v2-dev-so1", f"{d}.dev.searcho1", "records.jsonl", '{"id": "1"}\n', 100)
    rec("e3-dev", "gpqa.dev.e3", "branches.jsonl", '{"b": 1}\n{"b": 2}\n', 50)
    run = {"name": "gpqa.dev.e3", "args": P.PLANS["e3-dev"]()["runs"][0]["args"], "script": "scripts/run_branch.py"}
    prov = KN["run_provenance"](run, SRV, KPLAN, "c" * 64, "d" * 64)
    KN["write_run_args"](os.path.join(results, "e3-dev", "outputs", "gpqa.dev.e3"), prov, ["python"], None, "fresh", 0,
                         KPLAN)
    rec("e4-gpqa-a", "gpqa.test.hedge", "records.jsonl", '{"id": "h"}\n', 40)
    rec("e4-gpqa-a", "gpqa.test.hedge", "run_args.json", '{}', 40)
    rec("e4-gpqa-a", "gpqa.test.hedge.cfg-0123abcd", "records.jsonl", '{"id": "h2"}\n', 30)
    rec("e4-gpqa-a", "gpqa.test.hedgehog", "records.jsonl", '{"id": "khac"}\n', 30)
    for eng in ("serper", "wikipedia"):
        for fn in ("search_cache.json", "url_cache.json"):
            write(os.path.join(results, "e1v2-dev-so1", "cache", eng, fn), json.dumps({f"{eng}-{fn}": 1}))
    return prov


def test_cmd_prev():
    print("[8] prev: bỏ job pilot, đóng gói branches.jsonl / run_args.json / biến thể cấu hình, ghi manifest")
    build, results = os.path.join(TMP, "build8"), os.path.join(TMP, "results8")
    make_results(results)
    gate = write(os.path.join(TMP, "gate8", "gate_lr_qa.joblib"), "x")
    fake = FakeKaggle()
    out = io.StringIO()
    with patched_ops(build, results, fake), contextlib.redirect_stdout(out):
        K.cmd_prev(ns(runs=["gpqa.dev.searcho1", "gpqa.dev.e3", "gpqa.test.hedge", "khong.co.run"],
                      caches=["serper"], gate=[gate]))
    d = os.path.join(build, "prev_acc")
    files = sorted(x for x in os.listdir(d) if x != "dataset-metadata.json")
    want = ["cache__serper__search_cache.json", "cache__serper__url_cache.json", "gate__gate_lr_qa.joblib",
            "prev__gpqa.dev.e3__branches.jsonl", "prev__gpqa.dev.e3__run_args.json",
            "prev__gpqa.dev.searcho1__records.jsonl", "prev__gpqa.test.hedge.cfg-0123abcd__records.jsonl",
            "prev__gpqa.test.hedge__records.jsonl", "prev__gpqa.test.hedge__run_args.json"]
    check(files == want, f"file đóng gói: {files}")
    with open(os.path.join(d, "prev__gpqa.dev.searcho1__records.jsonl"), encoding="utf-8") as f:
        check("e1v2" in f.read(), "run trùng tên: bỏ job pilot (dù mới nhất), lấy bản mới nhất còn lại (e1v2)")
    txt = out.getvalue()
    check("job e1v2-dev-so1" in txt and "e1-dev" in txt and "không thấy kết quả của khong.co.run" in txt,
          "in job được chọn, bản bị bỏ qua và run không tìm thấy")
    check(("datasets", "create", "-p", d, "-t") in fake.calls, "tải lên dataset searcho1-prev")
    man_path = os.path.join(build, "prev_acc_manifest.json")   # = K.prev_manifest_path("acc") khi BUILD = build
    with open(man_path, encoding="utf-8") as f:
        man = json.load(f)
    check(man["files"] == want and man["ref"] == "user/searcho1-prev"
          and man["sources"]["prev__gpqa.dev.searcho1__records.jsonl"].startswith("e1v2-dev-so1/"),
          "manifest ghi danh sách file và nguồn của từng file")
    # --from_jobs: chỉ các job nêu tên, job đứng sau ưu tiên (kể cả pilot nếu nêu rõ)
    with patched_ops(build, results, FakeKaggle()), contextlib.redirect_stdout(io.StringIO()):
        K.cmd_prev(ns(runs=["gpqa.dev.searcho1"], from_jobs=["e1v2-dev-so1", "pilot-4b"]))
    with open(os.path.join(d, "prev__gpqa.dev.searcho1__records.jsonl"), encoding="utf-8") as f:
        check("pilot" in f.read(), "--from_jobs e1v2-dev-so1 pilot-4b: lấy pilot-4b (đứng sau)")
    # tải lên lỗi: manifest giữ nguyên (vẫn mô tả phiên bản đang có trên Kaggle)
    with open(man_path, encoding="utf-8") as f:
        before = f.read()
    with patched_ops(build, results, FakeKaggle(fail_on="create")), contextlib.redirect_stdout(io.StringIO()):
        e = raises(lambda: K.cmd_prev(ns(runs=["gpqa.dev.e3"])), SystemExit)
    with open(man_path, encoding="utf-8") as f:
        check(e is not None and f.read() == before, "tải lên lỗi: không ghi đè manifest")


def kernel_plan_from(build, account, job):
    with open(os.path.join(build, f"kernel_{account}_{job}", "kernel.py"), encoding="utf-8") as f:
        code = f.read()
    start = code.index('json.loads(r"""') + len('json.loads(r"""')
    return code, json.loads(code[start:code.index('""")', start)])


def test_cmd_push_requires():
    print("[9] push: kiểm tra requires với manifest của prev trước khi đẩy; plan mang job / bundle")
    build, results = os.path.join(TMP, "build9"), os.path.join(TMP, "results9")
    make_results(results)
    fake = FakeKaggle()
    quiet = contextlib.redirect_stdout(io.StringIO())
    with patched_ops(build, results, fake), quiet:
        e = raises(lambda: K.cmd_push(ns(job="e3-dev")), SystemExit)
    check(e is not None and "prev" in str(e) and not any("kernels" in c for c in fake.calls)
          and not os.path.exists(os.path.join(build, "kernel_acc_e3-dev")), "chưa từng chạy prev: dừng, không đẩy kernel")
    with patched_ops(build, results, fake), contextlib.redirect_stdout(io.StringIO()):
        K.cmd_prev(ns(runs=["gpqa.dev.searcho1", "bamboogle.dev.searcho1"], caches=["serper", "wikipedia"]))
        e = raises(lambda: K.cmd_push(ns(job="e3-dev")), SystemExit)
    msg = str(e)
    check(e is not None and "prev__musique.dev.searcho1__records.jsonl" in msg
          and "prev__gpqa.dev.searcho1__records.jsonl" not in msg and not any("kernels" in c for c in fake.calls),
          "prev thiếu vết nguồn của 3 bộ: dừng và liệt kê đúng file thiếu, không đẩy")
    a = ns(job="e3-dev", resume_ignore=["code_sha256"])
    with patched_ops(build, results, fake), contextlib.redirect_stdout(io.StringIO()):
        K.cmd_prev(ns(runs=[f"{d}.dev.searcho1" for d in E3_DS], caches=["serper", "wikipedia"]))
        K.cmd_push(a)
    check(any(c[:2] == ("kernels", "push") for c in fake.calls) and a.with_prev, "đủ file: đẩy kernel, tự bật --with_prev")
    with open(os.path.join(build, "kernel_acc_e3-dev", "kernel-metadata.json"), encoding="utf-8") as f:
        meta = json.load(f)
    check(meta["dataset_sources"] == ["user/searcho1-keys", "user/searcho1-prev"], "kernel gắn dataset searcho1-prev")
    code, plan = kernel_plan_from(build, "acc", "e3-dev")
    check(plan["job"] == "e3-dev" and "git_head" in plan["bundle"] and plan["requires"] == P.PLANS["e3-dev"]()["requires"]
          and plan["resume_ignore"] == ["code_sha256"] and plan["runs"] == P.PLANS["e3-dev"]()["runs"],
          "PLAN nhúng trong kernel: requires, job, bundle (commit git), resume_ignore, runs không đổi")
    try:
        compile(code, "kernel.py", "exec")
        check(True, "kernel.py sinh ra biên dịch được")
    except SyntaxError as e:
        check(False, f"kernel.py sinh ra lỗi cú pháp: {e}")
    with open(os.path.join(results, "jobs.json"), encoding="utf-8") as f:
        check([j["job"] for j in json.load(f)] == ["e3-dev"], "đăng ký job vào results/jobs.json (bản tạm)")
    # file của prev đi qua bộ nạp của kernel: đủ mọi file job cần
    loaded = KN["load_prev"](os.path.join(build, "prev_acc"), os.path.join(TMP, "code9"), os.path.join(TMP, "work9"))
    check(KN["missing_requires"](plan["requires"], loaded) == [], "kernel nạp prev: không thiếu file bắt buộc")
    # job thường (không requires) đẩy như cũ, không cần prev
    fake2 = FakeKaggle()
    with patched_ops(os.path.join(TMP, "build9b"), results, fake2), contextlib.redirect_stdout(io.StringIO()):
        a2 = ns(job="e1v2-gpqa-so1")
        K.cmd_push(a2)
    code2, plan2 = kernel_plan_from(os.path.join(TMP, "build9b"), "acc", "e1v2-gpqa-so1")
    old = P.PLANS["e1v2-gpqa-so1"]()
    check(not a2.with_prev and "requires" not in plan2 and {k: plan2[k] for k in old} == old
          and set(plan2) - set(old) == {"job", "bundle"}, "job E1: plan giữ nguyên, chỉ thêm job / bundle, không gắn prev")


# ============================================================================ kernel_template.py
def test_kernel_load_prev():
    print("[10] kernel: nạp file phẳng của prev, kiểm tra requires, băm mã nguồn")
    inp = os.path.join(TMP, "kin")
    for fn in ("cache__serper__search_cache.json", "prev__gpqa.dev.e3__branches.jsonl",
               "prev__gpqa.dev.e3__run_args.json", "gate__gate_lr_qa.joblib", "ghi_chu.txt"):
        write(os.path.join(inp, "searcho1-prev", fn), fn)
    code, work = os.path.join(TMP, "kcode"), os.path.join(TMP, "kwork")
    loaded = KN["load_prev"](inp, code, work)
    check(sorted(loaded) == sorted(["cache__serper__search_cache.json", "prev__gpqa.dev.e3__branches.jsonl",
                                    "prev__gpqa.dev.e3__run_args.json", "gate__gate_lr_qa.joblib"]), f"nạp {loaded}")
    check(os.path.isfile(os.path.join(work, "cache", "serper", "search_cache.json"))
          and os.path.isfile(os.path.join(code, "prev", "gpqa.dev.e3", "branches.jsonl"))
          and os.path.isfile(os.path.join(code, "prev", "gate_lr_qa.joblib")), "đúng thư mục đích")
    check(KN["missing_requires"](["gate__gate_lr_qa.joblib", "cache__wikipedia__search_cache.json"], loaded)
          == ["cache__wikipedia__search_cache.json"] and KN["missing_requires"](None, loaded) == [],
          "missing_requires liệt kê đúng file thiếu")
    t1, t2 = os.path.join(TMP, "tree1"), os.path.join(TMP, "tree2")
    write(os.path.join(t1, "a.py"), "print(1)\n")
    write(os.path.join(t1, "sub", "b.json"), "{}")
    h1 = KN["tree_sha256"](t1)
    write(os.path.join(t1, "__pycache__", "a.cpython-311.pyc"), "bytecode")
    write(os.path.join(t1, "sub", "c.pyc"), "bytecode")
    shutil.copytree(t1, t2)
    check(h1 == KN["tree_sha256"](t1) == KN["tree_sha256"](t2), "băm bỏ qua __pycache__ / .pyc, không phụ thuộc vị trí")
    write(os.path.join(t2, "a.py"), "print(2)\n")
    check(KN["tree_sha256"](t2) != h1 and KN["tree_sha256"](os.path.join(TMP, "khong_co")) is None,
          "sửa một file thì băm đổi; thư mục không có -> None")
    src = open(os.path.join(ROOT, "kaggle", "kernel_template.py"), encoding="utf-8").read()
    check(src.index("missing_requires(PLAN") < src.index("pip install"), "kernel kiểm tra requires trước khi cài vLLM")
    check(src.index("plan_resume(") < src.index("write_run_args(out_dir") < src.index("subprocess.Popen(args"),
          "kernel chọn nguồn chạy tiếp và ghi run_args.json trước khi chạy run")
    check('"[branch]"' in src, "kernel chuyển dòng [branch] của run_branch ra log trực tiếp")


def test_kernel_resume_provenance():
    print("[11] kernel: chạy tiếp chỉ khi cùng cấu hình; khác thì chạy lại trong <run>.cfg-<băm>")
    run = {"name": "gpqa.test.hedge", "args": ["--trigger", "hedge", "--tau", "12.5", "--gate", "dup"]}
    cur = KN["run_provenance"](run, SRV, KPLAN, "c" * 64, "d" * 64)
    check(cur["script"] == "scripts/run_agent.py" and cur["model"] == SRV["model"] and cur["vllm_version"] == "0.34.0"
          and cur["git_head"] == "abc123", "run_args có script, args, mô hình, phiên bản vLLM, băm mã, commit git")
    root = os.path.join(TMP, "kprev")
    pr = lambda ign=(): KN["plan_resume"](run["name"], cur, root, ign)  # noqa: E731
    check(pr() == ("gpqa.test.hedge", None, None, "fresh"), "không có kết quả dở: chạy mới, tên giữ nguyên")
    pdir = os.path.join(root, "gpqa.test.hedge")
    write(os.path.join(pdir, "records.jsonl"), '{"id": "1"}\n{"id": "2"}\n')
    r = pr()
    check(r[0] == "gpqa.test.hedge" and r[1] == pdir and r[3] == "legacy", "kết quả từ kernel cũ (chưa có run_args): chạy tiếp như trước")
    KN["write_run_args"](pdir, cur, ["python", "x"], None, "fresh", 0, KPLAN)
    r = pr()
    check(r[1] == pdir and r[3] == "same" and r[2]["args"] == run["args"], "cùng cấu hình: chạy tiếp từ prev/<run>")

    def with_prev(**chg):
        p2 = dict(cur, **chg)
        KN["write_run_args"](pdir, p2, ["python"], None, "fresh", 0, KPLAN)
        return pr

    with_prev(args=["--trigger", "hedge", "--tau", "8.0", "--gate", "dup"])
    fp = KN["prov_fingerprint"](cur)
    r = pr()
    check(r == (f"gpqa.test.hedge.cfg-{fp}", None, None, "conflict:args"),
          f"khác tau: không trộn, chạy lại từ đầu trong gpqa.test.hedge.cfg-{fp} ({r[3]})")
    alt = os.path.join(root, f"gpqa.test.hedge.cfg-{fp}")
    write(os.path.join(alt, "records.jsonl"), '{"id": "9"}\n')
    KN["write_run_args"](alt, cur, ["python"], None, "fresh", 0, KPLAN)
    r = pr()
    check(r[0] == f"gpqa.test.hedge.cfg-{fp}" and r[1] == alt and r[3] == "same",
          "phiên sau cùng cấu hình mới: chạy tiếp trong thư mục .cfg-<băm> (nếu prev có)")
    shutil.rmtree(alt)
    with_prev(vllm_version=None)
    check(pr()[3] == "same", "phiên bản vLLM không rõ ở kết quả cũ: không kết luận khác")
    with_prev(vllm_version="0.11.0")
    check(pr()[3] == "conflict:vllm_version" and pr({"vllm_version"})[3] == "same",
          "khác phiên bản vLLM: không trộn (trừ khi resume_ignore vllm_version)")
    with_prev(code_sha256="e" * 64)
    check(pr()[3] == "conflict:code_sha256" and pr({"code_sha256"})[3] == "same", "khác băm mã nguồn: không trộn")
    with_prev(model="Qwen/Qwen3-8B-AWQ")
    check(pr({"model", "args"})[3] == "conflict:model", "resume_ignore không bỏ qua được trường chính (model, args)")
    write(os.path.join(pdir, "run_args.json"), "{hỏng")
    check(pr()[3] == "conflict:run_args.json", "run_args.json hỏng: không trộn")
    # E3: chỉ có branches.jsonl
    e3 = {"name": "gpqa.dev.e3", "args": P.PLANS["e3-dev"]()["runs"][0]["args"], "script": "scripts/run_branch.py"}
    cur3 = KN["run_provenance"](e3, SRV, KPLAN, "c" * 64, "d" * 64)
    d3 = os.path.join(root, "gpqa.dev.e3")
    write(os.path.join(d3, "branches.jsonl"), '{"b": 1}\n{"b": 2}\n{"b": 3}\n')
    first = KN["write_run_args"](d3, cur3, ["python"], None, "fresh", 0, dict(KPLAN, job="e3-dev"))
    out_name, src, prev_args, note = KN["plan_resume"]("gpqa.dev.e3", cur3, root, ())
    check((out_name, src, note) == ("gpqa.dev.e3", d3, "same"), "E3: branches.jsonl của phiên trước được nhận để chạy tiếp")
    out_dir = os.path.join(TMP, "kout", out_name)
    n = KN["restore_partial"](src, out_dir)
    check(n == 3 and os.path.isfile(os.path.join(out_dir, "branches.jsonl"))
          and not os.path.exists(os.path.join(out_dir, "records.jsonl")), "E3: chép branches.jsonl (3 dòng) vào out_dir")
    write(os.path.join(out_dir, "branches.jsonl"), "moi\n")
    check(KN["restore_partial"](src, out_dir) == 0 and open(os.path.join(out_dir, "branches.jsonl")).read() == "moi\n",
          "không ghi đè kết quả đã có trong out_dir")
    rec = KN["write_run_args"](out_dir, cur3, ["python", "scripts/run_branch.py", "--out_dir", out_dir], prev_args, note,
                               n, dict(KPLAN, job="e3-dev"))
    with open(os.path.join(out_dir, "run_args.json"), encoding="utf-8") as f:
        on_disk = json.load(f)
    check(on_disk == rec and len(rec["sessions"]) == 2 and rec["sessions"][0] == first["sessions"][0]
          and rec["sessions"][1]["resume"] == "same" and rec["sessions"][1]["resumed_lines"] == 3
          and rec["argv"][1] == "scripts/run_branch.py" and rec["out_dir"] == "gpqa.dev.e3",
          "run_args.json: argv đầy đủ, lịch sử các phiên góp kết quả (cùng cấu hình thì nối tiếp)")
    rec2 = KN["write_run_args"](out_dir, cur3, ["python"], None, "conflict:args", 0, KPLAN)
    check(len(rec2["sessions"]) == 1, "chạy lại từ đầu: lịch sử bắt đầu lại")
    check(KN["prov_fingerprint"](cur) == KN["prov_fingerprint"](copy.deepcopy(cur))
          and KN["prov_fingerprint"](cur) != KN["prov_fingerprint"](dict(cur, args=["--tau", "1"]))
          and KN["prov_fingerprint"](dict(cur, git_head="khac")) == KN["prov_fingerprint"](cur),
          "băm cấu hình ổn định, đổi theo args, không đổi theo commit git (chỉ ghi lại)")


def set_arg(args, flag, value):
    """Bản sao args với '--cờ giá_trị' được đặt (thêm vào cuối nếu chưa có)."""
    out = list(args)
    if flag in out:
        out[out.index(flag) + 1] = value
    else:
        out += [flag, value]
    return out


def test_kernel_scope_resume():
    print("[12] kernel: chỉ khác tham số phạm vi / tốc độ (SCOPE_FLAGS) thì vẫn chạy tiếp; khác cấu hình thì không")
    root = os.path.join(TMP, "kscope")
    prov = lambda run: KN["run_provenance"](run, SRV, KPLAN, "c" * 64, "d" * 64)  # noqa: E731
    # E3: tăng --samples 1 -> 4 trên --max_questions 8 (cùng tên run): giữ các nhánh mẫu 0 đã có
    e1 = P.e3_plans("qwen3-14b")["e3-dev"]["runs"][0]
    e4 = P.e3_plans("qwen3-14b", samples=4, max_q=8)["e3-dev"]["runs"][0]
    p1, p4 = prov(e1), prov(e4)
    d = os.path.join(root, e1["name"])
    write(os.path.join(d, "branches.jsonl"), '{"b": 1}\n')
    KN["write_run_args"](d, p1, ["python"], None, "fresh", 0, KPLAN)
    r = KN["plan_resume"](e4["name"], p4, root, ())
    check(e1["name"] == e4["name"] and r[:2] == (e1["name"], d) and r[3] == "same",
          f"E3 --samples 1 -> 4, --max_questions 8: chạy tiếp trong {e1['name']} ({r[3]})")
    check(KN["prov_fingerprint"](p1) == KN["prov_fingerprint"](p4), "băm cấu hình không đổi theo tham số phạm vi")
    rec = KN["write_run_args"](os.path.join(TMP, "kscope_out", e1["name"]), p4, ["python"], r[2], r[3], 1, KPLAN)
    check([x["args"] for x in rec["sessions"]] == [p1["args"], p4["args"]] and rec["args"] == p4["args"],
          "run_args.json ghi args thật của từng phiên")
    for flag, val, what in (("--score_key", "hvr", "khóa điểm"), ("--seed", "1", "seed")):
        pc = prov(dict(e1, args=set_arg(e1["args"], flag, val)))
        check(KN["plan_resume"](e1["name"], pc, root, ())[3] == "conflict:args", f"E3 đổi {what} ({flag}): không trộn")
    # E4: --subset_num 40 rồi đủ 80 câu, đổi --concurrency: chạy tiếp; đổi tau / p: không trộn
    cal = calib_file("scope.json", calibration())
    sub = P.e4_plans("qwen3-14b", cal, groups=("qa",), qa_subset=40)["e4-qa-hedge-1"]["runs"][0]
    full = P.e4_plans("qwen3-14b", cal, groups=("qa",))["e4-qa-hedge-1"]["runs"][0]
    d = os.path.join(root, sub["name"])
    write(os.path.join(d, "records.jsonl"), '{"id": "1"}\n')
    KN["write_run_args"](d, prov(sub), ["python"], None, "fresh", 0, KPLAN)
    check(KN["plan_resume"](full["name"], prov(full), root, ())[3] == "same", "E4 --subset_num 40 -> đủ câu: chạy tiếp")
    fast = dict(full, args=set_arg(set_arg(full["args"], "--concurrency", "8"), "--max_inflight", "16"))
    check(KN["plan_resume"](full["name"], prov(fast), root, ())[3] == "same", "đổi --concurrency / --max_inflight: chạy tiếp")
    for flag, val in (("--tau", "4.0"), ("--cooldown", "0"), ("--gate", "none"), ("--collect_logprobs", "0")):
        pc = prov(dict(full, args=set_arg(full["args"], flag, val)))
        check(KN["plan_resume"](full["name"], pc, root, ())[3] == "conflict:args", f"E4 đổi {flag}: không trộn")
    check(KN["config_args"]({"script": "scripts/khac.py", "args": ["--subset_num", "4", "--samples", "2"]})
          == ["--subset_num", "4", "--samples", "2"]
          and KN["config_args"]({"script": "scripts/run_agent.py", "args": ["--samples", "2", "--subset_num", "4"]})
          == ["--samples", "2"], "SCOPE_FLAGS theo từng script (run_agent không có --samples)")


if __name__ == "__main__":
    try:
        for t in [test_old_plans_unchanged, test_e3_plan, test_e4_plans, test_e4_lr_subset_arms, test_e4_invalid,
                  test_register_e4, test_get_plan, test_cmd_prev, test_cmd_push_requires, test_kernel_load_prev,
                  test_kernel_resume_provenance, test_kernel_scope_resume]:
            try:
                t()
            except Exception as e:  # noqa: BLE001 — một bài lỗi không chặn các bài sau
                import traceback
                traceback.print_exc()
                FAILS.append(f"{t.__name__}: {e!r}")
    finally:
        shutil.rmtree(TMP, ignore_errors=True)
    print("\nKẾT QUẢ:", "đạt" if not FAILS else f"{len(FAILS)} lỗi")
    sys.exit(1 if FAILS else 0)
