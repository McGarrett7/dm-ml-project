"""HedgeGate: kích hoạt tìm kiếm theo tín hiệu do dự (hesitation-gated search) cho Search-o1.

Ý tưởng: Hình 1 của bài báo Search-o1 đếm các từ do dự (perhaps, alternatively, wait, likely)
trong chuỗi suy luận nhưng không dùng chúng làm tín hiệu điều khiển. Module này:
  * tách chuỗi suy luận thành đoạn (ranh giới là dòng trống),
  * tính đặc trưng cho mỗi đoạn: mật độ từ do dự (nhận thức / thủ tục), thống kê logprob/entropy token,
  * quyết định có chèn gợi ý + thẻ <|begin_search_query|> để buộc mô hình tìm kiếm hay không,
  * cổng chặn truy vấn gần trùng (giảm tìm kiếm thừa).
Mô hình ngôn ngữ giữ nguyên (không huấn luyện); biến thể "lr" dùng một hồi quy logistic nhỏ.
"""
from __future__ import annotations

import math
import random
import re
from collections import Counter, deque
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple

BEGIN_SEARCH_QUERY = "<|begin_search_query|>"
END_SEARCH_QUERY = "<|end_search_query|>"
BEGIN_SEARCH_RESULT = "<|begin_search_result|>"
END_SEARCH_RESULT = "<|end_search_result|>"

HINT = "\n\nHmm, I am not fully certain about this. Let me verify it with a quick search.\n"

# --- Từ điển hạt giống -------------------------------------------------------------------
# Do dự về TRI THỨC (epistemic): dấu hiệu thiếu kiến thức -> nên tìm kiếm.
EPISTEMIC = [
    r"perhaps", r"likely", r"maybe", r"possibly", r"probably", r"i think", r"i believe", r"i recall",
    r"if i remember", r"if i recall", r"as far as i know", r"not sure", r"not certain", r"uncertain",
    r"don't remember", r"do not remember", r"might be", r"i'm not sure", r"i am not sure", r"i guess",
    r"i'm not certain", r"unclear", r"supposedly", r"i'm trying to recall", r"i need to recall",
]
# Kiểm tra (verify) — theo nhóm "verify markers" của SELFDOUBT (arXiv 2604.06389): tự kiểm chứng.
VERIFY = [r"check", r"recheck", r"verify", r"double-check", r"double check", r"confirm", r"let me make sure",
          r"recompute", r"recalculate", r"cross-check", r"sanity check"]
# Phản tư (reflection): đổi hướng / dừng lại suy nghĩ — xếp riêng vì tài liệu chưa thống nhất
# "wait" là do dự nhận thức (Kim et al. 2026) hay thủ tục (TrigReason, Funnel of Thoughts).
REFLECT = [r"wait", r"hmm", r"alternatively", r"on second thought", r"let me re-?examine", r"let me reconsider",
           r"actually"]
PROCEDURAL = VERIFY + REFLECT
FIG1_WORDS = ["perhaps", "alternatively", "wait", "likely"]


def _compile(words: Sequence[str]) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(words) + r")\b", flags=re.IGNORECASE)


EPI_RE = _compile(EPISTEMIC)
VERIFY_RE = _compile(VERIFY)
REFLECT_RE = _compile(REFLECT)
PROC_RE = _compile(PROCEDURAL)
START_RE = _compile([r"wait", r"alternatively"])   # điểm chèn gợi ý của START Hint-infer
FIG1_RE = {w: re.compile(r"\b" + w + r"\b", re.IGNORECASE) for w in FIG1_WORDS}
ENTITY_RE = re.compile(r"\b(?:[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*|\d+(?:\.\d+)?)\b")
RESULT_BLOCK_RE = re.compile(re.escape(BEGIN_SEARCH_RESULT) + r".*?" + re.escape(END_SEARCH_RESULT), re.S)
PARA_SPLIT_RE = re.compile(r"\n\s*\n")


def strip_tool_text(text: str) -> str:
    """Bỏ khối kết quả tìm kiếm và câu gợi ý để chỉ còn lời suy luận của mô hình."""
    text = RESULT_BLOCK_RE.sub(" ", text)
    return text.replace(HINT.strip(), " ")


def word_count(text: str) -> int:
    return len(text.split())


def density(text: str, pattern: re.Pattern) -> float:
    """Số lần khớp trên 1000 từ (mẫu số tối thiểu 50 từ để đoạn ngắn không bị phóng đại)."""
    return 1000.0 * len(pattern.findall(text)) / max(50, word_count(text))


# --- Thống kê logprob -----------------------------------------------------------------------
@dataclass
class TokStats:
    n: int = 0
    sum_nll: float = 0.0
    max_nll: float = 0.0
    n_low: int = 0          # số token có xác suất < 0.5
    sum_ent: float = 0.0    # entropy xấp xỉ từ top-k logprobs

    def add(self, lp: Optional[float], top: Optional[Dict[str, float]]):
        if lp is None:
            return
        nll = -lp
        self.n += 1
        self.sum_nll += nll
        self.max_nll = max(self.max_nll, nll)
        if lp < math.log(0.5):
            self.n_low += 1
        if top:
            ps = [math.exp(v) for v in top.values() if v is not None]
            s = sum(ps)
            rest = max(0.0, 1.0 - s)
            ent = -sum(p * math.log(p) for p in ps if p > 0)
            if rest > 1e-6:
                ent += -rest * math.log(rest)
            self.sum_ent += ent

    def merge(self, other: "TokStats") -> "TokStats":
        return TokStats(self.n + other.n, self.sum_nll + other.sum_nll, max(self.max_nll, other.max_nll),
                        self.n_low + other.n_low, self.sum_ent + other.sum_ent)

    def summary(self) -> Dict[str, float]:
        n = max(1, self.n)
        return {"tok_n": self.n, "mean_nll": self.sum_nll / n, "max_nll": self.max_nll,
                "frac_low": self.n_low / n, "mean_ent": self.sum_ent / n}


@dataclass
class Paragraph:
    text: str
    stats: TokStats = field(default_factory=TokStats)
    idx: int = 0
    tokens_before: int = 0       # vị trí (số token đã sinh, không tính phần bị cắt bỏ) tại ranh giới cuối đoạn
    searches_before: int = 0
    tok_since_search: int = 0
    last_result_empty: bool = False
    followed_by_query: bool = False  # nhãn tự giám sát: đoạn kế tiếp mở truy vấn do mô hình tự phát


def paragraph_features(window: Sequence[Paragraph], para: Paragraph, budget: int) -> Dict[str, float]:
    """Đặc trưng cho ranh giới đoạn `para` (cửa sổ = W đoạn gần nhất, gồm cả `para`)."""
    wtext = strip_tool_text(" \n".join(p.text for p in window))
    ptext = strip_tool_text(para.text)
    st = TokStats()
    for p in window:
        st = st.merge(p.stats)
    s = st.summary()
    h_epi, h_ver = density(wtext, EPI_RE), density(wtext, VERIFY_RE)
    feats = {
        "h_epi": h_epi,
        "h_verify": h_ver,
        "h_reflect": density(wtext, REFLECT_RE),
        "h_proc": density(wtext, PROC_RE),
        "hvr": h_epi / (h_ver + 1.0),                       # Hedge-to-Verify Ratio (SELFDOUBT), theo cửa sổ
        "para_h_epi": density(ptext, EPI_RE),
        "para_start": float(bool(START_RE.search(ptext))),   # đoạn có "wait"/"alternatively"
        "win_hedge_all": float(all(EPI_RE.search(strip_tool_text(p.text)) for p in window)),  # luật TrigReason
        "ent_density": 1000.0 * len(ENTITY_RE.findall(ptext)) / max(50, word_count(ptext)),
        "qmark": ptext.count("?"),
        "para_words": word_count(ptext),
        "rel_pos": para.tokens_before / max(1, budget),
        "searches_before": para.searches_before,
        "tok_since_search": para.tok_since_search,
        "last_result_empty": float(para.last_result_empty),
        **{f"fig1_{w}": len(rx.findall(wtext)) for w, rx in FIG1_RE.items()},
        **s,
    }
    return feats


FEATURE_ORDER = ["h_epi", "h_verify", "h_reflect", "hvr", "para_h_epi", "ent_density", "qmark", "para_words", "rel_pos",
                 "searches_before", "tok_since_search", "last_result_empty", "fig1_perhaps",
                 "fig1_alternatively", "fig1_wait", "fig1_likely", "mean_nll", "max_nll", "frac_low", "mean_ent"]


def stats_between(token_offsets: Optional[List[int]], token_lps: Optional[List[Optional[float]]],
                  top_lps: Optional[List[Optional[Dict[str, float]]]], start: int, end: int) -> TokStats:
    """Thống kê logprob của các token bắt đầu trong khoảng ký tự [start, end) của văn bản vừa sinh."""
    st = TokStats()
    if not token_offsets:
        return st
    for t in range(len(token_offsets)):
        if start <= token_offsets[t] < end:
            st.add(token_lps[t] if token_lps else None, top_lps[t] if top_lps else None)
    return st


def segment_chunk(text: str, token_offsets: Optional[List[int]], token_lps: Optional[List[Optional[float]]],
                  top_lps: Optional[List[Optional[Dict[str, float]]]]) -> List[Tuple[str, TokStats, int, bool]]:
    """Chia đoạn văn bản vừa sinh thành các đoạn (paragraph).

    Trả về danh sách (text, stats, end_char, complete). Đoạn cuối có complete=False nếu chưa gặp dòng trống.
    """
    bounds = [m.end() for m in PARA_SPLIT_RE.finditer(text)]
    segs = []
    start, ti = 0, 0
    n_tok = len(token_offsets) if token_offsets else 0
    for b in bounds + [len(text)]:
        st = TokStats()
        while ti < n_tok and token_offsets[ti] < b:
            st.add(token_lps[ti] if token_lps else None, top_lps[ti] if top_lps else None)
            ti += 1
        complete = b in bounds
        if b > start or complete:
            segs.append((text[start:b], st, b, complete))
        start = b
    return segs


# --- Chính sách kích hoạt --------------------------------------------------------------------
KINDS = ("none", "hedge", "hvr", "lr", "entropy", "random", "interval", "start", "trigreason")
RULE_KINDS = ("random", "interval", "start", "trigreason")   # điểm 0/1, ngưỡng cố định 0.5 (không dùng tau)
NO_SEARCH_TSS = 10 ** 6       # tok_since_search mà run_agent ghi khi câu hỏi chưa tìm lần nào


@dataclass
class TriggerConfig:
    kind: str = "none"            # một trong KINDS
    tau: float = 8.0              # ngưỡng điểm (hedge: số từ do dự / 1000 từ). Với lr: ngưỡng xác suất trong (0, 1),
                                  # LUÔN lấy từ --tau; tau ghi trong gói .joblib chỉ để tham khảo
    window: int = 2               # W: số đoạn trong cửa sổ (TrigReason cần cửa sổ đủ W đoạn)
    cooldown: int = 600           # số token tối thiểu kể từ lần tìm kiếm gần nhất
    max_triggers: int = 3
    random_p: float = 0.02        # xác suất kích hoạt tại mỗi ranh giới (đối chứng ngẫu nhiên)
    interval_k: int = 25          # đối chứng chu kỳ: kích hoạt khi đã đủ k ranh giới đủ điều kiện kể từ lần kích hoạt
                                  # hoặc tìm kiếm gần nhất
    seed: int = 2026
    lr_model_path: Optional[str] = None


@dataclass
class _QuestionState:
    """Trạng thái theo câu hỏi của đối chứng chu kỳ và TrigReason, gắn vào rng của câu (rng_for(qid) được gọi một lần
    cho mỗi vòng lặp, nên mỗi câu / mỗi nhánh E3 có trạng thái riêng và tất định theo (seed, mã câu))."""
    prev_i: Optional[int] = None      # chỉ số của ranh giới được chấm gần nhất
    prev_row: Optional[Dict] = None   # chính dict đặc trưng của ranh giới đó (run_agent ghi cờ lên dict này)
    prev_score: float = 0.0
    n_par: int = 0                    # số đoạn kể từ lần kích hoạt / tìm kiếm gần nhất, gồm đoạn hiện tại
    n_elig: int = 0                   # số ranh giới đủ điều kiện (chưa trả lời) kể từ lần kích hoạt / tìm kiếm gần nhất


def _question_state(rng) -> _QuestionState:
    st = getattr(rng, "_hedgegate_qstate", None)
    if st is None:
        if rng is None:
            raise ValueError("score() cần rng = TriggerPolicy.rng_for(qid) để giữ trạng thái theo câu hỏi")
        st = _QuestionState()
        rng._hedgegate_qstate = st
    return st


class TriggerPolicy:
    """Hàm điểm s(.) và các điều kiện (i)-(v) của mục 'Chính sách kích hoạt'; (vi) và (vii) do run_agent kiểm tra.

    run_agent._loop gọi score(feats, para_idx, rng) cho mọi đoạn hoàn chỉnh của một khối dừng vì đủ độ dài (khi mô hình
    không đang viết truy vấn), với feats là chính dict được ghi vào rec["paragraphs"], rồi gọi fires(score, state).
    """

    def __init__(self, cfg: TriggerConfig):
        self.cfg = cfg
        self.model = None
        self.feature_order: List[str] = []
        self.lr_meta: Dict = {}
        self._lr_named = False
        if cfg.kind not in KINDS:
            raise ValueError(f"trigger không hợp lệ: {cfg.kind!r} (chọn trong {KINDS})")
        if cfg.kind == "interval" and int(cfg.interval_k) < 1:
            raise ValueError(f"interval_k phải >= 1 (đang là {cfg.interval_k})")
        if cfg.kind == "random" and not 0.0 <= float(cfg.random_p) <= 1.0:
            raise ValueError(f"random_p phải nằm trong [0, 1] (đang là {cfg.random_p})")
        if cfg.kind in ("hedge", "hvr", "entropy", "lr") and cfg.tau is None:
            raise ValueError(f"--trigger {cfg.kind} cần --tau")
        if cfg.kind == "lr":
            self._load_lr(cfg.lr_model_path)
            # Ngưỡng của lr luôn là cfg.tau (--tau), không bị tau trong gói ghi đè, để quét tau (A4) đổi được ngưỡng.
            # Điểm là xác suất: tau ngoài (0, 1) (ví dụ mặc định 8.0 khi quên --tau) nghĩa là nhánh không bao giờ
            # (hoặc luôn luôn) kích hoạt, nên báo lỗi ngay khi khởi động thay vì tốn GPU cho một nhánh hỏng.
            if not 0.0 < float(cfg.tau) < 1.0:
                raise ValueError(f"--trigger lr cần --tau là ngưỡng xác suất trong (0, 1), đang là {cfg.tau} "
                                 f"(tau hiệu chỉnh ghi trong gói: {self.lr_meta.get('tau')})")

    def _load_lr(self, path: Optional[str]):
        """Nạp gói cổng LR (định dạng B): {"model", "features", "tau", "C", "cv_auroc", "group"}.
        Chỉ "model" và "features" là bắt buộc; mọi chỗ không khớp đều báo lỗi ngay lúc nạp."""
        if not path:
            raise ValueError("--trigger lr cần --lr_model (analysis/out/gate_lr_<nhóm>.joblib)")
        import joblib
        bundle = joblib.load(path)
        if not isinstance(bundle, dict) or "model" not in bundle or "features" not in bundle:
            raise ValueError(f"{path}: gói cổng LR phải là dict có khóa 'model' và 'features'")
        feats = [str(f) for f in bundle["features"]]
        unknown = [f for f in feats if f not in FEATURE_ORDER]
        if not feats or unknown or len(set(feats)) != len(feats):
            raise ValueError(f"{path}: danh sách đặc trưng không hợp lệ {feats} (tên lạ: {unknown}); "
                             f"phải là các tên trong FEATURE_ORDER, không lặp")
        model = bundle["model"]
        if not hasattr(model, "predict_proba"):
            raise ValueError(f"{path}: 'model' không có predict_proba")
        n_in = getattr(model, "n_features_in_", None)
        if n_in is not None and int(n_in) != len(feats):
            raise ValueError(f"{path}: mô hình nhận {n_in} đặc trưng nhưng 'features' có {len(feats)}")
        names = getattr(model, "feature_names_in_", None)
        if names is not None and [str(x) for x in names] != feats:
            raise ValueError(f"{path}: thứ tự cột lúc huấn luyện {list(names)} khác 'features' {feats}")
        classes = getattr(model, "classes_", None)
        if classes is not None and list(classes) not in ([0, 1], [False, True]):
            raise ValueError(f"{path}: cần phân loại nhị phân với nhãn dương ở cột 1 (classes_={list(classes)})")
        self.model, self.feature_order, self._lr_named = model, feats, names is not None
        self.lr_meta = {k: bundle.get(k) for k in ("tau", "C", "cv_auroc", "group")}

    def rng_for(self, qid: str) -> random.Random:
        return random.Random(f"{self.cfg.seed}-{qid}")

    def score(self, feats: Dict[str, float], para_idx: int, rng: random.Random) -> float:
        k = self.cfg.kind
        if k == "hedge":
            return feats["h_epi"]
        if k == "hvr":
            return feats["hvr"]
        if k == "entropy":
            return feats["mean_ent"]
        if k == "start":        # đối chứng START: gợi ý ngay sau đoạn có wait/alternatively
            return feats["para_start"]
        if k == "lr":
            return self._lr_score(feats)
        if k == "random":
            return 1.0 if rng.random() < self.cfg.random_p else 0.0
        if k in ("interval", "trigreason"):
            return self._count_score(feats, para_idx, rng)
        return 0.0

    def _lr_score(self, feats: Dict[str, float]) -> float:
        missing = [f for f in self.feature_order if f not in feats]
        if missing:   # không điền 0 âm thầm: thiếu đặc trưng nghĩa là vết và cổng không cùng phiên bản
            raise KeyError(f"cổng LR: đoạn thiếu đặc trưng {missing}")
        row = [float(feats[f]) for f in self.feature_order]   # đúng thứ tự cột của gói
        if self._lr_named:      # mô hình học trên DataFrame: đưa đúng tên cột
            import pandas as pd
            x = pd.DataFrame([row], columns=self.feature_order)
        else:
            import numpy as np
            x = np.asarray([row], dtype=float)
        return float(self.model.predict_proba(x)[0, 1])

    @staticmethod
    def _event_between(prev_i: int, prev: Dict, i: int, cur: Dict) -> bool:
        """Có lần kích hoạt hoặc tìm kiếm nào giữa ranh giới được chấm trước (prev_i) và ranh giới hiện tại (i) không.

        Suy ra từ luồng của run_agent._loop (không cần truyền thêm tham số):
          (a) khi kích hoạt, run_agent ghi 'fired' = True lên dict của đoạn vừa chấm (kể cả khi truy vấn ép thất bại);
          (b) truy vấn tự phát đánh dấu 'followed_by_query' lên đoạn được ghi cuối cùng trước nó: nếu giữa hai lần chấm
              không có đoạn nào được ghi thì dấu nằm trên đoạn chấm trước;
          (c) đoạn được ghi mà không được chấm (khối dừng ở thẻ đóng truy vấn, mô hình đang viết dở truy vấn) luôn đứng
              trước một lần tìm (hoặc vòng lặp kết thúc), nên chỉ số nhảy cóc nghĩa là đã có lần tìm;
          (d) số lần tìm thật tăng, hoặc tok_since_search giảm, cũng chỉ xảy ra sau một lần tìm.
        """
        return bool(prev.get("fired") or prev.get("followed_by_query") or i > prev_i + 1
                    or cur.get("searches_before", 0) > prev.get("searches_before", 0)
                    or cur.get("tok_since_search", NO_SEARCH_TSS) < prev.get("tok_since_search", NO_SEARCH_TSS))

    def _count_score(self, feats: Dict[str, float], i: int, rng) -> float:
        """Điểm 0/1 của đối chứng chu kỳ và TrigReason, đếm theo câu hỏi kể từ lần kích hoạt / tìm kiếm gần nhất.

        interval: 1 khi số ranh giới đủ điều kiện (đoạn chưa có </think> hay \\boxed{) kể từ lần kích hoạt hoặc tìm
          kiếm gần nhất (gồm ranh giới hiện tại) đạt k. Điểm giữ 1 cho tới khi kích hoạt được, nên nếu ranh giới thứ k
          bị chặn (thời gian chờ, ...) thì ranh giới hợp lệ kế tiếp sẽ kích hoạt, không phải đợi tới 2k.
        trigreason: 1 khi cửa sổ ĐỦ W đoạn mới kể từ lần kích hoạt hoặc tìm kiếm gần nhất và mọi đoạn trong cửa sổ có
          từ do dự nhận thức (win_hedge_all). Cửa sổ của run_agent được làm rỗng sau mỗi lần tìm, nên ngay sau một lần
          tìm (và ở đoạn đầu tiên) cửa sổ chỉ có 1 đoạn và không được kích hoạt.
        """
        st = _question_state(rng)
        if st.prev_i is not None and i == st.prev_i:      # gọi lại cho cùng ranh giới: không đếm hai lần
            return st.prev_score
        if st.prev_i is None or i < st.prev_i:            # ranh giới được chấm đầu tiên của vòng lặp
            # Chưa tìm lần nào: cửa sổ giữ mọi đoạn từ đầu vòng lặp (đoạn 0..i). Đã tìm: theo (c), đoạn được chấm đầu
            # tiên sau lần tìm là đoạn đầu tiên được ghi sau lần tìm đó.
            st.n_par = i if feats.get("tok_since_search", NO_SEARCH_TSS) >= NO_SEARCH_TSS else 0
            st.n_elig = 0
        elif self._event_between(st.prev_i, st.prev_row, i, feats):
            st.n_par, st.n_elig = 0, 0
        st.n_par += 1
        if not feats.get("answered", False):
            st.n_elig += 1
        if self.cfg.kind == "interval":
            s = 1.0 if st.n_elig >= int(self.cfg.interval_k) else 0.0
        else:
            full = st.n_par >= max(1, int(self.cfg.window))   # deque của run_agent có maxlen = max(1, window)
            s = 1.0 if full and feats["win_hedge_all"] >= 0.5 else 0.0
        st.prev_i, st.prev_row, st.prev_score = i, feats, s
        return s

    def fires(self, score: float, st: Dict) -> bool:
        """(i) điểm >= ngưỡng; (ii) số lần tìm thật < giới hạn; (iii) số lần kích hoạt < max_triggers; (iv) đã qua
        cooldown token kể từ lần tìm gần nhất (đo tại ranh giới đoạn); (v) chưa có </think> hay \\boxed{."""
        if self.cfg.kind == "none":
            return False
        thr = 0.5 if self.cfg.kind in RULE_KINDS else self.cfg.tau
        return (score >= thr and st["search_count"] < st["max_search"] and st["n_trig"] < self.cfg.max_triggers
                and st["tok_since_search"] >= self.cfg.cooldown and not st["answered"])


# --- Cổng chặn truy vấn gần trùng ----------------------------------------------------------
def _char_ngrams(s: str, n_min: int = 3, n_max: int = 5) -> Counter:
    s = " " + re.sub(r"\s+", " ", s.lower()).strip() + " "
    c = Counter()
    for n in range(n_min, n_max + 1):
        for i in range(len(s) - n + 1):
            c[s[i:i + n]] += 1
    return c


def cosine(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na = math.sqrt(sum(v * v for v in a.values()))
    nb = math.sqrt(sum(v * v for v in b.values()))
    return dot / (na * nb) if na and nb else 0.0


def is_near_duplicate(query: str, previous: Sequence[str], delta: float = 0.8) -> Tuple[bool, float]:
    qa = _char_ngrams(query)
    best = 0.0
    for p in previous:
        best = max(best, cosine(qa, _char_ngrams(p)))
    return best >= delta, best


def count_fig1_words(text: str) -> Dict[str, int]:
    """Tái hiện Hình 1: số lần xuất hiện mỗi từ do dự trong một đầu ra (bỏ khối kết quả tìm kiếm)."""
    t = strip_tool_text(text)
    return {w: len(rx.findall(t)) for w, rx in FIG1_RE.items()}
