"""공식 공개 출처: 한국은행 ECOS(국내 지수·환율), 미 재무부(국채 금리), 뉴욕 연준(SOFR·EFFR),
세인트루이스 연준 FRED(미국 지수·유가·VIX·비트코인·신용 스프레드·달러지수).
FRED가 응답하지 않으면 지수는 Cboe·닛케이, VIX는 Cboe, 비트코인은 Coinbase의 공개 자료로 대신 받는다.

FRED 그래프 CSV는 GitHub Actions 러너에서 응답하지 않을 때가 있다. 한 번 시간이 초과되면
그 실행에서는 FRED를 다시 부르지 않는다. FRED_KEY 환경변수(무료 공식 API 키)가 있으면 공식 API를 쓴다."""
from __future__ import annotations
import csv, io, json, os, re
from datetime import date, timedelta
from monitors import ecos, http

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}&cosd={start}"
FRED_API = "https://api.stlouisfed.org/fred/series/observations?series_id={sid}&api_key={key}&file_type=json&observation_start={start}"
TSY = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/{y}/all"
       "?type={t}&field_tdr_date_value={y}&page&_format=csv")
NYFED = "https://markets.newyorkfed.org/api/rates/all/search.json?startDate={a}&endDate={b}&type=rate"
_down = set()  # 이번 실행에서 응답하지 않은 출처

# key -> ("ecos", 통계표, 항목 이름 정규식, 예비 코드) 또는 ("fred", 계열 ID)
SRC = {
    "kospi": ("ecos", "802Y001", r"^(KOSPI|코스피)(지수)?$", "0001000"),
    "kosdaq": ("ecos", "802Y001", r"^(KOSDAQ|코스닥)(지수)?$", "0089000"),
    "usdkrw": ("ecos", "731Y001", r"미국\s*달러", "0000001"),
    "spx": ("fred", "SP500"), "ndx": ("fred", "NASDAQCOM"), "nky": ("fred", "NIKKEI225"),
    "wti": ("fred", "DCOILWTICO"), "ust10": ("treasury", "y10"), "vix": ("fred", "VIXCLS"), "btc": ("fred", "CBBTCUSD"),
}


# 주 출처가 실패하면 차례로 시도하는 열쇠 없는 공개 출처
# cboe: Cboe가 공개하는 지수 일별 이력 CSV(VIX), coinbase: Coinbase Exchange 공개 시세 API의 일봉(BTC-USD)
# (Stooq 일별 CSV는 2026-12-18 실행에서 모든 종목이 빈 응답이라 뺐다)
CBOE = "https://cdn.cboe.com/api/global/us_indices/daily_prices/{sym}_History.csv"
COINBASE = "https://api.exchange.coinbase.com/products/{sym}/candles?granularity=86400&start={s}&end={e}"
# cboeidx: Cboe 지연 시세 차트의 일별 이력(JSON, S&P 500 지수. 나스닥은 화면이 종합지수라 대신하지 않는다), nikkei: 닛케이 공식 일별 CSV(닛케이225)
CBOE_IDX = "https://cdn.cboe.com/api/global/delayed_quotes/charts/historical/_{sym}.json"
NIKKEI = "https://indexes.nikkei.co.jp/nkave/historical/nikkei_stock_average_daily_jp.csv"
ALT = {
    "vix": [("cboe", "VIX")],
    "btc": [("coinbase", "BTC-USD")],
    "spx": [("cboeidx", "SPX")],
    "nky": [("nikkei", "N225")],
}
SRC_NAME = {"cboe": "Cboe", "coinbase": "Coinbase", "cboeidx": "Cboe", "nikkei": "닛케이"}


def parse_cboe_json(j) -> dict:
    """Cboe 지연 시세 차트 이력: {"data": [{"date": "YYYY-MM-DD", "close": ...}, ...]}. 종가만 쓴다."""
    rows = j.get("data") if isinstance(j, dict) else j
    out = {}
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict):
            continue
        d = str(r.get("date") or "")[:10]
        try:
            v = float(r.get("close"))
        except (TypeError, ValueError):
            continue
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) and v > 0:
            out[d] = v
    return out


def parse_nikkei(raw: bytes) -> dict:
    """닛케이 공식 CSV: 첫 열 날짜(YYYY/MM/DD), 둘째 열 종가. Shift-JIS로 오며 끝에 안내문 줄이 붙는다."""
    for enc in ("utf-8-sig", "cp932"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    else:
        return {}
    out = {}
    for r in csv.reader(io.StringIO(txt)):
        if len(r) < 2:
            continue
        m = re.fullmatch(r"(\d{4})[/.-](\d{1,2})[/.-](\d{1,2})", r[0].strip())
        if not m:
            continue
        try:
            v = float(r[1].replace(",", ""))
        except ValueError:
            continue
        out[f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}"] = v
    return out


def parse_cboe(txt: str) -> dict:
    """Cboe 지수 이력: DATE,OPEN,HIGH,LOW,CLOSE (날짜는 MM/DD/YYYY). 종가만 쓴다."""
    rows = list(csv.reader(io.StringIO(txt.lstrip("\ufeff"))))
    if not rows:
        return {}
    head = [h.strip().upper() for h in rows[0]]
    if "DATE" not in head or "CLOSE" not in head:
        return {}
    di, ci = head.index("DATE"), head.index("CLOSE")
    out = {}
    for r in rows[1:]:
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", (r[di] if len(r) > di else "").strip())
        if not m:
            continue
        try:
            out[f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"] = float(r[ci])
        except (IndexError, ValueError):
            continue
    return out


def parse_coinbase(raw) -> dict:
    """Coinbase 일봉: [[unix초, 저가, 고가, 시가, 종가, 거래량], ...] (최근 것이 앞). 종가만, UTC 날짜로."""
    from datetime import datetime, timezone
    out = {}
    if not isinstance(raw, list):
        return out
    for r in raw:
        try:
            t, close = int(r[0]), float(r[4])
        except (TypeError, ValueError, IndexError):
            continue
        if close > 0:
            out[datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d")] = close
    return out


def coinbase(sym: str, start: date, today: date) -> dict:
    """한 번에 300개까지 주므로 290일씩 나눠 받는다."""
    out, s = {}, start
    while s <= today:
        e = min(s + timedelta(days=289), today)
        out.update(parse_coinbase(http.get_json(COINBASE.format(sym=sym, s=s.isoformat(), e=e.isoformat()), tries=2, timeout=30)))
        s = e + timedelta(days=1)
    return out


def alt(kind: str, sym: str, start: date, today: date | None = None) -> dict:
    if kind in _down:
        raise RuntimeError(f"{kind}가 이번 실행에서 응답하지 않아 건너뜀")
    try:
        if kind == "cboe":
            d = parse_cboe(http.get(CBOE.format(sym=sym), tries=2, timeout=30).decode("utf-8", "replace"))
        elif kind == "coinbase":
            d = coinbase(sym, start, today or date.today())
        elif kind == "cboeidx":
            d = parse_cboe_json(http.get_json(CBOE_IDX.format(sym=sym), tries=2, timeout=30))
        elif kind == "nikkei":
            d = parse_nikkei(http.get(NIKKEI, tries=2, timeout=30))
        else:
            raise RuntimeError(f"모르는 출처 {kind}")
    except RuntimeError as e:
        if "timed out" in str(e) or "timeout" in str(e).lower():
            _down.add(kind)
        raise
    d = {k: v for k, v in d.items() if k >= start.isoformat()}
    if not d:
        raise RuntimeError(f"{kind} {sym} 빈 응답")
    return d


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
    key = os.environ.get("FRED_KEY", "").strip()
    if key:
        j = json.loads(http.get(FRED_API.format(sid=sid, key=key, start=start.isoformat()), tries=3).decode("utf-8"))
        out = {}
        for o in j.get("observations", []):
            try:
                out[o["date"]] = float(o["value"])
            except (KeyError, ValueError):
                continue
        return out
    if "fred" in _down:
        raise RuntimeError("FRED가 이번 실행에서 응답하지 않아 건너뜀")
    try:
        return parse_fred(http.get(FRED.format(sid=sid, start=start.isoformat()), tries=2, timeout=30).decode("utf-8"))
    except RuntimeError as e:
        if "timed out" in str(e) or "timeout" in str(e).lower():
            _down.add("fred")
        raise


TSY_COLS = {"1 mo": "m1", "3 mo": "m3", "6 mo": "m6", "1 yr": "y1", "2 yr": "y2", "3 yr": "y3", "5 yr": "y5",
            "7 yr": "y7", "10 yr": "y10", "20 yr": "y20", "30 yr": "y30"}
TSY_REAL = {"5 yr": "r5", "7 yr": "r7", "10 yr": "r10", "20 yr": "r20", "30 yr": "r30"}


def parse_treasury(txt: str, cols: dict) -> dict:
    """미 재무부 CSV: Date 열은 MM/DD/YYYY, 만기 열 이름은 '10 Yr'(실질은 '10 YR')."""
    rows = list(csv.reader(io.StringIO(txt.lstrip("\ufeff"))))
    if not rows:
        return {}
    head = [h.strip().strip('"').lower() for h in rows[0]]
    if "date" not in head:
        return {}
    di = head.index("date")
    idx = {cols[h]: i for i, h in enumerate(head) if h in cols}
    out = {}
    for r in rows[1:]:
        m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", (r[di] if len(r) > di else "").strip())
        if not m:
            continue
        d = f"{m.group(3)}-{m.group(1)}-{m.group(2)}"
        for k, i in idx.items():
            try:
                out.setdefault(d, {})[k] = float(r[i])
            except (IndexError, ValueError):
                continue
    return out


def treasury(start: date, today: date, real: bool = False) -> dict:
    """연도별로 받는다(전체 기간 한 번에 받는 주소는 막혀 있다)."""
    t = "daily_treasury_real_yield_curve" if real else "daily_treasury_yield_curve"
    out = {}
    for y in range(start.year, today.year + 1):
        txt = http.get(TSY.format(y=y, t=t), tries=3, timeout=40).decode("utf-8", "replace")
        for d, v in parse_treasury(txt, TSY_REAL if real else TSY_COLS).items():
            if d >= start.isoformat():
                out[d] = v
    return out


def parse_nyfed(j) -> dict:
    """뉴욕 연준 기준금리 JSON에서 {종류: {날짜: %}}. 목록 안 effectiveDate·type·percentRate만 쓴다."""
    out = {}
    def walk(o):
        if isinstance(o, dict):
            if "effectiveDate" in o and "type" in o and o.get("percentRate") is not None:
                try:
                    out.setdefault(str(o["type"]).upper(), {})[o["effectiveDate"][:10]] = float(o["percentRate"])
                except (TypeError, ValueError):
                    pass
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(j)
    return out


def nyfed(start: date, today: date) -> dict:
    out = {}
    a = start
    while a <= today:
        b = min(today, a + timedelta(days=365))
        j = json.loads(http.get(NYFED.format(a=a.isoformat(), b=b.isoformat()), tries=3, timeout=40).decode("utf-8"))
        for k, v in parse_nyfed(j).items():
            out.setdefault(k, {}).update(v)
        a = b + timedelta(days=1)
    return out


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
    start = date.fromisoformat(since) - timedelta(days=10) if since else today - timedelta(days=5 * 365 + 10)
    errs = []
    if key in SRC:
        try:
            return _primary(key, start, today)
        except Exception as e:
            errs.append(str(e)[:80])
    for kind, sym in ALT.get(key, []):
        try:
            return alt(kind, sym, start, today), f"{SRC_NAME.get(kind, kind)} {sym}"
        except Exception as e:
            errs.append(f"{kind} {sym}: {str(e)[:160]}")
    raise RuntimeError(" / ".join(errs) or "출처 없음")


def _primary(key: str, start: date, today: date) -> tuple[dict, str]:
    src = SRC[key]
    if src[0] == "treasury":
        d = {k: v[src[1]] for k, v in treasury(start, today).items() if src[1] in v}
        if not d:
            raise RuntimeError("미 재무부 빈 응답")
        return d, "미 재무부"
    if src[0] == "fred":
        d = fred(src[1], start)
        if not d:
            raise RuntimeError(f"FRED {src[1]} 빈 응답")
        return d, f"FRED {src[1]}"
    d, tag = ecos_daily(src[1], src[2], src[3], start, today)
    if not d:
        raise RuntimeError(f"ECOS {tag} 빈 응답")
    return d, f"ECOS {tag}"


def to_trade_day(h: dict, cal) -> dict:
    """ECOS 731Y001(매매기준율)은 고시일 D에 전 영업일 서울 외환시장의 평균 환율을 적는다.
    같은 날 마감한 코스피·국고채와 하루 단위로 묶을 때는 cal(국내 거래일 목록)에서 D 바로 앞 날짜로 옮긴다.
    cal에 D보다 앞선 날이 없으면 버린다. 같은 거래일로 두 고시일이 몰리면 늦은 고시일 값을 쓴다."""
    import bisect
    cal = sorted(set(cal))
    out = {}
    for d in sorted(h):
        i = bisect.bisect_left(cal, d)
        if i > 0:
            out[cal[i - 1]] = h[d]
    return out
