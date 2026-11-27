"""run_agent.py — bộ điều phối bất đồng bộ cho Direct / Standard RAG / Search-o1 / HedgeGate.

Chạy trên Kaggle (2xT4) với một máy chủ vLLM OpenAI-compatible (`/v1/completions`, prompt thô).
So với `run_search_o1.py` gốc (sinh theo lô bằng vLLM offline), bản này xử lý từng câu hỏi như một
tác vụ asyncio để có thể (i) chèn tín hiệu kích hoạt tìm kiếm giữa chừng (HedgeGate), (ii) ghi kết quả
từng câu ngay khi xong (chạy tiếp được nếu phiên Kaggle bị ngắt). Phần giữ nguyên từ repo gốc:
prompt (prompts.py), thẻ đặc biệt, giới hạn số lần tìm kiếm theo bộ dữ liệu, cách cắt "Previous Reasoning
Steps" trước Reason-in-Documents, định dạng tài liệu (JSON của từng trang), cách trích "Final Information",
thông điệp khi vượt giới hạn / tìm lại truy vấn cũ, và hàm đánh giá (evaluate.py).
"""
from __future__ import annotations

import argparse
import asyncio
import bisect
import json
import os
import random
import re
import sys
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from typing import Dict, List, Optional

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hedge as H  # noqa: E402
from bing_search import (extract_relevant_info, extract_snippet_with_context,  # noqa: E402
                         fetch_page_content, is_error_text)
from evaluate import evaluate_predictions, extract_answer, run_evaluation  # noqa: E402


def live_label(dataset, item):
    """Nhãn và chế độ chấm như evaluate.run_evaluation (để in độ đúng tạm tính)."""
    if dataset == "gpqa":
        return item["Correct Choice"], "choose"
    if dataset in ("math500", "aime", "amc"):
        return item["answer"], "gen"
    return item["answer"], "qa"
from prompts import (get_gpqa_search_o1_instruction, get_math_search_o1_instruction,  # noqa: E402
                     get_multiqa_search_o1_instruction, get_naive_rag_instruction,
                     get_singleqa_search_o1_instruction, get_task_instruction_math,
                     get_task_instruction_multi_choice, get_task_instruction_openqa,
                     get_webpage_to_reasonchain_instruction)
from search_backends import SearchClient, configure_from_keys, load_serper_keys  # noqa: E402

BOQ, EOQ = H.BEGIN_SEARCH_QUERY, H.END_SEARCH_QUERY
BOR, EOR = H.BEGIN_SEARCH_RESULT, H.END_SEARCH_RESULT
SINGLE_QA = ["nq", "triviaqa"]
MULTI_QA = ["hotpotqa", "musique", "bamboogle", "2wiki"]
QA_SETS = SINGLE_QA + MULTI_QA


# =========================================================================== arguments
def parse_args(argv=None):
    p = argparse.ArgumentParser(description="Search-o1 / HedgeGate async controller")
    p.add_argument("--method", choices=["direct", "stdrag", "searcho1"], required=True)
    p.add_argument("--dataset", required=True,
                   choices=["gpqa", "math500", "aime", "amc", "nq", "triviaqa", "hotpotqa", "2wiki", "musique", "bamboogle"])
    p.add_argument("--split", default="test")
    p.add_argument("--data_dir", default="./data")
    p.add_argument("--ids_file", default=None, help="JSON list các id cần chạy (tập dev/test)")
    p.add_argument("--subset_num", type=int, default=-1)
    # LLM
    p.add_argument("--backend", choices=["vllm", "llamacpp", "mock"], default="vllm")
    p.add_argument("--api_base", default="http://127.0.0.1:8000/v1")
    p.add_argument("--model", default="m", help="served-model-name của máy chủ vLLM")
    p.add_argument("--tokenizer", required=True, help="HF id/đường dẫn tokenizer (để áp chat template, đếm token)")
    p.add_argument("--model_family", choices=["qwq", "qwen3", "other"], default="qwen3")
    p.add_argument("--enable_thinking", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--max_model_len", type=int, default=32768)
    p.add_argument("--max_tokens", type=int, default=None, help="ngân sách token sinh cho chuỗi chính / câu hỏi")
    p.add_argument("--refiner_max_tokens", type=int, default=8192)
    p.add_argument("--temperature", type=float, default=0.7)
    p.add_argument("--top_p", type=float, default=0.8)
    p.add_argument("--top_k_sampling", type=int, default=20)
    p.add_argument("--repetition_penalty", type=float, default=1.05)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--concurrency", type=int, default=16, help="số câu hỏi xử lý song song")
    p.add_argument("--max_inflight", type=int, default=32, help="số yêu cầu HTTP đồng thời tới vLLM")
    p.add_argument("--collect_logprobs", type=int, default=5, help="top-k logprobs để tính entropy (0 = tắt)")
    # Search
    p.add_argument("--search_engine", choices=["serper", "wikipedia", "ddgs"], default="serper")
    p.add_argument("--keys_file", default=os.path.expanduser("~/.searcho1/keys.json"))
    p.add_argument("--use_jina", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--jina_api_key", default=None)
    p.add_argument("--max_search_limit", type=int, default=5)
    p.add_argument("--max_turn", type=int, default=10)
    p.add_argument("--top_k", type=int, default=10)
    p.add_argument("--max_doc_len", type=int, default=3000)
    p.add_argument("--cache_dir", default="./cache")
    # HedgeGate
    p.add_argument("--trigger", default="none",
                   choices=["none", "hedge", "hvr", "lr", "entropy", "random", "interval", "start", "trigreason"])
    p.add_argument("--tau", type=float, default=8.0)
    p.add_argument("--window", type=int, default=2)
    p.add_argument("--cooldown", type=int, default=600)
    p.add_argument("--max_triggers", type=int, default=3)
    p.add_argument("--random_p", type=float, default=0.02)
    p.add_argument("--interval_k", type=int, default=25)
    p.add_argument("--lr_model", default=None)
    p.add_argument("--gate", choices=["none", "dup"], default="none")
    p.add_argument("--dup_delta", type=float, default=0.8)
    p.add_argument("--chunk_tokens", type=int, default=768)
    p.add_argument("--max_llm_calls", type=int, default=150)
    # Output
    p.add_argument("--out_dir", default=None)
    p.add_argument("--run_name", default=None)
    return p.parse_args(argv)


def apply_dataset_overrides(a):
    """Giữ đúng các giá trị ghi đè theo bộ dữ liệu của run_search_o1.py gốc (L199-205, L388-394)."""
    if a.dataset in QA_SETS:
        a.max_search_limit = 5
        if a.dataset in MULTI_QA:
            a.max_search_limit = 10
            a.max_turn = 15
        a.top_k = 10
        a.max_doc_len = 3000
    if a.max_tokens is None:
        a.max_tokens = 32768 if a.dataset in ["aime", "amc"] else 20480
    a.max_tokens = min(a.max_tokens, a.max_model_len - 1024)


# ================================================================================ data
def load_data(a) -> List[Dict]:
    if a.dataset in ["math500", "gpqa", "aime", "amc"]:
        path = os.path.join(a.data_dir, a.dataset.upper(), f"{a.split}.json")
    else:
        path = os.path.join(a.data_dir, "QA_Datasets", f"{a.dataset}.json")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    for i, it in enumerate(data):
        it.setdefault("id", i)
    if a.ids_file:
        with open(a.ids_file, "r", encoding="utf-8") as f:
            ids = set(str(x) for x in json.load(f))
        data = [it for it in data if str(it["id"]) in ids]
    if a.subset_num != -1:
        data = data[: a.subset_num]
    return data


def task_prompt(a, item) -> str:
    q = item["Question"]
    mname = "qwq" if a.model_family in ("qwq", "qwen3") else None  # mô hình suy luận: không thêm câu CoT
    if a.dataset in QA_SETS:
        return get_task_instruction_openqa(q, model_name=mname)
    if a.dataset in ["math500", "aime", "amc"]:
        return get_task_instruction_math(q, model_name=mname)
    if a.dataset == "gpqa":
        return get_task_instruction_multi_choice(q, model_name=mname)
    raise ValueError(a.dataset)


def search_instruction(a) -> str:
    if a.dataset in SINGLE_QA:
        return get_singleqa_search_o1_instruction(a.max_search_limit)
    if a.dataset in MULTI_QA:
        return get_multiqa_search_o1_instruction(a.max_search_limit)
    if a.dataset in ["math500", "aime", "amc"]:
        return get_math_search_o1_instruction(a.max_search_limit)
    if a.dataset == "gpqa":
        return get_gpqa_search_o1_instruction(a.max_search_limit)
    raise ValueError(a.dataset)


# ================================================================================= LLM
EOS_TEXTS = ("<|im_end|>", "<|endoftext|>")


def strip_eos(text: str) -> str:
    """Phòng hờ: bỏ token kết thúc dạng chữ ở cuối (máy chủ đặt skip_special_tokens=False sẽ trả về chúng)."""
    changed = True
    while changed:
        changed = False
        for e in EOS_TEXTS:
            if text.endswith(e):
                text, changed = text[: -len(e)], True
    return text


def clean_forced_query(text: str) -> str:
    """Truy vấn do mô hình viết sau gợi ý của HedgeGate: rỗng hoặc lẫn thẻ/EOS thì coi như kích hoạt thất bại."""
    q = strip_eos(text).replace(EOQ, "").strip()
    if not q or any(t in q for t in (BOQ, BOR, EOR, "<think>", "</think>") + EOS_TEXTS):
        return ""
    return q


class Completion:
    __slots__ = ("text", "finish", "stop_reason", "n_tokens", "offsets", "lps", "tops", "prompt_tokens")

    def __init__(self, text, finish, stop_reason, n_tokens, offsets=None, lps=None, tops=None, prompt_tokens=0):
        self.text, self.finish, self.stop_reason, self.n_tokens = text, finish, stop_reason, n_tokens
        self.offsets, self.lps, self.tops, self.prompt_tokens = offsets, lps, tops, prompt_tokens


class VLLMClient:
    def __init__(self, a, tokenizer):
        self.a, self.tok = a, tokenizer
        self.sem = asyncio.Semaphore(a.max_inflight)
        self.session = None
        self.usage = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}

    async def start(self):
        import aiohttp
        self.session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=3 * 3600))

    async def close(self):
        if self.session:
            await self.session.close()

    def count(self, text: str) -> int:
        return len(self.tok(text, add_special_tokens=False).input_ids)

    async def complete(self, prompt: str, max_tokens: int, stop: Optional[List[str]] = None, logprobs: int = 0,
                       seed: Optional[int] = None) -> Completion:
        a = self.a
        body = {"model": a.model, "prompt": prompt, "max_tokens": int(max_tokens),
                "temperature": a.temperature, "top_p": a.top_p, "top_k": a.top_k_sampling,
                "repetition_penalty": a.repetition_penalty, "stop": stop or [],
                # skip_special_tokens=True như mặc định SamplingParams của bản gốc: token EOS (<|im_end|>) không được
                # trả về dạng chữ (nếu không nó bị chèn vào khối kết quả tìm kiếm và prompt Reason-in-Documents).
                # <think>/</think> của Qwen3 không phải special token nên vẫn được giữ.
                "include_stop_str_in_output": True, "skip_special_tokens": True}
        if logprobs:
            body["logprobs"] = int(logprobs)
        if seed is not None:
            body["seed"] = int(seed)
        err = None
        for attempt in range(6):
            try:
                async with self.sem:
                    async with self.session.post(f"{a.api_base}/completions", json=body) as r:
                        if r.status >= 500:
                            raise RuntimeError(f"HTTP {r.status}: {(await r.text())[:200]}")
                        data = await r.json()
                if "choices" not in data:
                    raise RuntimeError(str(data)[:300])
                ch = data["choices"][0]
                usage = data.get("usage") or {}
                self.usage["calls"] += 1
                self.usage["prompt_tokens"] += usage.get("prompt_tokens", 0)
                self.usage["completion_tokens"] += usage.get("completion_tokens", 0)
                lp = ch.get("logprobs") or {}
                return Completion(strip_eos(ch.get("text", "")), ch.get("finish_reason"), ch.get("stop_reason"),
                                  usage.get("completion_tokens", 0), lp.get("text_offset"), lp.get("token_logprobs"),
                                  lp.get("top_logprobs"), usage.get("prompt_tokens", 0))
            except Exception as e:  # mạng hoặc máy chủ bận: thử lại có giãn cách
                err = e
                await asyncio.sleep(min(60, 2 ** attempt))
        raise RuntimeError(f"vLLM request failed after retries: {err}")


class LlamaCppClient(VLLMClient):
    """llama.cpp `llama-server` (endpoint gốc /completion) — chạy local trên iGPU qua Vulkan.
    Khác vLLM: chuỗi dừng không nằm trong `content` (trả về ở `stopping_word`), logprobs ở `completion_probabilities`."""

    async def complete(self, prompt, max_tokens, stop=None, logprobs=0, seed=None):
        a = self.a
        body = {"prompt": prompt, "n_predict": int(max_tokens), "temperature": a.temperature, "top_p": a.top_p,
                "top_k": a.top_k_sampling, "min_p": 0.0, "repeat_penalty": a.repetition_penalty,
                "repeat_last_n": 256, "stop": stop or [], "cache_prompt": True}
        if logprobs:
            body["n_probs"] = int(logprobs)
        if seed is not None:
            body["seed"] = int(seed)
        base = a.api_base[:-3] if a.api_base.endswith("/v1") else a.api_base
        err = None
        for attempt in range(6):
            try:
                async with self.sem:
                    async with self.session.post(f"{base}/completion", json=body) as r:
                        if r.status >= 500:
                            raise RuntimeError(f"HTTP {r.status}: {(await r.text())[:200]}")
                        data = await r.json()
                text = data.get("content", "")
                stype = data.get("stop_type", "")
                if stype == "word" and data.get("stopping_word"):
                    text += data["stopping_word"]          # tương đương include_stop_str_in_output=True
                finish = "length" if stype == "limit" else "stop"
                offs, lps, tops, pos = [], [], [], 0
                for tp in data.get("completion_probabilities") or []:
                    tok_s = tp.get("token", tp.get("content", ""))
                    offs.append(pos)
                    pos += len(tok_s)
                    if "logprob" in tp:
                        lps.append(tp["logprob"])
                        tops.append({t.get("token", ""): t.get("logprob") for t in tp.get("top_logprobs", [])})
                    else:  # định dạng cũ: probs
                        import math as _m
                        pr = tp.get("probs", [])
                        lps.append(_m.log(max(1e-12, pr[0]["prob"])) if pr else None)
                        tops.append({p.get("tok_str", ""): _m.log(max(1e-12, p["prob"])) for p in pr})
                n_tok = data.get("tokens_predicted", len(offs))
                self.usage["calls"] += 1
                self.usage["prompt_tokens"] += data.get("tokens_evaluated", 0)
                self.usage["completion_tokens"] += n_tok
                return Completion(text, finish, data.get("stopping_word"), n_tok, offs or None, lps or None,
                                  tops or None, data.get("tokens_evaluated", 0))
            except Exception as e:
                err = e
                await asyncio.sleep(min(60, 2 ** attempt))
        raise RuntimeError(f"llama.cpp request failed after retries: {err}")


class MockLLM:
    """LLM giả lập để kiểm thử logic trên máy không có GPU (không đánh giá chất lượng)."""

    def __init__(self, a, tokenizer):
        self.a, self.tok = a, tokenizer
        self.usage = {"calls": 0, "prompt_tokens": 0, "completion_tokens": 0}

    async def start(self):
        pass

    async def close(self):
        pass

    def count(self, text):
        return len(text) // 4

    async def complete(self, prompt, max_tokens, stop=None, logprobs=0, seed=None):
        self.usage["calls"] += 1
        await asyncio.sleep(0.01)
        if "**Task Instruction:**" in prompt and "Searched Web Pages" in prompt:  # Reason-in-Documents
            m = re.search(r"\*\*Current Search Query:\*\*\s*\n(.*)\n", prompt)
            q = m.group(1).strip() if m else "?"
            text = f"<think>\nReading pages about {q}.\n</think>\n\n**Final Information**\n\nFact about {q}: mock evidence."
            return Completion(text, "stop", None, len(text) // 4)
        gen = prompt.split("<|im_start|>assistant")[-1]       # chỉ phần do "mô hình" sinh
        if gen.rstrip().endswith(BOQ):                        # sau gợi ý của HedgeGate: viết truy vấn
            text = " capital of the mock country" + EOQ
            return Completion(text, "stop", EOQ, 8)
        n_res = gen.count(BOR)
        if stop and EOQ in stop and n_res == 0 and BOQ not in gen:
            if self.a.trigger != "none" and max_tokens <= self.a.chunk_tokens:
                body = ("<think>\nPerhaps the answer is X. Maybe it is likely Y, I think, not sure.\n\n"
                        "Perhaps I recall it might be Z, probably.\n\n")
                offs = list(range(0, len(body), 4))
                return Completion(body, "length", None, len(offs), offs, [-1.2] * len(offs), [None] * len(offs))
            text = "<think>\nI need to check a fact.\n\n" + BOQ + "mock fact query" + EOQ
            return Completion(text, "stop", EOQ, 20)
        text = "\nUsing the information, the answer follows.\n</think>\n\nThe answer is \\boxed{A}."
        return Completion(text, "stop", None, 20)


# =========================================================================== retrieval
class Retriever:
    def __init__(self, a):
        self.a = a
        self.dir = os.path.join(a.cache_dir, a.search_engine)
        os.makedirs(self.dir, exist_ok=True)
        self.sp = os.path.join(self.dir, "search_cache.json")
        self.up = os.path.join(self.dir, "url_cache.json")
        self.search_cache = self._load(self.sp)
        self.url_cache = self._load(self.up)
        configure_from_keys(a.keys_file)   # liên hệ Wikimedia: cần cả khi đọc trang Wikipedia từ kết quả Serper
        keys = load_serper_keys(a.keys_file) if a.search_engine == "serper" else []
        self.client = SearchClient(a.search_engine, keys, num=a.top_k)
        self.pool = ThreadPoolExecutor(max_workers=8)
        self.lock = asyncio.Lock()
        self.n_new_search = self.n_new_fetch = self.n_cache_hit = 0
        self._last_save = time.time()

    @staticmethod
    def _load(path):
        if os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def save(self, force=False):
        if not force and time.time() - self._last_save < 120:
            return
        for path, obj in ((self.sp, self.search_cache), (self.up, self.url_cache)):
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(obj, f, ensure_ascii=False)
            os.replace(tmp, path)
        self._last_save = time.time()

    async def search(self, query: str):
        loop = asyncio.get_running_loop()
        cached = query in self.search_cache
        if cached:
            results = self.search_cache[query]
            self.n_cache_hit += 1
        else:
            try:
                results = await loop.run_in_executor(self.pool, self.client.search, query)
                self.n_new_search += 1
            except Exception as e:
                print(f"[search] lỗi '{query[:60]}': {e}", flush=True)
                results = {}
            if results.get("webPages", {}).get("value"):
                self.search_cache[query] = results  # [port] không lưu kết quả rỗng/lỗi
        info = extract_relevant_info(results)[: self.a.top_k]
        urls = [it["url"] for it in info if it["url"] not in self.url_cache]
        if urls:
            fetched = await loop.run_in_executor(
                self.pool, lambda: fetch_page_content(urls, use_jina=self.a.use_jina, jina_api_key=self.a.jina_api_key))
            self.n_new_fetch += len(urls)
            for u, c in fetched.items():
                if not is_error_text(c):
                    self.url_cache[u] = c
        self.save()
        return info, cached

    def format_documents(self, relevant_info) -> str:
        """Định dạng tài liệu y như run_search_o1.py gốc (L634-650)."""
        out = ""
        for i, doc_info in enumerate(relevant_info):
            doc_info = dict(doc_info)
            raw = self.url_cache.get(doc_info["url"], "")
            doc_info["snippet"] = doc_info["snippet"].replace("<b>", "").replace("</b>", "")
            ok, ctx = extract_snippet_with_context(raw, doc_info["snippet"], context_chars=self.a.max_doc_len)
            doc_info["context"] = ctx if ok else raw[: self.a.max_doc_len * 2]
            out += f"**Web Page {i + 1}:**\n" + json.dumps(doc_info, ensure_ascii=False, indent=2) + "\n"
        return out


def truncate_prev_reasoning(output: str) -> str:
    """Sao chép nguyên văn logic cắt chuỗi suy luận của run_search_o1.py gốc (L565-583)."""
    steps = output.replace("\n\n", "\n").split("\n")
    s = "".join(f"Step {i + 1}: {st}\n\n" for i, st in enumerate(steps))
    prev = s.split("\n\n")
    if len(prev) <= 5:
        s = "\n\n".join(prev)
    else:
        s = ""
        for i, st in enumerate(prev):
            if i == 0 or i >= len(prev) - 4 or BOQ in st or BOR in st:
                s += st + "\n\n"
            elif s[-len("\n\n...\n\n"):] != "\n\n...\n\n":
                s += "...\n\n"
    return s.strip("\n")


# ============================================================================= solver
class Agent:
    def __init__(self, a, llm, tok, retriever: Optional[Retriever]):
        self.a, self.llm, self.tok, self.ret = a, llm, tok, retriever
        cfg = H.TriggerConfig(kind=a.trigger, tau=a.tau, window=a.window, cooldown=a.cooldown,
                              max_triggers=a.max_triggers, random_p=a.random_p, interval_k=a.interval_k,
                              seed=a.seed, lr_model_path=a.lr_model)
        self.policy = H.TriggerPolicy(cfg)

    def chat(self, user_text: str) -> str:
        kw = {"enable_thinking": self.a.enable_thinking} if self.a.model_family == "qwen3" else {}
        return self.tok.apply_chat_template([{"role": "user", "content": user_text}], tokenize=False,
                                            add_generation_prompt=True, **kw)

    async def refine(self, prev_reasoning: str, query: str, docs: str, rec: Dict) -> str:
        user = get_webpage_to_reasonchain_instruction(prev_reasoning, query, docs)
        prompt = self.chat(user)
        budget = self.a.max_model_len - self.a.refiner_max_tokens - 64
        n = self.llm.count(prompt)
        if n > budget:  # [port] bản gốc âm thầm bỏ qua prompt quá dài; ở đây cắt bớt tài liệu và ghi log
            keep = max(2000, int(len(docs) * budget / n) - 2000)
            while True:   # đếm lại sau mỗi lần cắt, vì phần suy luận trước cũng chiếm chỗ
                prompt = self.chat(get_webpage_to_reasonchain_instruction(prev_reasoning, query, docs[:keep]))
                n = self.llm.count(prompt)
                if n <= budget or keep <= 2000:
                    break
                keep = max(2000, int(keep * 0.8))
            rec["refine_truncated"] += 1
        max_new = min(self.a.refiner_max_tokens, self.a.max_model_len - n - 64)
        if max_new < 256:   # vẫn không vừa ngữ cảnh: bỏ lần tinh lọc này thay vì để máy chủ báo lỗi
            rec["refine_skipped"] = rec.get("refine_skipped", 0) + 1
            return "No helpful information found."
        r = await self.llm.complete(prompt, max_new, stop=None, seed=self.a.seed)
        rec["refine_calls"] += 1
        rec["refine_prompt_tokens"] += r.prompt_tokens
        rec["refine_tokens"] += r.n_tokens
        text = strip_eos(r.text)
        final = text.split("</think>")[-1] if "</think>" in text else text
        return extract_answer(final, mode="infogen")

    # ------------------------------------------------------------------ main entry
    async def solve(self, item: Dict, idx: int) -> Dict:
        a = self.a
        t0 = time.time()
        qid = str(item["id"])
        rec = {"id": qid, "idx": idx, "dataset": a.dataset, "method": a.method, "trigger": a.trigger,
               "gate": a.gate, "gen_tokens": 0, "llm_calls": 0, "search_count": 0, "n_trig": 0, "n_trig_fail": 0,
               "n_skip": 0, "waste_tokens": 0, "refine_calls": 0, "refine_tokens": 0, "refine_prompt_tokens": 0,
               "refine_truncated": 0, "searches": [], "paragraphs": [], "finish": None}
        if a.method == "direct":
            base = self.chat(task_prompt(a, item))
        elif a.method == "stdrag":
            info, _ = await self.ret.search(item["Question"])
            docs = ""
            for i, d in enumerate(info):  # định dạng của run_naive_rag.py gốc
                raw = self.ret.url_cache.get(d["url"], "")
                ok, ctx = extract_snippet_with_context(raw, d.get("snippet", ""), context_chars=a.max_doc_len)
                ctx = ctx if ok else raw[: 2 * a.max_doc_len]
                sn = re.sub("<[^<]+?>", "", d.get("snippet", ""))
                docs += (f"**Document {i + 1}:**\n**Title:** {d.get('title', '')}\n**URL:** {d['url']}\n"
                         f"**Snippet:** {sn}\n**Content:** {ctx}\n\n")
            base = self.chat(get_naive_rag_instruction(item["Question"], docs) + task_prompt(a, item))
            rec["search_count"] = 1
        else:
            base = self.chat(search_instruction(a) + task_prompt(a, item))
        rec["prompt"] = base
        out = await self._loop(base, rec, qid)
        rec["output"] = out
        rec["fig1"] = H.count_fig1_words(out)
        rec["time_sec"] = round(time.time() - t0, 2)
        return rec

    async def _loop(self, base: str, rec: Dict, qid: str, out_init: str = "", force_first: bool = False,
                    gen_init: int = 0, executed_init: Optional[List[str]] = None) -> str:
        """Vòng lặp suy luận. Với --trigger none, một lần gọi = một lượt như run_search_o1.py gốc.

        gen_init: số token đã sinh trong phần tiền tố out_init (E3), để ngân sách và vị trí tính tiếp từ đó.
        executed_init: (E3) các truy vấn đã THỰC SỰ được tìm trong tiền tố out_init (trạng thái 'ok' của lượt nguồn);
            search_count và danh sách chặn trùng bắt đầu từ đó. None = như cũ: mọi cặp thẻ truy vấn trong out_init
            đều coi là đã tìm (kể cả truy vấn bị chặn vì trùng hoặc vì vượt giới hạn).
        """
        a = self.a
        use_search = a.method == "searcho1"
        trig_mode = use_search and a.trigger != "none"
        lp_k = a.collect_logprobs
        rng = self.policy.rng_for(qid)
        out = out_init
        prefix_queries = [q.strip() for q in re.findall(re.escape(BOQ) + r"(.*?)" + re.escape(EOQ), out_init, re.S)]
        executed: List[str] = list(prefix_queries if executed_init is None else executed_init)  # bản sao: bị nối thêm
        rec["search_count"] += len(executed)
        rec["gen_tokens"] += gen_init
        window: deque = deque(maxlen=max(1, a.window))
        pending_text, pending_stats = "", H.TokStats()   # đoạn đang viết dở (có thể kéo qua nhiều lần gọi)
        para_idx, last_empty = 0, False
        kept_tok = gen_init          # số token sinh ra còn nằm trong chuỗi (không tính phần bị cắt bỏ)
        last_search_tok = None       # kept_tok tại lần tìm kiếm gần nhất; None = chưa tìm lần nào
        ins_end = len(out)           # cuối khối do bộ điều phối chèn gần nhất: truy vấn chỉ được trích sau điểm này
        # số lượt kết thúc bằng truy vấn + số lần kích hoạt (thay cho MAX_TURN gốc); mọi truy vấn của tiền tố, kể cả
        # truy vấn bị chặn vì trùng / vượt giới hạn, đều đã tính một lượt ở lượt nguồn
        events = len(prefix_queries)

        def tss(pos_tok: int) -> int:
            return 10 ** 6 if last_search_tok is None else min(10 ** 6, pos_tok - last_search_tok)

        def is_answered(text: str) -> bool:
            return ("</think>" in text) or ("\\boxed{" in text)

        def log_paragraph(text: str, stats: H.TokStats, pos_tok: int, abs_end: int, answered: bool) -> H.Paragraph:
            """Ghi đặc trưng của một ranh giới đoạn. pos_tok = vị trí (token) của ranh giới, đúng thời điểm
            chính sách kích hoạt ra quyết định, nên đặc trưng ghi lại (dùng cho E2/cổng LR) trùng với đặc trưng
            được dùng trực tuyến."""
            nonlocal para_idx
            par = H.Paragraph(text=text, stats=stats, idx=para_idx, tokens_before=pos_tok,
                              searches_before=rec["search_count"], tok_since_search=tss(pos_tok),
                              last_result_empty=last_empty)
            window.append(par)
            feats = H.paragraph_features(list(window), par, a.max_tokens)
            row = {"i": para_idx, **{k: (round(v, 4) if isinstance(v, float) else v) for k, v in feats.items()},
                   "followed_by_query": False, "fired": False, "score": None, "abs_end": abs_end,
                   "answered": answered}
            rec["paragraphs"].append(row)
            para_idx += 1
            return par

        async def forced_query(prefix: str, seed: int):
            """Sau gợi ý + thẻ mở: để mô hình viết truy vấn (tối đa 64 token, không vượt ngữ cảnh)."""
            mt = min(64, a.max_model_len - self.llm.count(base + prefix) - 16)
            if mt < 8:
                return "", 0
            q = await self.llm.complete(base + prefix, mt, stop=[EOQ, "\n"], seed=seed)
            rec["llm_calls"] += 1
            rec["gen_tokens"] += q.n_tokens
            return clean_forced_query(q.text), q.n_tokens

        def last_search_empty() -> bool:
            s = rec["searches"][-1] if rec["searches"] else {}
            return bool(s.get("status") == "ok" and s.get("info_empty"))

        if force_first:  # E3: ép một lần tìm kiếm ngay tại ranh giới đoạn (gợi ý + thẻ mở)
            forced = out.rstrip("\n") + H.HINT + BOQ
            query, nq = await forced_query(forced, a.seed + 104729)
            if query:
                rec["n_trig"] += 1
                events += 1
                kept_tok += nq
                out = await self._handle_query(base, forced + query + EOQ, query, "forced", executed, rec)
                ins_end, last_search_tok, last_empty = len(out), kept_tok, last_search_empty()
            else:
                rec["n_trig_fail"] += 1
                rec["waste_tokens"] += nq

        while True:
            if rec["gen_tokens"] >= a.max_tokens:
                rec["finish"] = "budget"
                break
            if rec["llm_calls"] >= a.max_llm_calls:
                rec["finish"] = "max_calls"
                break
            prompt = base + out
            room = a.max_model_len - self.llm.count(prompt) - 16
            remaining = a.max_tokens - rec["gen_tokens"]
            max_new = min(remaining, room)
            if trig_mode:
                max_new = min(max_new, a.chunk_tokens)
            if max_new <= 0:
                rec["finish"] = "context"
                break
            r = await self.llm.complete(prompt, max_new, stop=[EOQ] if use_search else None,
                                        logprobs=lp_k, seed=a.seed + rec["llm_calls"])
            rec["llm_calls"] += 1
            rec["gen_tokens"] += r.n_tokens
            text, n_tok, fin, offs = r.text, r.n_tokens, r.finish, r.offsets
            kept0 = kept_tok

            def tok_upto(ch: int) -> int:
                """Số token của lần gọi này bắt đầu trước ký tự thứ ch của văn bản vừa sinh."""
                if offs:
                    return bisect.bisect_left(offs, ch)
                return int(round(n_tok * ch / max(1, len(text))))

            # Chế độ kích hoạt sinh theo khối: thẻ đóng truy vấn có thể bị cắt ngang ranh giới hai khối, khi đó
            # vLLM không dừng được. Cắt văn bản ngay sau thẻ đóng, như thể máy chủ đã dừng ở đó.
            if trig_mode and fin == "length":
                prev_part = out[ins_end:]
                p = (prev_part + text).find(EOQ, max(0, len(prev_part) - len(EOQ) + 1))
                if p >= 0:
                    end_in_text = p + len(EOQ) - len(prev_part)
                    n_keep = tok_upto(end_in_text)
                    rec["waste_tokens"] += max(0, n_tok - n_keep)
                    text, n_tok, fin = text[:end_in_text], n_keep, "stop"

            # ---- chia đoạn để ghi đặc trưng (và để HedgeGate quyết định) ----
            segs = H.segment_chunk(text, offs, r.lps, r.tops)
            cut_at, fired_row = None, None
            # mô hình đang tự viết truy vấn (thẻ mở chưa đóng) -> không kích hoạt chồng lên
            model_querying = BOQ in (out[ins_end:] + text).split(EOQ)[-1]
            inc_start, carry_text, carry_stats = len(text), "", H.TokStats()
            for seg_text, st, end_char, complete in segs:
                if not complete:   # đoạn dở cuối khối: nối sang lần gọi sau
                    inc_start = end_char - len(seg_text)
                    carry_text, carry_stats = pending_text, pending_stats
                    pending_text += seg_text
                    pending_stats = pending_stats.merge(st)
                    continue
                full_text, full_st = pending_text + seg_text, pending_stats.merge(st)
                pending_text, pending_stats = "", H.TokStats()
                if not full_text.strip():
                    continue
                pos = kept0 + tok_upto(end_char)
                answered = is_answered(out) or is_answered(text[:end_char])
                par = log_paragraph(full_text, full_st, pos, len(out) + end_char, answered)
                if trig_mode and fin == "length" and cut_at is None and not model_querying:
                    feats = rec["paragraphs"][-1]
                    score = self.policy.score(feats, par.idx, rng)
                    feats["score"] = round(score, 4)
                    state = {"search_count": rec["search_count"], "max_search": a.max_search_limit,
                             "n_trig": rec["n_trig"], "tok_since_search": tss(pos), "answered": answered}
                    if events < a.max_turn and self.policy.fires(score, state):
                        cut_at, fired_row = end_char, feats
                        break  # các đoạn sau điểm cắt bị bỏ, không ghi đặc trưng
            if cut_at is not None:
                n_keep = tok_upto(cut_at)
                rec["waste_tokens"] += max(0, n_tok - n_keep)
                kept_tok = kept0 + n_keep
                fired_row["fired"] = True
                rec["n_trig"] += 1
                events += 1
                pending_text, pending_stats = "", H.TokStats()
                out_before = out + text[:cut_at]
                forced = out_before.rstrip("\n") + H.HINT + BOQ
                query, nq = await forced_query(forced, a.seed + 7919 + rec["n_trig"])
                if not query:
                    rec["n_trig_fail"] += 1
                    rec["waste_tokens"] += nq
                    out = out_before  # gợi ý thất bại: quay lại, tiếp tục suy luận bình thường
                    continue
                kept_tok += nq
                out = await self._handle_query(base, forced + query + EOQ, query, "trigger", executed, rec)
                ins_end, last_search_tok, last_empty = len(out), kept_tok, last_search_empty()
                window.clear()
                continue

            chunk_start = len(out)
            out += text
            kept_tok = kept0 + n_tok
            if use_search and fin == "stop" and out.rstrip().endswith(EOQ):
                # như extract_between() của bản gốc: truy vấn cuối cùng trong văn bản của lượt hiện tại
                found = re.findall(re.escape(BOQ) + r"(.*?)" + re.escape(EOQ), out[ins_end:], flags=re.S)
                query = found[-1].strip() if found else ""
                # nhãn tự giám sát: phần đoạn dở ngay trước thẻ mở (thống kê token chỉ tính tới thẻ mở)
                boq_abs = out.rfind(BOQ, ins_end)
                before, st_before, pos_b = "", H.TokStats(), kept_tok
                if boq_abs >= 0:
                    rel = boq_abs - chunk_start
                    if rel >= inc_start:            # thẻ mở nằm trong đoạn dở của lần gọi này
                        before = carry_text + text[inc_start:rel]
                        st_before = carry_stats.merge(H.stats_between(offs, r.lps, r.tops, inc_start, rel))
                        pos_b = kept0 + tok_upto(rel)
                    elif rel < 0 and BOQ in carry_text:   # thẻ mở ở khối trước (chế độ kích hoạt)
                        before, st_before, pos_b = carry_text.split(BOQ)[0], carry_stats, kept0
                if len(before.split()) >= 5:
                    log_paragraph(before, st_before, pos_b, boq_abs, is_answered(out[:max(0, boq_abs)]))
                if rec["paragraphs"]:
                    rec["paragraphs"][-1]["followed_by_query"] = True
                pending_text, pending_stats = "", H.TokStats()
                if not query:
                    rec["finish"] = "empty_query"
                    break
                events += 1
                if events > a.max_turn:   # chỉ xảy ra khi các lần kích hoạt đã dùng hết lượt
                    rec["finish"] = "max_turn"
                    break
                out = await self._handle_query(base, out, query, "model", executed, rec)
                ins_end, last_search_tok, last_empty = len(out), kept_tok, last_search_empty()
                window.clear()
                if events >= a.max_turn:
                    # như bản gốc: truy vấn của lượt cuối vẫn được tìm, nhưng không sinh thêm lượt nào
                    rec["finish"] = "max_turn"
                    break
                continue
            if fin == "length" and trig_mode and rec["gen_tokens"] < a.max_tokens and max_new < room:
                continue  # chỉ là ranh giới khối, sinh tiếp
            if fin == "stop":
                rec["finish"] = "eos"
            elif fin == "length":
                rec["finish"] = "context" if (max_new == room and room < remaining) else "budget"
            else:
                rec["finish"] = str(fin)
            break
        if pending_text.strip():
            log_paragraph(pending_text, pending_stats, kept_tok, len(out), is_answered(out))
        return out

    async def _handle_query(self, base, out, query, source, executed, rec) -> str:
        a = self.a
        if rec["search_count"] >= a.max_search_limit:
            msg = f"\n{BOR}\nThe maximum search limit is exceeded. You are not allowed to search.\n{EOR}\n"
            rec["searches"].append({"q": query, "source": source, "status": "limit"})
            return out + msg
        dup = query in executed
        sim = 1.0 if dup else 0.0
        if not dup and a.gate == "dup" and executed:
            dup, sim = H.is_near_duplicate(query, executed, a.dup_delta)
            if dup:
                rec["n_skip"] += 1
        if dup:
            msg = f"\n{BOR}\nYou have searched this query. Please refer to previous results.\n{EOR}\n"
            rec["searches"].append({"q": query, "source": source, "status": "duplicate", "sim": round(sim, 3)})
            return out + msg
        info, cached = await self.ret.search(query)
        docs = self.ret.format_documents(info)
        prev = truncate_prev_reasoning(out)
        analysis = await self.refine(prev, query, docs, rec)
        rec["search_count"] += 1
        executed.append(query)
        rec["searches"].append({"q": query, "source": source, "status": "ok", "n_docs": len(info), "cached": cached,
                                "info_chars": len(analysis),
                                "info_empty": analysis.strip().startswith("No helpful information")})
        return out + f"\n\n{BOR}{analysis}{EOR}\n\n"


# =============================================================================== main
async def amain(a):
    from transformers import AutoTokenizer
    tok = AutoTokenizer.from_pretrained(a.tokenizer, trust_remote_code=True)
    llm = {"vllm": VLLMClient, "llamacpp": LlamaCppClient, "mock": MockLLM}[a.backend](a, tok)
    await llm.start()
    ret = Retriever(a) if a.method in ("stdrag", "searcho1") else None
    agent = Agent(a, llm, tok, ret)
    data = load_data(a)
    os.makedirs(a.out_dir, exist_ok=True)
    rec_path = os.path.join(a.out_dir, "records.jsonl")
    done = {}
    if os.path.exists(rec_path):
        with open(rec_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    done[str(r["id"])] = r
                except Exception:
                    pass
    todo = [(i, it) for i, it in enumerate(data) if str(it["id"]) not in done]
    print(f"[run] {a.run_name}: {len(data)} câu, đã xong {len(done)}, còn {len(todo)}", flush=True)
    sem = asyncio.Semaphore(a.concurrency)
    fout = open(rec_path, "a", encoding="utf-8")
    t_start = time.time()
    n_done = 0
    live = {"correct": 0.0, "searches": 0}

    async def worker(i, it):
        nonlocal n_done
        async with sem:
            try:
                r = await agent.solve(it, i)
            except Exception as e:
                print(f"[run] lỗi ở câu {it['id']}: {e!r}", flush=True)
                return
            fout.write(json.dumps(r, ensure_ascii=False) + "\n")
            fout.flush()
            done[str(it["id"])] = r
            n_done += 1
            # tiến độ từng câu (bộ theo dõi đọc dòng này từ log trực tiếp của Kaggle)
            try:
                lab, mode = live_label(a.dataset, it)
                m, _ = evaluate_predictions(r["output"], lab, mode=mode)
                live["correct"] += float(m["em"] if mode != "gen" else m["math_equal"])
            except Exception:
                pass
            live["searches"] += r["search_count"]
            el = time.time() - t_start
            print(f"[run] {n_done}/{len(todo)} xong | đúng {live['correct'] / n_done:.3f} | "
                  f"tìm {live['searches'] / n_done:.2f} | {el / 60:.1f} phút", flush=True)

    await asyncio.gather(*(worker(i, it) for i, it in todo))
    fout.close()
    await llm.close()
    if ret:
        ret.save(force=True)
    total_time = time.time() - t_start

    # ---- đánh giá bằng evaluate.py gốc ----
    items, inputs, outputs = [], [], []
    for it in data:
        r = done.get(str(it["id"]))
        if r is None:
            continue
        items.append(dict(it))
        inputs.append(r["prompt"])
        outputs.append(r["output"])
    if items:
        run_evaluation(items, inputs, outputs, a.dataset, a.out_dir, total_time, a.split)
    summary = {"run_name": a.run_name, "n": len(items), "args": vars(a), "llm_usage": llm.usage,
               "search": ({"new_queries": ret.n_new_search, "cache_hits": ret.n_cache_hit, "new_fetches": ret.n_new_fetch}
                          if ret else None),
               "wall_time_sec": round(total_time, 1)}
    with open(os.path.join(a.out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(f"[run] xong {a.run_name} trong {total_time / 60:.1f} phút", flush=True)


def main(argv=None):
    a = parse_args(argv)
    apply_dataset_overrides(a)
    if a.run_name is None:
        tag = a.method if a.method != "searcho1" else ("searcho1" if a.trigger == "none" else f"hedgegate-{a.trigger}")
        if a.gate != "none":
            tag += f"-gate{a.gate}"
        a.run_name = f"{a.dataset}.{a.split}.{tag}"
    if a.out_dir is None:
        a.out_dir = os.path.join("outputs", a.run_name)
    random.seed(a.seed)
    asyncio.run(amain(a))


if __name__ == "__main__":
    main()
