"""국고채 금리 시나리오 손익 계산기의 재료: 국고채 모니터가 쌓아 둔 ECOS 이력(state/ktb.json)에서
오늘 곡선, 만기별 듀레이션·컨벡시티·DV01, 주성분 충격(1개월 1σ), 과거 1개월 국면별 금리 변화를 뽑는다.
손익 계산은 화면에서 사용자가 넣은 보유액으로 한다. 새로 받는 자료는 없다."""
from __future__ import annotations
import json, os
import numpy as np
from . import paths, curve, ecos

SRC = paths.state("ktb.json")
DOCS = paths.docs("ktb-scenario")
TEN = ["ktb1", "ktb2", "ktb3", "ktb5", "ktb10", "ktb20", "ktb30", "ktb50"]
PCA_KEYS = ["ktb1", "ktb3", "ktb5", "ktb10", "ktb20", "ktb30"]
HZ = 21  # 1개월(영업일)


def _interp_loading(keys_pca, load, keys_all):
    x = np.log([ecos.TENOR[k] for k in keys_pca]); xs = np.log([ecos.TENOR[k] for k in keys_all])
    return [float(v) for v in np.interp(xs, x, load)]


def build(state: dict, generated: str) -> dict:
    hist = state["hist"]
    days = [d for d in sorted(hist) if all(hist[d].get(k) is not None for k in ("ktb3", "ktb10"))]
    if len(days) < 120:
        raise RuntimeError(f"국고채 이력 부족({len(days)}일)")
    last = days[-1]; h = hist[last]
    keys = [k for k in TEN if h.get(k) is not None]
    fund = h.get("cd91") if h.get("cd91") is not None else h.get("call")
    tenors = []
    for k in keys:
        T = ecos.TENOR[k]; d = curve.par_duration(h[k], T)
        tenors.append({"key": k, "name": f"{int(T)}년", "tenor": T, "y": h[k], "mod": d["mod"], "conv": d["conv"], "dv01": d["dv01_1e8"]})
    scen = []
    pk = [k for k in PCA_KEYS if k in keys]
    pc = curve.pca(hist, pk) if len(pk) >= 4 else None
    if pc:
        nm = ["수준(1주성분)", "기울기(2주성분)", "곡률(3주성분)"]
        for j in range(3):
            sd = pc["daily_sd_bp"][j] * np.sqrt(HZ)
            shock = [v * sd for v in _interp_loading(pk, pc["loadings"][j], keys)]
            scen.append({"id": f"pc{j + 1}", "kind": "pc", "name": nm[j], "explained": pc["explained"][j], "sd1m_bp": float(sd), "shock": shock})
    # 과거 1개월 국면: 10년 급등·급락, 10−3 급한 스티프닝·플래트닝, 최근 1개월
    full = [d for d in days if all(hist[d].get(k) is not None for k in keys)]
    if len(full) > HZ + 20:
        M = np.array([[hist[d][k] for k in keys] for d in full]) * 100
        dM = M[HZ:] - M[:-HZ]
        i10, i3 = keys.index("ktb10"), keys.index("ktb3")
        cands = [("up10", "10년 1개월 최대 상승", int(np.argmax(dM[:, i10]))), ("dn10", "10년 1개월 최대 하락", int(np.argmin(dM[:, i10]))),
                 ("steep", "10−3년 최대 스티프닝", int(np.argmax(dM[:, i10] - dM[:, i3]))), ("flat", "10−3년 최대 플래트닝", int(np.argmin(dM[:, i10] - dM[:, i3]))),
                 ("last1m", "최근 1개월 그대로", len(dM) - 1)]
        for sid, nm, i in cands:
            scen.append({"id": sid, "kind": "hist", "name": nm, "from": full[i], "to": full[i + HZ], "shock": [round(float(v), 2) for v in dM[i]]})
    # 평행 이동 크기 참고용: 10년 1개월 변화의 표준편차
    s10 = np.array([hist[d]["ktb10"] for d in days]) * 100
    sd10 = float(np.std(s10[HZ:] - s10[:-HZ])) if len(s10) > HZ + 20 else None
    summary = {"date": last, "ktb3": h.get("ktb3"), "ktb10": h.get("ktb10"), "n_scen": len(scen), "sd10_1m": sd10, "generated_kst": generated}
    return {"generated_kst": generated, "date": last, "first": days[0], "n_days": len(days), "fund": fund, "fund_key": "cd91" if h.get("cd91") is not None else "call",
            "tenors": tenors, "scenarios": scen, "sd10_1m": sd10, "pca_from": pc["from"] if pc else None, "summary": summary}


def _clean(o):
    if isinstance(o, float):
        return None if not np.isfinite(o) else round(o, 5)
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
        state, gen = json.load(open(fixture, encoding="utf-8")), "fixture"
    else:
        state, gen = json.load(open(SRC, encoding="utf-8")), now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, gen)
    write(out)
    return out["summary"]
