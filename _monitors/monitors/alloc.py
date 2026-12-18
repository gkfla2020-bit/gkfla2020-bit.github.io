"""원화 자산배분 백테스터의 재료: 국내 증시·단기자금·국고채·미국 금리·환율 모니터가 쌓아 둔 이력을 다시 읽어
코스피, 국고채 3년·10년, 달러, 환오픈 미 국채 10년, CD 91일의 원화 기준 일별 지수를 만든다.
채권 지수는 금리 이력에서 이자(캐리) + 듀레이션·컨벡시티 가격 변화로 근사하고, 코스피는 배당을 뺀 가격 지수다.
비중과 리밸런싱 계산은 화면에서 한다. 새로 받는 자료는 없다."""
from __future__ import annotations
import json, os
from datetime import date
import numpy as np
from . import paths, altsrc

EQ, MONEY, KTB, US, FX = (paths.state(x) for x in ("equity.json", "money.json", "ktb.json", "usrates.json", "fx.json"))
DOCS = paths.docs("alloc")
# id, 이름, 근사 듀레이션, 컨벡시티(채권만)
ASSETS = [("kospi", "코스피", None, None), ("ktb3", "국고채 3년", 2.8, 9.0), ("ktb10", "국고채 10년", 8.6, 85.0),
          ("usd", "달러(원/달러)", None, None), ("ust10", "미 국채 10년(환오픈)", 8.4, 80.0), ("cash", "CD 91일", None, None)]


def _byday(d: dict):
    """{계열: {날짜: 값}} 또는 {날짜: {계열: 값}} 중 하나를 {날짜: {계열: 값}}으로."""
    if not d:
        return {}
    k = next(iter(d))
    if len(k) == 10 and k[4] == "-":
        return d
    out = {}
    for s, ser in d.items():
        if isinstance(ser, dict):
            for day, v in ser.items():
                out.setdefault(day, {})[s] = v
    return out


def _bond_ret(y: np.ndarray, gap: np.ndarray, dur: float, cvx: float) -> np.ndarray:
    y = y / 100
    dy = y[1:] - y[:-1]
    return y[:-1] * gap / 365 - dur * dy + 0.5 * cvx * dy ** 2


def _stats(idx: np.ndarray, years: float, rf: float):
    r = idx[1:] / idx[:-1] - 1
    cagr = idx[-1] ** (1 / years) - 1 if years > 0 else None
    vol = float(r.std() * np.sqrt(252))
    peak = np.maximum.accumulate(idx)
    dd = idx / peak - 1
    return {"cagr": float(cagr * 100), "vol": float(vol * 100), "mdd": float(dd.min() * 100),
            "sharpe": float((cagr - rf) / vol) if vol > 0 else None, "total": float((idx[-1] - 1) * 100)}


def build(eq: dict, money: dict, ktb: dict, us: dict, fx: dict, generated: str) -> dict:
    E, M, K, U, X = (_byday(x.get("hist", {})) for x in (eq, money, ktb, us, fx))
    # 환율 고시일을 국내 거래일(코스피 날짜) 기준으로 하루 당긴다(altsrc.to_trade_day 참고)
    if E and X:
        X = altsrc.to_trade_day(X, E.keys())
    need = [(E, "kospi"), (M, "ktb3"), (M, "cd91"), (X, "usd"), (U, "y10")]
    days = sorted(set.intersection(*[{d for d, v in S.items() if v.get(k) is not None} for S, k in need]))
    has10 = sum(1 for d in days if K.get(d, {}).get("ktb10") is not None) >= len(days) * 0.95
    if has10:
        days = [d for d in days if K.get(d, {}).get("ktb10") is not None]
    if len(days) < 250:
        raise RuntimeError(f"자산배분 공통 이력 부족({len(days)}일)")
    A = lambda S, k: np.array([float(S[d][k]) for d in days])
    dts = np.array([date.fromisoformat(d).toordinal() for d in days], float)
    gap = dts[1:] - dts[:-1]
    usd = A(X, "usd")
    rets = {
        "kospi": A(E, "kospi")[1:] / A(E, "kospi")[:-1] - 1,
        "ktb3": _bond_ret(A(M, "ktb3"), gap, 2.8, 9.0),
        "usd": usd[1:] / usd[:-1] - 1,
        "cash": A(M, "cd91")[:-1] / 100 * gap / 365,
    }
    if has10:
        rets["ktb10"] = _bond_ret(A(K, "ktb10"), gap, 8.6, 85.0)
    ub = _bond_ret(A(U, "y10"), gap, 8.4, 80.0)
    rets["ust10"] = (1 + ub) * (1 + rets["usd"]) - 1
    years = (dts[-1] - dts[0]) / 365.25
    rf = float(np.prod(1 + rets["cash"]) ** (1 / years) - 1)
    assets, idx = [], {}
    for aid, name, dur, cvx in ASSETS:
        if aid not in rets:
            continue
        lvl = np.concatenate([[1.0], np.cumprod(1 + rets[aid])])
        idx[aid] = lvl
        st = _stats(lvl, years, rf)
        st.update({"id": aid, "name": name, "dur": dur})
        assets.append(st)
    ids = [a["id"] for a in assets]
    R = np.array([rets[i] for i in ids])
    corr = np.corrcoef(R).round(3).tolist()
    # 주식·채권 63일 상관(국고 10년이 없으면 3년)
    bk = "ktb10" if "ktb10" in rets else "ktb3"
    a, b = rets["kospi"], rets[bk]
    rc = [[days[i + 1], round(float(np.corrcoef(a[i - 62:i + 1], b[i - 62:i + 1])[0, 1]), 3)] for i in range(62, len(a))]
    rc2 = [[days[i + 1], round(float(np.corrcoef(a[i - 62:i + 1], rets["usd"][i - 62:i + 1])[0, 1]), 3)] for i in range(62, len(a))]
    summary = {"date": days[-1], "first": days[0], "n_days": len(days), "rf": rf * 100, "sb_corr": rc[-1][1] if rc else None, "bond": bk,
               "generated_kst": generated}
    for x in assets:
        summary[x["id"] + "_cagr"] = x["cagr"]
    return {"generated_kst": generated, "date": days[-1], "first": days[0], "n_days": len(days), "years": years, "rf": rf * 100,
            "dates": days, "index": {k: [round(float(v), 6) for v in idx[k]] for k in ids},
            "assets": assets, "ids": ids, "corr": corr, "sb_bond": bk, "roll_sb": rc, "roll_su": rc2, "summary": summary}


def _clean(o):
    if isinstance(o, float):
        return None if not np.isfinite(o) else round(o, 6)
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
        eq = L(fixture)
        money, ktb, us, fx = (L(os.path.join(b, f)) for f in ("fixture_money.json", "fixture_ktb.json", "fixture_usrates.json", "fixture_fx.json"))
        gen = "fixture"
    else:
        eq, money, ktb, us, fx = L(EQ), L(MONEY), L(KTB), L(US), L(FX)
        gen = now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(eq, money, ktb, us, fx, gen)
    write(out)
    return out["summary"]
