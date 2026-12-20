"""크로스에셋 리스크: 주식·환율·원자재·금리·변동성 지표를 매일 받아 수익률, 변동성, 상관, 낙폭, 위험 온도, 리스크 패리티를 계산한다."""
from __future__ import annotations
import json, os
import numpy as np
from datetime import date, timedelta
from monitors import altsrc, http, yahoo

from . import paths
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = paths.state("xasset.json")
KTB_STATE = paths.state("ktb.json")
DOCS = paths.docs("cross-asset")

# key, Yahoo 기호, 이름, 분류, 종류(price=수익률, rate=금리 %, level=지수 수준), 통화
ASSETS = [
    ("kospi", "^KS11", "코스피", "주식", "price", "KRW"),
    ("kosdaq", "^KQ11", "코스닥", "주식", "price", "KRW"),
    ("spx", "^GSPC", "S&P 500", "주식", "price", "USD"),
    ("ndx", "^IXIC", "나스닥 종합", "주식", "price", "USD"),
    ("nky", "^N225", "닛케이 225", "주식", "price", "JPY"),
    ("sx5e", "^STOXX50E", "유로스톡스 50", "주식", "price", "EUR"),
    ("hsi", "^HSI", "항셍", "주식", "price", "HKD"),
    ("usdkrw", "KRW=X", "원/달러", "환율", "price", "KRW"),
    ("gold", "GC=F", "금", "원자재", "price", "USD"),
    ("wti", "CL=F", "WTI 원유 선물", "원자재", "price", "USD"),
    ("btc", "BTC-USD", "비트코인", "가상자산", "price", "USD"),
    ("ust10", "^TNX", "미국 국채 10년", "금리", "rate", "USD"),
    ("ktb10", None, "국고채 10년", "금리", "rate", "KRW"),
    ("vix", "^VIX", "VIX", "변동성", "level", "USD"),
]
META = {a[0]: {"name": a[2], "cls": a[3], "kind": a[4], "ccy": a[5]} for a in ASSETS}
EQ = ["kospi", "kosdaq", "spx", "ndx", "nky", "sx5e", "hsi"]
WIN = 60


REQUIRED = ["kospi", "usdkrw"]  # 이 둘 중 하나라도 부족하면 페이지를 덮어쓰지 않는다(해외 자산은 받은 것만 표시)


def fetch(old: dict | None = None) -> tuple[dict, list[str]]:
    """공식 출처(ECOS·FRED)가 있는 자산은 거기서 이어 받고, 나머지만 Yahoo에 한 번씩 요청한다."""
    data, log, old = {}, [], old or {}
    src_old, src = dict(old.get("_src") or {}), {}
    today = http.now_kst().date()
    for k, sym, *_ in ASSETS:
        if sym is None:
            continue
        prev = old.get(k) or {}
        if k in altsrc.SRC or k in altsrc.ALT:
            try:
                got, tag = altsrc.history(k, max(prev) if prev else None, today)
                fam = tag.split()[0]
                if prev and src_old.get(k) not in (None, fam):
                    # 출처가 바뀌면(예: 선물 → 현물) 이어 붙이지 않고 같은 출처의 전체 이력으로 바꾼다
                    got, tag = altsrc.history(k, None, today)
                    fam, prev = tag.split()[0], {}
                data[k], src[k] = {**prev, **got}, fam
                log.append(f"{k} {tag}: {len(got)}행 받음, 누적 {len(data[k])}행")
                continue
            except Exception as e:
                log.append(f"{k} 공개 출처 실패: {str(e)[:160]}")
        try:
            rows = yahoo.closes(sym)
            data[k], src[k] = dict(rows), "Yahoo"
            log.append(f"{k} Yahoo {sym}: {len(rows)}행")
        except RuntimeError as e:
            log.append(f"{k} 실패: Yahoo {str(e)[:100]}")
    data["_src"] = {**src_old, **src}
    # 국고채 10년은 같은 실행에서 받은 ECOS 이력을 다시 쓴다
    if os.path.exists(KTB_STATE):
        h = json.load(open(KTB_STATE, encoding="utf-8"))["hist"]
        data["ktb10"] = {d: v["ktb10"] for d, v in h.items() if v.get("ktb10") is not None}
        log.append(f"ktb10 ECOS: {len(data['ktb10'])}행")
    return data, log


ALWAYS_ON = {"btc"}  # 365일 거래되는 자산


def _panel(data: dict, keys: list[str]):
    dates = sorted(set().union(*[data[k].keys() for k in keys if k in data]))
    P = np.full((len(dates), len(keys)), np.nan)
    for j, k in enumerate(keys):
        s = data.get(k, {})
        for i, d in enumerate(dates):
            v = s.get(d)
            if v is not None:
                P[i, j] = v
    return dates, P


def _ret(col: np.ndarray, kind: str) -> np.ndarray:
    """실제 관측일끼리의 일간 변화(가격은 로그수익률, 금리는 bp, 수준은 로그 변화). 관측 없는 날은 nan."""
    out = np.full(len(col), np.nan)
    idx = np.where(~np.isnan(col))[0]
    for a, b in zip(idx[:-1], idx[1:]):
        out[b] = (col[b] - col[a]) * 100 if kind == "rate" else np.log(col[b] / col[a])
    return out


def _last_before(dates, col, target):
    """target 날짜 이전(같은 날 포함) 마지막 관측값."""
    for i in range(len(dates) - 1, -1, -1):
        if dates[i] <= target and not np.isnan(col[i]):
            return col[i]
    return None


def _nancorr(a, b, min_n=20):
    m = ~np.isnan(a) & ~np.isnan(b)
    if m.sum() < min_n:
        return None
    x, y = a[m], b[m]
    if x.std() == 0 or y.std() == 0:
        return None
    return float(np.corrcoef(x, y)[0, 1])


def erc(C: np.ndarray, iters: int = 500) -> np.ndarray:
    """위험 기여가 같은 비중(롱 전용) — 순환 좌표 하강."""
    n = len(C)
    w = np.ones(n) / n
    for _ in range(iters):
        for i in range(n):
            s = C[i] @ w - C[i, i] * w[i]
            w[i] = (-s + np.sqrt(s * s + 4 * C[i, i] * (w @ C @ w) / n)) / (2 * C[i, i])
        w /= w.sum()
    return w


def build(data: dict, generated: str) -> dict:
    # 원/달러(ECOS 매매기준율)는 고시일이 실제 거래일보다 하루 늦다. 코스피·국고채와 같은 날로 맞춘다.
    cal = set(data.get("kospi") or {}) | set(data.get("ktb10") or {})
    if data.get("usdkrw") and cal:
        data = {**data, "usdkrw": altsrc.to_trade_day(data["usdkrw"], cal)}
    keys = [k for k, *_ in ASSETS if k in data and len(data[k]) > 30]
    dates, P = _panel(data, keys)
    kind = {k: META[k]["kind"] for k in keys}
    R = np.column_stack([_ret(P[:, j], kind[k]) for j, k in enumerate(keys)])
    # 비트코인은 주말·휴일에도 거래돼 마지막 날짜가 하루 앞설 수 있다. 기준일은 증시·금리·환율이 마지막으로 관측된 날로 둔다.
    mkt = [j for j, k in enumerate(keys) if k not in ALWAYS_ON]
    seen = [i for i in range(len(dates)) if mkt and np.isfinite(P[i, mkt]).any()]
    asof = dates[seen[-1]] if seen else dates[-1]
    d0 = date.fromisoformat(asof)
    refs = {"1w": (d0 - timedelta(days=7)).isoformat(), "1m": (d0 - timedelta(days=30)).isoformat(),
            "ytd": f"{d0.year - 1}-12-31", "1y": (d0 - timedelta(days=365)).isoformat()}
    board = []
    for j, k in enumerate(keys):
        col, r = P[:, j], R[:, j]
        idx = np.where(~np.isnan(col))[0]
        last_i = idx[-1]
        last = col[last_i]
        prev = col[idx[-2]] if len(idx) > 1 else None

        def chg(ref):
            if ref is None:
                return None
            return round((last - ref) * 100, 1) if kind[k] == "rate" else round((last / ref - 1) * 100, 2)
        rv = r[~np.isnan(r)]
        vol = rv[-WIN:].std(ddof=1) if len(rv) > WIN else None
        # 변동성 백분위: 지난 3년 동안의 60일 변동성 분포에서 지금 위치
        rolls = [rv[i - WIN:i].std(ddof=1) for i in range(WIN, len(rv) + 1, 5)]
        pct = float((np.array(rolls) <= vol).mean() * 100) if vol is not None and len(rolls) > 10 else None
        y1 = [col[i] for i in idx if dates[i] >= refs["1y"]]
        ann = np.sqrt(252) if kind[k] != "rate" else np.sqrt(252)
        board.append({
            "k": k, **META[k], "date": dates[last_i], "last": float(last),
            "d1": chg(prev), "w1": chg(_last_before(dates, col, refs["1w"])), "m1": chg(_last_before(dates, col, refs["1m"])),
            "ytd": chg(_last_before(dates, col, refs["ytd"])), "y1": chg(_last_before(dates, col, refs["1y"])),
            "vol": None if vol is None else float(vol * ann * (1 if kind[k] == "rate" else 100)),
            "vol_pct": pct,
            "z1": None if vol is None or np.isnan(r[last_i]) else float(r[last_i] / vol),
            "dd": None if kind[k] != "price" or META[k]["cls"] == "환율" or not y1 else float((last / max(y1) - 1) * 100),
            "hi1y": float(max(y1)) if y1 else None, "lo1y": float(min(y1)) if y1 else None,
        })

    # 1년 성과(100 기준). 달러 자산은 원화 환산도 같이
    j_fx = keys.index("usdkrw") if "usdkrw" in keys else None
    perf = {}
    start = refs["1y"]
    for j, k in enumerate(keys):
        if kind[k] != "price":
            continue
        rows = [(dates[i], P[i, j], None if j_fx is None else P[i, j_fx]) for i in range(len(dates)) if dates[i] >= start and not np.isnan(P[i, j])]
        if not rows:
            continue
        base = rows[0][1]
        perf[k] = {"local": [[d, round(v / base * 100, 2)] for d, v, _ in rows]}
        if META[k]["ccy"] == "USD" and j_fx is not None:
            fx = {}
            lastfx = None
            for i in range(len(dates)):
                if not np.isnan(P[i, j_fx]):
                    lastfx = P[i, j_fx]
                fx[dates[i]] = lastfx
            kr = [(d, v * fx[d]) for d, v, _ in rows if fx.get(d)]
            if kr:
                b2 = kr[0][1]
                perf[k]["krw"] = [[d, round(v / b2 * 100, 2)] for d, v in kr]

    # 상관행렬(최근 60일, 1년): 관측이 겹치는 날끼리
    def cmat(cal_days):
        cut = (d0 - timedelta(days=cal_days)).isoformat()  # 달력 기준으로 자른 뒤 두 자산이 모두 거래한 날만 쓴다
        m = [i for i, d in enumerate(dates) if d > cut]
        sub = R[m]
        return [[None if a == b else (lambda c: None if c is None else round(c, 3))(_nancorr(sub[:, a], sub[:, b], 15)) for b in range(len(keys))] for a in range(len(keys))]
    corr = {"keys": keys, "60d": cmat(87), "1y": cmat(365)}

    # 롤링 상관(60일): 주식-채권, 미국 주식-금리, 코스피-환율
    dn = np.array([date.fromisoformat(d).toordinal() for d in dates])

    def rolling(a, b):
        ja, jb = keys.index(a), keys.index(b)
        out = []
        for i in range(len(dates)):
            if dates[i] < refs["1y"] or np.isnan(R[i, ja]) or np.isnan(R[i, jb]):
                continue
            lo = int(np.searchsorted(dn, dn[i] - 87, side="right"))
            c = _nancorr(R[lo:i + 1, ja], R[lo:i + 1, jb], 30)
            if c is not None:
                out.append([dates[i], round(c, 3)])
        return out
    pairs = [("kospi", "ktb10", "코스피 vs 국고 10년 금리"), ("spx", "ust10", "S&P 500 vs 미 국채 10년 금리"), ("kospi", "usdkrw", "코스피 vs 원/달러")]
    rcorr = [{"a": a, "b": b, "name": nm, "data": rolling(a, b)} for a, b, nm in pairs if a in keys and b in keys]

    # 롤링 변동성(60일, 연율 %)
    rvol = {}
    for k in ("kospi", "spx", "usdkrw", "gold"):
        if k not in keys:
            continue
        j = keys.index(k)
        idx = [i for i in range(len(dates)) if not np.isnan(R[i, j])]
        series = []
        for n, i in enumerate(idx):
            if n < WIN or dates[i] < refs["1y"]:
                continue
            w = R[[idx[t] for t in range(n - WIN + 1, n + 1)], j]
            series.append([dates[i], round(float(w.std(ddof=1) * np.sqrt(252) * 100), 2)])
        rvol[k] = series

    # 위험 온도: 주식 변동성 백분위 평균과 VIX 1년 백분위의 평균(0~100)
    parts = [b["vol_pct"] for b in board if b["k"] in EQ and b["vol_pct"] is not None]
    vix = next((b for b in board if b["k"] == "vix"), None)
    vix_pct = None
    if vix:
        j = keys.index("vix")
        vv = [P[i, j] for i in range(len(dates)) if dates[i] >= refs["1y"] and not np.isnan(P[i, j])]
        vix_pct = float((np.array(vv) <= vix["last"]).mean() * 100) if vv else None
    temp = None
    if parts:
        temp = float(np.mean(parts)) if vix_pct is None else float((np.mean(parts) + vix_pct) / 2)

    # 원화 투자자 예시 포트폴리오: 코스피, S&P(원화), 국고 10년(근사), 금(원화) — 1년 공분산으로 위험 균형 비중
    # 금처럼 받지 못한 자산은 빼고 남은 자산(최소 3개)으로 계산한다
    port = None
    legs = [("kospi", "코스피"), ("spx", "S&P 500 (원화)"), ("ktb10", "국고채 10년 (근사)"), ("gold", "금 (원화)")]
    legs = [(k, nm) for k, nm in legs if k in keys]
    if len(legs) >= 3 and "usdkrw" in keys:
        jfx = keys.index("usdkrw")
        rows = []
        for i in range(len(dates)):
            if dates[i] < refs["1y"]:
                continue
            fx = 0.0 if np.isnan(R[i, jfx]) else R[i, jfx]
            row = []
            for k, _ in legs:
                j = keys.index(k)
                r = R[i, j]
                if k == "ktb10":  # 금리 변화(bp)를 듀레이션 8 근사 채권 수익률로
                    y = _last_before(dates[: i + 1], P[: i + 1, j], dates[i])
                    row.append(np.nan if np.isnan(r) or y is None else y / 100 / 252 - 8.0 * r / 1e4)
                elif k == "kospi":
                    row.append(r)
                else:  # 달러 자산은 원화로
                    row.append(r + fx if not np.isnan(r) else np.nan)
            if not any(np.isnan(row)):
                rows.append(row)
        X = np.array(rows)
        if len(X) > 120:
            n = len(legs)
            C = np.cov(X, rowvar=False) * 252
            w = erc(C)
            rc = w * (C @ w) / (w @ C @ w)
            pr = X @ w
            var95 = float(-np.percentile(pr, 5) * 100)
            cvar = float(-pr[pr <= np.percentile(pr, 5)].mean() * 100)
            eqw = np.ones(n) / n
            port = {"keys": [k for k, _ in legs], "names": [nm for _, nm in legs], "w": [float(v) for v in w], "rc": [float(v) for v in rc],
                    "vol": float(np.sqrt(w @ C @ w) * 100), "vol_eq": float(np.sqrt(eqw @ C @ eqw) * 100),
                    "rc_eq": [float(v) for v in eqw * (C @ eqw) / (eqw @ C @ eqw)], "var95": var95, "cvar95": cvar, "n": int(len(X)),
                    "ret1y": float((np.exp(np.log1p(pr).sum()) - 1) * 100)}

    out = {"generated_kst": generated, "date": asof, "keys": keys, "meta": {k: META[k] for k in keys}, "board": board,
           "perf": perf, "corr": corr, "rcorr": rcorr, "rvol": rvol, "temp": temp, "vix_pct": vix_pct, "port": port,
           "first": dates[0], "n_days": len(dates)}
    b = {x["k"]: x for x in board}
    out["summary"] = {"date": asof, "temp": None if temp is None else round(temp), "kospi_d1": b.get("kospi", {}).get("d1"),
                      "spx_d1": b.get("spx", {}).get("d1"), "usdkrw": b.get("usdkrw", {}).get("last"), "vix": b.get("vix", {}).get("last"), "generated_kst": generated,
                      # 항목마다 마지막 관측일이 다르다(기준일은 그중 가장 늦은 날). 모니터끼리 대조할 때 이 날짜로 맞춘다.
                      "field_dates": {f: b[k]["date"] for f, k in (("kospi_d1", "kospi"), ("spx_d1", "spx"), ("usdkrw", "usdkrw"), ("vix", "vix")) if k in b}}
    return out


def _clean(o):
    if isinstance(o, float):
        return None if not np.isfinite(o) else round(o, 6)
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def write(data: dict, out: dict):
    os.makedirs(os.path.join(DOCS, "data"), exist_ok=True)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(data, open(STATE, "w", encoding="utf-8"), separators=(",", ":"), sort_keys=True)
    json.dump(_clean(out), open(os.path.join(DOCS, "data", "latest.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    json.dump(_clean(out["summary"]), open(os.path.join(DOCS, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, allow_nan=False)


def run(fixture: str | None = None) -> dict:
    if fixture:
        data, generated = json.load(open(fixture, encoding="utf-8")), "fixture"
    else:
        old = json.load(open(STATE, encoding="utf-8")) if os.path.exists(STATE) else {}
        data, log = fetch(old)
        for line in log:
            print("  xasset", line)
        # 이번에 못 받은 자산은 지난번 저장분으로 채운다
        for k, v in old.items():
            if k not in data:
                data[k] = v
        miss = [k for k in REQUIRED if len(data.get(k) or {}) < 300]
        if miss:  # 핵심 자산 없이 만든 화면은 올리지 않는다(지난 화면 유지)
            raise RuntimeError("핵심 자산 이력이 부족해 갱신하지 않음: " + ", ".join(miss))
        generated = http.now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(data, generated)
    write(data, out)
    return out["summary"]
