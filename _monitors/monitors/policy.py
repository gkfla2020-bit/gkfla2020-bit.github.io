"""기준금리 경로 모니터: 단기자금·국고채·미국 금리·미국 단기자금 모니터가 쌓아 둔 이력을 다시 읽어
시장 금리에 담긴 앞으로의 정책금리(한국은행 기준금리, 연준 목표 범위)를 선도금리로 계산한다.
선도금리에는 기간 프리미엄과 수급이 섞여 있으므로 순수한 기대가 아니라 '시장 가격이 말하는 경로'로 읽는다. 새로 받는 자료는 없다."""
from __future__ import annotations
import json, os
import numpy as np
from . import paths

MONEY = paths.state("money.json")
KTB = paths.state("ktb.json")
USR = paths.state("usrates.json")
USL = paths.state("usliq.json")
DOCS = paths.docs("policy")
WIN = 250
STEP = 0.25


def _fwd(y1: float, t1: float, y2: float, t2: float) -> float:
    """두 만기 금리(연 %)로 t1~t2 구간 선도금리(연 %). 1년 이하는 단리, 넘으면 연 복리로 본다."""
    g = lambda y, t: (1 + y / 100 * t) if t <= 1 else (1 + y / 100) ** t
    r = g(y2, t2) / g(y1, t1)
    if t2 <= 1:                       # 1년 안 구간은 단리 선도
        return (r - 1) / (t2 - t1) * 100
    return (r ** (1 / (t2 - t1)) - 1) * 100


def _ffill(series: dict, days: list[str]) -> dict:
    out, last, ks, i = {}, None, sorted(series), 0
    for d in days:
        while i < len(ks) and ks[i] <= d:
            last = series[ks[i]]; i += 1
        out[d] = last
    return out


def _z(a):
    w = a[-WIN:]; w = w[np.isfinite(w)]
    return None if len(w) < 60 or w.std() == 0 else float((w[-1] - w.mean()) / w.std())


def _pct(a):
    w = a[-WIN:]; w = w[np.isfinite(w)]
    return None if len(w) < 60 else float((w <= w[-1]).mean() * 100)


def _chg(a, n):
    return None if len(a) <= n or not (np.isfinite(a[-1]) and np.isfinite(a[-1 - n])) else float(a[-1] - a[-1 - n])


def _ser(days, a, nd=1):
    return [[d, round(float(v), nd)] for d, v in zip(days, a) if np.isfinite(v)]


def _changes(anchor: dict, days: list[str]):
    ch, prev = [], None
    for d in days:
        v = anchor.get(d)
        if v is None:
            continue
        if prev is not None and abs(v - prev) > 1e-9:
            ch.append({"date": d, "from": prev, "to": v})
        prev = v
    return ch


def _side(days, Y: dict, anchor: dict, pts_def, fwd_def, spreads_def, label):
    A = np.array([np.nan if anchor.get(d) is None else anchor[d] for d in days], float)
    S = {k: np.array([np.nan if Y[k].get(d) is None else Y[k][d] for d in days], float) for k in Y}
    pts = [[T, float(S[k][-1])] for k, T in pts_def if np.isfinite(S[k][-1])]
    fwds, fser = [], {}
    for fid, nm, (k1, t1), (k2, t2) in fwd_def:
        a, b = S[k1], S[k2]
        f = np.array([_fwd(x, t1, y, t2) if np.isfinite(x) and np.isfinite(y) else np.nan for x, y in zip(a, b)])
        mv = (f - A) * 100
        if not np.isfinite(f[-1]):
            continue
        fser[fid] = mv
        fwds.append({"id": fid, "name": nm, "from": t1, "to": t2, "rate": float(f[-1]), "move_bp": float(mv[-1]), "moves": float(mv[-1] / (STEP * 100)),
                     "d1m": _chg(mv, 21), "z": _z(mv), "series": _ser(days, mv)})
    spreads = []
    for sid, nm, k in spreads_def:
        s = (S[k] - A) * 100
        if not np.isfinite(s[-1]):
            continue
        spreads.append({"id": sid, "name": nm, "last": float(s[-1]), "d1m": _chg(s, 21), "z": _z(s), "pct": _pct(s), "series": _ser(days, s)})
    ch = _changes(anchor, days)
    last = ch[-1] if ch else None
    return {"anchor": float(A[-1]), "anchor_name": label, "pts": pts, "fwd": fwds, "spreads": spreads,
            "changes": ch[-8:], "last_change": last, "anchor_series": _ser(days, A, 3)}


def build(money: dict, ktb: dict, usr: dict, usl: dict, generated: str) -> dict:
    mh, kh, uh = money.get("hist", {}), ktb.get("hist", {}), usr.get("hist", {})
    # 한국: 기준금리는 바뀐 날만 있으므로 이어 쓴다. 단기는 통안 91일·1년, 길게는 국고채
    kdays = sorted(set(mh.get("msb91", {})) & set(kh))
    if len(kdays) < WIN:
        raise RuntimeError(f"한국 금리 이력 부족({len(kdays)}일)")
    kdays = kdays[-WIN * 3:]
    base = _ffill(mh.get("base", {}), kdays)
    get_k = lambda k: {d: kh[d].get(k) for d in kdays if kh[d].get(k) is not None}
    m1y = mh.get("msb1y") or {}
    KY = {"msb91": {d: mh["msb91"][d] for d in kdays if d in mh["msb91"]},
          "y1": {d: (m1y.get(d) if m1y.get(d) is not None else kh[d].get("ktb1")) for d in kdays},
          "ktb2": get_k("ktb2"), "ktb3": get_k("ktb3")}
    KY["y1"] = {d: v for d, v in KY["y1"].items() if v is not None}
    kr = _side(kdays, KY, base, [("msb91", 0.25), ("y1", 1), ("ktb2", 2), ("ktb3", 3)],
               [("f3m1y", "3개월 → 1년", ("msb91", 0.25), ("y1", 1)), ("f1y1y", "1년 → 2년", ("y1", 1), ("ktb2", 2)), ("f2y1y", "2년 → 3년", ("ktb2", 2), ("ktb3", 3))],
               [("k3m", "통안 91일 − 기준금리", "msb91"), ("k1y", "1년 − 기준금리", "y1"), ("k3y", "국고 3년 − 기준금리", "ktb3")], "한국은행 기준금리")
    # 미국: 정책금리는 연준 목표 범위 중간값(뉴욕 연준 EFFR 자료에 함께 옴), 없으면 연방기금 실효금리
    eff = (usl.get("rates") or {}).get("EFFR") or {}
    rng = {d: ((v.get("lo") + v.get("hi")) / 2) for d, v in eff.items() if v.get("lo") is not None and v.get("hi") is not None}
    udays = [d for d in sorted(uh) if uh[d].get("m3") is not None and uh[d].get("y2") is not None]
    if len(udays) < WIN:
        raise RuntimeError(f"미국 금리 이력 부족({len(udays)}일)")
    udays = udays[-WIN * 3:]
    if rng:
        anc, us_label, us_kind = _ffill(rng, udays), "연준 목표 범위 중간값", "range"
        if anc[udays[-1]] is None:
            rng = {}
    if not rng:
        anc = {d: uh[d].get("ff") for d in udays}; us_label, us_kind = "연방기금 실효금리", "effr"
    UY = {k: {d: uh[d].get(k) for d in udays if uh[d].get(k) is not None} for k in ("m1", "m3", "m6", "y1", "y2")}
    us = _side(udays, UY, anc, [("m1", 1 / 12), ("m3", 0.25), ("m6", 0.5), ("y1", 1), ("y2", 2)],
               [("f3m3m", "3개월 → 6개월", ("m3", 0.25), ("m6", 0.5)), ("f6m6m", "6개월 → 1년", ("m6", 0.5), ("y1", 1)), ("f1y1y", "1년 → 2년", ("y1", 1), ("y2", 2))],
               [("u3m", "국채 3개월 − 정책금리", "m3"), ("u1y", "국채 1년 − 정책금리", "y1"), ("u2y", "국채 2년 − 정책금리", "y2")], us_label)
    us["kind"] = us_kind
    if us_kind == "range":
        last_eff = eff[max(d for d in eff if d <= udays[-1])] if any(d <= udays[-1] for d in eff) else {}
        us["range"] = [last_eff.get("lo"), last_eff.get("hi")]
    kr["date"], us["date"] = kdays[-1], udays[-1]
    kr["first"], us["first"] = kdays[0], udays[0]
    pick = lambda side, fid: next((f for f in side["fwd"] if f["id"] == fid), None)
    k1, u1 = pick(kr, "f3m1y"), pick(us, "f6m6m")
    summary = {"date": max(kdays[-1], udays[-1]), "kr_date": kdays[-1], "us_date": udays[-1], "kr_anchor": kr["anchor"], "us_anchor": us["anchor"],
               "kr_move": k1["move_bp"] if k1 else None, "us_move": u1["move_bp"] if u1 else None,
               "kr_moves": k1["moves"] if k1 else None, "us_moves": u1["moves"] if u1 else None, "generated_kst": generated}
    return {"generated_kst": generated, "date": summary["date"], "n_days": len(kdays), "step_bp": STEP * 100, "kr": kr, "us": us, "summary": summary}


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
    L = lambda p: json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    if fixture:
        b = os.path.dirname(fixture)
        money, ktb, usr, usl, gen = L(fixture), L(os.path.join(b, "fixture_ktb.json")), L(os.path.join(b, "fixture_usrates.json")), L(os.path.join(b, "fixture_usliq.json")), "fixture"
    else:
        money, ktb, usr, usl, gen = L(MONEY), L(KTB), L(USR), L(USL), now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(money, ktb, usr, usl, gen)
    write(out)
    return out["summary"]
