"""환율 모니터: 한국은행 ECOS 매매기준율(원/달러·원/100엔·원/유로·원/위안)과 FRED 달러지수로
변화율, 실현 변동성, 52주 위치, 달러 강세와 원화 고유 요인 분해, 한미 금리차를 계산한다."""
from __future__ import annotations
import csv, json, os, time
from datetime import date, timedelta
import numpy as np
from monitors import altsrc

from . import paths
STATE = paths.state("fx.json")
KTB_STATE = paths.state("ktb.json")
US_STATE = paths.state("usrates.json")
DOCS = paths.docs("fx")

# key, 출처, 통계표/계열, 이름 정규식, 예비 코드, 이름, 단위
PAIRS = [
    ("usd", "ecos", "731Y001", r"미국\s*달러", "0000001", "원/달러", "원"),
    ("jpy", "ecos", "731Y001", r"일본\s*엔", "0000002", "원/100엔", "원"),
    ("eur", "ecos", "731Y001", r"유로", "0000003", "원/유로", "원"),
    ("cny", "ecos", "731Y001", r"위안", "0000053", "원/위안", "원"),
    ("dxy", "fred", "DTWEXBGS", None, None, "달러지수(광의)", "지수"),
]
KRW = ["usd", "jpy", "eur", "cny"]
NAME = {p[0]: p[5] for p in PAIRS}
NAME["bkt"] = "달러 바스켓(계산)"
# 원화 환율 셋으로 계산하는 달러 강약: 달러/유로·달러/엔·달러/위안의 가중 기하평균(원화는 빠진다).
# 한국은행 고시와 같은 날짜라 FRED 달러지수(한 주 늦게 발표)가 없어도 바로 계산된다.
BASKET = {"eur": 0.5, "jpy": 0.25, "cny": 0.25}


def basket(H: dict) -> dict:
    if not all(len(H.get(k, {})) for k in ["usd", *BASKET]):
        return {}
    ds = sorted(set(H["usd"]).intersection(*[H[k] for k in BASKET]))
    if not ds:
        return {}
    unit = {"jpy": 100.0}
    lb = [sum(w * np.log(H["usd"][d] / (H[k][d] / unit.get(k, 1.0))) for k, w in BASKET.items()) for d in ds]
    return {d: round(float(100 * np.exp(x - lb[0])), 4) for d, x in zip(ds, lb)}
BACKFILL_DAYS = 3 * 365 + 10
REQUIRED_ROWS = 200


def load() -> dict:
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"hist": {}, "src": {}}


def fetch(state: dict, today: date) -> list[str]:
    log = []
    for k, kind, stat, pat, fb, *_ in PAIRS:
        h = state["hist"].setdefault(k, {})
        start = date.fromisoformat(max(h)) - timedelta(days=10) if h else today - timedelta(days=BACKFILL_DAYS)
        try:
            if kind == "fred":
                got, tag = altsrc.fred(stat, start), f"FRED {stat}"
            else:
                got, tag = altsrc.ecos_daily(stat, pat, fb, start, today)
                tag = "ECOS " + tag
        except Exception as e:
            log.append(f"{k} 실패: {str(e)[:100]}")
            continue
        h.update(got)
        state["src"][k] = tag
        log.append(f"{k} {tag}: {len(got)}행 (누적 {len(h)})")
        time.sleep(0.3)
    return log


def _ser(h: dict) -> tuple[list[str], np.ndarray]:
    ds = sorted(h)
    return ds, np.array([h[d] for d in ds], float)


def _before(ds: list[str], v: np.ndarray, ref: str):
    i = np.searchsorted(ds, ref, side="right") - 1
    return float(v[i]) if i >= 0 else None


def _vol(lr: np.ndarray, n: int) -> np.ndarray:
    out = np.full(len(lr), np.nan)
    for i in range(n - 1, len(lr)):
        out[i] = lr[i - n + 1:i + 1].std(ddof=1) * np.sqrt(252) * 100
    return out


def _r(x, n=4):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def build(state: dict, generated: str) -> dict:
    H = dict(state["hist"])
    H["bkt"] = basket(H)
    if len(H.get("usd", {})) < REQUIRED_ROWS:
        raise RuntimeError(f"원/달러 이력 부족({len(H.get('usd', {}))}행)")
    asof = max(H["usd"])
    d0 = date.fromisoformat(asof)
    refs = {"1w": (d0 - timedelta(days=7)).isoformat(), "1m": (d0 - timedelta(days=30)).isoformat(),
            "3m": (d0 - timedelta(days=91)).isoformat(), "ytd": f"{d0.year - 1}-12-31", "1y": (d0 - timedelta(days=365)).isoformat()}
    y1 = refs["1y"]
    board, series, vols = [], {}, {}
    for k in [p[0] for p in PAIRS] + ["bkt"]:
        if len(H.get(k, {})) < 30:
            continue
        ds, v = _ser(H[k])
        lr = np.diff(np.log(v))
        last, prev = float(v[-1]), float(v[-2])
        ch = {"1d": (last / prev - 1) * 100}
        for h, ref in refs.items():
            b = _before(ds, v, ref)
            ch[h] = (last / b - 1) * 100 if b else None
        m = np.array(ds) > y1
        lo, hi = float(v[m].min()), float(v[m].max())
        v20, v60 = _vol(lr, 20), _vol(lr, 60)
        ok = v20[np.isfinite(v20)]
        board.append({"key": k, "name": NAME[k], "date": ds[-1], "last": last, "prev": prev,
                      "chg": {h: _r(x, 3) for h, x in ch.items()}, "lo52": lo, "hi52": hi,
                      "pos52": (last - lo) / (hi - lo) * 100 if hi > lo else 50.0,
                      "vol20": _r(v20[-1], 2), "vol60": _r(v60[-1], 2),
                      "vol_pct": _r(float((ok <= v20[-1]).mean() * 100), 1) if len(ok) else None})
        series[k] = [[d, round(float(x), 4)] for d, x in zip(ds, v)]
        vols[k] = [[d, _r(a, 2), _r(b, 2)] for d, a, b in zip(ds[1:], v20, v60) if np.isfinite(a)]
    # 원/달러를 달러 바스켓으로 회귀: 하루 로그수익률, 최근 1년 공통 날짜
    reg = None
    if len(H.get("bkt", {})) > 60:
        common = sorted(set(H["usd"]) & set(H["bkt"]))
        cu = np.array([H["usd"][d] for d in common]); cd = np.array([H["bkt"][d] for d in common])
        ru, rd = np.diff(np.log(cu)), np.diff(np.log(cd)); dd = common[1:]
        m = np.array(dd) > y1
        if m.sum() > 60:
            x, y = rd[m], ru[m]
            beta = float(np.cov(x, y, ddof=1)[0, 1] / x.var(ddof=1))
            alpha = float(y.mean() - beta * x.mean())
            res = y - alpha - beta * x
            r2 = 1 - res.var() / y.var()
            dsel = [d for d, k in zip(dd, m) if k]
            cum_u = (np.exp(np.cumsum(y)) - 1) * 100
            cum_b = (np.exp(np.cumsum(beta * x)) - 1) * 100
            cum_r = (np.exp(np.cumsum(y - beta * x)) - 1) * 100
            roll = []
            for i in range(60, len(rd) + 1):
                xs, ys = rd[i - 60:i], ru[i - 60:i]
                if xs.var() > 0:
                    roll.append([dd[i - 1], round(float(np.cov(xs, ys, ddof=1)[0, 1] / xs.var(ddof=1)), 3)])
            reg = {"beta": beta, "alpha_bp": alpha * 1e4, "r2": float(r2), "corr": float(np.corrcoef(x, y)[0, 1]), "n": int(m.sum()),
                   "from": dsel[0], "to": dsel[-1], "dxy_part": float(cum_b[-1]), "own_part": float(cum_r[-1]), "total": float(cum_u[-1]),
                   "cum": [[d, round(float(a), 3), round(float(b), 3), round(float(c), 3)] for d, a, b, c in zip(dsel, cum_u, cum_b, cum_r)],
                   "roll": roll[-780:]}
    # 상관(최근 1년 하루 로그수익률, 공통 날짜)
    keys = [b["key"] for b in board if b["key"] != "dxy"]  # 달러지수는 한 주 늦어 공통 날짜를 줄이므로 뺀다
    common = sorted(set.intersection(*[set(H[k]) for k in keys]))
    common = [d for d in common if d > (d0 - timedelta(days=372)).isoformat()]
    corr = None
    if len(common) > 40:
        M = np.column_stack([np.diff(np.log([H[k][d] for d in common])) for k in keys])
        corr = {"keys": keys, "m": np.round(np.corrcoef(M.T), 3).tolist(), "n": len(common) - 1}
    # 한미 금리차(국고채 − 미 국채, bp): 같은 저장소의 다른 모니터가 받아 둔 이력을 쓴다
    diff = None
    kh, uh = state.get("_ktb"), state.get("_us")  # 예시 데이터는 파일 안에 함께 넣는다
    if kh is None and os.path.exists(KTB_STATE) and os.path.exists(US_STATE):
        kh = json.load(open(KTB_STATE, encoding="utf-8"))["hist"]
        uh = json.load(open(US_STATE, encoding="utf-8"))["hist"]
    if kh and uh:
        out = {}
        for tag, kk, uk in (("3y", "ktb3", "y3"), ("10y", "ktb10", "y10")):
            ds = sorted(d for d in kh if kh[d].get(kk) is not None and uh.get(d, {}).get(uk) is not None)
            out[tag] = [[d, round((kh[d][kk] - uh[d][uk]) * 100, 1)] for d in ds]
        if out["10y"]:
            s10 = out["10y"]; dd = [p[0] for p in s10]; vv = np.array([p[1] for p in s10])
            b1m = _before(dd, vv, refs["1m"]); b1y = _before(dd, vv, refs["1y"])
            # 금리차와 원/달러의 주간 변화 상관(1년)
            wk = [d for i, d in enumerate(dd) if d > y1 and i % 5 == 0]
            pu = [_before(*_ser(H["usd"]), d) for d in wk]
            pdf = [_before(dd, vv, d) for d in wk]
            c = None
            if len(wk) > 12:
                a, b = np.diff(pdf), np.diff(np.log(pu))
                c = float(np.corrcoef(a, b)[0, 1])
            diff = {"s": out, "last10": float(vv[-1]), "last3": out["3y"][-1][1] if out["3y"] else None, "date": dd[-1],
                    "m1": float(vv[-1] - b1m) if b1m is not None else None, "y1": float(vv[-1] - b1y) if b1y is not None else None,
                    "corr_wk": c, "n_wk": len(wk) - 1,
                    "usd": [[d, H["usd"][d]] for d in dd if d in H["usd"]]}
    u = next(b for b in board if b["key"] == "usd")
    g = {b["key"]: b for b in board}
    summary = {"date": asof, "usd": u["last"], "usd_d1": u["chg"]["1d"], "jpy": g.get("jpy", {}).get("last"),
               "eur": g.get("eur", {}).get("last"), "vol20": u["vol20"], "diff10_bp": diff["last10"] if diff else None,
               "generated_kst": generated}
    return {"date": asof, "generated_kst": generated, "refs": refs, "board": board, "series": series, "vol": vols, "reg": reg,
            "corr": corr, "diff": diff, "src": {**state.get("src", {}), "bkt": "ECOS 환율로 계산 (유로 50%·엔 25%·위안 25%)"}, "names": NAME, "n_days": len(H["usd"]),
            "first": min(H["usd"]), "summary": summary}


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
    json.dump({k: v for k, v in state.items() if not k.startswith("_")}, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    out = _clean(out)
    json.dump(out, open(os.path.join(DOCS, "data", "latest.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    json.dump(out["summary"], open(os.path.join(DOCS, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, allow_nan=False)
    dates = sorted(set().union(*[state["hist"][k].keys() for k in state["hist"]]))
    with open(os.path.join(DOCS, "data", "history.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); keys = [p[0] for p in PAIRS]
        w.writerow(["date"] + [NAME[k] for k in keys])
        for d in dates:
            w.writerow([d] + [state["hist"].get(k, {}).get(d, "") for k in keys])


def run(fixture: str | None = None) -> dict:
    from monitors.http import now_kst
    if fixture:
        state = json.load(open(fixture, encoding="utf-8"))
        gen = "fixture"
    else:
        state = load()
        for line in fetch(state, now_kst().date()):
            print("  fx", line)
        gen = now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, gen)
    write(state, out)
    return out["summary"]
