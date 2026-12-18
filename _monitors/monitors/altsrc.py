"""공식 공개 출처: 한국은행 ECOS(국내 지수·환율), 미국 세인트루이스 연준 FRED(미국 지수·금리·유가·VIX·비트코인)."""
from __future__ import annotations
import csv, io, re
from datetime import date, timedelta
from monitors import ecos, http

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}"

# key -> ("ecos", 통계표, 항목 이름 정규식, 예비 코드) 또는 ("fred", 계열 ID)
SRC = {
    "kospi": ("ecos", "802Y001", r"^(KOSPI|코스피)(지수)?$", "0001000"),
    "kosdaq": ("ecos", "802Y001", r"^(KOSDAQ|코스닥)(지수)?$", "0089000"),
    "usdkrw": ("ecos", "731Y001", r"미국\s*달러", "0000001"),
    "spx": ("fred", "SP500"), "ndx": ("fred", "NASDAQCOM"), "nky": ("fred", "NIKKEI225"),
    "wti": ("fred", "DCOILWTICO"), "ust10": ("fred", "DGS10"), "vix": ("fred", "VIXCLS"), "btc": ("fred", "CBBTCUSD"),
}


def parse_fred(txt: str) -> dict:
    out = {}
    for row in csv.reader(io.StringIO(txt)):
        if len(row) < 2 or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", row[0]):
            continue
        try:
            out[row[0]] = float(row[1])
        except ValueError:  # 휴장일은 "."
            continue
    return out


def fred(sid: str, start: date) -> dict:
    return parse_fred(http.get(FRED.format(sid=sid, start=start.isoformat()), tries=3).decode("utf-8"))


def ecos_daily(stat: str, pat: str, fallback: str, start: date, end: date) -> tuple[dict, str]:
    try:
        its = [r for r in ecos.items(stat) if r.get("CYCLE") == "D" and re.search(pat, (r.get("ITEM_NAME") or "").strip())]
    except RuntimeError:
        its = []
    code = its[0]["ITEM_CODE"] if its else fallback
    rows = ecos.series(stat, "D", f"{start:%Y%m%d}", f"{end:%Y%m%d}", code)
    return {f"{t[:4]}-{t[4:6]}-{t[6:8]}": v for t, v in rows}, f"{stat}/{code}{'' if its else ' 예비코드'}"


def history(key: str, since: str | None, today: date) -> tuple[dict, str]:
    """since(이미 가진 마지막 날)가 있으면 그 열흘 전부터만 받는다. 없으면 약 5년."""
    src = SRC.get(key)
    if not src:
        raise RuntimeError("공식 출처 없음")
    start = date.fromisoformat(since) - timedelta(days=10) if since else today - timedelta(days=5 * 365 + 10)
    if src[0] == "fred":
        d = fred(src[1], start)
        if not d:
            raise RuntimeError(f"FRED {src[1]} 빈 응답")
        return d, f"FRED {src[1]}"
    d, tag = ecos_daily(src[1], src[2], src[3], start, today)
    if not d:
        raise RuntimeError(f"ECOS {tag} 빈 응답")
    return d, f"ECOS {tag}"
