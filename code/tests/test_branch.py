"""Kiểm thử cho E3 (scripts/run_branch.py) và phần tiền tố của Agent._loop (không cần GPU, không gọi mạng).

  python tests/test_branch.py

Vết nguồn được sinh bằng chính Agent.solve (trigger none) với một LLM giả trả lời theo kịch bản, nên vị trí đoạn,
nhãn, trạng thái tìm kiếm ('ok' / 'duplicate' / 'limit') và prompt giống hệt vết thật của E1.
"""
import asyncio
import contextlib
import io
import json
import os
import random
import re
import statistics
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import hedge as H  # noqa: E402
import run_agent as RA  # noqa: E402
import run_branch as RB  # noqa: E402
from evaluate import evaluate_predictions  # noqa: E402

BOQ, EOQ, BOR, EOR = RA.BOQ, RA.EOQ, RA.BOR, RA.EOR
# Biểu thức của kaggle/progress.py (bộ theo dõi đọc log trực tiếp của Kaggle)
HEADER_RE = re.compile(r"\[run\] (\S+): (\d+) câu, đã xong (\d+), còn (\d+)")
PROGRESS_RE = re.compile(r"\[run\] (\d+)/(\d+) xong(.*)")
REFINE = "<think>\nreading\n</think>\n\n**Final Information**\n\nThe fact is 42."
NOKEYS = os.path.join(tempfile.gettempdir(), "khong_co_keys_e3_test.json")   # không tồn tại: không đọc khóa thật
FAILS = []


def read_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


# ============================================================================ đồ giả
class Tok:
    """Tokenizer giả: mẫu hội thoại kiểu Qwen3."""

    def apply_chat_template(self, msgs, tokenize=False, add_generation_prompt=True, **kw):
        return "<|im_start|>user\n" + msgs[0]["content"] + "<|im_end|>\n<|im_start|>assistant\n"


def completion(text, finish="stop"):
    toks = re.findall(r"\S+\s*|\s+", text) or [""]
    offs, pos = [], 0
    for t in toks:
        offs.append(pos)
        pos += len(t)
    return RA.Completion(text, finish, None, len(toks), offs, [-0.1] * len(toks), [{"a": -0.1}] * len(toks), 100)


class ScriptedLLM:
    """Chuỗi chính: mỗi lời gọi lấy văn bản kế tiếp của kịch bản; Reason-in-Documents trả lời cố định."""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []
        self.usage = {"calls": 0}

    async def start(self):
        pass

    async def close(self):
        pass

    def count(self, text):
        return len(text.split())

    async def complete(self, prompt, max_tokens, stop=None, logprobs=0, seed=None):
        self.calls.append({"prompt": prompt, "max_tokens": max_tokens, "stop": stop, "seed": seed, "logprobs": logprobs})
        if "Searched Web Pages" in prompt:
            return completion(REFINE)
        return completion(self.script.pop(0))

    def main_calls(self):
        return [c for c in self.calls if "Searched Web Pages" not in c["prompt"]]


class BranchLLM(ScriptedLLM):
    """Cho các nhánh chạy đồng thời: trả lời theo prompt. Nhánh force tại ranh giới high trả lời đúng (B),
    mọi nhánh khác trả lời sai (C) -> Δ thô = 1."""

    def __init__(self, high_prefixes):
        super().__init__([])
        self.high = set(high_prefixes)

    async def complete(self, prompt, max_tokens, stop=None, logprobs=0, seed=None):
        self.calls.append({"prompt": prompt, "max_tokens": max_tokens, "stop": stop, "seed": seed, "logprobs": logprobs})
        await asyncio.sleep(0)
        if "Searched Web Pages" in prompt:
            return completion(REFINE)
        if prompt.endswith(BOQ):
            if "Question 2:" in prompt and prompt[:-len(H.HINT + BOQ)] not in self.high:
                return completion("</think>")       # câu 2, ranh giới low: mô hình không viết được truy vấn
            return completion("forced lookup query" + EOQ)
        ans = "B" if H.HINT in prompt and prompt.split(H.HINT)[0] in self.high else "C"
        return completion("\n\nFinal step of reasoning here.\n</think>\n\nThe answer is \\boxed{" + ans + "}.")


class FakeRetriever:
    def __init__(self):
        self.url_cache = {}
        self.queries = []
        self.n_new_search = self.n_cache_hit = self.n_new_fetch = 0

    async def search(self, q):
        self.queries.append(q)
        return [{"title": "T", "url": "https://en.wikipedia.org/wiki/T", "snippet": "s"}], False

    def format_documents(self, info):
        return "**Web Page 1:**\n{\"title\": \"T\"}\n"

    def save(self, force=False):
        pass


def make_args(extra=()):
    argv = ["--method", "searcho1", "--dataset", "gpqa", "--split", "diamond", "--tokenizer", "x",
            "--model_family", "qwen3", "--backend", "mock", "--max_model_len", "100000", "--max_tokens", "20480",
            "--max_search_limit", "2", "--keys_file", NOKEYS, "--search_engine", "ddgs"] + list(extra)
    a = RA.parse_args(argv)
    RA.apply_dataset_overrides(a)
    return a


def new_rec():
    return {"id": "q", "gen_tokens": 0, "llm_calls": 0, "search_count": 0, "n_trig": 0, "n_trig_fail": 0,
            "n_skip": 0, "waste_tokens": 0, "refine_calls": 0, "refine_tokens": 0, "refine_prompt_tokens": 0,
            "refine_truncated": 0, "searches": [], "paragraphs": [], "finish": None}


# ------------------------------------------------------------------ vết nguồn theo kịch bản
# giới hạn 2 lần tìm: T1 tìm thật, T2 tìm lại đúng truy vấn cũ (trùng), T3 tìm thật, T4 vượt giới hạn, T5 trả lời
T1 = ("<think>\nThe question asks about a reaction mechanism in organic chemistry today.\n\n"
      "Perhaps the product is likely an ester, maybe not, I think so.\n\n"
      "I should look up the reagent first before going on. " + BOQ + "reagent X properties" + EOQ)
T2 = ("\n\nThe result says it is an acid catalyst used widely in labs.\n\n"
      "Now consider the second step of the mechanism carefully here.\n\n"
      "Let me check that again very carefully. " + BOQ + "reagent X properties" + EOQ)
T3 = ("\n\nOkay the previous results suffice for this step of reasoning.\n\n"
      "Maybe the answer could perhaps be B, possibly, not sure about it.\n\n"
      "I will search for the other compound now to be safe. " + BOQ + "compound Y boiling point" + EOQ)
T4 = ("\n\nThe compound boils at one hundred degrees under normal pressure.\n\n"
      "One more query is needed for the final check here. " + BOQ + "compound Z" + EOQ)
T5 = ("\n\nWithout more searches I will reason from what I have now.\n\n"
      "The mechanism suggests the answer B is the best choice here.\n\n"
      "All options considered, the final choice is B indeed.\n\n"
      "So the final answer is B for this question.\n</think>\n\nThe answer is \\boxed{B}.")
SCRIPT = [T1, T2, T3, T4, T5]
NO_CONTRAST = ["<think>\nAlpha beta gamma delta epsilon zeta.\n\nEta theta iota kappa lambda mu.\n\n"
               "Nu xi omicron pi rho sigma.\n\nTau upsilon phi chi psi omega.\n</think>\n\nThe answer is \\boxed{B}."]
ONE_CAND = ["<think>\nOne short paragraph with enough words here.\n</think>\n\nThe answer is \\boxed{B}."]


def item(i):
    return {"id": i, "Question": f"Question {i}: which reagent?\nA) w\nB) x\nC) y\nD) z", "Correct Choice": "B"}


def source_record(i, script=SCRIPT):
    """Chạy Agent.solve (Search-o1, trigger none) để có một bản ghi nguồn như E1."""
    a = make_args()
    llm, ret = ScriptedLLM(script), FakeRetriever()
    ag = RA.Agent(a, llm, Tok(), ret)
    rec = asyncio.run(ag.solve(item(i), i))
    return rec, ag, llm, ret, a


def row_ending(rec, suffix):
    rows = [p for p in rec["paragraphs"] if rec["output"][:p["abs_end"]].endswith(suffix)]
    assert len(rows) == 1, (suffix, len(rows))
    return rows[0]


# ================================================================================ kiểm thử
def test_source_trace():
    print("[1] vết nguồn theo kịch bản: đúng trạng thái tìm kiếm của E1")
    rec, ag, llm, ret, a = source_record(7)
    check([s["status"] for s in rec["searches"]] == ["ok", "duplicate", "ok", "limit"],
          f"trạng thái tìm kiếm: {[s['status'] for s in rec['searches']]}")
    check(rec["search_count"] == 2 and ret.queries == ["reagent X properties", "compound Y boiling point"],
          f"chỉ 2 lần tìm thật ({rec['search_count']}, {ret.queries})")
    check(rec["finish"] == "eos" and rec["output"].rstrip().endswith("\\boxed{B}."), "kết thúc bằng đáp án")


def test_prefix_state():
    print("[2] trạng thái tiền tố (#36, #37): chỉ đếm lần tìm thật; phần mô hình sinh bỏ đúng các khối chèn")
    rec = source_record(7)[0]
    out = rec["output"]
    ok_all = True
    for p in rec["paragraphs"]:     # mọi ranh giới: số lần tìm 'ok' trùng với số vết nguồn ghi tại ranh giới đó
        st = RB.prefix_state(rec, p["abs_end"])
        ok_all &= (len(st["executed"]) == p["searches_before"]) and st["n_queries"] == out[:p["abs_end"]].count(BOR)
    check(ok_all, "len(executed) = searches_before và n_queries = số khối kết quả, tại mọi ranh giới")
    p_dup = row_ending(rec, "for this step of reasoning.\n\n")     # sau 1 lần tìm thật + 1 lần trùng
    st = RB.prefix_state(rec, p_dup["abs_end"])
    check(st["executed"] == ["reagent X properties"] and st["n_queries"] == 2,
          f"sau truy vấn trùng: executed={st['executed']}, n_queries={st['n_queries']}")
    check(st["gen_text"] == T1 + T2 + "\n\nOkay the previous results suffice for this step of reasoning.\n\n",
          "gen_text = đúng phần mô hình đã sinh (bỏ khối 'ok' và khối 'duplicate' cùng dòng trống bao quanh)")
    check(st["out_init"] == out[:p_dup["abs_end"]] and (BOR + "The fact is 42." + EOR) in st["out_init"]
          and "You have searched this query. Please refer to previous results." in st["out_init"],
          "out_init giữ nguyên văn các khối kết quả trước đó")
    p_lim = row_ending(rec, "from what I have now.\n\n")           # sau ok, trùng, ok, vượt giới hạn
    st = RB.prefix_state(rec, p_lim["abs_end"])
    check(st["executed"] == ["reagent X properties", "compound Y boiling point"] and st["n_queries"] == 4,
          f"sau truy vấn vượt giới hạn: executed={st['executed']}, n_queries={st['n_queries']}")
    check(st["gen_text"] == T1 + T2 + T3 + T4 + "\n\nWithout more searches I will reason from what I have now.\n\n",
          "gen_text sau 4 khối (ok, trùng, ok, vượt giới hạn)")


def run_branch_loop(rec, par, script, cond, executed_init="auto", extra=()):
    a = make_args(extra)
    llm, ret = ScriptedLLM(script), FakeRetriever()
    ag = RA.Agent(a, llm, Tok(), ret)
    st = RB.prefix_state(rec, par["abs_end"])
    n0 = llm.count(st["gen_text"])
    r = new_rec()
    kw = {"out_init": st["out_init"], "force_first": cond == "force", "gen_init": n0}
    if executed_init == "auto":
        kw["executed_init"] = st["executed"]
    out = asyncio.run(ag._loop(rec["prompt"], r, "q-b", **kw))
    return out, r, st, n0, llm, ret, a


FINAL = "\n\nDone with the check.\n</think>\n\nThe answer is \\boxed{B}."


def test_executed_init():
    print("[3] executed_init (#36): nhánh bắt đầu với đúng số lần tìm thật; mặc định None giữ hành vi cũ")
    rec = source_record(7)[0]
    par = row_ending(rec, "for this step of reasoning.\n\n")
    out, r, st, n0, llm, ret, a = run_branch_loop(rec, par, ["compound W melting point" + EOQ, FINAL], "force")
    check(ret.queries == ["compound W melting point"] and r["searches"][0]["status"] == "ok",
          f"force: truy vấn ép được tìm thật vì lượt nguồn còn 1 lần ({ret.queries}, {r['searches']})")
    check(r["search_count"] == 2 and r["n_trig"] == 1, f"search_count = 1 (tiền tố) + 1 ({r['search_count']})")
    check(st["executed"] == ["reagent X properties"], "danh sách executed của trạng thái không bị _loop sửa")
    out, r, st, n0, llm, ret, a = run_branch_loop(rec, par, ["compound W melting point" + EOQ, FINAL], "force",
                                                  executed_init=None)
    check(r["searches"][0]["status"] == "limit" and ret.queries == [],
          "mặc định (None): hành vi cũ, truy vấn trùng trong tiền tố bị tính là đã tìm -> vượt giới hạn")
    script = ["\n\nLet me look at it once more now. " + BOQ + "reagent X properties" + EOQ, FINAL]
    out, r, st, n0, llm, ret, a = run_branch_loop(rec, par, script, "cont")
    check(r["searches"][0]["status"] == "duplicate" and ret.queries == [],
          "cont: truy vấn đã tìm trong tiền tố vẫn bị chặn là trùng")
    script = ["compound W melting point" + EOQ, "\n\nAnother check is needed. " + BOQ + "compound V" + EOQ, FINAL]
    out, r, st, n0, llm, ret, a = run_branch_loop(rec, par, script, "force", extra=["--max_turn", "3"])
    check(len(r["searches"]) == 1 and r["finish"] == "max_turn",
          f"max_turn vẫn tính mọi truy vấn của tiền tố (kể cả trùng): {[s['status'] for s in r['searches']]}, "
          f"{r['finish']}")


def test_gen_init_budget():
    print("[4] gen_init (#37): nhánh dùng phần ngân sách còn lại của câu")
    rec = source_record(7)[0]
    par = row_ending(rec, "for this step of reasoning.\n\n")
    out, r, st, n0, llm, ret, a = run_branch_loop(rec, par, [FINAL], "cont")
    first = llm.main_calls()[0]
    check(n0 == len(st["gen_text"].split()) and n0 > 0, f"n0 = số token mô hình đã sinh trong tiền tố ({n0})")
    check(first["max_tokens"] == a.max_tokens - n0, f"lần gọi đầu: max_tokens = {a.max_tokens} - {n0} "
                                                    f"({first['max_tokens']})")
    check(r["gen_tokens"] == n0 + completion(FINAL).n_tokens, f"gen_tokens = tiền tố + phần nhánh ({r['gen_tokens']})")
    check(first["prompt"] == rec["prompt"] + st["out_init"], "prompt = rec['prompt'] + tiền tố")
    out, r, st, n0, llm, ret, a = run_branch_loop(rec, par, [FINAL], "cont", extra=["--max_tokens", str(n0 + 5)])
    check(llm.main_calls()[0]["max_tokens"] == 5, "tiền tố đã dùng gần hết ngân sách: chỉ còn 5 token")


def test_prompt_reconstruction():
    print("[5] prompt nguồn: rec['prompt'] là đúng base của Agent._loop; tiền tố nhánh nối liền prompt thật")
    rec, ag, llm, ret, a = source_record(7)
    base = ag.chat(RA.search_instruction(a) + RA.task_prompt(a, item(7)))
    check(rec["prompt"] == base, "rec['prompt'] = chat(chỉ dẫn Search-o1 + câu hỏi)")
    mains = llm.main_calls()
    check(mains[0]["prompt"] == rec["prompt"], "lời gọi đầu của vết nguồn dùng đúng rec['prompt']")
    out = rec["output"]
    t3_start = out.index(T3)
    check(mains[2]["prompt"] == rec["prompt"] + out[:t3_start], "lượt 3 của vết nguồn: prompt = base + output trước T3")
    par = row_ending(rec, "for this step of reasoning.\n\n")
    o, r, st, n0, bl, bret, ba = run_branch_loop(rec, par, [FINAL], "cont")
    check(bl.main_calls()[0]["prompt"].startswith(mains[2]["prompt"]),
          "prompt của nhánh cont là phần nối tiếp của prompt mà mô hình đã thấy ở vết nguồn")
    o, r, st, n0, bl, bret, ba = run_branch_loop(rec, par, ["compound W melting point" + EOQ, FINAL], "force")
    check(bl.main_calls()[0]["prompt"] == rec["prompt"] + st["out_init"].rstrip("\n") + H.HINT + BOQ,
          "nhánh force: prompt viết truy vấn = base + tiền tố + gợi ý + thẻ mở (như một lần kích hoạt)")


def synth(scores, rid="q1", **row_kw):
    """Vết tổng hợp: mỗi đoạn một điểm h_epi cho trước, đủ điều kiện (trừ khi row_kw đổi)."""
    paras = [f"para {i} has some words in it.\n\n" for i in range(len(scores))]
    out = "<think>\n" + "".join(paras) + "x" * (20 * sum(map(len, paras)) + 100) + "\n</think>\n\n\\boxed{A}"
    rows, pos = [], len("<think>\n")
    for i, (s, ptxt) in enumerate(zip(scores, paras)):
        pos += len(ptxt)
        rows.append({"i": i, "abs_end": pos, "h_epi": s, "hvr": s / 2, "para_words": 6, "followed_by_query": False,
                     "answered": False, **row_kw})
    return {"id": rid, "output": out, "paragraphs": rows}


def test_pick_rule():
    print("[6] chọn ranh giới (#35): low < trung vị (hoặc thấp nhất), không bao giờ hòa với high, cố định theo seed+id")
    ex = synth([29.7, 20.83, 21.16, 29.59], rid="18")
    picks = [RB.pick_boundaries(ex, "h_epi", s) for s in range(200)]
    check(all(dict(p)["high"]["h_epi"] == 29.7 for p in picks), "ví dụ Bamboogle id 18: high = 29.7")
    lows = {dict(p)["low"]["h_epi"] for p in picks}
    check(lows == {20.83, 21.16}, f"low chỉ trong các đoạn dưới trung vị 25.375 (không còn 29.59): {sorted(lows)}")
    lows = {dict(RB.pick_boundaries(synth([1, 5, 3, 9, 7], rid=f"o{s}"), "h_epi", 0))["low"]["h_epi"] for s in range(100)}
    check(lows == {1, 3}, f"n lẻ: đoạn đúng bằng trung vị không được chọn làm low ({sorted(lows)})")
    got = {dict(RB.pick_boundaries(synth([0, 0, 0, 4, 8], rid=f"z{s}"), "h_epi", 0))["low"]["i"] for s in range(100)}
    check(got == {0, 1, 2}, f"không đoạn nào dưới trung vị: chọn ngẫu nhiên trong các đoạn điểm thấp nhất ({got})")
    picks, info = RB.choose_boundaries(synth([3, 3, 3]), "h_epi", 0)
    check(picks == [] and "tương phản" in info["reason"], f"mọi đoạn cùng điểm: bỏ câu ({info})")
    check(RB.pick_boundaries(synth([5, 5]), "h_epi", 0) == [], "2 đoạn cùng điểm: bỏ câu")
    p = dict(RB.pick_boundaries(synth([2, 5]), "h_epi", 0))
    check(p["high"]["h_epi"] == 5 and p["low"]["h_epi"] == 2, "2 đoạn khác điểm: high/low đúng")
    check(RB.pick_boundaries(synth([7]), "h_epi", 0) == [], "1 ứng viên: bỏ câu")
    his = {dict(RB.pick_boundaries(synth([9, 1, 9, 0], rid=f"t{s}"), "h_epi", 0))["high"]["i"] for s in range(100)}
    check(his == {0, 2}, f"hòa điểm cao nhất: chọn ngẫu nhiên có seed giữa các đoạn hòa ({his})")
    ex = synth([9, 1, 9, 0, 4, 4], rid="abc")
    check(RB.pick_boundaries(ex, "h_epi", 3) == RB.pick_boundaries(ex, "h_epi", 3), "cùng seed + id -> cùng kết quả")
    try:
        RB.pick_boundaries(synth([1, 2]), "hedge", 0)
        check(False, "khóa điểm sai phải báo lỗi")
    except KeyError:
        check(True, "khóa điểm sai -> KeyError (không âm thầm coi mọi điểm = 0)")
    rng, bad = random.Random(1), 0
    for k in range(600):
        sc = [rng.choice([0, 0, 1, 2, 3, 5.5]) for _ in range(rng.randint(1, 12))]
        picks = RB.pick_boundaries(synth(sc, rid=str(k)), "h_epi", k)
        if not picks:
            bad += not (len(sc) < 2 or len(set(sc)) == 1)
            continue
        hi, lo = dict(picks)["high"]["h_epi"], dict(picks)["low"]["h_epi"]
        med = statistics.median(sc)
        bad += not (hi == max(sc) and lo < hi and (lo < med or (lo == min(sc) and not any(x < med for x in sc))))
    check(bad == 0, f"600 vết ngẫu nhiên: high = max, low < high, low < trung vị hoặc = min khi không có ({bad} sai)")


def test_eligibility():
    print("[7] điều kiện ranh giới: không trước truy vấn, chưa trả lời, trong 70% đầu và trước </think>, >= 5 từ")
    ex = synth([1, 2, 3, 4, 5, 6, 7])
    ex["paragraphs"][0]["followed_by_query"] = True
    ex["paragraphs"][1]["para_words"] = 4
    ex["paragraphs"][2]["answered"] = True
    keep = [p["i"] for p in RB.eligible_boundaries(ex)]
    check(keep == [3, 4, 5, 6], f"bỏ đoạn trước truy vấn / < 5 từ / answered ({keep})")
    ex = synth([1, 2, 3, 4])
    for p in ex["paragraphs"]:
        p.pop("answered")
    cut = ex["paragraphs"][1]["abs_end"]
    ex["output"] = ex["output"][:cut] + "\\boxed{C} " + ex["output"][cut:]
    for p in ex["paragraphs"][2:]:
        p["abs_end"] += len("\\boxed{C} ")
    keep = [p["i"] for p in RB.eligible_boundaries(ex)]
    check(keep == [0, 1], f"vết cũ không có cờ answered: suy ra từ văn bản trước ranh giới ({keep})")
    ex = synth([1, 2, 3])
    ex["paragraphs"][2]["abs_end"] = int(len(ex["output"]) * 0.7) + 1
    ex["paragraphs"][1]["abs_end"] = ex["output"].index("</think>") + 2
    check([p["i"] for p in RB.eligible_boundaries(ex)] == [0], "bỏ ranh giới sau 70% đầu ra và sau </think>")
    ex = synth([1, 2, 3])
    cut = ex["paragraphs"][0]["abs_end"]
    ex["output"] = ex["output"][:cut] + BOQ + "open query\n\n" + ex["output"][cut:]
    for p in ex["paragraphs"]:
        p["abs_end"] += len(BOQ + "open query\n\n")
    check([p["i"] for p in RB.eligible_boundaries(ex)] == [], "bỏ ranh giới nằm giữa một cặp thẻ truy vấn")
    rec = source_record(7)[0]
    el = RB.eligible_boundaries(rec)
    check(el and all(not p["followed_by_query"] and not p["answered"] for p in el),
          f"vết theo kịch bản: {len(el)} ranh giới hợp lệ, không đoạn nào trước truy vấn / đã trả lời")


# ------------------------------------------------------------------ chạy amain đầy đủ (offline)
def setup_dir(tmp, ids=(1, 2, 3, 4)):
    os.makedirs(os.path.join(tmp, "data", "GPQA"), exist_ok=True)
    all_ids = list(ids) + [5, 6]
    with open(os.path.join(tmp, "data", "GPQA", "diamond.json"), "w", encoding="utf-8") as f:
        json.dump([item(i) for i in all_ids], f)
    recs = [source_record(i)[0] for i in ids]
    recs.append(source_record(5, NO_CONTRAST)[0])
    recs.append(source_record(6, ONE_CAND)[0])
    other = dict(recs[0], trigger="hedge")          # vết HedgeGate: không phải nguồn của E3
    src = os.path.join(tmp, "src", "gpqa.dev.searcho1", "records.jsonl")
    os.makedirs(os.path.dirname(src), exist_ok=True)
    with open(src, "w", encoding="utf-8") as f:
        for r in recs + [other]:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    return src, recs


def run_amain(tmp, src, recs, out_name="out", extra_argv=(), seed=0):
    argv = ["--source_records", src, "--method", "searcho1", "--dataset", "gpqa", "--split", "diamond",
            "--data_dir", os.path.join(tmp, "data"), "--tokenizer", "x", "--backend", "mock",
            "--max_model_len", "100000", "--max_tokens", "20480", "--max_search_limit", "2",
            "--out_dir", os.path.join(tmp, out_name), "--run_name", "gpqa.dev.e3", "--concurrency", "4",
            "--trigger", "hedge", "--gate", "dup", "--collect_logprobs", "5", "--seed", str(seed),
            "--keys_file", NOKEYS, "--search_engine", "ddgs", "--cache_dir", os.path.join(tmp, "cache")] + list(extra_argv)
    a, extra = RB.parse(argv)
    high = set()
    for rec in recs:
        p = RB.pick_boundaries(rec, "h_epi", seed)
        if p:
            high.add(rec["prompt"] + rec["output"][:dict(p)["high"]["abs_end"]].rstrip("\n"))
    llm, ret = BranchLLM(high), FakeRetriever()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        asyncio.run(RB.amain(a, extra, tok=Tok(), llm=llm, ret=ret))
    path = os.path.join(tmp, out_name, "branches.jsonl")
    rows = read_jsonl(path) if os.path.exists(path) else []
    return buf.getvalue().splitlines(), rows, llm, a, extra


def test_amain_integration():
    print("[8] amain offline: bản ghi theo giao diện (D), tiến độ '[run] k/n xong', tóm tắt, chạy tiếp")
    with tempfile.TemporaryDirectory() as tmp:
        src, recs = setup_dir(tmp)
        by_id = {r["id"]: r for r in recs}
        lines, rows, llm, a, extra = run_amain(tmp, src, recs)
        check((a.trigger, a.gate, a.collect_logprobs) == ("none", "none", 0),
              "tham số ép về Search-o1 thường: trigger none, gate none, không xin logprobs")
        check(all(c["logprobs"] == 0 for c in llm.calls), "không lời gọi nào xin logprobs")
        check(len(rows) == 4 * 4, f"4 câu x 2 ranh giới x 2 nhánh = 16 dòng ({len(rows)})")
        missing = [k for r in rows for k in RB.ROW_KEYS if k not in r]
        check(not missing, f"đủ các khóa của giao diện (D) ({sorted(set(missing))})")
        check(all(r["dataset"] == "gpqa" and r["score_key"] == "h_epi" and r["boundary"] in ("high", "low")
                  and r["condition"] in ("cont", "force") and r["sample"] == 0 for r in rows), "giá trị các khóa")
        good = True
        for r in rows:
            m, pred = evaluate_predictions(by_id[r["id"]]["output"][:r["abs_end"]] + r["output_tail"], "B", mode="choose")
            good &= (r["correct"] == float(m["em"]) and r["valid"] == (pred != "" and len(pred) == 1)
                     and isinstance(r["correct"], float) and isinstance(r["valid"], bool))
        check(good, "correct / valid chấm lại từ tiền tố + output_tail khớp luật của load_runs")
        check(all(r["gen_tokens"] >= r["prefix_tokens"] > 0 and r["search_count"] >= r["prefix_searches"] for r in rows),
              "gen_tokens, search_count tính cả phần tiền tố")
        force = [r for r in rows if r["condition"] == "force"]
        cont = [r for r in rows if r["condition"] == "cont"]
        check(all(r["n_trig"] == 1 for r in force) and all(r["n_trig"] == r["n_trig_fail"] == 0 for r in cont),
              "force: n_trig = 1 lần ép (nghĩa như E4, kể cả thất bại); cont: không ép")
        fail = [r for r in force if r["n_trig_fail"]]
        check(len(fail) == 1 and (fail[0]["id"], fail[0]["boundary"]) == ("2", "low")
              and fail[0]["search_count"] == fail[0]["prefix_searches"] and H.HINT.strip() not in fail[0]["output_tail"]
              and (sum(r["n_trig"] for r in force) - sum(r["n_trig_fail"] for r in force)) / len(force) == 7 / 8,
              "truy vấn ép thất bại: n_trig = 1, n_trig_fail = 1, không tìm, gỡ gợi ý; tuân thủ = 7/8")
        check(all(r["correct"] == (1.0 if (r["boundary"], r["condition"]) == ("high", "force") else 0.0) for r in rows),
              "LLM giả: chỉ force tại high trả lời đúng")
        with open(os.path.join(tmp, "out", "summary.json"), encoding="utf-8") as f:
            summ = json.load(f)
        check(summ["raw"]["delta"] == 1.0 and summ["raw"]["n_questions"] == 4, f"Δ thô = 1 ({summ['raw']})")
        check(set(summ["not_picked"]) == {"không có tương phản (mọi ranh giới cùng điểm)", "ít hơn 2 ranh giới hợp lệ"}
              and summ["source_skipped"].get("không phải vết Search-o1 thường") == 1,
              f"lý do bỏ câu được ghi ({summ['not_picked']}, {summ['source_skipped']})")
        check(summ["n_prefix_count_mismatch"] == 0 and summ["n_prompt_diff"] == 0,
              "số lần tìm trong tiền tố khớp searches_before; prompt nguồn khớp prompt dựng lại")
        heads = [HEADER_RE.search(l) for l in lines if HEADER_RE.search(l)]
        check(len(heads) == 1 and heads[0].groups() == ("gpqa.dev.e3", "4", "0", "4"),
              f"dòng mở đầu theo định dạng run_agent (progress.py đọc được): {[h.group(0) for h in heads]}")
        prog = [PROGRESS_RE.search(l) for l in lines if PROGRESS_RE.search(l)]
        check([int(m.group(1)) for m in prog] == list(range(1, 17)) and all(m.group(2) == "16" for m in prog),
              f"16 dòng tiến độ '[run] k/16 xong' ({len(prog)})")
        fmt = re.compile(r"^\[run\] \d+/16 xong \| nhánh \d+ (high|low)/(cont|force) \| đúng cao c/f ")
        check(all(fmt.match(l) for l in lines if PROGRESS_RE.search(l)),
              "dòng tiến độ đúng định dạng '[run] k/n xong | ...' của run_agent.py")
        check(lines and lines[-1].startswith("[run] xong gpqa.dev.e3") and "Δ thô +1.000" in lines[-1],
              f"dòng kết thúc: {lines[-1] if lines else ''}")
        check(all(l.startswith("[run]") for l in lines if l.strip()), "mọi dòng in ra bắt đầu bằng [run] (kernel chuyển)")
        check(any("ghi chú: --trigger hedge -> none" in l for l in lines), "ghi chú khi ép tham số")

        # ---- chạy tiếp: không còn gì để chạy
        lines2, rows2, llm2, _, _ = run_amain(tmp, src, recs)
        check(len(rows2) == 16 and not llm2.calls and not [l for l in lines2 if PROGRESS_RE.search(l)],
              "chạy lại cùng out_dir: không sinh lại nhánh nào")
        check(any(HEADER_RE.search(l) and HEADER_RE.search(l).groups()[2:] == ("4", "0") for l in lines2),
              "dòng mở đầu: đã xong 4, còn 0")
        # ---- dòng ghi dở + thiếu 2 dòng: chỉ chạy lại 2 nhánh, bỏ dòng hỏng
        path = os.path.join(tmp, "out", "branches.jsonl")
        keep = [json.dumps(r, ensure_ascii=False) for r in rows2[2:]]
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(keep) + "\n" + json.dumps(rows2[0], ensure_ascii=False)[:57])
        lines3, rows3, _, _, _ = run_amain(tmp, src, recs)
        check(len([l for l in lines3 if PROGRESS_RE.search(l)]) == 2 and len(rows3) == 16,
              f"dòng ghi dở bị bỏ, chỉ 2 nhánh thiếu được chạy lại ({len(rows3)} dòng)")
        keys = {(r["id"], r["boundary"], r["condition"], r["sample"]) for r in rows3}
        check(len(keys) == 16, "không có ô trùng lặp")
        # ---- dòng không còn khớp ranh giới (luật chọn đổi): chuyển sang branches_stale.jsonl rồi chạy lại
        rows3[0]["para_i"] = 999
        old = dict(rows3[1])
        for k in ("dataset", "score_key", "correct", "valid"):
            rows3[1].pop(k)
        with open(path, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows3))
        lines4, rows4, _, _, _ = run_amain(tmp, src, recs)
        stale = read_jsonl(os.path.join(tmp, "out", "branches_stale.jsonl"))
        check(len(stale) == 1 and stale[0]["para_i"] == 999 and len(rows4) == 16
              and all(r["para_i"] != 999 for r in rows4), "dòng lệch ranh giới được tách ra và nhánh được chạy lại")
        r1 = [r for r in rows4 if (r["id"], r["boundary"], r["condition"]) == (old["id"], old["boundary"], old["condition"])]
        check(len(r1) == 1 and all(r1[0].get(k) == old[k] for k in ("dataset", "score_key", "correct", "valid")),
              "dòng ghi bởi bản cũ được bổ sung dataset / score_key / correct / valid")

        # ---- --max_questions / --qids_file: chọn cố định theo seed
        eligible = [r["id"] for r in recs if RB.pick_boundaries(r, "h_epi", 0)]
        _, rows5, _, _, _ = run_amain(tmp, src, recs, "out_sub", ["--max_questions", "2"])
        ids5 = sorted({r["id"] for r in rows5})
        check(len(rows5) == 8 and ids5 == sorted(RB.subsample(eligible, 2, 0)), f"--max_questions 2 -> câu {ids5}")
        lines6, rows6, llm6, _, _ = run_amain(tmp, src, recs, "out_sub", ["--max_questions", "2"])
        check(len(rows6) == 8 and not llm6.calls, "chạy lại --max_questions 2: cùng tập câu, không sinh thêm")
        qf = os.path.join(tmp, "qids.json")
        with open(qf, "w", encoding="utf-8") as f:
            json.dump(["1", "3", "4"], f)
        _, rows7, _, _, _ = run_amain(tmp, src, recs, "out_q", ["--qids_file", qf, "--max_questions", "2"])
        ids7 = {r["id"] for r in rows7}
        check(len(ids7) == 2 and ids7 <= {"1", "3", "4"}, f"--qids_file rồi --max_questions: {sorted(ids7)}")
        # ---- --samples 2: mỗi mẫu một seed riêng
        _, rows8, llm8, _, _ = run_amain(tmp, src, recs, "out_s2", ["--samples", "2", "--max_questions", "1"])
        check(len(rows8) == 8 and {r["sample"] for r in rows8} == {0, 1}, "--samples 2: 2 mẫu mỗi ô")
        seeds = {c["seed"] for c in llm8.main_calls()}
        check(any(s >= 1000 for s in seeds) and any(s < 1000 for s in seeds), "mẫu 1 dùng seed + 1000")


def test_cli_smoke():
    print("[9] chạy dòng lệnh (backend mock, tokenizer Qwen3 offline, tìm kiếm ddgs không cài -> lỗi nhanh)")
    env = {**os.environ, "PYTHONUTF8": "1", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}
    probe = subprocess.run([sys.executable, "-c", "from transformers import AutoTokenizer as T; "
                            "T.from_pretrained('Qwen/Qwen3-14B')"], env=env, capture_output=True, timeout=600)
    if probe.returncode != 0:
        print("  bỏ qua: không nạp được tokenizer Qwen/Qwen3-14B khi offline")
        return
    with tempfile.TemporaryDirectory() as tmp:
        src, recs = setup_dir(tmp)
        out_dir = os.path.join(tmp, "cli")
        cmd = [sys.executable, os.path.join(ROOT, "scripts", "run_branch.py"), "--source_records", src,
               "--method", "searcho1", "--dataset", "gpqa", "--split", "diamond", "--data_dir", os.path.join(tmp, "data"),
               "--tokenizer", "Qwen/Qwen3-14B", "--backend", "mock", "--search_engine", "ddgs", "--keys_file", NOKEYS,
               "--cache_dir", os.path.join(tmp, "cache"), "--out_dir", out_dir, "--run_name", "gpqa.dev.e3",
               "--max_search_limit", "2", "--concurrency", "4", "--max_questions", "2", "--seed", "0"]
        p = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=600, cwd=tmp)
        out = p.stdout + p.stderr
        bp = os.path.join(out_dir, "branches.jsonl")
        rows = read_jsonl(bp) if os.path.exists(bp) else []
        check(p.returncode == 0, f"mã thoát 0 ({p.returncode}) {out[-600:] if p.returncode else ''}")
        check(len(rows) == 8 and all(all(k in r for k in RB.ROW_KEYS) for r in rows),
              f"8 dòng đủ khóa ({len(rows)})")
        check(any(HEADER_RE.search(l) for l in p.stdout.splitlines()) and "[run] xong gpqa.dev.e3" in p.stdout,
              "có dòng mở đầu và dòng kết thúc")
        check(len([l for l in p.stdout.splitlines() if PROGRESS_RE.search(l)]) == 8, "8 dòng tiến độ")


if __name__ == "__main__":
    for t in [test_source_trace, test_prefix_state, test_executed_init, test_gen_init_budget, test_prompt_reconstruction,
              test_pick_rule, test_eligibility, test_amain_integration, test_cli_smoke]:
        t()
    print("\nKẾT QUẢ:", "đạt" if not FAILS else f"{len(FAILS)} lỗi")
    sys.exit(1 if FAILS else 0)
