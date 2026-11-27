# Kernel Kaggle (GPU T4 x2) cho thực nghiệm Search-o1 / HedgeGate.
# File này được kaggle_ops.py sinh tự động: khối PLAN bên dưới được thay bằng kế hoạch của từng job.
# Mỗi run ghi outputs/<run>/run_args.json (dòng lệnh, mô hình, phiên bản vLLM, băm mã nguồn, commit git) để biết
# kết quả do cấu hình nào sinh ra; chạy tiếp từ phiên trước chỉ khi cùng cấu hình (không trộn kết quả).
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request

PLAN = json.loads(r"""__PLAN_JSON__""")

T0 = time.time()
WORK = "/kaggle/working"
CODE = os.path.join(WORK, "searcho1")
LOGS = os.path.join(WORK, "logs")
os.makedirs(LOGS, exist_ok=True)


def log(msg):
    line = f"[{(time.time() - T0) / 60:6.1f} min] {msg}"
    print(line, flush=True)
    with open(os.path.join(LOGS, "kernel.log"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sh(cmd, **kw):
    log("$ " + (cmd if isinstance(cmd, str) else " ".join(cmd)))
    return subprocess.run(cmd, shell=isinstance(cmd, str), **kw)


# --------------------------------------- hàm hỗ trợ: dữ liệu từ job trước, chạy tiếp, nguồn gốc kết quả (provenance)
RESUME_FILES = ("records.jsonl", "branches.jsonl")   # kết quả dở: run_agent.py / run_branch.py (E3)
CORE_KEYS = ("script", "args", "model", "tokenizer")  # luôn so khi chạy tiếp
PROV_KEYS = CORE_KEYS + ("vllm_version", "code_sha256", "data_sha256")   # các trường sau: thiếu ở một bên thì bỏ qua
# Tham số chỉ chọn PHẠM VI (câu / mẫu nào được chạy) hoặc TỐC ĐỘ, không đổi cách sinh từng câu / từng nhánh: khác nhau
# giữa hai phiên vẫn được chạy tiếp, vì kết quả ghi theo id câu (run_agent.py) hay theo (câu, ranh giới, nhánh, mẫu)
# (run_branch.py, ranh giới cố định theo seed + id), nên không trộn hai cấu hình. Ví dụ: E4 chạy --subset_num 40 rồi
# chạy đủ 80 câu; E3 tăng --samples 1 -> 4 trên một tập con --max_questions mà vẫn giữ các nhánh mẫu 0 đã có.
SCOPE_FLAGS = {"scripts/run_agent.py": ("--subset_num", "--concurrency", "--max_inflight"),
               "scripts/run_branch.py": ("--samples", "--max_questions", "--qids_file", "--concurrency",
                                         "--max_inflight")}


def load_prev(input_root, code_dir, work_dir):
    """Nạp file phẳng của dataset searcho1-prev; trả về danh sách tên file đã nạp.
      cache__<engine>__<file>   -> <work_dir>/cache/<engine>/<file>
      prev__<run_name>__<file>  -> <code_dir>/prev/<run_name>/<file>
      gate__<file>              -> <code_dir>/prev/<file>"""
    loaded = []
    for f in glob.glob(os.path.join(input_root, "**", "*"), recursive=True):
        base = os.path.basename(f)
        if not os.path.isfile(f):
            continue
        if base.startswith("cache__") and base.count("__") >= 2:
            _, eng, fn = base.split("__", 2)
            dst = os.path.join(work_dir, "cache", eng)
        elif base.startswith("prev__") and base.count("__") >= 2:
            _, run_name, fn = base.split("__", 2)
            dst = os.path.join(code_dir, "prev", run_name)
        elif base.startswith("gate__"):
            fn, dst = base[len("gate__"):], os.path.join(code_dir, "prev")
        else:
            continue
        os.makedirs(dst, exist_ok=True)
        shutil.copy(f, os.path.join(dst, fn))
        loaded.append(base)
    return loaded


def missing_requires(requires, loaded):
    """File job khai báo cần (khóa 'requires' của plan) mà dataset searcho1-prev không có."""
    have = set(loaded)
    return [r for r in requires or [] if r not in have]


def tree_sha256(root):
    """Băm nội dung mọi file trong một cây thư mục (bỏ __pycache__/.pyc), thứ tự cố định; None nếu không có."""
    if not os.path.isdir(root):
        return None
    h = hashlib.sha256()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for fn in sorted(filenames):
            if fn.endswith(".pyc"):
                continue
            p = os.path.join(dirpath, fn)
            h.update(os.path.relpath(p, root).replace(os.sep, "/").encode("utf-8") + b"\0")
            with open(p, "rb") as f:
                h.update(hashlib.sha256(f.read()).digest())
    return h.hexdigest()


def read_json(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None


def run_provenance(run, srv, plan, code_sha, data_sha):
    """Cấu hình sinh ra kết quả của một run (các trường PROV_KEYS được so khi chạy tiếp; git_head chỉ để ghi lại)."""
    return {"run": run["name"], "script": run.get("script", "scripts/run_agent.py"), "args": list(run["args"]),
            "model": srv["model"], "tokenizer": srv["tokenizer"], "vllm_version": plan.get("vllm_version"),
            "torch_version": plan.get("torch_version"), "code_sha256": code_sha, "data_sha256": data_sha,
            "git_head": (plan.get("bundle") or {}).get("git_head")}


def config_args(prov):
    """args dùng để so cấu hình khi chạy tiếp: args của run, bỏ các cặp '--cờ giá_trị' trong SCOPE_FLAGS của script."""
    prov = prov if isinstance(prov, dict) else {}
    flags = set(SCOPE_FLAGS.get(prov.get("script"), ()))
    args, out, i = list(prov.get("args") or []), [], 0
    while i < len(args):
        if args[i] in flags:
            i += 2
            continue
        out.append(args[i])
        i += 1
    return out


def prov_value(prov, k):
    return config_args(prov) if k == "args" else prov.get(k)


def prov_diff(prev, cur, ignore=()):
    """Các trường cấu hình khác nhau giữa kết quả cũ và run hiện tại ('args' so theo config_args, tức bỏ các tham số
    phạm vi / tốc độ). Trường phụ (phiên bản vLLM, băm mã/dữ liệu) thiếu ở một bên thì không kết luận; `ignore`
    (khóa 'resume_ignore' của plan) không áp dụng cho CORE_KEYS."""
    out = []
    for k in PROV_KEYS:
        if k in ignore and k not in CORE_KEYS:
            continue
        a, b = prov_value(prev, k), prov_value(cur, k)
        if k not in CORE_KEYS and (a is None or b is None):
            continue
        if a != b:
            out.append(k)
    return out


def prov_fingerprint(cur, ignore=()):
    """8 ký tự hex định danh cấu hình: hậu tố thư mục '<run>.cfg-<băm>' khi không được trộn với kết quả cũ."""
    keys = [k for k in PROV_KEYS if k in CORE_KEYS or k not in ignore]
    s = json.dumps({k: prov_value(cur, k) for k in keys}, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()[:8]


def plan_resume(name, cur, prev_root, ignore=()):
    """Chọn thư mục ra và nguồn chạy tiếp cho run `name`. Trả về (tên thư mục ra, thư mục nguồn hoặc None,
    run_args cũ, ghi chú). Ghi chú: 'fresh' (không có kết quả dở), 'same' (cùng cấu hình: chạy tiếp),
    'legacy' (kết quả từ kernel cũ chưa có run_args.json: chạy tiếp như trước, không kiểm được),
    'conflict:<trường>' (khác cấu hình: không trộn, chạy lại từ đầu trong '<run>.cfg-<băm>'). Thư mục
    '<run>.cfg-<băm>' của đúng cấu hình hiện tại (nếu đã có trong prev) cũng được dùng để chạy tiếp."""
    alt = f"{name}.cfg-{prov_fingerprint(cur, ignore)}"
    conflict = []
    for cand in (name, alt):
        d = os.path.join(prev_root, cand)
        if not any(os.path.isfile(os.path.join(d, fn)) for fn in RESUME_FILES):
            continue
        pa_path = os.path.join(d, "run_args.json")
        if not os.path.exists(pa_path):
            return cand, d, None, "legacy"
        prev_args = read_json(pa_path)
        diffs = prov_diff(prev_args, cur, ignore) if isinstance(prev_args, dict) else ["run_args.json"]
        if not diffs:
            return cand, d, prev_args, "same"
        conflict = conflict or diffs
    if conflict:
        return alt, None, None, "conflict:" + ",".join(conflict)
    return name, None, None, "fresh"


def restore_partial(src_dir, out_dir):
    """Chép kết quả dở (records.jsonl, branches.jsonl) của phiên trước vào out_dir; trả về số dòng đã chép."""
    n = 0
    for fn in RESUME_FILES:
        s, d = os.path.join(src_dir, fn), os.path.join(out_dir, fn)
        if os.path.isfile(s) and not os.path.exists(d):
            os.makedirs(out_dir, exist_ok=True)
            shutil.copy(s, d)
            with open(d, "rb") as f:
                n += sum(1 for _ in f)
    return n


def write_run_args(out_dir, prov, argv, prev_args, note, n_resumed, plan):
    """Ghi <out_dir>/run_args.json: cấu hình + dòng lệnh đầy đủ + lịch sử các phiên đã góp kết quả vào thư mục này."""
    # args của từng phiên: các phiên cùng cấu hình vẫn có thể khác tham số phạm vi / tốc độ (SCOPE_FLAGS)
    sess = {"job": plan.get("job"), "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "resume": note, "resumed_lines": n_resumed, "vllm_spec": plan.get("vllm_installed"),
            "bundle": plan.get("bundle"), "args": list(prov.get("args") or [])}
    history = list((prev_args or {}).get("sessions", [])) if note == "same" else []
    rec = {**prov, "argv": list(argv), "out_dir": os.path.basename(out_dir), "sessions": history + [sess]}
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "run_args.json"), "w", encoding="utf-8") as f:
        json.dump(rec, f, ensure_ascii=False, indent=1)
    return rec


# ---------------------------------------------------------------- 1. mã nguồn + dữ liệu + khóa
BUNDLE_B64 = "__BUNDLE_B64__"


def find_bundle():
    if BUNDLE_B64 and not BUNDLE_B64.startswith("__BUNDLE"):   # gói mã nhúng sẵn trong kernel
        import base64
        import io
        out = "/tmp/bundle"
        with tarfile.open(fileobj=io.BytesIO(base64.b64decode(BUNDLE_B64)), mode="r:gz") as t:
            t.extractall(out)
        return out
    for root in glob.glob("/kaggle/input/*"):
        for dirpath, dirnames, filenames in os.walk(root):
            if "run_agent.py" in filenames and dirpath.endswith("scripts"):
                return os.path.dirname(dirpath)
            for fn in filenames:
                if fn.startswith("searcho1_bundle") and fn.endswith((".tar", ".tar.gz", ".tgz")):
                    out = "/tmp/bundle"
                    with tarfile.open(os.path.join(dirpath, fn)) as t:
                        t.extractall(out)
                    return out
    raise SystemExit("Không tìm thấy bundle mã nguồn trong /kaggle/input")


src = find_bundle()
if os.path.exists(CODE):
    shutil.rmtree(CODE)
shutil.copytree(src, CODE)
log(f"bundle: {src} -> {CODE}")
# băm nội dung mã và dữ liệu thực sự chạy (ghi vào run_args.json; khác băm thì không trộn kết quả khi chạy tiếp)
CODE_SHA = tree_sha256(os.path.join(CODE, "scripts"))
DATA_SHA = tree_sha256(os.path.join(CODE, "data"))
GIT_HEAD = (PLAN.get("bundle") or {}).get("git_head")
log(f"mã nguồn: scripts {str(CODE_SHA)[:12]}, data {str(DATA_SHA)[:12]}, git {GIT_HEAD}")

keys = glob.glob("/kaggle/input/**/keys.json", recursive=True)
if keys:
    os.makedirs(os.path.expanduser("~/.searcho1"), exist_ok=True)
    shutil.copy(keys[0], os.path.expanduser("~/.searcho1/keys.json"))  # ngoài /kaggle/working: không lộ trong output
    log("keys.json: đã nạp")
else:
    log("CẢNH BÁO: không có keys.json (chỉ chạy được backend wikipedia)")

# cache tìm kiếm có sẵn từ các job trước (nếu có trong bundle)
os.makedirs(os.path.join(WORK, "cache"), exist_ok=True)
if os.path.isdir(os.path.join(CODE, "cache_seed")):
    for eng in os.listdir(os.path.join(CODE, "cache_seed")):
        shutil.copytree(os.path.join(CODE, "cache_seed", eng), os.path.join(WORK, "cache", eng), dirs_exist_ok=True)
    log("đã nạp cache_seed")

# dữ liệu từ các job trước (dataset searcho1-prev, file phẳng, không nén):
#   cache__<engine>__<file>   -> /kaggle/working/cache/<engine>/<file>
#   prev__<run_name>__<file>  -> searcho1/prev/<run_name>/<file>
#   gate__<file>              -> searcho1/prev/<file>
prev_loaded = load_prev("/kaggle/input", CODE, WORK)
if prev_loaded:
    log(f"đã nạp {len(prev_loaded)} file từ các job trước")
# job khai báo file bắt buộc (vết nguồn E3, bộ đệm E1, cổng LR): thiếu thì dừng ngay, trước khi tốn thời gian cài vLLM
missing = missing_requires(PLAN.get("requires"), prev_loaded)
if missing:
    log("LỖI: dataset searcho1-prev thiếu file bắt buộc của job: " + ", ".join(missing))
    with open(os.path.join(WORK, "status.json"), "w") as f:
        json.dump({"plan": PLAN, "status": [], "error": {"missing_requires": missing}}, f, indent=2)
    raise SystemExit("Thiếu file bắt buộc từ searcho1-prev: " + ", ".join(missing))

# ------------------------------------------------------------------------------ 2. cài vLLM
sh("nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv")
ok = False
for spec in PLAN.get("vllm_specs", ["vllm"]):
    r = sh(f"pip install -q {spec} aiohttp nltk pdfplumber beautifulsoup4 lxml 2>&1 | tail -3")
    chk = sh([sys.executable, "-c", "import vllm, torch; print(vllm.__version__, torch.__version__, torch.cuda.is_available())"],
             capture_output=True, text=True)
    log(chk.stdout.strip() + " " + chk.stderr.strip()[-300:])
    if chk.returncode == 0 and "True" in chk.stdout:
        ok = True
        PLAN["vllm_installed"] = spec
        ver = (chk.stdout.strip().splitlines() or [""])[-1].split()   # "<vllm> <torch> True"
        PLAN["vllm_version"] = ver[0] if ver else None
        PLAN["torch_version"] = ver[1] if len(ver) > 1 else None
        break
if not ok:
    raise SystemExit("Không cài được vLLM")

# --------------------------------------------------------------------------- 3. máy chủ vLLM
srv = PLAN["server"]
cmd = [sys.executable, "-m", "vllm.entrypoints.openai.api_server", "--model", srv["model"],
       "--served-model-name", "m", "--tensor-parallel-size", str(srv.get("tp", 2)), "--dtype", "float16",
       "--max-model-len", str(srv.get("max_model_len", 32768)),
       "--gpu-memory-utilization", str(srv.get("gpu_mem", 0.92)), "--enable-prefix-caching",
       "--max-num-seqs", str(srv.get("max_num_seqs", 32)), "--port", "8000"] + srv.get("extra_args", [])
log("khởi động vLLM: " + " ".join(cmd))
server_log = open(os.path.join(LOGS, "vllm_server.log"), "w")
proc = subprocess.Popen(cmd, stdout=server_log, stderr=subprocess.STDOUT)
for i in range(240):  # tối đa 40 phút (tải mô hình + biên dịch CUDA graph)
    time.sleep(10)
    if proc.poll() is not None:
        server_log.flush()
        raise SystemExit("vLLM dừng bất thường, xem logs/vllm_server.log")
    try:
        urllib.request.urlopen("http://127.0.0.1:8000/v1/models", timeout=5)
        log("vLLM sẵn sàng")
        break
    except Exception:
        pass
else:
    raise SystemExit("vLLM không khởi động kịp")

# ------------------------------------------------------------------------------ 4. chạy plan
os.chdir(CODE)
env = {**os.environ, "PYTHONUTF8": "1", "TOKENIZERS_PARALLELISM": "false"}
budget_min = PLAN.get("time_budget_min", 690)  # dừng nhận việc mới trước giới hạn 12 giờ
resume_ignore = set(PLAN.get("resume_ignore") or [])   # trường cấu hình phụ được bỏ qua khi chạy tiếp (push --resume_ignore)
status = []
for run in PLAN["runs"]:
    elapsed = (time.time() - T0) / 60
    if elapsed > budget_min:
        log(f"hết ngân sách thời gian ({elapsed:.0f} phút): bỏ qua {run['name']}")
        status.append({"name": run["name"], "status": "skipped_time"})
        with open(os.path.join(WORK, "status.json"), "w") as f:   # ghi cả run bị bỏ để biết cần chạy tiếp
            json.dump({"plan": PLAN, "status": status}, f, indent=2)
        continue
    # chạy tiếp từ phiên trước (prev/<run>/records.jsonl, hoặc branches.jsonl của E3): bỏ qua các câu/nhánh đã xong,
    # nhưng chỉ khi kết quả cũ do cùng cấu hình sinh ra (so với prev/<run>/run_args.json)
    prov = run_provenance(run, srv, PLAN, CODE_SHA, DATA_SHA)
    out_name, src_dir, prev_args, note = plan_resume(run["name"], prov, os.path.join(CODE, "prev"), resume_ignore)
    if note.startswith("conflict"):
        log(f"LỖI cấu hình: kết quả dở của {run['name']} trong prev được tạo với cấu hình khác "
            f"({note.split(':', 1)[1]}); không trộn, chạy lại từ đầu trong outputs/{out_name}")
    out_dir = os.path.join(WORK, "outputs", out_name)
    n_resumed = restore_partial(src_dir, out_dir) if src_dir else 0
    if src_dir:
        scope = " (chỉ khác tham số phạm vi / tốc độ)" if prev_args and prev_args.get("args") != prov["args"] else ""
        log(f"{run['name']}: nạp kết quả dở từ phiên trước ({n_resumed} dòng, "
            + ("chưa có run_args.json nên không kiểm được cấu hình)" if note == "legacy" else f"cùng cấu hình{scope})"))
    args = [sys.executable, prov["script"], "--tokenizer", srv["tokenizer"], "--out_dir", out_dir,
            "--cache_dir", os.path.join(WORK, "cache"), "--run_name", run["name"]] + run["args"]
    write_run_args(out_dir, prov, args, prev_args, note, n_resumed, PLAN)
    remaining = max(60, (budget_min - elapsed) * 60)
    t1 = time.time()
    with open(os.path.join(LOGS, f"{run['name']}.log"), "w", encoding="utf-8") as lf:
        # ghi toàn bộ vào file log của run; các dòng tiến độ/lỗi thì in thêm ra log chính (xem trực tiếp được)
        p = subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True,
                             encoding="utf-8", errors="replace")
        import threading
        timed_out = {"v": False}

        def _kill():
            timed_out["v"] = True
            p.kill()
        watchdog = threading.Timer(remaining, _kill)   # kill cả khi run treo không in gì
        watchdog.start()
        for line in p.stdout:
            lf.write(line)
            if line.startswith(("[run]", "[branch]")) or "Traceback" in line or "Error" in line or "lỗi" in line:
                print(line.rstrip(), flush=True)
        p.wait()
        watchdog.cancel()
        rc = "timeout" if timed_out["v"] else p.returncode
    st = {"name": run["name"], "status": rc, "minutes": round((time.time() - t1) / 60, 1)}
    if note != "fresh":
        st["resume"] = note
    if out_name != run["name"]:
        st["out_dir"] = out_name
    status.append(st)
    log(f"run {run['name']}: rc={rc} ({(time.time() - t1) / 60:.1f} phút)")
    with open(os.path.join(WORK, "status.json"), "w") as f:
        json.dump({"plan": PLAN, "status": status}, f, indent=2)

proc.terminate()
log("hoàn tất job")
