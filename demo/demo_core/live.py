"""Các chức năng chạy trực tiếp của demo.

1. search(query): gọi thật MediaWiki API qua lớp chuyển đổi của nhóm (kết quả có đúng định dạng phản hồi của Bing).
2. run_pipeline(...): chạy bộ điều phối của nhóm (scripts/run_agent.py) như một tiến trình con và trả từng dòng log.
   - backend "mock": mô hình giả lập (không cần GPU). Tìm kiếm Wikipedia, tải trang, tinh lọc, chèn kết quả, chấm điểm
     đều chạy thật; chỉ phần văn bản của mô hình là kịch bản cố định.
   - backend "vllm": gọi một máy chủ vLLM tương thích OpenAI (ví dụ chạy trên Kaggle) để có mô hình thật.
"""
import datetime
import json
import os
import subprocess
import sys

from . import paths
from . import trace_parse as TP

_configured = False


def _configure():
    global _configured
    if not _configured:
        import search_backends as SB
        SB.configure_from_keys(paths.KEYS_FILE)   # chỉ nạp thông tin liên hệ cho User-Agent, không in ra
        _configured = True


def search(query, num=5, with_context=False):
    _configure()
    import search_backends as SB
    res = SB.wikipedia_search(query, num=num)
    values = res.get("webPages", {}).get("value", [])
    out = {"query": query, "engine": "wikipedia", "bing_shape": res, "results": values}
    if with_context and values:
        import bing_search as BS
        top = values[0]
        try:
            text = SB.wikipedia_page_text(top["url"], max_chars=60000)
            ok, ctx = BS.extract_snippet_with_context(text, top.get("snippet", ""), 3000)
            out["context"] = {"url": top["url"], "found_snippet": bool(ok), "text": ctx[:6000]}
        except Exception as e:  # noqa: BLE001
            out["context"] = {"url": top["url"], "error": str(e)}
    return out


def _custom_data_dir(run_dir, question, gold):
    """Tạo thư mục dữ liệu tạm chứa đúng một câu hỏi do người dùng nhập (định dạng như bộ Bamboogle)."""
    d = os.path.join(run_dir, "data", "QA_Datasets")
    os.makedirs(d, exist_ok=True)
    item = {"id": 0, "Question": question.strip(), "answer": [gold.strip()] if gold.strip() else ["(không có đáp án)"]}
    with open(os.path.join(d, "bamboogle.json"), "w", encoding="utf-8") as f:
        json.dump([item], f, ensure_ascii=False)
    return os.path.join(run_dir, "data")


def build_cmd(method="searcho1", n=1, backend="mock", api_base="", question="", gold="", tau=None, dataset="bamboogle"):
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    run_dir = os.path.join(paths.RUNS, f"{stamp}-{method}-{backend}")
    os.makedirs(run_dir, exist_ok=True)
    data_dir = os.path.join(paths.CODE, "data")
    if question.strip():
        data_dir, dataset, n = _custom_data_dir(run_dir, question, gold), "bamboogle", 1
    tokenizer = "Qwen/Qwen3-8B" if backend == "mock" else "Qwen/Qwen3-14B"
    cmd = [sys.executable, "-u", os.path.join(paths.SCRIPTS, "run_agent.py"), "--method", "searcho1",
           "--dataset", dataset, "--data_dir", data_dir, "--subset_num", str(int(n)), "--backend", backend,
           "--tokenizer", tokenizer, "--model_family", "qwen3", "--search_engine", "wikipedia",
           "--keys_file", paths.KEYS_FILE, "--cache_dir", os.path.join(paths.RUNS, "cache"),
           "--out_dir", os.path.join(run_dir, "out"), "--run_name", f"demo.{method}", "--concurrency", "1",
           "--max_inflight", "2", "--seed", "0"]
    if backend == "vllm":
        cmd += ["--api_base", api_base.rstrip("/") or "http://127.0.0.1:8000/v1", "--model", "m",
                "--max_tokens", "8192"]
    if method == "hedgegate":
        # Mô hình giả lập viết sẵn các đoạn đầy từ do dự; hạ ngưỡng và bỏ thời gian chờ để thấy cơ chế kích hoạt.
        t = tau if tau is not None else (5 if backend == "mock" else 36.3636)
        cmd += ["--trigger", "hedge", "--tau", str(t), "--gate", "dup"]
        if backend == "mock":
            cmd += ["--cooldown", "0"]
    return cmd, run_dir


def run_pipeline(**kw):
    """Generator: trả về ("log", dòng) trong lúc chạy, cuối cùng ("done", kết quả) hoặc ("error", thông báo)."""
    if not paths.code_available():
        yield "error", f"Không thấy mã nguồn ở {paths.CODE}. Đặt biến SEARCHO1_CODE trỏ tới thư mục search_01_develop."
        return
    cmd, run_dir = build_cmd(**kw)
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "TOKENIZERS_PARALLELISM": "false",
           "HF_HUB_OFFLINE": os.environ.get("HF_HUB_OFFLINE", "1"), "TRANSFORMERS_VERBOSITY": "error"}
    shown = " ".join(c if " " not in c else f'"{c}"' for c in cmd[2:])
    yield "log", "$ python " + shown.replace(paths.CODE + os.sep, "").replace(paths.DEMO + os.sep, "")
    proc = subprocess.Popen(cmd, cwd=paths.CODE, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, encoding="utf-8", errors="replace")
    for line in proc.stdout:
        line = line.rstrip()
        if line and "PyTorch was not found" not in line:
            yield "log", line
    proc.wait()
    rec_path = os.path.join(run_dir, "out", "records.jsonl")
    if proc.returncode != 0 or not os.path.exists(rec_path):
        yield "error", f"Tiến trình kết thúc với mã {proc.returncode}; xem log ở trên."
        return
    traces = []
    with open(rec_path, encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            q = rec["prompt"].split("Question:")[-1].split("<|im_end|>")[0].strip() if "Question:" in rec["prompt"] else ""
            traces.append({"key": f"live-{rec['id']}", "id": str(rec["id"]), "question": q,
                           "pred": TP.boxed(rec["output"]), "segments": TP.segments(rec["output"], rec.get("searches")),
                           "stats": {"gen_tokens": rec.get("gen_tokens"), "searches": rec.get("search_count"),
                                     "llm_calls": rec.get("llm_calls"), "n_trig": rec.get("n_trig"),
                                     "time_sec": round(rec.get("time_sec", 0), 1)}})
    summary = {}
    sp = os.path.join(run_dir, "out", "summary.json")
    if os.path.exists(sp):
        summary = json.load(open(sp, encoding="utf-8"))
    yield "done", {"run_dir": os.path.relpath(run_dir, paths.DEMO), "traces": traces,
                   "accuracy": summary.get("metrics", summary.get("overall", None))}
