"""Chương trình demo Search-o1 và HedgeGate (nhóm Tùng – Ngân – Nhung, môn Học máy và Khai phá dữ liệu).

Chạy:  python demo/app.py            (mở trình duyệt tại http://127.0.0.1:8765)
       python demo/app.py --port 9000 --no-browser

Chỉ dùng thư viện chuẩn của Python cùng mã nguồn của nhóm (Code/search_01_develop). Không cần GPU.
API:
  GET  /api/info                trạng thái (có mã nguồn, có khóa liên hệ Wikipedia hay không)
  GET  /api/traces              vết suy luận thật để phát lại (tab 1)
  GET  /api/signal/presets      đoạn văn mẫu cho tab 2
  POST /api/signal              {"text", "tau", "window", "cooldown"} -> phân tích tín hiệu do dự (tab 2)
  GET  /api/timeline            điểm do dự theo đoạn của HedgeGate trên GPQA, chỉ số liệu (tab 3)
  GET  /api/search?q=...        tìm Wikipedia trực tiếp (tab 4)
  GET  /api/run?...             chạy bộ điều phối, trả log theo thời gian thực (Server-Sent Events) (tab 4)
  GET  /api/results             số liệu tổng hợp (tab 5)
"""
import argparse
import json
import mimetypes
import os
import sys
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from demo_core import paths  # noqa: E402

_RUN_LOCK = threading.Lock()       # chỉ một lượt chạy trực tiếp tại một thời điểm


def _load(name):
    with open(os.path.join(paths.DATA, name), encoding="utf-8") as f:
        return json.load(f)


class Handler(BaseHTTPRequestHandler):
    server_version = "SearchO1Demo/1.0"

    def log_message(self, fmt, *args):     # log gọn trên console
        if "/api/" in (args[0] if args else ""):
            sys.stderr.write("[demo] " + (fmt % args) + "\n")

    # ------------------------------------------------------------------ tiện ích
    def _json(self, obj, code=200):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _static(self, rel):
        rel = rel.lstrip("/") or "index.html"
        path = os.path.normpath(os.path.join(paths.STATIC, rel))
        if not path.startswith(paths.STATIC) or not os.path.isfile(path):
            self.send_error(404)
            return
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        with open(path, "rb") as f:
            body = f.read()
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _sse(self, event, data):
        payload = json.dumps(data, ensure_ascii=False)
        self.wfile.write(f"event: {event}\ndata: {payload}\n\n".encode("utf-8"))
        self.wfile.flush()

    # ------------------------------------------------------------------ định tuyến
    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[-1] for k, v in parse_qs(u.query).items()}
        try:
            if u.path == "/api/info":
                return self._json({"code_available": paths.code_available(), "code_dir": paths.CODE,
                                   "wiki_contact": os.path.exists(paths.KEYS_FILE)})
            if u.path == "/api/traces":
                return self._json(_load("traces.json"))
            if u.path == "/api/timeline":
                return self._json(_load("hedge_timeline.json"))
            if u.path == "/api/results":
                return self._json(_load("results.json"))
            if u.path == "/api/signal/presets":
                from demo_core import signal
                return self._json(signal.PRESETS)
            if u.path == "/api/search":
                from demo_core import live
                return self._json(live.search(q.get("q", ""), num=int(q.get("n", 5)), with_context=q.get("ctx") == "1"))
            if u.path == "/api/run":
                return self._run(q)
            return self._static(u.path)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._json({"error": f"{type(e).__name__}: {e}"}, 500)

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length", 0) or 0)
        try:
            body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            if u.path == "/api/signal":
                from demo_core import signal
                return self._json(signal.analyze(body.get("text", ""), tau=float(body.get("tau", 36.3636)),
                                                 window=int(body.get("window", 2)), cooldown=int(body.get("cooldown", 600))))
            self.send_error(404)
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            return self._json({"error": f"{type(e).__name__}: {e}"}, 500)

    def _run(self, q):
        from demo_core import live
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if not _RUN_LOCK.acquire(blocking=False):
            self._sse("fail", "Đang có một lượt chạy khác, hãy đợi lượt đó xong.")
            return
        try:
            kw = {"method": q.get("method", "searcho1"), "n": max(1, min(3, int(q.get("n", 1)))),
                  "backend": q.get("backend", "mock"), "api_base": q.get("api_base", ""),
                  "question": q.get("question", ""), "gold": q.get("gold", "")}
            for kind, val in live.run_pipeline(**kw):
                self._sse({"log": "log", "done": "done", "error": "fail"}[kind], val)
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            try:
                self._sse("fail", f"{type(e).__name__}: {e}")
            except Exception:  # noqa: BLE001
                pass
        finally:
            _RUN_LOCK.release()


def main():
    ap = argparse.ArgumentParser(description="Demo Search-o1 và HedgeGate")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--no-browser", action="store_true")
    a = ap.parse_args()
    for f in ["traces.json", "hedge_timeline.json", "results.json"]:
        if not os.path.exists(os.path.join(paths.DATA, f)):
            sys.exit(f"Thiếu demo/data/{f}. Chạy: python demo/tools/build_data.py")
    srv = ThreadingHTTPServer((a.host, a.port), Handler)
    url = f"http://{a.host}:{a.port}/"
    print(f"Demo Search-o1 / HedgeGate đang chạy tại {url}  (Ctrl+C để dừng)")
    print(f"Mã nguồn của nhóm: {paths.CODE} ({'có' if paths.code_available() else 'KHÔNG THẤY'})")
    if not a.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nĐã dừng demo.")


if __name__ == "__main__":
    main()
