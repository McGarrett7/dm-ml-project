# local_retriever.py
"""BM25 retriever over a local Wikipedia-paragraph corpus.

Replaces Bing Web Search + Jina Reader (A1). The corpus is a JSONL file with
one paragraph per line: {"id": str, "title": str, "text": str}.
`search()` returns a dict in the Bing Web Search layout so that
`bing_search.extract_relevant_info` can consume it unchanged.
"""
import json
import re
from typing import Dict, List

import bm25s

_TOKEN_RE = re.compile(r"\w+", re.UNICODE)


class LocalRetriever:
    def __init__(self, corpus_path: str):
        self.docs: List[Dict] = []
        with open(corpus_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    self.docs.append(json.loads(line))
        self.by_url = {self._url(d): d for d in self.docs}
        corpus_text = [f"{d['title']}. {d['text']}" for d in self.docs]
        corpus_tokens = bm25s.tokenize(corpus_text, stopwords="en", show_progress=False)
        self.bm25 = bm25s.BM25()
        self.bm25.index(corpus_tokens, show_progress=False)
        print(f"[LocalRetriever] indexed {len(self.docs)} paragraphs from {corpus_path}")

    @staticmethod
    def _url(doc: Dict) -> str:
        return f"local://{doc['id']}"

    def search_docs(self, query: str, top_k: int = 10) -> List[Dict]:
        if not _TOKEN_RE.search(query or ""):
            return []
        q_tokens = bm25s.tokenize([query], stopwords="en", show_progress=False)
        if len(q_tokens.ids[0]) == 0:
            return []
        k = min(top_k, len(self.docs))
        ids, scores = self.bm25.retrieve(q_tokens, k=k, show_progress=False)
        out = []
        for i, s in zip(ids[0], scores[0]):
            if s <= 0:
                continue
            d = self.docs[int(i)]
            out.append({**d, "score": float(s)})
        return out

    def search(self, query: str, top_k: int = 10) -> Dict:
        """Bing-compatible response: {'webPages': {'value': [...]}}."""
        value = []
        for d in self.search_docs(query, top_k):
            first_sent = re.split(r"(?<=[.!?])\s+", d["text"], maxsplit=1)[0]
            value.append({
                "name": d["title"],
                "url": self._url(d),
                "siteName": "Wikipedia (local)",
                "snippet": first_sent[:300],
            })
        return {"webPages": {"value": value}}

    def get_text(self, url: str) -> str:
        d = self.by_url.get(url)
        return f"{d['title']}\n{d['text']}" if d else ""
