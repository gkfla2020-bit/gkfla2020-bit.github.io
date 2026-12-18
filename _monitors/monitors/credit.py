"""크레딧 스프레드 모니터: 단기자금 모니터(state/money.json)의 회사채·국고채 3년 금리와 미국 금리 모니터(state/usrates.json)의
ICE BofA 옵션조정 스프레드를 다시 읽어, 등급별 스프레드가 이력에서 어디쯤인지, 1년 들고 있으면 스프레드가 얼마나 벌어져야
캐리가 사라지는지 계산한다. 듀레이션은 지수 평균 근사값이다. 새로 받는 자료는 없다."""
from __future__ import annotations
import json, os
import numpy as np
from . import paths

MONEY = paths.state("money.json")
US = paths.state("usrates.json")
DOCS = paths.docs("credit")
WIN = 250
# id, 시장, 이름, 무엇의 차이, 근사 듀레이션(년), 금리 기준 이름
SEGS = [
    ("aa", "kr", "AA-", "AA- 3년 − 국고 3년", 2.7, "국고 3년"),
    ("bbb", "kr", "BBB-", "BBB- 3년 − 국고 3년", 2.7, "국고 3년"),
    ("kprem", "kr", "등급 프리미엄", "BBB- − AA- (3년)", 2.7, None),
    ("ig", "us", "투자등급", "ICE BofA US Corporate OAS", 6.8, "미 국채 7년"),
    ("ubbb", "us", "BBB", "ICE BofA BBB US Corporate OAS", 6.6, "미 국채 7년"),
    ("hy", "us", "하이일드", "ICE BofA US High Yield OAS", 3.2, "미 국채 5년"),
    ("uprem", "us", "하이일드 − 투자등급", "HY OAS − IG OAS", 3.2, None),
]


def _ser(days, a, nd=1):
    return [[d, round(float(v), nd)] for d, v in zip(days, a) if np.isfinite(v)]


def _chg(a, n):
    return None if len(a) <= n or not (np.isfinite(a[-1]) and np.isfinite(a[-1 - n])) else float(a[-1] - a[-1 - n])


def _stats(days, a, dur, base_name, base):
    ok = np.isfinite(a)
    a, dd = a[ok], [d for d, o in zip(days, ok) if o]
    base = base[ok] if base is not None else None
    w = a[-WIN:]
    last = float(a[-1])
    m1 = a[21:] - a[:-21]
    m1v = m1[np.isfinite(m1)]
    out = {"last": last, "date": dd[-1], "first": dd[0], "n": int(len(a)),
           "d1w": _chg(a, 5), "d1m": _chg(a, 21), "d3m": _chg(a, 63), "d1y": _chg(a, 250),
           "pct": float((a <= last).mean() * 100), "pct1y": float((w <= last).mean() * 100),
           "z": float((last - w.mean()) / w.std()) if w.std() > 0 else None,
           "hi1y": float(w.max()), "lo1y": float(w.min()), "max": float(a.max()), "min": float(a.min()),
           "max_d": dd[int(np.argmax(a))], "min_d": dd[int(np.argmin(a))],
           "med": float(np.median(a)), "dur": dur,
           "be": last / max(dur - 1, 0.5),  # 1년 들고 있는 동안 이만큼 벌어지면 스프레드 캐리를 다 잃는다(bp), 남은 듀레이션 = dur − 1년
           "m1_pct": float((m1v <= m1v[-1]).mean() * 100) if len(m1v) else None,
           "m1_sd": float(m1v[-WIN:].std()) if len(m1v) > 60 else None,
           "series": _ser(dd, a)}
    # 1개월 변화 분포(지난 3년), 5bp(국내)·구간 자동
    h = m1v[-750:]
    if len(h) > 60:
        step = max(1.0, float(np.ceil((np.percentile(h, 99) - np.percentile(h, 1)) / 24)))
        lo = np.floor(h.min() / step) * step
        edges = np.arange(lo, h.max() + step * 1.01, step)
        cnt, _ = np.histogram(h, edges)
        out["dist"] = {"step": step, "x": [float(e + step / 2) for e in edges[:-1]], "n": [int(c) for c in cnt], "now": float(m1v[-1])}
    if base is not None:
        out["base_name"] = base_name
        out["base"] = float(base[-1])
        out["yield"] = float(base[-1] + last / 100)
        out["share"] = float(last / 100 / (base[-1] + last / 100) * 100) if base[-1] + last / 100 > 0 else None
        out["yield_series"] = _ser(dd[-750:], (base + a / 100)[-750:], 3)
    return out


def build(money: dict, us: dict, generated: str) -> dict:
    mh = money.get("hist", {})
    kd = sorted(set(mh.get("aa3", {})) & set(mh.get("ktb3", {})))
    kd = [d for d in kd if mh["aa3"][d] is not None and mh["ktb3"][d] is not None]
    uh = us.get("hist", {})
    ud = [d for d in sorted(uh) if uh[d].get("ig") is not None and uh[d].get("hy") is not None]
    if len(kd) < 300 and len(ud) < 300:
        raise RuntimeError(f"크레딧 이력 부족(국내 {len(kd)}일, 미국 {len(ud)}일)")
    K = lambda k: np.array([np.nan if mh.get(k, {}).get(d) is None else float(mh[k][d]) for d in kd], float)
    U = lambda k: np.array([np.nan if uh[d].get(k) is None else float(uh[d][k]) for d in ud], float)
    raw = {}
    if len(kd) >= 300:
        ktb3, aa3, bbb3 = K("ktb3"), K("aa3"), K("bbb3")
        raw["aa"] = (kd, (aa3 - ktb3) * 100, ktb3)
        raw["bbb"] = (kd, (bbb3 - ktb3) * 100, ktb3)
        raw["kprem"] = (kd, (bbb3 - aa3) * 100, None)
    if len(ud) >= 300:
        ig, bb, hy = U("ig"), U("bbb"), U("hy")
        raw["ig"] = (ud, ig * 100, U("y7"))
        raw["ubbb"] = (ud, bb * 100, U("y7"))
        raw["hy"] = (ud, hy * 100, U("y5"))
        raw["uprem"] = (ud, (hy - ig) * 100, None)
    segs = []
    for sid, mk, name, what, dur, bname in SEGS:
        if sid not in raw:
            continue
        days, a, base = raw[sid]
        if np.isfinite(a).sum() < 300:
            continue
        s = _stats(days, a, dur, bname, base)
        s.update({"id": sid, "mkt": mk, "name": name, "what": what})
        segs.append(s)
    by = {s["id"]: s for s in segs}
    # 국내 AA-와 미 투자등급: 같은 날짜의 1년 z-점수와 1개월 변화 상관
    cross = None
    if "aa" in raw and "ig" in raw:
        common = sorted(set(raw["aa"][0]) & set(raw["ig"][0]))
        ia = {d: i for i, d in enumerate(raw["aa"][0])}; ii = {d: i for i, d in enumerate(raw["ig"][0])}
        A = np.array([raw["aa"][1][ia[d]] for d in common]); B = np.array([raw["ig"][1][ii[d]] for d in common])
        ok = np.isfinite(A) & np.isfinite(B); A, B = A[ok], B[ok]; cd = [d for d, o in zip(common, ok) if o]
        if len(A) > 300:
            def rz(x):
                out = np.full(len(x), np.nan)
                for i in range(WIN, len(x)):
                    w = x[i - WIN + 1:i + 1]
                    if w.std() > 0:
                        out[i] = (x[i] - w.mean()) / w.std()
                return out
            za, zb = rz(A), rz(B)
            dA, dB = A[21:] - A[:-21], B[21:] - B[:-21]
            corr = float(np.corrcoef(dA[-WIN:], dB[-WIN:])[0, 1]) if len(dA) > WIN else None
            cross = {"z_aa": _ser(cd, za, 2), "z_ig": _ser(cd, zb, 2), "corr1m": corr,
                     "gap": float(za[-1] - zb[-1]) if np.isfinite(za[-1]) and np.isfinite(zb[-1]) else None}
    date = max(s["date"] for s in segs)
    summary = {"date": date, "generated_kst": generated}
    for k in ("aa", "bbb", "ig", "hy"):
        if k in by:
            summary[k] = by[k]["last"]; summary[k + "_pct"] = by[k]["pct"]; summary[k + "_d1m"] = by[k]["d1m"]
    return {"generated_kst": generated, "date": date, "segs": segs, "cross": cross, "summary": summary}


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
        money, us, gen = L(fixture), L(os.path.join(b, "fixture_usrates.json")), "fixture"
    else:
        money, us, gen = L(MONEY), L(US), now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(money, us, gen)
    write(out)
    return out["summary"]
