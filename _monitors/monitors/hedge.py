"""환헤지 수익률 모니터: 국고채·미국 금리·환율 모니터가 쌓아 둔 이력(state/ktb.json, usrates.json, fx.json)을 다시 읽어
원화 투자자가 미 국채를 환헤지해서 살 때의 수익률을 국고채와 비교한다. 헤지 프리미엄은 덮인 이자율 평형(CIP)으로 근사해
CD 91일 − SOFR로 계산한다. 실제 스와프포인트에는 통화 베이시스가 더해지므로 차이가 날 수 있다. 새로 받는 자료는 없다."""
from __future__ import annotations
import json, os
import numpy as np
from . import paths, altsrc

KTB = paths.state("ktb.json")
US = paths.state("usrates.json")
FX = paths.state("fx.json")
DOCS = paths.docs("hedge")
TEN = [(2, "ktb2", "y2"), (3, "ktb3", "y3"), (5, "ktb5", "y5"), (10, "ktb10", "y10"), (20, "ktb20", "y20"), (30, "ktb30", "y30")]
WIN = 250


def _get(h: dict, d: str, k: str):
    v = h.get(d, {}).get(k)
    return None if v is None else float(v)


def _z(a: np.ndarray):
    w = a[-WIN:]; w = w[np.isfinite(w)]
    if len(w) < 60 or w.std() == 0:
        return None
    return float((w[-1] - w.mean()) / w.std())


def _pct(a: np.ndarray):
    w = a[-WIN:]; w = w[np.isfinite(w)]
    return None if len(w) < 60 else float((w <= w[-1]).mean() * 100)


def _chg(a: np.ndarray, n: int):
    return None if len(a) <= n or not (np.isfinite(a[-1]) and np.isfinite(a[-1 - n])) else float(a[-1] - a[-1 - n])


def _ser(days, a, nd=3):
    return [[d, round(float(v), nd)] for d, v in zip(days, a) if np.isfinite(v)]


def build(ktb: dict, us: dict, fx: dict, generated: str) -> dict:
    kh, uh, xh = ktb.get("hist", {}), us.get("hist", {}), fx.get("hist", {}).get("usd", {})
    if kh and xh:  # 매매기준율 고시일 → 실제 거래일
        xh = altsrc.to_trade_day(xh, kh.keys())
    days = [d for d in sorted(set(kh) & set(uh) & set(xh))
            if _get(kh, d, "cd91") is not None and _get(kh, d, "ktb10") is not None and _get(uh, d, "y10") is not None
            and (_get(uh, d, "sofr") is not None or _get(uh, d, "ff") is not None)]
    if len(days) < WIN:
        raise RuntimeError(f"세 이력이 겹치는 날 부족({len(days)}일)")
    days = days[-WIN * 3:]
    last = days[-1]
    A = lambda h, k: np.array([np.nan if _get(h, d, k) is None else _get(h, d, k) for d in days], float)
    kr = A(kh, "cd91")
    sofr, ff = A(uh, "sofr"), A(uh, "ff")
    usr = np.where(np.isfinite(sofr), sofr, ff)
    us_key = "sofr" if np.isfinite(sofr[-1]) else "ff"
    spot = np.array([float(xh[d]) for d in days])
    hedge = kr - usr                                            # % 연율, 음수면 비용
    # 3개월 선물환 = 현물 × (1 + 원화 금리·τ) / (1 + 달러 금리·τ), 스와프포인트는 원 단위
    swap3m = spot * ((1 + kr / 100 * 0.25) / (1 + usr / 100 * 0.25) - 1)
    board, pick_series = [], {}
    for T, kk, uk in TEN:
        ky, uy = A(kh, kk), A(uh, uk)
        if not (np.isfinite(ky[-1]) and np.isfinite(uy[-1])):
            continue
        hy = uy + hedge
        pk = (hy - ky) * 100
        raw = (uy - ky) * 100
        pick_series[str(T)] = pk
        board.append({"T": T, "name": f"{T}년", "ktb": float(ky[-1]), "ust": float(uy[-1]), "hedged": float(hy[-1]),
                      "pick_bp": float(pk[-1]), "pick_d1m": _chg(pk, 21), "pick_z": _z(pk), "pick_pct": _pct(pk),
                      "raw_bp": float(raw[-1]), "be_fx": float(raw[-1] / 100)})   # 비헤지: 1년 동안 원화가 이만큼(%) 강해지면 금리 차를 다 잃는다
    if not board:
        raise RuntimeError("비교할 만기 없음")
    r = np.diff(np.log(spot))
    rv63 = float(np.std(r[-63:]) * np.sqrt(252) * 100)
    rv = np.sqrt(np.convolve(r ** 2, np.ones(63) / 63, "valid") * 252) * 100
    y1 = spot[-WIN:]
    m12 = np.log(spot[WIN:] / spot[:-WIN]) * 100 if len(spot) > WIN + 20 else np.log(spot[63:] / spot[:-63]) * 100 * 2
    dist = {"p5": float(np.percentile(m12, 5)), "p25": float(np.percentile(m12, 25)), "med": float(np.median(m12)),
            "p75": float(np.percentile(m12, 75)), "p95": float(np.percentile(m12, 95)), "n": int(len(m12)), "h": "1y" if len(spot) > WIN + 20 else "3m×2"}
    hz = _z(hedge * 100)
    p10 = next((b for b in board if b["T"] == 10), board[-1])
    best = max(board, key=lambda b: b["pick_bp"])
    fx = {"spot": float(spot[-1]), "d1": float((spot[-1] / spot[-2] - 1) * 100), "ret3m": float((spot[-1] / spot[-64] - 1) * 100) if len(spot) > 64 else None,
          "ret1y": float((spot[-1] / spot[-WIN - 1] - 1) * 100) if len(spot) > WIN else None, "hi1y": float(y1.max()), "lo1y": float(y1.min()),
          "pct1y": float((y1 <= spot[-1]).mean() * 100), "rv63": rv63, "dist": dist}
    summary = {"date": last, "hedge": float(hedge[-1]), "swap3m": float(swap3m[-1]), "pick10": p10["pick_bp"], "best": best["name"],
               "best_pick": best["pick_bp"], "spot": fx["spot"], "rv63": rv63, "generated_kst": generated}
    return {"generated_kst": generated, "date": last, "first": days[0], "n_days": len(days),
            "kr_key": "cd91", "us_key": us_key, "kr": float(kr[-1]), "us": float(usr[-1]), "hedge": float(hedge[-1]),
            "hedge_d1m": _chg(hedge * 100, 21), "hedge_z": hz, "hedge_pct": _pct(hedge * 100), "swap3m": float(swap3m[-1]),
            "board": board, "fx": fx,
            "series": {"hedge": _ser(days, hedge), "swap3m": _ser(days, swap3m, 2), "spot": _ser(days, spot, 2),
                       "rv63": _ser(days[64:], rv, 2), "pick": {k: _ser(days, v, 1) for k, v in pick_series.items()},
                       "raw10": _ser(days, (A(uh, "y10") - A(kh, "ktb10")) * 100, 1)},
            "summary": summary}


def _clean(o):
    if isinstance(o, float):
        return None if not np.isfinite(o) else round(o, 4)
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    return o


def write(out: dict):
    os.makedirs(os.path.join(DOCS, "data"), exist_ok=True)
    out = _clean(out)
    json.dump(out, open(os.path.join(DOCS, "data", "latest.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    json.dump(out["summary"], open(os.path.join(DOCS, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, allow_nan=False)


def run(fixture: str | None = None) -> dict:
    from monitors.http import now_kst
    L = lambda p: json.load(open(p, encoding="utf-8"))
    if fixture:
        b = os.path.dirname(fixture)
        fx, ktb, us, gen = L(fixture), L(os.path.join(b, "fixture_ktb.json")), L(os.path.join(b, "fixture_usrates.json")), "fixture"
    else:
        ktb, us, fx, gen = L(KTB), L(US), L(FX), now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(ktb, us, fx, gen)
    write(out)
    return out["summary"]
