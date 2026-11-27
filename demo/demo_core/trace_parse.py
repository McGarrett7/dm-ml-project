"""Tách đầu ra của một lượt Search-o1 / HedgeGate thành các bước để hiển thị.

Các loại bước:
  think      lời suy nghĩ trong khối <think>
  think_end  chỗ mô hình đóng khối </think> (Qwen3 thường đóng khối rồi mới viết truy vấn)
  text       lời mô hình viết sau khi đã đóng </think>
  hint       câu gợi ý do HedgeGate chèn vào
  query      truy vấn tìm kiếm (source = "model": mô hình tự viết; "hedgegate": viết sau gợi ý của HedgeGate)
  result     tri thức đã tinh lọc bởi Reason-in-Documents, được chèn lại vào chuỗi
  answer     đoạn cuối chứa \\boxed{...}
"""
import re

BOQ, EOQ = "<|begin_search_query|>", "<|end_search_query|>"
BOR, EOR = "<|begin_search_result|>", "<|end_search_result|>"
HINT = "Hmm, I am not fully certain about this. Let me verify it with a quick search."
SPLIT_RE = re.compile("(" + re.escape(BOQ) + ".*?" + re.escape(EOQ) + "|" + re.escape(BOR) + ".*?" + re.escape(EOR) + ")", re.S)
BOXED_RE = re.compile(r"\\boxed\{((?:[^{}]|\{[^{}]*\})*)\}")


def segments(output: str, searches=None):
    sources = [s.get("source", "model") for s in (searches or [])]
    segs, qi, closed = [], 0, False

    def add_text(t):
        t = t.strip("\n")
        if not t.strip():
            return
        kind = "text" if closed else "think"
        if t.rstrip().endswith(HINT):
            head = t[: t.rfind(HINT)].rstrip()
            if head:
                segs.append({"type": kind, "text": head})
            segs.append({"type": "hint", "text": HINT})
        else:
            segs.append({"type": kind, "text": t})

    for part in SPLIT_RE.split(output or ""):
        if not part:
            continue
        if part.startswith(BOQ):
            src = sources[qi] if qi < len(sources) else "model"
            qi += 1
            segs.append({"type": "query", "text": part[len(BOQ):-len(EOQ)].strip(),
                         "source": "hedgegate" if src == "trigger" else "model", "inside_think": not closed})
        elif part.startswith(BOR):
            segs.append({"type": "result", "text": part[len(BOR):-len(EOR)].strip()})
        else:
            text = part.replace("<think>", "")
            while "</think>" in text and not closed:
                before, text = text.split("</think>", 1)
                add_text(before)
                segs.append({"type": "think_end", "text": "</think>"})
                closed = True
            add_text(text.replace("</think>", ""))
    for s in reversed(segs):
        if s["type"] in ("think", "text") and "\\boxed" in s["text"]:
            s["type"] = "answer"
            break
    return segs


def boxed(output: str):
    m = BOXED_RE.findall(output or "")
    return m[-1].strip() if m else None
