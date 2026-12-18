"""옵션 그릭스 시뮬레이터의 재료: 국내 증시 수급 모니터(state/equity.json)의 코스피 이력과
국고채 모니터(state/ktb.json)의 CD 91일 금리로 오늘 기초자산 가격, 실현 변동성과 변동성 콘, 무위험 금리를 매일 만든다.
옵션 가격과 그릭스는 화면에서 블랙-숄즈로 계산한다. 새로 받는 자료는 없다."""
from __future__ import annotations
import json, os
import numpy as np
from . import paths

EQ = paths.state("equity.json")
KTB = paths.state("ktb.json")
DOCS = paths.docs("greeks")
WINS = [10, 20, 60, 120, 250]


def build(eq: dict, ktb: dict, generated: str) -> dict:
    k = eq.get("hist", {}).get("kospi", {})
    days = sorted(k)
    if len(days) < 300:
        raise RuntimeError(f"코스피 이력 부족({len(days)}일)")
    px = np.array([k[d] for d in days], float)
    r = np.diff(np.log(px))
    cone, rv_series = [], {}
    for w in WINS:
        if len(r) < w + 20:
            continue
        roll = np.sqrt(np.convolve(r ** 2, np.ones(w) / w, "valid") * 252) * 100
        cur = float(roll[-1])
        cone.append({"w": w, "cur": cur, "min": float(roll.min()), "p25": float(np.percentile(roll, 25)), "med": float(np.median(roll)),
                     "p75": float(np.percentile(roll, 75)), "max": float(roll.max()), "pct": float((roll <= cur).mean() * 100)})
        if w in (20, 60):
            rv_series[str(w)] = [[d, round(float(v), 2)] for d, v in zip(days[w:], roll)][-750:]
    kh = ktb.get("hist", {})
    kd = [d for d in sorted(kh) if kh[d].get("cd91") is not None]
    rate = float(kh[kd[-1]]["cd91"]) if kd else None
    rate_date = kd[-1] if kd else None
    # 1개월(21영업일) 로그 수익률 분포: 시뮬레이터의 '과거 1개월 움직임' 기준선
    m = np.log(px[21:] / px[:-21]) * 100
    dist = {"p5": float(np.percentile(m, 5)), "p25": float(np.percentile(m, 25)), "med": float(np.median(m)), "p75": float(np.percentile(m, 75)), "p95": float(np.percentile(m, 95)), "n": int(len(m))}
    c20 = next((c for c in cone if c["w"] == 20), cone[0])
    c60 = next((c for c in cone if c["w"] == 60), c20)
    summary = {"date": days[-1], "spot": float(px[-1]), "rv20": c20["cur"], "rv60": c60["cur"], "rate": rate, "generated_kst": generated}
    return {"generated_kst": generated, "date": days[-1], "first": days[0], "n_days": len(days), "spot": float(px[-1]), "spot_d1": float((px[-1] / px[-2] - 1) * 100),
            "rate": rate, "rate_date": rate_date, "cone": cone, "rv": rv_series, "m1": dist,
            "spot_series": [[d, float(v)] for d, v in zip(days, px)][-260:], "summary": summary}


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
    if fixture:
        base = os.path.dirname(fixture)
        eq, ktb, gen = json.load(open(fixture, encoding="utf-8")), json.load(open(os.path.join(base, "fixture_ktb.json"), encoding="utf-8")), "fixture"
    else:
        eq, gen = json.load(open(EQ, encoding="utf-8")), now_kst().strftime("%Y-%m-%d %H:%M")
        ktb = json.load(open(KTB, encoding="utf-8")) if os.path.exists(KTB) else {}
    out = build(eq, ktb, gen)
    write(out)
    return out["summary"]
