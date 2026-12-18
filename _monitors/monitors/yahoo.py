"""Yahoo Finance 차트 API(v8, 키 없음)에서 일별 종가를 받는다. ELS 재평가와 같은 출처."""
from __future__ import annotations
import time
from datetime import datetime, timezone, timedelta
from monitors import http

URL = "https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d&includePrePost=false&events=div%2Csplits"
ALT = "https://query2.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d&includePrePost=false&events=div%2Csplits"


def history(sym: str, rng: str = "5y") -> dict:
    """{"close": {날짜: 종가}, "adj": {날짜: 수정종가}, "div": {날짜: 분배금}} — 거래소 현지 날짜, 장중 막대 제외."""
    last = None
    for u in (URL, ALT):
        try:
            j = http.get_json(u.format(sym=sym.replace("^", "%5E").replace("=", "%3D"), rng=rng), tries=1)
            r = j["chart"]["result"][0]
            off = int(r["meta"].get("gmtoffset", 0))
            day = lambda t: datetime.fromtimestamp(int(t) + off, tz=timezone.utc).date().isoformat()
            ts, cl = r.get("timestamp") or [], r["indicators"]["quote"][0].get("close") or []
            adj = (r["indicators"].get("adjclose") or [{}])[0].get("adjclose") or []
            # 장중에 받으면 마지막 막대는 아직 종가가 아니므로 버린다
            reg = (r["meta"].get("currentTradingPeriod") or {}).get("regular") or {}
            now = time.time()
            if ts and reg.get("start") and reg.get("end") and reg["start"] <= now < reg["end"] and ts[-1] >= reg["start"]:
                ts, cl, adj = ts[:-1], cl[:-1], adj[:-1]
            out = {"close": {}, "adj": {}, "div": {}}
            for i, t in enumerate(ts):
                c = cl[i] if i < len(cl) else None
                if c is None:
                    continue
                out["close"][day(t)] = float(c)
                a = adj[i] if i < len(adj) else None
                out["adj"][day(t)] = float(a if a is not None else c)
            for e in ((r.get("events") or {}).get("dividends") or {}).values():
                if e.get("amount"):
                    out["div"][day(e["date"])] = out["div"].get(day(e["date"]), 0.0) + float(e["amount"])
            return out
        except Exception as e:  # 다른 호스트로 한 번 더. 요청 제한(429)이면 거기서 멈춘다
            last = e
            if "429" in str(e):
                break
    raise RuntimeError(f"{sym}: {last}")


def closes(sym: str, rng: str = "5y") -> list[tuple[str, float]]:
    """[(현지 거래일, 수정종가)]"""
    return sorted(history(sym, rng)["adj"].items())
