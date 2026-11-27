"""Search backends thay cho Bing Web Search API (đã ngừng 11/08/2025).

Mọi backend trả về JSON có dạng giống Bing:
    {"webPages": {"value": [{"name", "url", "siteName", "datePublished", "snippet"}, ...]}}
nhờ vậy hàm `extract_relevant_info` của repo gốc dùng lại được nguyên vẹn.

Backend:
  - serper    : Google qua serper.dev (2.500 truy vấn miễn phí / tài khoản). Xoay vòng nhiều key.
  - wikipedia : MediaWiki API (miễn phí, cần User-Agent, <=200 yêu cầu/phút).
  - ddgs      : thư viện `ddgs` (không chính thức, chỉ dùng khi phát triển).
"""
from __future__ import annotations

import html
import json
import os
import re
import threading
import time
from typing import Dict, List, Optional
from urllib.parse import quote, unquote, urlparse

import requests

USER_AGENT = "SearchO1-Reproduction/1.0 (course project) python-requests"
_WIKI_CONTACT = None   # email/URL liên hệ cho Wikimedia; nạp từ keys.json (trường "wiki_contact"), không ghi trong mã


def set_wiki_contact(contact: Optional[str]):
    global _WIKI_CONTACT
    _WIKI_CONTACT = (contact or "").strip() or None


def wiki_user_agent() -> str:
    """User-Agent theo chính sách Wikimedia: <tên>/<phiên bản> (<liên hệ>) <thư viện>/<phiên bản>.
    Có liên hệ hợp lệ thì được ~200 yêu cầu/phút; không có thì chỉ ~10 yêu cầu/phút (HTTP 429)."""
    contact = _WIKI_CONTACT or os.environ.get("WIKI_CONTACT")
    if contact:
        return f"SearchO1-Reproduction/1.0 ({contact}) python-requests/{requests.__version__}"
    return USER_AGENT

# Trang web có thể làm lộ đáp án của bộ đánh giá (issue #38 của repo gốc).
BLOCKED_SUBSTRINGS = (
    "huggingface.co/datasets",
    "hf.co/datasets",
    "artofproblemsolving.com",
    "paperswithcode.com",
    "github.com/idavidrein/gpqa",
    "kaggle.com/datasets",
    "kaggle.com/competitions",
)


def is_blocked(url: str) -> bool:
    u = (url or "").lower()
    return any(b in u for b in BLOCKED_SUBSTRINGS)


class _RateLimiter:
    """Giới hạn số yêu cầu mỗi giây (an toàn đa luồng)."""

    def __init__(self, min_interval: float):
        self.min_interval = min_interval
        self._lock = threading.Lock()
        self._last = 0.0

    def wait(self):
        with self._lock:
            now = time.monotonic()
            delay = self._last + self.min_interval - now
            if delay > 0:
                time.sleep(delay)
            self._last = time.monotonic()


_WIKI_LIMITER = _RateLimiter(0.4)    # ~150 yêu cầu/phút/tiến trình, dưới ngưỡng 200 khi có liên hệ
_SERPER_LIMITER = _RateLimiter(0.05)


def _bing_shape(values: List[Dict]) -> Dict:
    return {"webPages": {"value": values}}


# ----------------------------------------------------------------------------- serper
class SerperKeyPool:
    """Xoay vòng các key Serper; key hết hạn mức (HTTP 400/401/403/429) bị loại."""

    def __init__(self, keys: List[str]):
        self.keys = [k for k in keys if k]
        self.idx = 0
        self.dead = set()
        self._lock = threading.Lock()

    def current(self) -> Optional[str]:
        with self._lock:
            alive = [k for k in self.keys if k not in self.dead]
            if not alive:
                return None
            return alive[self.idx % len(alive)]

    def kill(self, key: str):
        with self._lock:
            self.dead.add(key)


def serper_search(query: str, pool: SerperKeyPool, num: int = 10, gl: str = "us", hl: str = "en",
                  timeout: int = 20, retries: int = 3) -> Dict:
    last_err = None
    for attempt in range(retries + len(pool.keys)):
        key = pool.current()
        if key is None:
            raise RuntimeError("Serper: không còn key hợp lệ (hết hạn mức?)")
        _SERPER_LIMITER.wait()
        try:
            r = requests.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": key, "Content-Type": "application/json"},
                data=json.dumps({"q": query, "num": num, "gl": gl, "hl": hl}),
                timeout=timeout,
            )
            if r.status_code in (400, 401, 403) and ("credit" in r.text.lower() or "key" in r.text.lower()):
                pool.kill(key)
                last_err = f"key bị loại: HTTP {r.status_code} {r.text[:120]}"
                continue
            if r.status_code == 429:
                time.sleep(2 ** min(attempt, 4))
                continue
            r.raise_for_status()
            data = r.json()
            values = []
            for it in data.get("organic", []):
                url = it.get("link", "")
                if not url or is_blocked(url):
                    continue
                values.append({
                    "name": it.get("title", ""),
                    "url": url,
                    "siteName": urlparse(url).netloc,
                    "datePublished": it.get("date", "") or "",
                    "snippet": it.get("snippet", "") or "",
                })
            return _bing_shape(values[:num])
        except requests.RequestException as e:  # mạng chập chờn: thử lại
            last_err = str(e)
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Serper thất bại: {last_err}")


# -------------------------------------------------------------------------- wikipedia
_TAG_RE = re.compile(r"<[^>]+>")


def _wiki_get(params: Dict, lang: str = "en", timeout: int = 20, retries: int = 4) -> Dict:
    url = f"https://{lang}.wikipedia.org/w/api.php"
    params = {**params, "format": "json", "formatversion": 2}
    err = None
    for attempt in range(retries + 2):
        _WIKI_LIMITER.wait()
        try:
            r = requests.get(url, params=params, headers={"User-Agent": wiki_user_agent()}, timeout=timeout)
            if r.status_code == 429:
                err = f"HTTP 429 (lần {attempt + 1})"
                try:
                    wait = float(r.headers.get("Retry-After", ""))
                except ValueError:
                    wait = 5.0 * (attempt + 1)
                time.sleep(min(60.0, max(2.0, wait)))
                continue
            r.raise_for_status()
            return r.json()
        except requests.RequestException as e:
            err = e
            time.sleep(1.5 * (attempt + 1))
    raise RuntimeError(f"Wikipedia API thất bại: {err}")


def wikipedia_search(query: str, num: int = 10, lang: str = "en") -> Dict:
    data = _wiki_get({"action": "query", "list": "search", "srsearch": query, "srlimit": num,
                      "srprop": "snippet|timestamp", "utf8": 1}, lang=lang)
    values = []
    for it in data.get("query", {}).get("search", []):
        title = it.get("title", "")
        url = f"https://{lang}.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
        snippet = html.unescape(_TAG_RE.sub("", it.get("snippet", "")))
        values.append({"name": title, "url": url, "siteName": f"{lang}.wikipedia.org",
                       "datePublished": (it.get("timestamp", "") or "").split("T")[0], "snippet": snippet})
    return _bing_shape(values)


def is_wikipedia_url(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    return host.endswith("wikipedia.org") and "/wiki/" in url


def wikipedia_page_text(url: str, max_chars: int = 50000) -> str:
    """Lấy toàn văn (plain text) của một trang Wikipedia qua API extracts."""
    parsed = urlparse(url)
    lang = parsed.netloc.split(".")[0] or "en"
    title = unquote(parsed.path.split("/wiki/", 1)[1]).replace("_", " ")
    data = _wiki_get({"action": "query", "prop": "extracts", "explaintext": 1, "redirects": 1,
                      "titles": title}, lang=lang)
    pages = data.get("query", {}).get("pages", [])
    if not pages or "extract" not in pages[0]:
        raise RuntimeError(f"Không lấy được nội dung Wikipedia cho {title}")
    return pages[0]["extract"][:max_chars]


# ------------------------------------------------------------------------------- ddgs
def ddgs_search(query: str, num: int = 10) -> Dict:
    from ddgs import DDGS  # import muộn: chỉ cần khi dùng backend này
    hits = DDGS().text(query, region="us-en", max_results=num) or []
    values = []
    for h in hits:
        url = h.get("href", "")
        if not url or is_blocked(url):
            continue
        values.append({"name": h.get("title", ""), "url": url, "siteName": urlparse(url).netloc,
                       "datePublished": "", "snippet": h.get("body", "")})
    return _bing_shape(values)


# ------------------------------------------------------------------------- dispatcher
class SearchClient:
    def __init__(self, engine: str, serper_keys: Optional[List[str]] = None, num: int = 10):
        self.engine = engine
        self.num = num
        self.pool = SerperKeyPool(serper_keys or [])
        self.n_calls = 0
        if engine == "serper" and not self.pool.keys:
            raise ValueError("Cần ít nhất một Serper API key (--keys_file hoặc biến môi trường SERPER_API_KEY)")

    def search(self, query: str) -> Dict:
        self.n_calls += 1
        if self.engine == "serper":
            return serper_search(query, self.pool, num=self.num)
        if self.engine == "wikipedia":
            return wikipedia_search(query, num=self.num)
        if self.engine == "ddgs":
            return ddgs_search(query, num=self.num)
        raise ValueError(f"Backend không hỗ trợ: {self.engine}")


def load_keys_file(keys_file: Optional[str]) -> Dict:
    if keys_file and os.path.exists(keys_file):
        with open(keys_file, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    return {}


def configure_from_keys(keys_file: Optional[str]):
    """Nạp thông tin liên hệ Wikimedia (nếu có) từ keys.json."""
    set_wiki_contact(load_keys_file(keys_file).get("wiki_contact"))


def load_serper_keys(keys_file: Optional[str]) -> List[str]:
    keys: List[str] = []
    env = os.environ.get("SERPER_API_KEY")
    if env:
        keys += [k.strip() for k in env.split(",") if k.strip()]
    if keys_file and os.path.exists(keys_file):
        with open(keys_file, "r", encoding="utf-8-sig") as f:  # chấp nhận file có BOM (Notepad/PowerShell)
            data = json.load(f)
        val = data.get("serper", [])
        keys += [val] if isinstance(val, str) else list(val)
    # bỏ trùng, giữ thứ tự
    seen, out = set(), []
    for k in keys:
        if k and k not in seen:
            seen.add(k)
            out.append(k)
    return out
