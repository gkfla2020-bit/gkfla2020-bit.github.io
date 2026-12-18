"""미국 금리·신용 모니터: 국채 명목·실질 금리는 미 재무부, SOFR·EFFR은 뉴욕 연준에서 받는다.
기대인플레이션은 명목 − 실질(브레이크이븐)로 계산한다. 회사채 스프레드와 달러지수는 FRED에서만 받을 수 있어
FRED가 응답하지 않으면 그 부분만 비운다. 재무부·뉴욕 연준이 실패하면 같은 계열을 FRED에서 다시 시도한다."""
from __future__ import annotations
import csv, json, os, time
from datetime import date, timedelta
import numpy as np
from monitors import altsrc, http, curve as model

from . import paths
STATE = paths.state("usrates.json")
DOCS = paths.docs("us-rates")

# key, FRED 계열, 이름, 만기(년, 국채만), 단위(pct=%, oas=% → bp로 표시, idx=지수)
SERIES = [
    ("m1", "DGS1MO", "국채 1개월", 1 / 12, "pct"), ("m3", "DGS3MO", "국채 3개월", 0.25, "pct"), ("m6", "DGS6MO", "국채 6개월", 0.5, "pct"),
    ("y1", "DGS1", "국채 1년", 1, "pct"), ("y2", "DGS2", "국채 2년", 2, "pct"), ("y3", "DGS3", "국채 3년", 3, "pct"),
    ("y5", "DGS5", "국채 5년", 5, "pct"), ("y7", "DGS7", "국채 7년", 7, "pct"), ("y10", "DGS10", "국채 10년", 10, "pct"),
    ("y20", "DGS20", "국채 20년", 20, "pct"), ("y30", "DGS30", "국채 30년", 30, "pct"),
    ("ff", "DFF", "연방기금 실효금리", None, "pct"), ("sofr", "SOFR", "SOFR", None, "pct"),
    ("r5", "DFII5", "5년 실질금리(TIPS)", None, "pct"), ("r10", "DFII10", "10년 실질금리(TIPS)", None, "pct"),
    ("be10", None, "10년 기대인플레이션(명목−실질)", None, "pct"), ("f5y5", None, "5년 뒤 5년 기대인플레이션", None, "pct"),
    ("ig", "BAMLC0A0CM", "투자등급 회사채 스프레드", None, "oas"), ("bbb", "BAMLC0A4CBBB", "BBB 회사채 스프레드", None, "oas"),
    ("hy", "BAMLH0A0HYM2", "하이일드 스프레드", None, "oas"), ("usd", "DTWEXBGS", "달러지수(광의, 무역가중)", None, "idx"),
]
NAME = {s[0]: s[2] for s in SERIES}
TENOR = {s[0]: s[3] for s in SERIES if s[3] is not None}
UST = list(TENOR)
KIND = {s[0]: s[4] for s in SERIES}
BACKFILL_DAYS = 6 * 365


def load() -> dict:
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"hist": {}}


def _since(hist: dict, k: str, today: date) -> date:
    have = [d for d, v in hist.items() if v.get(k) is not None]
    return date.fromisoformat(max(have)) - timedelta(days=14) if have else today - timedelta(days=BACKFILL_DAYS)


def _put(hist: dict, k: str, got: dict):
    for d, v in got.items():
        hist.setdefault(d, {})[k] = v


def fetch(state: dict, today: date) -> list[str]:
    hist, log, done = state["hist"], [], set()
    # 1) 미 재무부: 명목·실질 국채 금리
    for real, keys in ((False, UST), (True, ["r5", "r10"])):
        try:
            got = altsrc.treasury(_since(hist, keys[-1], today), today, real=real)
            for d, row in got.items():
                for k, v in row.items():
                    if k in keys:
                        hist.setdefault(d, {})[k] = v
            done.update(keys)
            log.append(f"재무부 {'실질' if real else '명목'}: {len(got)}일")
        except Exception as e:
            log.append(f"재무부 {'실질' if real else '명목'} 실패: {str(e)[:100]}")
    # 2) 뉴욕 연준: EFFR, SOFR
    try:
        got = altsrc.nyfed(min(_since(hist, "ff", today), _since(hist, "sofr", today)), today)
        for k, t in (("ff", "EFFR"), ("sofr", "SOFR")):
            if got.get(t):
                _put(hist, k, got[t]); done.add(k)
        log.append(f"뉴욕 연준: EFFR {len(got.get('EFFR', {}))}일, SOFR {len(got.get('SOFR', {}))}일")
    except Exception as e:
        log.append(f"뉴욕 연준 실패: {str(e)[:100]}")
    # 3) FRED: 신용 스프레드·달러지수, 그리고 위에서 못 받은 계열
    for k, sid, *_ in SERIES:
        if not sid or k in done:
            continue
        try:
            got = altsrc.fred(sid, _since(hist, k, today))
        except Exception as e:
            log.append(f"{k} FRED {sid} 실패: {str(e)[:80]}")
            continue
        _put(hist, k, got)
        log.append(f"{k} FRED {sid}: {len(got)}행")
        time.sleep(0.4)
    derive(hist)
    return log


def derive(hist: dict):
    """브레이크이븐: 10년 = 명목 10년 − 실질 10년, 5년 뒤 5년 = 2×10년 BEI − 5년 BEI."""
    for d, v in hist.items():
        if v.get("y10") is not None and v.get("r10") is not None:
            v["be10"] = round(v["y10"] - v["r10"], 4)
            if v.get("y5") is not None and v.get("r5") is not None:
                v["f5y5"] = round(2 * v["be10"] - (v["y5"] - v["r5"]), 4)


def _pct_rank(vals: list[float], x: float) -> float | None:
    return float((np.array(vals) <= x).mean() * 100) if vals else None


def build(state: dict, generated: str) -> dict:
    hist = state["hist"]
    # 기준일: 2년·10년 국채가 모두 있는 마지막 날. 표와 차트는 국채 거래일만 쓴다
    tdates = [d for d in sorted(hist) if hist[d].get("y2") is not None and hist[d].get("y10") is not None]
    if not tdates:
        raise RuntimeError("미국 국채 2년·10년 데이터가 없습니다")
    last = tdates[-1]
    # 정책금리·신용 등은 국채와 고시일이 조금 달라, 국채 거래일 기준으로 그날까지 마지막 값을 쓴다
    allk = [s[0] for s in SERIES]
    view, carry = {}, {}
    for d in sorted(hist):
        for k, v in hist[d].items():
            if v is not None:
                carry[k] = (d, v)
        if hist[d].get("y10") is not None and hist[d].get("y2") is not None:
            view[d] = {k: v for k, (dd, v) in carry.items() if (date.fromisoformat(d) - date.fromisoformat(dd)).days <= 7}
    dates = sorted(view)
    ch = model.changes(view, allk, last)
    keys = [k for k in UST if view[last].get(k) is not None]
    tau = [TENOR[k] for k in keys]
    y = [view[last][k] for k in keys]
    fit = model.ns_fit(tau, y)
    grid = [round(1 / 12 + 0.25 * i, 4) for i in range(0, 120)]

    def curve_at(d):
        if not d:
            return None
        ks = [k for k in UST if view[d].get(k) is not None]
        return {"date": d, "pts": [[TENOR[k], view[d][k]] for k in ks]}

    def series(k, n=780):
        return [[d, view[d][k]] for d in dates if view[d].get(k) is not None][-n:]

    def spread(a, b, n=780, mult=100):
        return [[d, round((view[d][a] - view[d][b]) * mult, 1)] for d in dates if view[d].get(a) is not None and view[d].get(b) is not None][-n:]

    # 신용 스프레드: bp, 받은 이력 안 백분위
    credit = {}
    for k in ("ig", "bbb", "hy"):
        s = [[d, round(v * 100, 1)] for d, v in series(k, 100000)]
        if not s:
            continue
        vals = [v for _, v in s]
        now = vals[-1]
        y1 = [v for d, v in s if d >= ch["ref"]["1y"]] if ch["ref"]["1y"] else vals
        credit[k] = {"name": NAME[k], "series": s[-780:], "last": now, "pct": _pct_rank(vals, now), "since": s[0][0],
                     "lo1y": min(y1), "hi1y": max(y1), "d1": ch["bp"][k]["1d"], "m1": ch["bp"][k]["1m"], "y1": ch["bp"][k]["1y"]}  # %의 변화×100 = bp
    # 역전: 10년−3개월이 음수인 연속 날짜와 마지막 부호 전환일
    s103 = spread("y10", "m3", 100000)
    inv = None
    if s103:
        sign = s103[-1][1] < 0
        i = len(s103) - 1
        while i > 0 and (s103[i - 1][1] < 0) == sign:
            i -= 1
        inv = {"inverted": sign, "since": s103[i][0], "days": len(s103) - i, "now": s103[-1][1]}
    # 10년 금리 분해: 실질금리 + 기대인플레이션 (+ 나머지)
    dec = [[d, view[d]["y10"], view[d].get("r10"), view[d].get("be10")] for d in dates if view[d].get("r10") is not None and view[d].get("be10") is not None][-780:]
    pca_keys = [k for k in ("y1", "y2", "y3", "y5", "y7", "y10", "y20", "y30") if view[last].get(k) is not None]
    cur = lambda k: view[last].get(k)
    # 2년 금리와 정책금리 차이: 음수면 시장이 앞으로 2년 동안 금리 인하를 더 많이 반영
    out = {
        "generated_kst": generated, "date": last, "source": "미 재무부 · 뉴욕 연준 · FRED",
        "labels": NAME, "tenor": TENOR, "kind": KIND,
        "today": {k: cur(k) for k in allk}, "changes": ch,
        "curve": {"pts": [[t, v] for t, v in zip(tau, y)], "past": {h: curve_at(ch["ref"][h]) for h in ("1w", "1m", "ytd", "1y")},
                  "ns": {"lam": fit["lam"], "b": fit["b"], "rmse_bp": fit["rmse_bp"],
                         "fit": [[t, round(v, 4)] for t, v in zip(grid, model.ns_curve(fit, grid))],
                         "fwd": [[t, round(v, 4)] for t, v in zip(grid, model.ns_forward(fit, grid))]}},
        "series": {k: series(k) for k in ("ff", "m3", "y2", "y10", "y30", "usd")},
        "spreads": {"10y_2y": spread("y10", "y2"), "10y_3m": spread("y10", "m3"), "30y_5y": spread("y30", "y5"), "2y_ff": spread("y2", "ff")},
        "credit": credit, "inversion": inv, "decomp": dec,
        "pca": model.pca(view, pca_keys),
        "duration": [{"k": k, "T": TENOR[k], "y": view[last][k], **model.par_duration(view[last][k], TENOR[k])} for k in keys if TENOR[k] >= 1],
        "n_days": len(dates), "first": dates[0],
    }
    sp = lambda a, b: round((cur(a) - cur(b)) * 100, 1) if cur(a) is not None and cur(b) is not None else None
    out["summary"] = {"date": last, "y2": cur("y2"), "y10": cur("y10"), "ff": cur("ff"), "s10_2_bp": sp("y10", "y2"),
                      "d1_y10_bp": ch["bp"]["y10"]["1d"], "hy_bp": credit.get("hy", {}).get("last"), "hy_pct": credit.get("hy", {}).get("pct"),
                      "generated_kst": generated}
    return out


def write(state: dict, out: dict):
    os.makedirs(os.path.join(DOCS, "data"), exist_ok=True)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(state, open(STATE, "w", encoding="utf-8"), sort_keys=True, separators=(",", ":"))
    json.dump(out, open(os.path.join(DOCS, "data", "latest.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    json.dump(out["summary"], open(os.path.join(DOCS, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, allow_nan=False)
    ks = [s[0] for s in SERIES]
    with open(os.path.join(DOCS, "data", "history.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["date"] + [f"{NAME[k]} ({s or '계산'})" for k, s, *_ in SERIES])
        for d in sorted(state["hist"]):
            w.writerow([d] + ["" if state["hist"][d].get(k) is None else state["hist"][d][k] for k in ks])


def run(fixture: str | None = None) -> dict:
    if fixture:
        state, generated = json.load(open(fixture, encoding="utf-8")), "fixture"
    else:
        state = load()
        for line in fetch(state, http.now_kst().date()):
            print("  usrates", line)
        generated = http.now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, generated)
    write(state, out)
    return out["summary"]
