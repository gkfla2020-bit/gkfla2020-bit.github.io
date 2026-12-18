"""공용 HTTP 도우미(urllib만 사용, 재시도 포함)."""
from __future__ import annotations
import json, time, urllib.request
from datetime import datetime, timedelta, timezone

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}


def get(url: str, tries: int = 5, timeout: int = 40, headers: dict | None = None) -> bytes:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={**UA, **(headers or {})})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as e:
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"요청 실패 {url[:80]}: {last}")


def get_json(url: str, **kw):
    return json.loads(get(url, **kw).decode("utf-8"))


def now_kst() -> datetime:
    return datetime.now(timezone(timedelta(hours=9)))
