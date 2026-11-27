"""Kiểm thử hồi quy cho vòng lặp Agent._loop (không cần GPU, không gọi mạng).

  python tests/test_agent_loop.py

Dùng một LLM giả trả lời theo kịch bản (mỗi lời gọi lấy câu trả lời kế tiếp) và một Retriever giả.
"""
import asyncio
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import run_agent as RA  # noqa: E402
import hedge as H  # noqa: E402

BOQ, EOQ, BOR, EOR = RA.BOQ, RA.EOQ, RA.BOR, RA.EOR


class Tok:
    """Tokenizer giả: mẫu hội thoại kiểu Qwen3, đếm token = số cụm không trắng."""

    def apply_chat_template(self, msgs, tokenize=False, add_generation_prompt=True, **kw):
        return "<|im_start|>user\n" + msgs[0]["content"] + "<|im_end|>\n<|im_start|>assistant\n"


def completion(text, finish, eos=False):
    """Token = cụm 'không trắng + trắng'; offset tính trên văn bản sinh. eos=True: thêm token EOS rỗng ở cuối."""
    toks = re.findall(r"\S+\s*|\s+", text) or [""]
    offs, pos = [], 0
    for t in toks:
        offs.append(pos)
        pos += len(t)
    lps = [-0.1] * len(toks)
    tops = [{"a": -0.1, "b": -2.5}] * len(toks)
    if eos:
        offs.append(len(text)); lps.append(-0.01); tops.append({"<eos>": -0.01})
    return RA.Completion(text, finish, None, len(offs), offs, lps, tops, 100)


class ScriptedLLM:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def count(self, text):
        return len(text.split())

    async def complete(self, prompt, max_tokens, stop=None, logprobs=0, seed=None):
        self.calls.append({"prompt": prompt, "max_tokens": max_tokens, "stop": stop})
        if "Searched Web Pages" in prompt:      # Reason-in-Documents
            return completion("<think>\nreading\n</think>\n\n**Final Information**\n\nThe fact is 42.", "stop", eos=True)
        item = self.script.pop(0)
        return item if isinstance(item, RA.Completion) else completion(*item)


class FakeRetriever:
    def __init__(self):
        self.url_cache = {}
        self.queries = []

    async def search(self, q):
        self.queries.append(q)
        return [{"title": "T", "url": "https://en.wikipedia.org/wiki/T", "snippet": "s"}], False

    def format_documents(self, info):
        return "**Web Page 1:**\n{\"title\": \"T\"}\n"

    def save(self, force=False):
        pass


def make_agent(script, extra=()):
    argv = ["--method", "searcho1", "--dataset", "gpqa", "--tokenizer", "x", "--model_family", "qwen3",
            "--backend", "mock", "--max_model_len", "100000", "--max_tokens", "20480"] + list(extra)
    a = RA.parse_args(argv)
    RA.apply_dataset_overrides(a)
    llm = ScriptedLLM(script)
    ret = FakeRetriever()
    ag = RA.Agent(a, llm, Tok(), ret)
    return ag, llm, ret, a


def new_rec():
    return {"id": "q", "gen_tokens": 0, "llm_calls": 0, "search_count": 0, "n_trig": 0, "n_trig_fail": 0,
            "n_skip": 0, "waste_tokens": 0, "refine_calls": 0, "refine_tokens": 0, "refine_prompt_tokens": 0,
            "refine_truncated": 0, "searches": [], "paragraphs": [], "finish": None}


def run(ag, rec, **kw):
    return asyncio.run(ag._loop("<BASE>", rec, "q", **kw))


FAILS = []


def check(cond, msg):
    print(("  ok   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def test_e1_fidelity():
    print("[1] trigger none: một truy vấn, EOS không lọt vào chuỗi, nhãn và vị trí đoạn")
    t1 = ("<think>\nThe first paragraph has quite a few words in it.\n\n"
          "I am not sure about this value, maybe I should check. " + BOQ + "capital of X" + EOQ)
    t2 = "\n\nSo the answer is Y.\n</think>\n\nThe answer is \\boxed{Y}"
    ag, llm, ret, a = make_agent([(t1, "stop"), completion(t2, "stop", eos=True)])
    rec = new_rec()
    out = run(ag, rec)
    check("<|im_end|>" not in out, "không có <|im_end|> trong đầu ra")
    check(out.count(BOR) == 1 and "The fact is 42." in out, "đúng một khối kết quả, chứa thông tin đã tinh lọc")
    check(ret.queries == ["capital of X"], f"truy vấn trích đúng: {ret.queries}")
    check(rec["finish"] == "eos", f"kết thúc eos ({rec['finish']})")
    rows = rec["paragraphs"]
    lab = [r for r in rows if r["followed_by_query"]]
    check(len(lab) == 1 and lab[0]["para_words"] >= 5, "đúng một đoạn mang nhãn 'ngay trước truy vấn'")
    before = lab[0]
    # cửa sổ W=2 gồm đoạn đầu + đoạn nhãn: đúng bằng số token đứng trước thẻ mở (không gồm thẻ, truy vấn, thẻ đóng)
    c = completion(t1, "stop")
    n_before_boq = sum(1 for o in c.offsets if o < t1.index(BOQ))
    check(before["tok_n"] == n_before_boq, f"thống kê token của đoạn nhãn không gồm truy vấn ({before['tok_n']} vs {n_before_boq}, cả khối {c.n_tokens})")
    pos = [r["rel_pos"] for r in rows]
    check(all(x <= y for x, y in zip(pos, pos[1:])), f"rel_pos tăng dần theo đoạn: {pos}")
    check(len(set(pos)) == len(pos), "mỗi đoạn có vị trí riêng (không còn hằng số theo lần gọi)")
    check(rows[0]["tok_since_search"] == 10 ** 6, "trước lần tìm đầu: tok_since_search = 10^6")
    after = [r for r in rows if r["searches_before"] == 1]
    check(after and all(0 < r["tok_since_search"] < 20 for r in after), "sau tìm kiếm: tok_since_search đếm từ lần tìm")
    check(rows[-1]["answered"], "đoạn cuối (sau </think>) được đánh dấu answered")
    check(not rows[0]["answered"], "đoạn đầu chưa answered")


def test_max_turn():
    print("[2] max_turn: truy vấn của lượt cuối vẫn được tìm nhưng không sinh tiếp (như bản gốc)")
    q = lambda i: (f"<think>\nStep {i} needs a lookup now please. " + BOQ + f"query {i}" + EOQ, "stop")
    ag, llm, ret, a = make_agent([q(1), q(2), q(3), q(4)], ["--max_turn", "2"])
    rec = new_rec()
    run(ag, rec)
    main_calls = [c for c in llm.calls if "Searched Web Pages" not in c["prompt"]]
    check(len(main_calls) == 2, f"đúng 2 lần sinh của chuỗi chính ({len(main_calls)})")
    check(ret.queries == ["query 1", "query 2"], f"cả 2 truy vấn được tìm: {ret.queries}")
    check(rec["finish"] == "max_turn", f"finish = max_turn ({rec['finish']})")


def test_malformed_boq():
    print("[3] thẻ mở hỏng ở lượt hiện tại: không được với ngược sang truy vấn của lượt trước")
    t1 = ("<think>\nNeed one fact for this question here. " + BOQ + "first query" + EOQ, "stop")
    t2 = ("\n\nNow let me check <|begin_search_query>second" + EOQ, "stop")
    ag, llm, ret, a = make_agent([t1, t2, ("\nDone.\n</think>\n\\boxed{A}", "stop")])
    rec = new_rec()
    run(ag, rec)
    check(ret.queries == ["first query"], f"chỉ tìm truy vấn hợp lệ: {ret.queries}")
    check(rec["finish"] == "empty_query", f"kết thúc như bản gốc (empty_query): {rec['finish']}")


def test_eoq_split_across_chunks():
    print("[4] chế độ kích hoạt: thẻ đóng truy vấn bị cắt ngang hai khối")
    c1 = ("<think>\nLet me look this up quickly. " + BOQ + "boiling point of Y" + EOQ[:9], "length")
    c2 = (EOQ[9:] + " and then the model rambles on without results.\n\nMore text here.", "length")
    c3 = ("\n\nFinal reasoning.\n</think>\n\\boxed{C}", "stop")
    ag, llm, ret, a = make_agent([c1, c2, c3], ["--trigger", "hedge", "--tau", "1e9", "--gate", "dup"])
    rec = new_rec()
    out = run(ag, rec)
    check(ret.queries == ["boiling point of Y"], f"truy vấn bị cắt ngang vẫn được tìm: {ret.queries}")
    check("rambles" not in out, "phần sinh sau thẻ đóng bị bỏ")
    check(rec["waste_tokens"] > 0, f"phần bỏ được tính vào waste_tokens ({rec['waste_tokens']})")
    check(out.rstrip().endswith("\\boxed{C}"), "chuỗi tiếp tục bình thường sau kết quả")


def test_cooldown():
    print("[5] cooldown 600 token tính tại ranh giới đoạn, không theo cả khối 768 token")
    para = lambda n: " ".join(["perhaps maybe likely unsure"] * (n // 4)) + "\n\n"
    # khối 1: tìm kiếm tự phát; khối 2: 10 đoạn x 60 token = 600 token sau kết quả
    c1 = ("<think>\nI need a fact before going further here. " + BOQ + "fact" + EOQ, "stop")
    c2 = ("".join(para(60) for _ in range(12)), "length")
    c3 = ("Fine.\n</think>\n\\boxed{A}", "stop")
    ag, llm, ret, a = make_agent([c1, c2, ("\n\nok", "length"), c3],
                                 ["--trigger", "hedge", "--tau", "0", "--cooldown", "600", "--max_triggers", "3"])
    rec = new_rec()
    run(ag, rec)
    fired = [r for r in rec["paragraphs"] if r["fired"]]
    check(len(fired) >= 1, f"có kích hoạt ({len(fired)})")
    check(all(r["tok_since_search"] >= 600 for r in fired), f"mọi lần kích hoạt cách lần tìm >= 600 token: {[r['tok_since_search'] for r in fired]}")
    early = [r for r in rec["paragraphs"] if r["searches_before"] == 1 and r["tok_since_search"] < 600]
    check(early and not any(r["fired"] for r in early), "các đoạn < 600 token sau kết quả không kích hoạt")


def test_bad_forced_query():
    print("[6] truy vấn ép buộc lẫn thẻ/EOS bị coi là kích hoạt thất bại")
    c1 = ("<think>\nperhaps maybe likely unsure perhaps maybe likely unsure.\n\nmore words here to continue on.\n\n", "length")
    bad = ("</think>", "stop")
    c2 = ("\nFinal.\n</think>\n\\boxed{B}", "stop")
    ag, llm, ret, a = make_agent([c1, bad, c2], ["--trigger", "hedge", "--tau", "0", "--max_triggers", "1"])
    rec = new_rec()
    out = run(ag, rec)
    check(rec["n_trig"] == 1 and rec["n_trig_fail"] == 1, f"1 kích hoạt, 1 thất bại ({rec['n_trig']}, {rec['n_trig_fail']})")
    check(ret.queries == [] and BOR not in out, "không có tìm kiếm nào được thực hiện")
    check(H.HINT.strip() not in out, "câu gợi ý bị gỡ khỏi chuỗi khi thất bại")


def test_strip_eos():
    print("[7] strip_eos / clean_forced_query")
    check(RA.strip_eos("abc<|im_end|>") == "abc", "bỏ <|im_end|> ở cuối")
    check(RA.strip_eos("abc<|endoftext|><|im_end|>") == "abc", "bỏ nhiều token kết thúc")
    check(RA.clean_forced_query(" boiling point" + EOQ) == "boiling point", "truy vấn hợp lệ giữ nguyên")
    check(RA.clean_forced_query("x </think>") == "", "truy vấn lẫn </think> bị loại")


if __name__ == "__main__":
    for t in [test_e1_fidelity, test_max_turn, test_malformed_boq, test_eoq_split_across_chunks, test_cooldown,
              test_bad_forced_query, test_strip_eos]:
        t()
    print("\nKẾT QUẢ:", "đạt" if not FAILS else f"{len(FAILS)} lỗi")
    sys.exit(1 if FAILS else 0)
