"""Điều phối Kaggle từ máy cá nhân (nhiều tài khoản thành viên).

Tài khoản: %USERPROFILE%/.kaggle/<ten>/kaggle.json   (không nằm trong thư mục dự án)
Khóa API tìm kiếm: %USERPROFILE%/.searcho1/keys.json  ({"serper": [...], "jina": "..."})

Ví dụ:
  python kaggle/kaggle_ops.py accounts
  python kaggle/kaggle_ops.py upload --account tung          # dataset riêng tư: mã + dữ liệu (+ cache_seed)
  python kaggle/kaggle_ops.py keys   --account tung          # dataset riêng tư: keys.json
  python kaggle/kaggle_ops.py push   --account tung --job pilot-8b
  python kaggle/kaggle_ops.py status --account tung --job pilot-8b
  python kaggle/kaggle_ops.py pull   --account tung --job pilot-8b

E3 / E4 (job có khóa "requires": file phải có trong dataset searcho1-prev; push kiểm tra trước khi đẩy):
  python kaggle/kaggle_ops.py prev --account tung --runs gpqa.dev.searcho1 bamboogle.dev.searcho1 musique.dev.searcho1 \
         hotpotqa.dev.searcho1 2wiki.dev.searcho1 --caches serper wikipedia
  python kaggle/kaggle_ops.py push --account tung --job e3-dev
  # thêm mẫu cho E3 trên một tập con (cùng tên run <ds>.dev.e3; có prev --runs <ds>.dev.e3 thì giữ các nhánh đã có):
  python kaggle/kaggle_ops.py push --account tung --job e3-dev-s4 --e3_samples 4 --e3_max_q 8
  python kaggle/kaggle_ops.py prev --account tung --caches serper wikipedia --gate analysis/out/gate_lr_qa.joblib
  python kaggle/kaggle_ops.py push --account tung --job e4-gpqa-a      # cần analysis/out/calibration.json (hoặc --calib)
Chạy tiếp một run bị ngắt: thêm tên run vào --runs của lệnh prev (lấy records.jsonl / branches.jsonl / run_args.json
từ results/<job>/outputs/<run>/, bỏ các job pilot-*), rồi push lại cùng job.
"""
import argparse
import copy
import datetime
import json
import os
import shutil
import subprocess
import sys
import tarfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
BUILD = os.path.join(os.path.expanduser("~"), "dmml_build", "kaggle")   # đường dẫn ASCII
RESULTS = os.path.join(ROOT, "results")
KAGGLE = os.path.join(os.path.dirname(sys.executable), "Scripts", "kaggle.exe")
if not os.path.exists(KAGGLE):
    KAGGLE = shutil.which("kaggle") or "kaggle"
sys.path.insert(0, HERE)
import plans as P  # noqa: E402


_USER_CACHE = {}


def account_env(name):
    """Hỗ trợ cả token kiểu mới ({"api_token": ...}) lẫn kiểu cũ ({"username", "key"})."""
    cfg_dir = os.path.join(os.path.expanduser("~"), ".kaggle", name)
    with open(os.path.join(cfg_dir, "kaggle.json"), "r", encoding="utf-8-sig") as f:
        cred = json.load(f)
    env = {k: v for k, v in os.environ.items() if not k.startswith("KAGGLE_")}
    env["PYTHONUTF8"] = "1"
    if cred.get("api_token"):
        env["KAGGLE_API_TOKEN"] = cred["api_token"]
        user = cred.get("username") or _whoami(name, env)
    elif "username" in cred and "key" in cred:
        env["KAGGLE_USERNAME"], env["KAGGLE_KEY"] = cred["username"], cred["key"]
        user = cred["username"]
    else:
        raise SystemExit(f"{name}/kaggle.json không có api_token hoặc username+key")
    return user, env


def _whoami(name, env):
    if name not in _USER_CACHE:
        r = subprocess.run([KAGGLE, "config", "view"], env=env, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        user = None
        for line in (r.stdout or "").splitlines():
            if line.strip().startswith("- username:"):
                user = line.split(":", 1)[1].strip()
        if not user or user == "None":
            raise SystemExit(f"Không xác định được username cho tài khoản {name}")
        _USER_CACHE[name] = user
    return _USER_CACHE[name]


def kaggle(env, *args, check=True):
    cmd = [KAGGLE, *args]
    print("$ kaggle " + " ".join(args), flush=True)
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out = (r.stdout or "") + (r.stderr or "")
    print(out.strip()[-2000:], flush=True)
    if check and r.returncode != 0:
        raise SystemExit(f"kaggle lỗi (rc={r.returncode})")
    return r.returncode, out


def cmd_accounts(a):
    base = os.path.join(os.path.expanduser("~"), ".kaggle")
    for name in sorted(os.listdir(base)):
        if os.path.exists(os.path.join(base, name, "kaggle.json")):
            user, _ = account_env(name)
            print(f"{name}: {user}")


def _dataset_exists(env, ref):
    rc, out = kaggle(env, "datasets", "files", ref, check=False)
    return rc == 0 and "404" not in out and "not found" not in out.lower()


def cmd_upload(a):
    user, env = account_env(a.account)
    d = os.path.join(BUILD, f"bundle_{a.account}")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    tar_path = os.path.join(d, "searcho1_bundle.tar.gz")
    with tarfile.open(tar_path, "w:gz") as t:
        t.add(os.path.join(ROOT, "scripts"), arcname="scripts",
              filter=lambda ti: None if "__pycache__" in ti.name else ti)
        t.add(os.path.join(ROOT, "data"), arcname="data")
        t.add(os.path.join(ROOT, "prepare_data.py"), arcname="prepare_data.py")
        if a.cache_seed and os.path.isdir(a.cache_seed):
            t.add(a.cache_seed, arcname="cache_seed")
        for extra in a.extra or []:
            t.add(extra, arcname=os.path.join("extra", os.path.basename(extra)))
    ref = f"{user}/searcho1-code"
    meta = {"title": "searcho1-code", "id": ref, "licenses": [{"name": "other"}]}
    with open(os.path.join(d, "dataset-metadata.json"), "w") as f:
        json.dump(meta, f)
    print(f"bundle {os.path.getsize(tar_path) / 1e6:.1f} MB")
    if _dataset_exists(env, ref):
        kaggle(env, "datasets", "version", "-p", d, "-m", a.message or "update")
    else:
        kaggle(env, "datasets", "create", "-p", d)


def cmd_keys(a):
    user, env = account_env(a.account)
    src = os.path.join(os.path.expanduser("~"), ".searcho1", "keys.json")
    d = os.path.join(BUILD, f"keys_{a.account}")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    shutil.copy(src, os.path.join(d, "keys.json"))
    ref = f"{user}/searcho1-keys"
    with open(os.path.join(d, "dataset-metadata.json"), "w") as f:
        json.dump({"title": "searcho1-keys", "id": ref, "licenses": [{"name": "other"}]}, f)
    if _dataset_exists(env, ref):
        kaggle(env, "datasets", "version", "-p", d, "-m", "update keys")
    else:
        kaggle(env, "datasets", "create", "-p", d)   # mặc định riêng tư
    shutil.rmtree(d, ignore_errors=True)            # không để lại bản sao khóa


RESUME_FILES = ("records.jsonl", "branches.jsonl")   # kết quả dở của run_agent.py / run_branch.py (như kernel_template)
PROV_FILE = "run_args.json"                          # cấu hình sinh ra kết quả (kernel ghi cho mỗi run)


def prev_manifest_path(account):
    """Danh sách file của lần tải dataset searcho1-prev thành công gần nhất từ máy này (lệnh prev ghi)."""
    return os.path.join(BUILD, f"prev_{account}_manifest.json")


def find_run_dirs(run, from_jobs=None):
    """Thư mục results/<job>/outputs/<tên>/ có kết quả của `run`, gồm cả các biến thể cấu hình '<run>.cfg-<băm>'
    (kernel tạo khi không được trộn với kết quả cũ). Bỏ các job pilot-* (mô hình nền khác) trừ khi --from_jobs nêu tên.
    Mỗi tên chọn một thư mục: theo thứ tự --from_jobs (job đứng sau ưu tiên) nếu có, ngược lại thư mục có kết quả
    mới nhất. Trả về {tên: (thư mục, job, [các job khác cũng có tên này])}."""
    import glob as _g
    cands = {}
    for pat in (run, run + ".cfg-*"):
        for d in _g.glob(os.path.join(_g.escape(RESULTS), "*", "outputs", pat)):
            job = os.path.basename(os.path.dirname(os.path.dirname(d)))
            if from_jobs:
                if job not in from_jobs:
                    continue
            elif job.startswith("pilot"):
                continue
            files = [os.path.join(d, fn) for fn in RESUME_FILES if os.path.isfile(os.path.join(d, fn))]
            if not files:
                continue
            key = from_jobs.index(job) if from_jobs else max(os.path.getmtime(f) for f in files)
            cands.setdefault(os.path.basename(d), []).append((key, d, job))
    out = {}
    for name, lst in sorted(cands.items()):
        lst.sort(key=lambda x: x[0])
        out[name] = (lst[-1][1], lst[-1][2], [j for _, _, j in lst[:-1]])
    return out


def cmd_prev(a):
    """Dataset riêng tư 'searcho1-prev' gồm file phẳng (không nén) cho các job sau:
    kết quả của các run (--runs: records.jsonl, branches.jsonl của E3, run_args.json), bộ nhớ đệm tìm kiếm gộp từ
    mọi job (--caches), mô hình cổng (--gate). Sau khi tải lên thành công, ghi danh sách file (manifest) để
    lệnh push kiểm tra các file mà job khai báo cần ("requires")."""
    import glob as _g
    user, env = account_env(a.account)
    d = os.path.join(BUILD, f"prev_{a.account}")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    sources = {}
    for run in a.runs or []:
        found = find_run_dirs(run, getattr(a, "from_jobs", None))
        if not found:
            print(f"không thấy kết quả của {run}")
            continue
        for name, (rd, job, others) in found.items():
            files = [fn for fn in RESUME_FILES + (PROV_FILE,) if os.path.isfile(os.path.join(rd, fn))]
            for fn in files:
                shutil.copy(os.path.join(rd, fn), os.path.join(d, f"prev__{name}__{fn}"))
                sources[f"prev__{name}__{fn}"] = f"{job}/outputs/{name}/{fn}"
            print(f"{name}: lấy {', '.join(files)} từ job {job}"
                  + (f" (bỏ qua bản ở: {', '.join(others)})" if others else ""))
    for eng in a.caches or []:
        for fn in ("search_cache.json", "url_cache.json"):
            merged = {}
            for p in sorted(_g.glob(os.path.join(RESULTS, "*", "cache", eng, fn)), key=os.path.getmtime):
                try:
                    with open(p, "r", encoding="utf-8") as f:
                        merged.update(json.load(f))
                except Exception as e:
                    print("bỏ qua", p, e)
            if merged:
                with open(os.path.join(d, f"cache__{eng}__{fn}"), "w", encoding="utf-8") as f:
                    json.dump(merged, f, ensure_ascii=False)
                sources[f"cache__{eng}__{fn}"] = f"gộp {len(merged)} mục từ results/*/cache/{eng}/{fn}"
                print(f"cache {eng}/{fn}: {len(merged)} mục")
    for g in a.gate or []:
        shutil.copy(g, os.path.join(d, "gate__" + os.path.basename(g)))
        sources["gate__" + os.path.basename(g)] = os.path.abspath(g)
    ref = f"{user}/searcho1-prev"
    with open(os.path.join(d, "dataset-metadata.json"), "w") as f:
        json.dump({"title": "searcho1-prev", "id": ref, "licenses": [{"name": "other"}]}, f)
    print("files:", sorted(os.listdir(d)))
    if _dataset_exists(env, ref):
        kaggle(env, "datasets", "version", "-p", d, "-m", a.message or "update prev", "-t")
    else:
        kaggle(env, "datasets", "create", "-p", d, "-t")
    # chỉ tới đây khi tải lên thành công (kaggle() dừng chương trình nếu lỗi): ghi manifest của phiên bản mới
    with open(prev_manifest_path(a.account), "w", encoding="utf-8") as f:
        json.dump({"ref": ref, "uploaded_at": datetime.datetime.now().isoformat(timespec="seconds"),
                   "files": sorted(x for x in os.listdir(d) if x != "dataset-metadata.json"), "sources": sources},
                  f, ensure_ascii=False, indent=1)


def prev_files(account):
    """(tập tên file, nguồn) của dataset searcho1-prev theo manifest; chưa có manifest thì dùng thư mục dựng gần nhất
    (kèm cảnh báo, vì không chắc lần tải đó đã thành công); (None, None) nếu máy này chưa từng chạy lệnh prev."""
    p = prev_manifest_path(account)
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f:
            return set(json.load(f).get("files", [])), p
    d = os.path.join(BUILD, f"prev_{account}")
    if os.path.isdir(d):
        print(f"CẢNH BÁO: chưa có {p}; dùng danh sách file trong {d} (không chắc lần tải đó đã thành công)")
        return {x for x in os.listdir(d) if x != "dataset-metadata.json"}, d
    return None, None


def check_requires(account, requires):
    """Dừng (trước khi đẩy kernel) nếu dataset searcho1-prev của tài khoản thiếu file mà job khai báo cần."""
    have, src = prev_files(account)
    if have is None:
        raise SystemExit(f"Job cần {len(requires)} file từ dataset searcho1-prev nhưng máy này chưa tải prev cho tài khoản "
                         f"{account}: chạy 'kaggle_ops.py prev --account {account} ...' trước. Các file cần:\n  "
                         + "\n  ".join(requires))
    missing = [r for r in requires if r not in have]
    if missing:
        raise SystemExit(f"Dataset searcho1-prev (theo {src}) thiếu {len(missing)} file mà job cần:\n  "
                         + "\n  ".join(missing) + "\nChạy lại lệnh prev với --runs / --caches / --gate phù hợp rồi push lại.")
    print(f"prev: có đủ {len(requires)} file job cần (theo {src})")


def _e4_groups(job_name):
    """Nhóm E4 của một tên job (chỉ dựng nhóm đó, để file hiệu chỉnh thiếu nhóm kia không cản trở)."""
    for g in P.E4_GROUP_SETS:
        if job_name.startswith(f"e4-{g}-"):
            return (g,)
    return tuple(P.E4_GROUP_SETS)


def _e4_plans(job_name, calib, qa_subset=None):
    """Dựng các job E4 cùng nhóm với job_name; lỗi của file hiệu chỉnh thành thông báo dừng rõ ràng."""
    if not os.path.exists(calib):
        raise SystemExit(f"Chưa có {calib}: chạy 'python analysis/analyze.py calibrate' trước (hoặc --calib).")
    try:
        return P.e4_plans(P.DEFAULT_MODEL, calib, groups=_e4_groups(job_name), qa_subset=qa_subset)
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise SystemExit(f"Không dựng được job E4 từ {calib}: {e}")


def _e3_plan(args):
    """Job E3 dựng lại với --e3_samples / --e3_max_q / --e3_score_key (None nếu không có tham số nào)."""
    samples, max_q = getattr(args, "e3_samples", None), getattr(args, "e3_max_q", None)
    score_key = getattr(args, "e3_score_key", None)
    if samples is None and max_q is None and score_key is None:
        return None
    if (samples is not None and samples < 1) or (max_q is not None and max_q < 1):
        raise SystemExit("--e3_samples và --e3_max_q phải >= 1")
    return P.e3_plans(P.DEFAULT_MODEL, score_key=score_key or "h_epi", samples=samples or 1, max_q=max_q)["e3-dev"]


def get_plan(job_name, args):
    calib, qa_subset = getattr(args, "calib", None), getattr(args, "qa_subset", None)
    if job_name.startswith("e3-"):   # vd. 'e3-dev-s4' --e3_samples 4 --e3_max_q 8: cùng tên run, chạy tiếp từ mẫu đã có
        plan = _e3_plan(args)
        if plan is not None:
            return plan
    if job_name.startswith("e4-") and (calib or qa_subset):   # dựng lại E4 với file hiệu chỉnh / cỡ tập QA khác
        plans = _e4_plans(job_name, calib or P.DEFAULT_CALIB, qa_subset)
        if job_name not in plans:
            raise SystemExit(f"Không có job {job_name}; các job E4 với tham số này: {', '.join(sorted(plans))}")
        return plans[job_name]
    if job_name in P.PLANS:
        return P.PLANS[job_name]()
    if args.plan_json:
        with open(args.plan_json, "r", encoding="utf-8") as f:
            return json.load(f)
    if job_name.startswith("e4-"):   # chưa đăng ký: thiếu hoặc lỗi calibration.json -> báo lý do cụ thể
        plans = _e4_plans(job_name, P.DEFAULT_CALIB)
        raise SystemExit(f"Không có job {job_name}; các job E4: {', '.join(sorted(plans))}")
    raise SystemExit(f"Không có job {job_name}")


def bundle_info():
    """Commit git của mã đưa vào kernel (chỉ để ghi nguồn gốc; kernel tự băm nội dung scripts/ và data/)."""
    info = {"git_head": None, "git_dirty": None}
    try:
        kw = dict(capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
        r = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"], **kw)
        if r.returncode == 0:
            info["git_head"] = r.stdout.strip()
            r = subprocess.run(["git", "-C", ROOT, "status", "--porcelain", "--", "scripts", "data"], **kw)
            info["git_dirty"] = bool(r.stdout.strip()) if r.returncode == 0 else None
    except Exception:
        pass
    return info


def make_bundle_b64(cache_seed=None):
    """Gói scripts/ + data/ (+ cache_seed/) thành tar.gz rồi mã hóa base64 để nhúng thẳng vào kernel.
    (Dataset chứa file .tar.gz bị kẹt khi Kaggle xử lý, nên không dùng dataset cho mã nguồn.)"""
    import base64
    import io
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        t.add(os.path.join(ROOT, "scripts"), arcname="scripts",
              filter=lambda ti: None if "__pycache__" in ti.name else ti)
        t.add(os.path.join(ROOT, "data"), arcname="data")
        if cache_seed and os.path.isdir(cache_seed):
            t.add(cache_seed, arcname="cache_seed")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def cmd_push(a):
    user, env = account_env(a.account)
    plan = copy.deepcopy(get_plan(a.job, a))
    req = plan.get("requires") or []
    if req:   # job cần file từ các job trước: phải gắn dataset searcho1-prev và dataset đó phải có đủ file
        if not a.with_prev:
            print("job cần file từ dataset searcho1-prev: tự bật --with_prev")
            a.with_prev = True
        check_requires(a.account, req)
    plan["job"] = a.job
    plan["bundle"] = bundle_info()
    if getattr(a, "resume_ignore", None):
        plan["resume_ignore"] = list(a.resume_ignore)
    if plan.get("est_hours") is not None:
        print(f"ước lượng {plan['est_hours']} giờ GPU; ngân sách {plan.get('time_budget_min')} phút")
    d = os.path.join(BUILD, f"kernel_{a.account}_{a.job}")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    with open(os.path.join(HERE, "kernel_template.py"), "r", encoding="utf-8") as f:
        code = f.read().replace("__PLAN_JSON__", json.dumps(plan, indent=1))
    code = code.replace("__BUNDLE_B64__", make_bundle_b64(a.cache_seed))
    with open(os.path.join(d, "kernel.py"), "w", encoding="utf-8") as f:
        f.write(code)
    print(f"kernel.py {os.path.getsize(os.path.join(d, 'kernel.py')) / 1e6:.2f} MB")
    slug = f"searcho1-{a.job}"
    meta = {"id": f"{user}/{slug}", "title": slug, "code_file": "kernel.py", "language": "python",
            "kernel_type": "script", "is_private": True, "enable_gpu": True, "enable_internet": True,
            "machine_shape": "NvidiaTeslaT4",
            "dataset_sources": [f"{user}/searcho1-keys"] + ([f"{user}/searcho1-prev"] if a.with_prev else []),
            "competition_sources": [], "kernel_sources": [], "model_sources": []}
    with open(os.path.join(d, "kernel-metadata.json"), "w") as f:
        json.dump(meta, f, indent=1)
    rc, out = kaggle(env, "kernels", "push", "-p", d, "--accelerator", "NvidiaTeslaT4")
    register_job(a.account, user, a.job, plan)


JOBS_FILE = os.path.join(RESULTS, "jobs.json")


def register_job(account, user, job, plan):
    """Sổ đăng ký job cho bộ theo dõi tiến độ (kaggle/progress.py)."""
    import datetime
    os.makedirs(RESULTS, exist_ok=True)
    jobs = json.load(open(JOBS_FILE, encoding="utf-8")) if os.path.exists(JOBS_FILE) else []
    jobs = [j for j in jobs if not (j["account"] == account and j["job"] == job)]
    jobs.append({"account": account, "user": user, "job": job, "ref": f"{user}/searcho1-{job}",
                 "pushed_at": datetime.datetime.now().isoformat(timespec="seconds"),
                 "model": plan["server"]["model"], "runs": [r["name"] for r in plan["runs"]],
                 "state": "pushed"})
    with open(JOBS_FILE, "w", encoding="utf-8") as f:
        json.dump(jobs, f, ensure_ascii=False, indent=1)


GPUTEST_CODE = r'''
import subprocess, urllib.request, json, time
res = {}
r = subprocess.run("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader", shell=True,
                   capture_output=True, text=True)
res["gpu"] = (r.stdout or r.stderr).strip()
for name, url in [("pypi", "https://pypi.org/simple/vllm/"), ("huggingface", "https://huggingface.co/api/models/Qwen/Qwen3-8B-AWQ"),
                  ("wikipedia", "https://en.wikipedia.org/w/api.php?action=query&list=search&srsearch=test&format=json")]:
    t = time.time()
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "SearchO1-Reproduction/1.0"})
        res[name] = f"OK {urllib.request.urlopen(req, timeout=20).status} ({time.time()-t:.1f}s)"
    except Exception as e:
        res[name] = f"FAIL {e!r}"[:200]
print(json.dumps(res, indent=1))
open("/kaggle/working/gputest.json", "w").write(json.dumps(res, indent=1))
'''


def cmd_gputest(a):
    """Kernel rất nhỏ: kiểm tra tài khoản có được cấp GPU T4x2 và Internet không (~1 phút GPU)."""
    user, env = account_env(a.account)
    d = os.path.join(BUILD, f"gputest_{a.account}")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    with open(os.path.join(d, "gputest.py"), "w", encoding="utf-8") as f:
        f.write(GPUTEST_CODE)
    meta = {"id": f"{user}/searcho1-gputest", "title": "searcho1-gputest", "code_file": "gputest.py",
            "language": "python", "kernel_type": "script", "is_private": True, "enable_gpu": True,
            "enable_internet": True, "machine_shape": "NvidiaTeslaT4", "dataset_sources": [],
            "competition_sources": [], "kernel_sources": [], "model_sources": []}
    with open(os.path.join(d, "kernel-metadata.json"), "w") as f:
        json.dump(meta, f, indent=1)
    kaggle(env, "kernels", "push", "-p", d, "--accelerator", "NvidiaTeslaT4", check=False)


def cmd_status(a):
    user, env = account_env(a.account)
    kaggle(env, "kernels", "status", f"{user}/searcho1-{a.job}", check=False)


def cmd_pull(a):
    user, env = account_env(a.account)
    dest = os.path.join(RESULTS, a.job)
    os.makedirs(dest, exist_ok=True)
    kaggle(env, "kernels", "output", f"{user}/searcho1-{a.job}", "-p", dest, "-o", check=False)
    print("->", dest)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["accounts", "upload", "keys", "push", "status", "pull", "gputest", "prev"])
    ap.add_argument("--account")
    ap.add_argument("--job")
    ap.add_argument("--plan_json")
    ap.add_argument("--cache_seed")
    ap.add_argument("--extra", nargs="*")
    ap.add_argument("--message")
    ap.add_argument("--runs", nargs="*")
    ap.add_argument("--caches", nargs="*")
    ap.add_argument("--gate", nargs="*")
    ap.add_argument("--with_prev", action="store_true")
    ap.add_argument("--from_jobs", nargs="*", help="prev: chỉ lấy kết quả từ các job này (job đứng sau ưu tiên)")
    ap.add_argument("--calib", help="push E4: file hiệu chỉnh (mặc định analysis/out/calibration.json)")
    ap.add_argument("--qa_subset", type=int, help="push E4: chỉ chạy N câu đầu mỗi bộ QA (--subset_num)")
    ap.add_argument("--e3_samples", type=int, help="push E3 (job e3-*): số mẫu mỗi nhánh (mặc định 1)")
    ap.add_argument("--e3_max_q", type=int, help="push E3: tối đa N câu mỗi bộ dev (chọn cố định theo seed)")
    ap.add_argument("--e3_score_key", help="push E3: đặc trưng làm điểm do dự (mặc định h_epi)")
    ap.add_argument("--resume_ignore", nargs="*", choices=["vllm_version", "code_sha256", "data_sha256"],
                    help="push: trường cấu hình phụ được bỏ qua khi chạy tiếp từ prev (mặc định so tất cả)")
    a = ap.parse_args()
    {"accounts": cmd_accounts, "upload": cmd_upload, "keys": cmd_keys, "push": cmd_push,
     "status": cmd_status, "pull": cmd_pull, "gputest": cmd_gputest, "prev": cmd_prev}[a.cmd](a)
