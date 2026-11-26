# nli_verifier.py
"""Verify Reason-in-Documents output against the retrieved documents (B2).

Each sentence of the refined information is a hypothesis; each chunk of the
retrieved documents is a premise. A sentence is "supported" when its maximum
entailment probability over all chunks is >= threshold.

Policies:
  log    : score only, return the refined text unchanged (faithfulness measurement)
  filter : keep supported sentences; if none remain -> NO_INFO
  drop   : keep the whole text only if the supported ratio >= threshold, else NO_INFO
"""
import re
from typing import Dict, List, Tuple

import torch
from transformers import AutoModelForSequenceClassification, AutoTokenizer

NO_INFO = "No helpful information found."
_SENT_SPLIT = re.compile(r"(?<=[.!?])\s+|(?<=[.!?])(?=[A-Z])|\n+")


def split_sentences(text: str) -> List[str]:
    parts = [p.strip(" -*\t") for p in _SENT_SPLIT.split(text or "")]
    return [p for p in parts if len(p.split()) >= 3]


def chunk_words(text: str, size: int = 200, stride: int = 150) -> List[str]:
    w = text.split()
    if len(w) <= size:
        return [text] if w else []
    return [" ".join(w[i:i + size]) for i in range(0, len(w) - size + stride, stride)]


class NLIVerifier:
    def __init__(self, model_name: str = "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli",
                 device: str = "cuda:0", threshold: float = 0.5, policy: str = "filter",
                 batch_size: int = 32):
        self.tok = AutoTokenizer.from_pretrained(model_name)
        self.model = AutoModelForSequenceClassification.from_pretrained(model_name).to(device).eval()
        if device.startswith("cuda"):
            self.model.half()
        self.device = device
        self.threshold = threshold
        self.policy = policy
        self.batch_size = batch_size
        labels = {v.lower(): k for k, v in self.model.config.id2label.items()}
        self.entail_id = next(i for l, i in labels.items() if l.startswith("entail"))

    @torch.no_grad()
    def _entail_probs(self, premises: List[str], hyps: List[str]) -> List[float]:
        probs = []
        for i in range(0, len(premises), self.batch_size):
            enc = self.tok(premises[i:i + self.batch_size], hyps[i:i + self.batch_size],
                           truncation="only_first", max_length=512, padding=True,
                           return_tensors="pt").to(self.device)
            logits = self.model(**enc).logits.float()
            probs.extend(torch.softmax(logits, -1)[:, self.entail_id].tolist())
        return probs

    def verify(self, info: str, docs: List[str]) -> Tuple[str, Dict]:
        detail = {"policy": self.policy, "n_sent": 0, "n_supported": 0, "scores": [],
                  "changed": False, "skipped": None}
        if not info or NO_INFO.lower().rstrip(".") in info.lower():
            detail["skipped"] = "no_info"
            return info, detail
        sents = split_sentences(info)
        chunks = [c for d in docs for c in chunk_words(d)]
        if not sents or not chunks:
            detail["skipped"] = "empty"
            return info, detail

        premises, hyps = [], []
        for s in sents:
            for c in chunks:
                premises.append(c)
                hyps.append(s)
        flat = self._entail_probs(premises, hyps)
        n_c = len(chunks)
        scores = [max(flat[j * n_c:(j + 1) * n_c]) for j in range(len(sents))]
        supported = [s for s, p in zip(sents, scores) if p >= self.threshold]

        detail.update(n_sent=len(sents), n_supported=len(supported),
                      scores=[round(p, 4) for p in scores])
        if self.policy == "log":
            return info, detail
        if self.policy == "filter":
            out = " ".join(supported) if supported else NO_INFO
        elif self.policy == "drop":
            out = info if len(supported) / len(sents) >= self.threshold else NO_INFO
        else:
            raise ValueError(self.policy)
        detail["changed"] = out != info
        return out, detail
