"""국내 증시 수급 모니터: 한국은행 ECOS 주식시장(일) 802Y001.
코스피·코스닥 지수, 거래대금, 시가총액, 외국인 순매수를 이름으로 찾아 받는다. 못 찾은 항목은 건너뛰고,
통계표에 있는 항목 이름을 상태에 남겨 다음 수정 때 참고한다. 단위는 ECOS가 알려주는 단위를 그대로 쓴다."""
from __future__ import annotations
import csv, json, os, re
from datetime import date, timedelta
import numpy as np
from monitors import ecos

from . import paths
STATE = paths.state("equity.json")
DOCS = paths.docs("kr-equity")
STAT = "802Y001"
# key, 이름 정규식(공백 제거 후), 예비 코드, 표시 이름
SERIES = [
    ("kospi", r"^(KOSPI|코스피)(지수)?$", "0001000", "코스피"),
    ("kosdaq", r"^(KOSDAQ|코스닥)(지수)?$", "0089000", "코스닥"),
    ("tv_k", r"^(유가증권시장|KOSPI|코스피)?거래대금(\((유가증권시장|KOSPI|코스피)\))?$", None, "코스피 거래대금"),
    ("tv_q", r"거래대금.*(KOSDAQ|코스닥)|(KOSDAQ|코스닥).*거래대금", None, "코스닥 거래대금"),
    ("cap_k", r"^(유가증권시장|KOSPI|코스피)?시가총액(\((유가증권시장|KOSPI|코스피)\))?$", None, "코스피 시가총액"),
    ("frn_k", r"^외국인순매수(\((유가증권시장|KOSPI|코스피)\))?$|외국인.*순매수.*(유가|KOSPI|코스피)", None, "외국인 순매수 코스피"),
    ("frn_q", r"외국인.*순매수.*(KOSDAQ|코스닥)", None, "외국인 순매수 코스닥"),
]
NAME = {s[0]: s[3] for s in SERIES}
BACKFILL_DAYS = 3 * 365 + 10


def load() -> dict:
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"hist": {}, "codes": {}, "units": {}, "names_seen": []}


def pick(items, pat):
    # ECOS 이름 끝의 각주 표시(예: '거래대금(유가증권시장)1)')는 떼고 비교한다
    norm = lambda t: re.sub(r"\d+\)$", "", re.sub(r"\s+", "", t or ""))
    hit = [r for r in items if r.get("CYCLE") == "D" and re.search(pat, norm(r.get("ITEM_NAME")))]
    return hit[0] if hit else None


def fetch(state: dict, today: date) -> list[str]:
    log = []
    try:
        items = ecos.items(STAT)
    except RuntimeError as e:
        items = []
        log.append(f"항목 목록 실패: {str(e)[:80]}")
    if items:
        state["names_seen"] = sorted({re.sub(r"\s+", "", r.get("ITEM_NAME") or "") for r in items if r.get("CYCLE") == "D"})[:80]
    for k, pat, fb, _ in SERIES:
        it = pick(items, pat)
        code = it["ITEM_CODE"] if it else fb
        if not code:
            log.append(f"{k} 항목을 이름으로 못 찾음")
            continue
        state["codes"][k] = f"{STAT}/{code}" + ("" if it else " 예비코드")
        if it and it.get("UNIT_NAME"):
            state["units"][k] = it["UNIT_NAME"]
        h = state["hist"].setdefault(k, {})
        start = date.fromisoformat(max(h)) - timedelta(days=10) if h else today - timedelta(days=BACKFILL_DAYS)
        try:
            rows = ecos.series(STAT, "D", f"{start:%Y%m%d}", f"{today:%Y%m%d}", code)
        except RuntimeError as e:
            log.append(f"{k} 실패: {str(e)[:100]}")
            continue
        for t, v in rows:
            h[f"{t[:4]}-{t[4:6]}-{t[6:8]}"] = v
        log.append(f"{k} {state['codes'][k]}: {len(rows)}행 (누적 {len(h)})")
    return log


def _r(x, n=4):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def build(state: dict, generated: str) -> dict:
    H = state["hist"]
    k = H.get("kospi", {})
    days = sorted(k)
    if len(days) < 250:
        raise RuntimeError(f"코스피 이력 부족({len(days)}일)")
    last = days[-1]
    n = len(days)
    col = lambda key: np.array([H.get(key, {}).get(d, np.nan) for d in days], float)
    px = col("kospi")
    ret = np.r_[np.nan, np.diff(np.log(px))]
    d0 = date.fromisoformat(last)
    refs = {"1w": 7, "1m": 30, "3m": 91, "1y": 365}
    def idx_before(dd):
        i = int(np.searchsorted(days, (d0 - timedelta(days=dd)).isoformat(), side="right")) - 1
        return max(i, 0)
    ytd_i = max(int(np.searchsorted(days, f"{d0.year}-01-01")) - 1, 0)
    board = []
    for key in ("kospi", "kosdaq"):
        v = col(key)
        if np.isnan(v[-1]):
            continue
        ch = {"1d": (v[-1] / v[-2] - 1) * 100}
        for hz, dd in refs.items():
            ch[hz] = (v[-1] / v[idx_before(dd)] - 1) * 100
        ch["ytd"] = (v[-1] / v[ytd_i] - 1) * 100
        w = v[idx_before(365):]
        hi = np.nanmax(v)
        board.append({"key": key, "name": NAME[key], "last": float(v[-1]), "chg": {h: _r(x, 2) for h, x in ch.items()},
                      "hi52": float(np.nanmax(w)), "lo52": float(np.nanmin(w)), "dd": float((v[-1] / hi - 1) * 100), "hi_all": float(hi),
                      "hi_date": days[int(np.nanargmax(v))]})
    flows = {}
    for key in ("frn_k", "frn_q"):
        f = col(key)
        if np.isfinite(f).sum() < 60:
            continue
        f0 = np.nan_to_num(f)
        cum = np.cumsum(f0)
        streak, sgn = 0, np.sign(f0[-1])
        for x in f0[::-1]:
            if np.sign(x) == sgn and sgn != 0:
                streak += 1
            else:
                break
        s20 = f0[-20:].sum(); s60 = f0[-60:].sum()
        roll20 = np.convolve(f0, np.ones(20), "valid")
        pct20 = float((roll20 <= s20).mean() * 100)
        flows[key] = {"name": NAME[key], "unit": state.get("units", {}).get(key, ""), "last": float(f0[-1]), "sum5": float(f0[-5:].sum()), "sum20": float(s20), "sum60": float(s60),
                      "ytd": float(f0[ytd_i + 1:].sum()), "streak": int(streak * sgn), "pct20": pct20,
                      "cum": [[d, round(float(c), 1)] for d, c in zip(days, cum)], "daily": [[d, float(x)] for d, x in zip(days, f) if np.isfinite(x)]}
    # 외국인 수급과 코스피 수익률의 관계(최근 1년, 20일 합 vs 20일 수익률)
    rel = None
    if "frn_k" in flows:
        f0 = np.nan_to_num(col("frn_k"))
        a = np.convolve(f0, np.ones(20), "valid")
        r20 = np.log(px[19:] / np.r_[px[0], px[:-20]][: len(px) - 19]) * 100 if n > 40 else None
        m = min(len(a), 250)
        if r20 is not None and m > 60:
            x, y = a[-m:], r20[-m:]
            ok = np.isfinite(x) & np.isfinite(y)
            if ok.sum() > 60:
                rel = {"corr": float(np.corrcoef(x[ok], y[ok])[0, 1]), "n": int(ok.sum()),
                       "pts": [[days[-m + i], round(float(x[i]), 1), round(float(y[i]), 2)] for i in range(m) if ok[i]][::5]}
    # 거래대금 회전율(거래대금 / 시가총액, 연율 %)과 20일 평균
    turn = None
    tv, cap = col("tv_k"), col("cap_k")
    if np.isfinite(tv).sum() > 60:
        tv20 = np.convolve(np.nan_to_num(tv), np.ones(20) / 20, "valid")
        turn = {"unit": state.get("units", {}).get("tv_k", ""), "last": float(tv[np.isfinite(tv)][-1]), "avg20": float(tv20[-1]),
                "avg250": float(np.nanmean(tv[-250:])), "series": [[days[i + 19], round(float(v), 1)] for i, v in enumerate(tv20)]}
        if np.isfinite(cap).sum() > 60:
            r = tv / cap * 250 * 100
            ok = np.isfinite(r)
            turn["turn"] = [[d, round(float(x), 1)] for d, x, o in zip(days, r, ok) if o][-750:]
            turn["turn_last"] = float(r[ok][-1]) if ok.any() else None
    vol20 = np.sqrt(np.nanmean(ret[-20:] ** 2) * 252) * 100
    rv = [np.sqrt(np.nanmean(ret[i - 19:i + 1] ** 2) * 252) * 100 for i in range(20, n)]
    series = {key: [[d, float(x)] for d, x in zip(days, col(key)) if np.isfinite(x)] for key in ("kospi", "kosdaq")}
    dd_series = [[d, round(float(x / np.nanmax(px[: i + 1]) - 1) * 100, 2)] for i, (d, x) in enumerate(zip(days, px)) if np.isfinite(x)]
    fk = flows.get("frn_k", {})
    summary = {"date": last, "kospi": float(px[-1]), "kospi_d1": board[0]["chg"]["1d"] if board else None,
               "frn20": fk.get("sum20"), "frn_unit": fk.get("unit"), "streak": fk.get("streak"), "generated_kst": generated}
    return {"generated_kst": generated, "date": last, "board": board, "flows": flows, "rel": rel, "turn": turn, "series": series,
            "dd": dd_series, "vol20": float(vol20), "rv": [[days[i], round(float(v), 2)] for i, v in zip(range(20, n), rv)],
            "names": NAME, "codes": state.get("codes", {}), "missing": [k for k, *_ in SERIES if not H.get(k)],
            "n_days": n, "first": days[0], "summary": summary}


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
    keys = [k for k in NAME if state["hist"].get(k)]
    ds = sorted(set().union(*[state["hist"][k].keys() for k in keys]))
    with open(os.path.join(DOCS, "data", "history.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date"] + [NAME[k] + (f" ({state['units'][k]})" if state.get("units", {}).get(k) else "") for k in keys])
        for d in ds:
            w.writerow([d] + [state["hist"][k].get(d, "") for k in keys])


def run(fixture: str | None = None) -> dict:
    from monitors.http import now_kst
    if fixture:
        state, gen = json.load(open(fixture, encoding="utf-8")), "fixture"
    else:
        state = load()
        for line in fetch(state, now_kst().date()):
            print("  equity", line)
        gen = now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, gen)
    write(state, out)
    return out["summary"]
