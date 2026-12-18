"""미국 단기자금·유동성 모니터: 뉴욕 연준 공개 API만 쓴다.
기준금리(SOFR·EFFR·OBFR·TGCR·BGCR)와 분포·거래량, 정책금리 범위, 역레포(ON RRP)·상설레포 잔액,
연준 보유자산(SOMA) 구성으로 달러 단기자금이 넉넉한지 빠듯한지를 본다."""
from __future__ import annotations
import csv, json, os
from datetime import date, timedelta
import numpy as np
from monitors import http

from . import paths
STATE = paths.state("usliq.json")
DOCS = paths.docs("us-liquidity")

API = "https://markets.newyorkfed.org/api"
RATES = API + "/rates/all/search.json?startDate={a}&endDate={b}&type=rate"
RP = API + "/rp/results/search.json?startDate={a}&endDate={b}"  # 레포·역레포 모두. 응답의 operationType으로 나눈다
RP_OLD = API + "/rp/all/all/results/search.json?startDate={a}&endDate={b}"
SOMA = API + "/soma/summary.json"
RATE_KEYS = ["SOFR", "EFFR", "OBFR", "TGCR", "BGCR"]
NAME = {"SOFR": "SOFR 담보 1일", "EFFR": "연방기금 실효금리", "OBFR": "은행 간 1일(OBFR)", "TGCR": "3자 국채 레포(TGCR)", "BGCR": "일반담보 레포(BGCR)"}
SOMA_KEYS = {"total": "합계", "bills": "단기 국채", "notesbonds": "중장기 국채", "tips": "물가연동 국채", "frn": "변동금리 국채", "mbs": "MBS", "agencies": "기관채"}
BACKFILL_DAYS = 5 * 365


def _num(v):
    try:
        return float(str(v).replace(",", ""))
    except (TypeError, ValueError):
        return None


def parse_rates(j) -> dict:
    """{종류: {날짜: {r, p1, p25, p75, p99, vol, lo, hi}}}"""
    out = {}
    def walk(o):
        if isinstance(o, dict):
            if "effectiveDate" in o and "type" in o and _num(o.get("percentRate")) is not None:
                rec = {"r": _num(o["percentRate"])}
                for src, k in (("percentPercentile1", "p1"), ("percentPercentile25", "p25"), ("percentPercentile75", "p75"),
                               ("percentPercentile99", "p99"), ("volumeInBillions", "vol"), ("targetRateFrom", "lo"), ("targetRateTo", "hi")):
                    v = _num(o.get(src))
                    if v is not None:
                        rec[k] = v
                out.setdefault(str(o["type"]).upper(), {})[str(o["effectiveDate"])[:10]] = rec
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(j)
    return out


def parse_rp(j) -> dict:
    """{"rrp": {날짜: 억달러 아닌 십억달러}, "repo": {...}} — 같은 날 여러 번이면 더한다."""
    out = {"rrp": {}, "repo": {}}
    def walk(o):
        if isinstance(o, dict):
            if "operationDate" in o and "operationType" in o:
                amt = _num(o.get("totalAmtAccepted"))
                if amt is not None:
                    t = str(o["operationType"]).lower()
                    k = "rrp" if "reverse" in t else "repo" if "repo" in t else None
                    if k:
                        d = str(o["operationDate"])[:10]
                        out[k][d] = out[k].get(d, 0.0) + amt / 1e9
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(j)
    return out


def parse_soma(j) -> dict:
    """{날짜: {total, bills, ...}} 단위 십억달러."""
    out = {}
    def walk(o):
        if isinstance(o, dict):
            if "asOfDate" in o:
                row = {k: _num(o.get(k)) / 1e9 for k in SOMA_KEYS if _num(o.get(k)) is not None}
                if row.get("total"):
                    out[str(o["asOfDate"])[:10]] = row
                return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(j)
    return out


def load() -> dict:
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"rates": {}, "rrp": {}, "repo": {}, "soma": {}}


def _chunks(start: date, today: date, days: int = 365):
    a = start
    while a <= today:
        b = min(today, a + timedelta(days=days))
        yield a, b
        a = b + timedelta(days=1)


def _start(h: dict, today: date) -> date:
    return date.fromisoformat(max(h)) - timedelta(days=10) if h else today - timedelta(days=BACKFILL_DAYS)


def fetch(state: dict, today: date) -> list[str]:
    log = []
    s0 = _start(state["rates"].get("SOFR", {}), today)
    n = 0
    try:
        for a, b in _chunks(s0, today):
            for k, v in parse_rates(http.get_json(RATES.format(a=a, b=b), tries=3, timeout=40)).items():
                state["rates"].setdefault(k, {}).update(v); n += len(v)
        log.append(f"기준금리 {n}개 (SOFR 누적 {len(state['rates'].get('SOFR', {}))})")
    except RuntimeError as e:
        log.append(f"기준금리 실패: {str(e)[:120]}")
    s1 = _start(state["rrp"], today)
    try:
        n = 0
        for a, b in _chunks(s1, today):
            got = None
            for url in (RP, RP_OLD):   # 첫 경로가 거절되면(400) 예전 경로로 한 번 더
                try:
                    got = parse_rp(http.get_json(url.format(a=a, b=b), tries=2, timeout=60))
                    break
                except RuntimeError as e:
                    err = e
            if got is None:
                raise err
            for k in ("rrp", "repo"):
                state[k].update(got[k]); n += len(got[k])
        log.append(f"레포·역레포 {n}건 (역레포 누적 {len(state['rrp'])})")
    except RuntimeError as e:
        log.append(f"레포·역레포 실패: {str(e)[:120]}")
    try:
        got = parse_soma(http.get_json(SOMA, tries=3, timeout=60))
        state["soma"].update(got)
        log.append(f"SOMA {len(got)}주")
    except RuntimeError as e:
        log.append(f"SOMA 실패: {str(e)[:120]}")
    return log


def _month_turn(d: str) -> bool:
    """월말 마지막 3일과 월초 첫 2일(달력 기준). 레포 금리가 회계·세금 일정 때문에 자주 튀는 날이다."""
    x = date.fromisoformat(d)
    return (x + timedelta(days=3)).month != x.month or x.day <= 2


def _r(x, n=4):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def _before(ks: list[str], ref: str):
    i = int(np.searchsorted(ks, ref, side="right")) - 1
    return ks[i] if i >= 0 else None


def build(state: dict, generated: str) -> dict:
    R = state["rates"]
    sofr = R.get("SOFR", {})
    if len(sofr) < 120:
        raise RuntimeError(f"SOFR 이력 부족({len(sofr)}일)")
    days = sorted(sofr)
    last = days[-1]
    d0 = date.fromisoformat(last)
    refs = {"1w": (d0 - timedelta(days=7)).isoformat(), "1m": (d0 - timedelta(days=30)).isoformat(),
            "3m": (d0 - timedelta(days=91)).isoformat(), "1y": (d0 - timedelta(days=365)).isoformat()}
    # 정책금리 범위: EFFR 기록의 목표 범위를 날짜별로 이어 쓴다
    eff = R.get("EFFR", {})
    rng, cur = {}, None
    for d in sorted(set(days) | set(eff)):
        e = eff.get(d)
        if e and "lo" in e and "hi" in e:
            cur = (e["lo"], e["hi"])
        if cur and d in sofr:
            rng[d] = cur
    board = []
    for k in RATE_KEYS:
        h = R.get(k, {})
        if not h:
            continue
        ks = sorted(h)
        lv = h[ks[-1]]["r"]
        ch = {"1d": (lv - h[ks[-2]]["r"]) * 100 if len(ks) > 1 else None}
        for hz, ref in refs.items():
            p = _before(ks, ref)
            ch[hz] = (lv - h[p]["r"]) * 100 if p else None
        lo_hi = rng.get(ks[-1]) or (rng[max(rng)] if rng else None)
        pos = None
        if lo_hi and lo_hi[1] > lo_hi[0]:
            pos = (lv - lo_hi[0]) / (lo_hi[1] - lo_hi[0]) * 100
        board.append({"key": k, "name": NAME[k], "date": ks[-1], "last": lv, "vol": h[ks[-1]].get("vol"),
                      "chg": {hz: _r(v, 1) for hz, v in ch.items()}, "pos": _r(pos, 1)})
    series = {k: [[d, R[k][d]["r"]] for d in sorted(R.get(k, {}))] for k in RATE_KEYS if R.get(k)}
    dist = [[d, sofr[d].get("p1"), sofr[d].get("p25"), sofr[d].get("p75"), sofr[d].get("p99")] for d in days if "p99" in sofr[d]]
    vols = {k: [[d, R[k][d]["vol"]] for d in sorted(R.get(k, {})) if R[k][d].get("vol") is not None] for k in ("SOFR", "EFFR", "TGCR", "BGCR") if R.get(k)}
    rlo = [[d, rng[d][0], rng[d][1]] for d in days if d in rng]
    # 스프레드(bp)
    spreads = {}
    def mk(key, name, what, pairs):
        if len(pairs) < 60:
            return
        v = np.array([p[1] for p in pairs])
        idx = int(np.argmax(v))
        spreads[key] = {"name": name, "what": what, "last": float(v[-1]), "date": pairs[-1][0], "pct": float((v <= v[-1]).mean() * 100),
                        "avg1m": float(v[-21:].mean()), "max": float(v[idx]), "max_date": pairs[idx][0], "series": [[d, round(x, 1)] for d, x in pairs]}
    mk("sofr_effr", "SOFR − EFFR", "담보 레포가 무담보 연방기금보다 비싼 정도", [[d, (sofr[d]["r"] - eff[d]["r"]) * 100] for d in days if d in eff])
    mk("sofr_lo", "SOFR − 범위 하단", "역레포 금리(범위 하단) 위로 올라간 정도", [[d, (sofr[d]["r"] - rng[d][0]) * 100] for d in days if d in rng])
    mk("tail", "SOFR 99% − 중앙", "가장 비싸게 빌린 거래와 보통 거래의 차이", [[d, (sofr[d]["p99"] - sofr[d]["r"]) * 100] for d in days if "p99" in sofr[d]])
    tg = R.get("TGCR", {})
    mk("sofr_tgcr", "SOFR − TGCR", "중앙청산 포함 레포가 3자 레포보다 비싼 정도", [[d, (sofr[d]["r"] - tg[d]["r"]) * 100] for d in days if d in tg])
    # 최근 90일 SOFR가 튄 날
    cut90 = (d0 - timedelta(days=90)).isoformat()
    spikes = []
    if "sofr_lo" in spreads:
        rec = [p for p in spreads["sofr_lo"]["series"] if p[0] >= cut90]
        base = float(np.median([p[1] for p in rec])) if rec else 0
        for d, v in sorted(rec, key=lambda p: -p[1])[:5]:
            spikes.append({"date": d, "bp": v, "over": round(v - base, 1), "eom": _month_turn(d)})
    # 역레포·상설레포
    def flow(h, label):
        if not h:
            return None
        ks = sorted(h)
        lv = h[ks[-1]]
        out = {"name": label, "date": ks[-1], "last": lv, "series": [[d, round(h[d], 3)] for d in ks]}
        for hz, ref in refs.items():
            p = _before(ks, ref)
            out[hz] = _r(lv - h[p], 2) if p else None
        w = [h[d] for d in ks if d >= refs["1y"]]
        out["max1y"], out["min1y"] = (max(w), min(w)) if w else (None, None)
        out["peak"], out["peak_date"] = max((h[d], d) for d in ks)
        return out
    rrp = flow(state.get("rrp", {}), "ON RRP 잔액")
    repo = flow(state.get("repo", {}), "상설레포(SRF) 이용")
    if repo:
        rec = [p for p in repo["series"] if p[0] >= cut90]
        repo["used90"] = sum(1 for p in rec if p[1] > 0.05)
        repo["max90"] = max((p[1] for p in rec), default=0.0)
    # SOMA
    S = state.get("soma", {})
    soma = None
    if len(S) >= 5:
        ks = sorted(S)
        lv = S[ks[-1]]
        chg = {}
        for hz, wk in (("4w", 4), ("13w", 13), ("52w", 52)):
            if len(ks) > wk:
                chg[hz] = {k: _r(lv.get(k, 0) - S[ks[-1 - wk]].get(k, 0), 1) for k in SOMA_KEYS if k in lv}
        pace = None
        if len(ks) > 13:
            pace = (lv["total"] - S[ks[-14]]["total"]) / 13 * 4.345  # 월 환산
        soma = {"date": ks[-1], "last": {k: _r(v, 1) for k, v in lv.items()}, "chg": chg, "pace_m": _r(pace, 1),
                "peak": max((S[d]["total"], d) for d in ks), "names": SOMA_KEYS,
                "series": {k: [[d, round(S[d][k], 1)] for d in ks if S[d].get(k) is not None] for k in ("total", "bills", "notesbonds", "mbs", "tips")}}
    g = {b["key"]: b for b in board}
    lohi = rlo[-1][1:] if rlo else [None, None]
    summary = {"date": last, "sofr": g["SOFR"]["last"], "effr": g.get("EFFR", {}).get("last"), "range": lohi,
               "sofr_effr_bp": spreads.get("sofr_effr", {}).get("last"), "rrp_bn": rrp["last"] if rrp else None,
               "soma_tn": soma["last"]["total"] / 1000 if soma else None, "generated_kst": generated}
    return {"generated_kst": generated, "date": last, "refs": refs, "board": board, "series": series, "dist": dist, "vols": vols,
            "range": rlo, "spreads": spreads, "spikes": spikes, "rrp": rrp, "repo": repo, "soma": soma, "names": NAME,
            "n_days": len(days), "first": days[0], "summary": summary}


def _clean(o):
    if isinstance(o, float):
        return None if not np.isfinite(o) else round(o, 4)
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def write(state: dict, out: dict):
    os.makedirs(os.path.join(DOCS, "data"), exist_ok=True)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    out = _clean(out)
    json.dump(out, open(os.path.join(DOCS, "data", "latest.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    json.dump(out["summary"], open(os.path.join(DOCS, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, allow_nan=False)
    R = state["rates"]
    dates = sorted(set().union(*[R.get(k, {}).keys() for k in RATE_KEYS], state.get("rrp", {}).keys()))
    with open(os.path.join(DOCS, "data", "history.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date"] + RATE_KEYS + ["SOFR_p1", "SOFR_p99", "SOFR_vol_bn", "range_lo", "range_hi", "ON_RRP_bn", "SRF_bn"])
        for d in dates:
            s = R.get("SOFR", {}).get(d, {})
            e = R.get("EFFR", {}).get(d, {})
            w.writerow([d] + [R.get(k, {}).get(d, {}).get("r", "") for k in RATE_KEYS] +
                       [s.get("p1", ""), s.get("p99", ""), s.get("vol", ""), e.get("lo", ""), e.get("hi", ""),
                        state.get("rrp", {}).get(d, ""), state.get("repo", {}).get(d, "")])


def run(fixture: str | None = None) -> dict:
    from monitors.http import now_kst
    if fixture:
        state, gen = json.load(open(fixture, encoding="utf-8")), "fixture"
    else:
        state = load()
        for line in fetch(state, now_kst().date()):
            print("  usliq", line)
        gen = now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, gen)
    write(state, out)
    return out["summary"]
