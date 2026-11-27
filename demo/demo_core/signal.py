"""Phân tích tín hiệu do dự trên một đoạn văn bản bằng CHÍNH mô-đun HedgeGate của nhóm (scripts/hedge.py).

Văn bản được tách thành đoạn tại dòng trống như lúc chạy thật. Với mỗi ranh giới đoạn, hàm tính đặc trưng trên cửa sổ
W đoạn gần nhất rồi hỏi chính sách kích hoạt (TriggerPolicy, loại "hedge") xem có chèn gợi ý tìm kiếm hay không.
Khác với lúc chạy thật: không có log-xác suất của token (ô nhập là văn bản thuần), và số token được ước lượng
bằng 1.3 × số từ để áp điều kiện thời gian chờ.
"""
import re

from . import paths  # noqa: F401  (thêm scripts/ vào sys.path)
import hedge as H  # noqa: E402

CLASSES = [("epi", H.EPI_RE), ("verify", H.VERIFY_RE), ("reflect", H.REFLECT_RE)]
TOK_PER_WORD = 1.3


def highlight_spans(text):
    """Vị trí các từ khớp từng lớp (để tô màu trên giao diện)."""
    spans = []
    for name, rx in CLASSES:
        for m in rx.finditer(text):
            spans.append({"start": m.start(), "end": m.end(), "cls": name, "word": m.group(0)})
    spans.sort(key=lambda s: (s["start"], -s["end"]))
    out, last = [], -1
    for s in spans:                    # bỏ chồng lấn (giữ khớp đứng trước)
        if s["start"] >= last:
            out.append(s)
            last = s["end"]
    return out


def analyze(text, tau=36.3636, window=2, cooldown=600, max_triggers=3, max_search=5):
    paras_text = [p for p in H.PARA_SPLIT_RE.split(text.replace("\r\n", "\n")) if p.strip()]
    policy = H.TriggerPolicy(H.TriggerConfig(kind="hedge", tau=float(tau), window=int(window),
                                             cooldown=int(cooldown), max_triggers=int(max_triggers)))
    rng = policy.rng_for("demo")
    win, rows = [], []
    n_trig, search_count, tok_total, tok_since = 0, 0, 0, H.NO_SEARCH_TSS
    answered = False
    for i, t in enumerate(paras_text):
        n_tok = int(round(TOK_PER_WORD * H.word_count(t)))
        tok_total += n_tok
        tok_since = tok_since if tok_since >= H.NO_SEARCH_TSS else tok_since + n_tok
        para = H.Paragraph(text=t, idx=i, tokens_before=tok_total, searches_before=search_count, tok_since_search=tok_since)
        win.append(para)
        win = win[-max(1, int(window)):]
        feats = H.paragraph_features(win, para, budget=20480)
        answered = answered or ("</think>" in t or "\\boxed{" in t)
        feats["answered"] = answered
        score = policy.score(feats, i, rng)
        st = {"search_count": search_count, "max_search": max_search, "n_trig": n_trig,
              "tok_since_search": tok_since, "answered": answered}
        fire = policy.fires(score, st)
        reasons = []
        if score < tau:
            reasons.append(f"điểm {score:.1f} < τ = {tau:g}")
        if tok_since < cooldown:
            reasons.append(f"mới cách lần tìm trước khoảng {tok_since} token (< {cooldown})")
        if n_trig >= max_triggers:
            reasons.append(f"đã kích hoạt đủ {max_triggers} lần")
        if answered:
            reasons.append("mô hình đã đóng </think> hoặc đã viết đáp án")
        rows.append({
            "i": i, "text": t, "words": H.word_count(t), "spans": highlight_spans(t),
            "h_epi": round(feats["h_epi"], 1), "h_verify": round(feats["h_verify"], 1),
            "h_reflect": round(feats["h_reflect"], 1), "hvr": round(feats["hvr"], 2),
            "para_h_epi": round(feats["para_h_epi"], 1), "window_words": H.word_count(" ".join(p.text for p in win)),
            "fire": bool(fire), "reasons": reasons if not fire else [],
        })
        if fire:                        # mô phỏng: sau khi kích hoạt, coi như vừa tìm kiếm xong
            n_trig += 1
            search_count += 1
            tok_since = 0
            win = []
    return {"tau": tau, "window": window, "cooldown": cooldown, "max_triggers": max_triggers,
            "paragraphs": rows, "n_trig": n_trig, "hint": H.HINT.strip(),
            "lexicon": {"epi": H.EPISTEMIC, "verify": H.VERIFY, "reflect": H.REFLECT}}


PRESETS = [
    {"name": "Suy luận tự tin (không nên tìm)",
     "text": ("The question asks for the capital of the country where the Eiffel Tower is located.\n\n"
              "The Eiffel Tower is in Paris, and Paris is the capital of France. This is a well-known fact, so the "
              "capital asked for is Paris.\n\n"
              "So the answer is Paris.")},
    {"name": "Do dự về kiến thức (nên tìm)",
     "text": ("We need the year in which the film studio that produced the anime was founded.\n\n"
              "I think the studio might be A-1 Pictures, but I'm not sure. Perhaps it was founded around 2005, "
              "or maybe slightly later. I recall it being a subsidiary of Aniplex, though I am not certain.\n\n"
              "If I remember correctly, the founding date is probably in May, but this is unclear to me.")},
    {"name": "Chỉ phản tư và kiểm tra (không phải thiếu kiến thức)",
     "text": ("Let's compute the total cost: 3 items at 12 dollars each give 36 dollars.\n\n"
              "Wait, let me double-check the multiplication. 3 times 12 is 36. Let me verify: 12 + 12 + 12 = 36. "
              "Hmm, alternatively we can check by division: 36 / 3 = 12.\n\n"
              "Actually the computation is consistent, so the total is 36 dollars.")},
]
