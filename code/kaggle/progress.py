"""Theo dõi tiến độ các job Kaggle theo thời gian thực -> TIEN_DO.md (thư mục gốc dự án) + results/progress.json.

Cách hoạt động: với mỗi job trong results/jobs.json còn đang chạy, mở luồng `kaggle kernels logs <ref> -f`
(log trực tiếp của phiên đang chạy), phân tích các dòng log để biết giai đoạn, run nào đã xong, tiến độ từng run.
Mỗi `--interval` giây ghi lại TIEN_DO.md. Khi job kết thúc: tải output về results/<job>/ và tính độ đúng bằng
evaluate.py của repo gốc. In ra stdout (sự kiện cho Monitor) chỉ khi có thay đổi đáng chú ý.

  python kaggle/progress.py --interval 60 --duration 1740
"""
import argparse
import datetime
import json
import os
import re
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import kaggle_ops as K  # noqa: E402

PROJECT = os.path.dirname(ROOT)                             # thư mục gốc của kho (chứa code/ và report/)
OUT_MD = os.path.join(PROJECT, "TIEN_DO.md")
PROG_JSON = os.path.join(K.RESULTS, "progress.json")
TERMINAL = ("COMPLETE", "ERROR", "CANCEL", "FAIL")


def fix_enc(s: str) -> str:
    """Log của Kaggle trả UTF-8 nhưng bị giải mã như Latin-1 -> sửa lại."""
    try:
        return s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return s


def emit(msg):
    print(f"[{datetime.datetime.now():%H:%M:%S}] {msg}", flush=True)


class JobWatch:
    def __init__(self, job):
        self.job = job
        self.name = job["job"]
        self.user, self.env = K.account_env(job["account"])
        self.status = job.get("last_status", "?")
        self.proc = None
        self.lock = threading.Lock()
        self.reset()
        os.makedirs(os.path.join(K.RESULTS, self.name), exist_ok=True)
        self.live_path = os.path.join(K.RESULTS, self.name, "live.log")
        # sự kiện đã báo: lưu ra file để không báo lặp khi nối lại luồng log hoặc bật lại bộ theo dõi
        self.emitted_path = os.path.join(K.RESULTS, self.name, "emitted.json")
        try:
            self.emitted = {tuple(x) for x in json.load(open(self.emitted_path, encoding="utf-8"))}
        except Exception:
            self.emitted = set()

    def mark(self, key):
        """True nếu sự kiện chưa từng báo (và ghi nhận nó)."""
        if key in self.emitted:
            return False
        self.emitted.add(key)
        try:
            json.dump(sorted(list(x) for x in self.emitted), open(self.emitted_path, "w", encoding="utf-8"))
        except Exception:
            pass
        return True

    def reset(self):
        self.lines = []
        self.stage = "chờ cấp máy / khởi động"
        self.elapsed = 0.0
        self.done_runs = {}          # run -> (rc, phút)
        self.run_progress = {}       # run -> chuỗi tiến độ mới nhất
        self.current = None
        self.errors = []
        self.vllm = None

    # ---------------------------------------------------------------- luồng log
    def start_stream(self):
        if self.proc and self.proc.poll() is None:
            return
        with self.lock:
            self.reset()
        self.proc = subprocess.Popen([K.KAGGLE, "kernels", "logs", self.job["ref"], "-f"], env=self.env,
                                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                     encoding="utf-8", errors="replace")
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self):
        with open(self.live_path, "w", encoding="utf-8") as live:
            for raw in self.proc.stdout:
                line = fix_enc(raw.rstrip("\n"))
                live.write(line + "\n")
                live.flush()
                with self.lock:
                    self._parse(line)

    def _parse(self, l):
        self.lines.append(l)
        self.lines = self.lines[-400:]
        m = re.search(r"\[\s*([\d.]+) min\]", l)
        if m:
            self.elapsed = float(m.group(1))
        if "pip install" in l:
            self.stage = "cài vLLM"
        m = re.search(r"\] ([\d.]+[^ ]*) ([\d.]+\S*) True$", l)
        if m:
            self.vllm = f"vLLM {m.group(1)}, torch {m.group(2)}"
        if "khởi động vLLM" in l:
            self.stage = "tải và nạp mô hình"
        if "vLLM sẵn sàng" in l:
            self.stage = "đang chạy thí nghiệm"
        m = re.search(r"run (\S+): rc=(\S+) \(([\d.]+) phút\)", l)
        if m:
            run, rc, mins = m.group(1), m.group(2), float(m.group(3))
            if run not in self.done_runs:
                self.done_runs[run] = (rc, mins)
                if self.mark(("done", run)):
                    emit(f"{self.name}: xong run {run} (rc={rc}, {mins:.1f} phút)")
        m = re.search(r"\[run\] (\S+): (\d+) câu, đã xong (\d+), còn (\d+)", l)
        if m:
            self.current = m.group(1)
            self.run_progress[self.current] = f"0/{m.group(4)}"
        m = re.search(r"\[run\] (\d+)/(\d+) xong(.*)", l)
        if m and self.current:
            self.run_progress[self.current] = f"{m.group(1)}/{m.group(2)}{m.group(3)}"
        if "hết ngân sách thời gian" in l:
            self.errors.append(l.strip()[:200])
        if re.search(r"Traceback|SystemExit|CUDA out of memory|Không cài được|dừng bất thường", l):
            self.errors.append(l.strip()[:200])
            if self.mark(("err", l.strip())):
                emit(f"{self.name}: LỖI/CẢNH BÁO: {l.strip()[:160]}")
        if "hoàn tất job" in l:
            self.stage = "hoàn tất"

    # ------------------------------------------------------------- trạng thái
    def poll_status(self):
        try:
            r = subprocess.run([K.KAGGLE, "kernels", "status", self.job["ref"]], env=self.env, capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=90)
            m = re.search(r"Status\.(\w+)", r.stdout + r.stderr)
            st = m.group(1) if m else self.status   # lỗi API tạm thời: giữ trạng thái cũ, không báo đổi
        except Exception:
            st = self.status
        if st != self.status:
            if self.mark(("status", st)):
                emit(f"{self.name} ({self.user}): {self.status} -> {st}")
            self.status = st
        return st

    def load_finished(self):
        """Job đã xong từ lần theo dõi trước: lấy run/thời gian từ status.json và log từ live.log đã lưu."""
        p = os.path.join(K.RESULTS, self.name, "status.json")
        try:
            st = json.load(open(p, encoding="utf-8")).get("status", [])
        except Exception:
            st = []
        with self.lock:
            for r in st:
                self.done_runs[r["name"]] = (str(r.get("status", "?")), float(r.get("minutes", 0)))
            self.elapsed = sum(m for _, m in self.done_runs.values())
            self.stage = "hoàn tất" if self.done_runs else "hoàn tất (không đọc được status.json)"
            try:
                self.lines = [l.rstrip("\n") for l in open(self.live_path, encoding="utf-8")][-400:]
            except Exception:
                pass

    def current_run(self):
        if self.job.get("state") in ("done", "cancelled"):
            return None
        for run in self.job["runs"]:
            if run not in self.done_runs:
                return run
        return None


def pull_and_score(w: JobWatch):
    """Tải output của job đã xong rồi tính bảng kết quả bằng analysis/analyze.py (dùng evaluate.py gốc)."""
    dest = os.path.join(K.RESULTS, w.name)
    subprocess.run([K.KAGGLE, "kernels", "output", w.job["ref"], "-p", dest, "-o"], env=w.env, capture_output=True,
                   text=True, encoding="utf-8", errors="replace", timeout=1800)
    rows = []
    try:
        sys.path.insert(0, os.path.join(ROOT, "analysis"))
        import analyze as AN
        df = AN.load_runs(dest)
        if len(df):
            g = df.groupby("run")
            for run, sub in g:
                rows.append({"run": run, "n": int(len(sub)), "acc": round(float(sub.correct.mean()), 4),
                             "f1": round(float(sub.f1.mean()), 4), "tag_rate": round(float(sub.has_query_tag.mean()), 3),
                             "searches": round(float(sub.searches.mean()), 2), "n_trig": round(float(sub.n_trig.mean()), 2),
                             "gen_tokens": int(sub.gen_tokens.mean()), "refine_tokens": int(sub.refine_tokens.mean()),
                             "valid": round(float(sub.valid.mean()), 3)})
    except Exception as e:
        rows.append({"run": "LỖI khi tính kết quả", "error": repr(e)[:200]})
    with open(os.path.join(dest, "scores.json"), "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=1)
    return rows


def write_md(watches, scores, note=""):
    now = datetime.datetime.now()
    L = ["# Tiến độ thực nghiệm trên Kaggle", "",
         "> Tự cập nhật mỗi phút bởi `code/kaggle/progress.py`. "
         "Mở file này bằng **Markdown Preview** (Ctrl+Shift+V trong VS Code) để xem số liệu thay đổi trực tiếp.", "",
         f"**Cập nhật lúc:** {now:%H:%M:%S %d/%m/%Y}{(' · ' + note) if note else ''}", "",
         "## Các job", "",
         "| Job | Tài khoản | Mô hình | Trạng thái | Đã chạy | Giai đoạn | Run xong | Run hiện tại | Kaggle |",
         "|---|---|---|---|---|---|---|---|---|"]
    for w in watches:
        with w.lock:
            cur = w.current_run()
            prog = w.run_progress.get(cur, "") if cur else ""
            try:
                wall = (now - datetime.datetime.fromisoformat(w.job["pushed_at"])).total_seconds() / 60
            except Exception:
                wall = w.elapsed
            if w.status in ("COMPLETE", "ERROR") or w.job.get("state") == "done":
                wall = w.elapsed
            cancelled = w.job.get("state") == "cancelled"
            wall_s = "—" if cancelled else f"{wall:.0f} phút"
            runs_s = "—" if cancelled else f"{len(w.done_runs)}/{len(w.job['runs'])}"
            L.append(f"| {w.name} | {w.user} | {w.job['model'].split('/')[-1]} | {w.status} | {wall_s} | "
                     f"{w.stage} | {runs_s} | {(cur or '—') + ((' ' + prog) if prog else '')} | "
                     f"[mở](https://www.kaggle.com/code/{w.job['ref']}) |")
    L += ["", "## Các run đã xong", "", "| Job | Run | Mã thoát | Thời gian |", "|---|---|---|---|"]
    for w in watches:
        with w.lock:
            for run, (rc, mins) in w.done_runs.items():
                L.append(f"| {w.name} | {run} | {rc} | {mins:.1f} phút |")
    if scores:
        L += ["", "## Kết quả (tính bằng evaluate.py gốc)", "",
              "| Job | Run | Số câu | Độ đúng / EM | F1 | Tỉ lệ có thẻ tìm kiếm | Số lần tìm TB | Lần kích hoạt TB | Token sinh TB | Token tinh lọc TB |",
              "|---|---|---|---|---|---|---|---|---|---|"]
        for job, rows in scores.items():
            for r in rows:
                if "error" in r:
                    L.append(f"| {job} | {r['run']} | {r['error']} |||||||")
                    continue
                L.append(f"| {job} | {r['run']} | {r['n']} | {r['acc']:.3f} | {r['f1']:.3f} | {r['tag_rate']:.0%} | "
                         f"{r['searches']:.2f} | {r['n_trig']:.2f} | {r['gen_tokens']} | {r['refine_tokens']} |")
    L += ["", "## Log gần nhất", ""]
    for w in watches:
        with w.lock:
            tail = [x for x in w.lines if x.strip()][-14:]
            errs = w.errors[-3:]
        L += [f"### {w.name} ({w.user}){(' — ' + w.vllm) if w.vllm else ''}", "", "```text", *(tail or ["(chưa có log)"]), "```", ""]
        if errs:
            L += ["**Cảnh báo:**", *[f"- `{e}`" for e in errs], ""]
    tmp = OUT_MD + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")
    os.replace(tmp, OUT_MD)
    with open(PROG_JSON, "w", encoding="utf-8") as f:
        json.dump({"updated": now.isoformat(timespec="seconds"),
                   "jobs": [{"job": w.name, "user": w.user, "model": w.job["model"], "status": w.status,
                             "elapsed_min": w.elapsed, "stage": w.stage, "runs_total": len(w.job["runs"]),
                             "runs_done": {k: list(v) for k, v in w.done_runs.items()},
                             "current": w.current_run(), "progress": w.run_progress.get(w.current_run() or "", ""),
                             "ref": w.job["ref"]} for w in watches],
                   "scores": scores}, f, ensure_ascii=False, indent=1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--duration", type=int, default=1740)
    a = ap.parse_args()
    jobs = json.load(open(K.JOBS_FILE, encoding="utf-8"))
    watches = [JobWatch(j) for j in jobs]
    scores = {}
    for w in watches:                      # kết quả của job đã xong từ trước
        p = os.path.join(K.RESULTS, w.name, "scores.json")
        if w.job.get("state") == "done":
            if os.path.exists(p):
                scores[w.name] = json.load(open(p, encoding="utf-8"))
            w.status = w.job.get("last_status", "COMPLETE")
            w.load_finished()
        if w.job.get("state") == "cancelled":   # job bị dừng chủ động (ví dụ phát hiện lỗi mã), không theo dõi nữa
            w.status, w.stage = "ĐÃ HỦY", w.job.get("note", "đã hủy")[:60]
    t_end = time.time() + a.duration
    emit(f"bắt đầu theo dõi {len(watches)} job")
    while time.time() < t_end:
        # job mới được đăng ký trong lúc đang theo dõi (kaggle_ops push) -> thêm vào danh sách
        try:
            known = {(w.job["account"], w.name) for w in watches}
            for j in json.load(open(K.JOBS_FILE, encoding="utf-8")):
                if (j["account"], j["job"]) not in known and j.get("state") not in ("done", "cancelled"):
                    watches.append(JobWatch(j))
                    emit(f"theo dõi thêm job {j['job']} ({j['user']})")
        except Exception:
            pass
        active = 0
        for w in watches:
            if w.job.get("state") in ("done", "cancelled"):
                continue
            st = w.poll_status()
            if st == "RUNNING":
                w.start_stream()
            if any(x in st.upper() for x in TERMINAL):
                if w.proc and w.proc.poll() is None:
                    time.sleep(5)
                    w.proc.kill()
                emit(f"{w.name}: kết thúc ({st}), đang tải output và chấm điểm...")
                scores[w.name] = pull_and_score(w)
                w.job["state"] = "done"
                w.job["last_status"] = st
                all_jobs = json.load(open(K.JOBS_FILE, encoding="utf-8"))
                for j in all_jobs:
                    if j["job"] == w.name and j["account"] == w.job["account"]:
                        j["state"], j["last_status"] = "done", st
                json.dump(all_jobs, open(K.JOBS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
                summary = "; ".join(f"{r['run']}: {r.get('acc', '?')}" for r in scores[w.name])
                emit(f"JOB_DONE {w.name}: {summary}")
            else:
                active += 1
        write_md(watches, scores)
        if active == 0:
            emit("ALL_JOBS_DONE")
            break
        time.sleep(a.interval)
    for w in watches:
        if w.proc and w.proc.poll() is None:
            w.proc.kill()
    if all(w.job.get("state") in ("done", "cancelled") for w in watches):
        write_md(watches, scores, note="ĐÃ XONG TOÀN BỘ: không còn job nào chạy trên Kaggle, bộ theo dõi đã tắt")
    else:
        write_md(watches, scores, note="bộ theo dõi tạm dừng, sẽ được bật lại")


if __name__ == "__main__":
    main()
