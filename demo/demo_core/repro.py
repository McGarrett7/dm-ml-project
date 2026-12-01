"""Chạy tools/reproduce.py như một tiến trình con và trả từng dòng log (cho nút "Tái hiện" của giao diện)."""
import datetime
import json
import os
import subprocess
import sys

from . import paths

EXPS = ("e1", "gate", "calibrate", "e2", "e3", "e4")


def run(exp):
    """Generator: ("log", dòng) trong lúc chạy, cuối cùng ("done", kết quả) hoặc ("error", thông báo)."""
    if exp not in EXPS:
        yield "error", f"Không có phần tái hiện '{exp}'."
        return
    if not paths.code_available():
        yield "error", f"Không thấy mã nguồn ở {paths.CODE}. Đặt biến SEARCHO1_CODE trỏ tới thư mục search_01_develop."
        return
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = os.path.join(paths.RUNS, "repro", f"{stamp}-{exp}")
    cmd = [sys.executable, "-u", os.path.join(paths.DEMO, "tools", "reproduce.py"), exp, "--out", out]
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    yield "log", f"$ python demo/tools/reproduce.py {exp}"
    proc = subprocess.Popen(cmd, cwd=paths.DEMO, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    tail = []
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            tail = (tail + [line])[-15:]
            yield "log", line
    proc.wait()
    res_path = os.path.join(out, "result.json")
    if proc.returncode != 0 or not os.path.exists(res_path):
        hint = ""
        if any("ModuleNotFoundError" in t for t in tail):
            hint = " Thiếu thư viện phân tích: hãy chạy demo bằng môi trường có pandas, scikit-learn (xem demo/README.md)."
        yield "error", f"Tiến trình kết thúc với mã {proc.returncode}.{hint}"
        return
    with open(res_path, encoding="utf-8") as f:
        yield "done", json.load(f)
