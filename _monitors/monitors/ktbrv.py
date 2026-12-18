"""국고채 상대가치 모니터: 국고채 모니터가 쌓아 둔 ECOS 금리 이력(state/ktb.json)을 다시 읽어
기간별 캐리·롤다운, 곡선 맞춤 대비 싸고 비싼 정도, 버터플라이와 커브 스프레드의 위치를 계산한다. 새로 받는 자료는 없다."""
from __future__ import annotations
import json, os
from datetime import date
import numpy as np
from . import paths, curve, ecos

SRC = paths.state("ktb.json")
DOCS = paths.docs("ktb-rv")
TEN = [k for k in ("ktb1", "ktb2", "ktb3", "ktb5", "ktb10", "ktb20", "ktb30", "ktb50")]
H = 0.25          # 보유 기간 3개월
WIN = 250         # z점수와 변동성 창(영업일)
FLIES = [("f2_5_10", "2·5·10년", ("ktb2", "ktb5", "ktb10")), ("f3_10_30", "3·10·30년", ("ktb3", "ktb10", "ktb30")),
         ("f5_10_20", "5·10·20년", ("ktb5", "ktb10", "ktb20")), ("f10_20_30", "10·20·30년", ("ktb10", "ktb20", "ktb30"))]
SPREADS = [("s2_3", "3년−2년", "ktb2", "ktb3"), ("s3_10", "10년−3년", "ktb3", "ktb10"), ("s10_30", "30년−10년", "ktb10", "ktb30"),
           ("s3_30", "30년−3년", "ktb3", "ktb30")]
NAME = {k: f"{int(ecos.TENOR[k])}년" for k in TEN}


def _z(a: np.ndarray) -> float | None:
    w = a[-WIN:]; w = w[np.isfinite(w)]
    if len(w) < 60 or np.std(w) == 0:
        return None
    return float((w[-1] - w.mean()) / w.std())


def _pct(a: np.ndarray) -> float | None:
    w = a[-WIN:]; w = w[np.isfinite(w)]
    return None if len(w) < 60 else float((w <= w[-1]).mean() * 100)


def _chg(a: np.ndarray, n: int) -> float | None:
    return None if len(a) <= n or not (np.isfinite(a[-1]) and np.isfinite(a[-1 - n])) else float(a[-1] - a[-1 - n])


KTB_CFG = {"ten": TEN, "tenor": {k: ecos.TENOR[k] for k in TEN}, "name": NAME, "fund": [("cd91", "CD 91일"), ("call", "콜 1일")],
           "flies": FLIES, "spreads": SPREADS, "anchor": ("ktb3", "ktb10"), "prefix": "국고 ", "ref": ("ktb10", "ktb3")}


def build(state: dict, generated: str) -> dict:
    return build_rv(state["hist"], KTB_CFG, generated)


def build_rv(hist: dict, cfg: dict, generated: str) -> dict:
    TEN, TENOR, NAME, FLIES, SPREADS = cfg["ten"], cfg["tenor"], cfg["name"], cfg["flies"], cfg["spreads"]
    days = [d for d in sorted(hist) if all(hist[d].get(k) is not None for k in cfg["anchor"])]
    if len(days) < 120:
        raise RuntimeError(f"{cfg['prefix'].strip() or '금리'} 이력 부족({len(days)}일)")
    days = days[-(WIN * 3):]
    last = days[-1]
    fkeys = [k for k, _ in cfg["fund"]]
    Y = {k: np.array([hist[d].get(k) if hist[d].get(k) is not None else np.nan for d in days], float) for k in TEN + fkeys}
    keys = [k for k in TEN if np.isfinite(Y[k][-1])]
    # 날마다 곡선을 맞춰 기간별 잔차(실제 − 맞춤, bp)를 쌓는다
    resid = {k: np.full(len(days), np.nan) for k in keys}
    fit_today = None
    for i, d in enumerate(days):
        ks = [k for k in keys if np.isfinite(Y[k][i])]
        if len(ks) < 5:
            continue
        ft = curve.ns_fit([TENOR[k] for k in ks], [Y[k][i] for k in ks])
        fy = curve.ns_curve(ft, [TENOR[k] for k in ks])
        for k, v in zip(ks, fy):
            resid[k][i] = (Y[k][i] - v) * 100
        if i == len(days) - 1:
            fit_today = ft
    if fit_today is None:
        raise RuntimeError("오늘 곡선 맞춤 실패")
    # 조달금리: 설정 순서대로 마지막 날 값이 있는 첫 계열(최근 5영업일 안의 마지막 값까지 허용)
    fund_key = fund_name = None; fund = None
    for k, nm in cfg["fund"]:
        w = Y[k][-5:]; w = w[np.isfinite(w)]
        if len(w):
            fund_key, fund_name, fund = k, nm, float(w[-1]); break
    if fund is None:
        raise RuntimeError("조달금리 없음")
    board = []
    for k in keys:
        T = TENOR[k]; y = float(Y[k][-1])
        dur = curve.par_duration(y, T)["mod"]
        y_roll = curve.ns_curve(fit_today, [max(T - H, 0.25)])[0] if T > H else y
        y_fit = curve.ns_curve(fit_today, [T])[0]
        carry_pct = (y - fund) * H                    # 가격 % (3개월)
        roll_pct = dur * (y_fit - y_roll)             # 곡선이 그대로일 때 만기가 짧아지며 생기는 가격 %
        tot = carry_pct + roll_pct
        be = tot / dur * 100                          # 이만큼(bp) 금리가 올라야 3개월 수익이 0
        dy = Y[k][63:] - Y[k][:-63]
        vol = float(np.nanstd(dy[-WIN:]) * 100) if np.isfinite(dy).sum() > 60 else None
        board.append({"key": k, "name": NAME[k], "tenor": T, "y": y, "d1m": _chg(Y[k] * 100, 21), "dur": dur,
                      "carry_bp": carry_pct / dur * 100, "roll_bp": roll_pct / dur * 100, "be_bp": be, "tot_pct": tot,
                      "vol3m_bp": vol, "ratio": be / vol if vol else None,
                      "resid": float(resid[k][-1]) if np.isfinite(resid[k][-1]) else None, "resid_z": _z(resid[k])})
    flies = []
    for fid, nm, (a, b, c) in FLIES:
        if not all(k in Y for k in (a, b, c)):
            continue
        s = (2 * Y[b] - Y[a] - Y[c]) * 100
        if not np.isfinite(s[-1]):
            continue
        flies.append({"id": fid, "name": nm, "legs": [a, b, c], "last": float(s[-1]), "d1m": _chg(s, 21), "z": _z(s), "pct": _pct(s),
                      "lo": float(np.nanmin(s[-WIN:])), "hi": float(np.nanmax(s[-WIN:])),
                      "series": [[d, round(float(v), 2)] for d, v in zip(days, s) if np.isfinite(v)]})
    be = {b["key"]: b["be_bp"] for b in board}
    spreads = []
    for sid, nm, a, b in SPREADS:
        if a not in Y or b not in Y:
            continue
        s = (Y[b] - Y[a]) * 100
        if not np.isfinite(s[-1]):
            continue
        # 듀레이션 중립 스티프너(짧은 쪽 매수, 긴 쪽 매도)의 3개월 캐리·롤다운, 스프레드 bp 기준
        st = be[a] - be[b] if a in be and b in be else None
        spreads.append({"id": sid, "name": nm, "legs": [a, b], "last": float(s[-1]), "d1m": _chg(s, 21), "z": _z(s), "pct": _pct(s), "steep_carry": st,
                        "series": [[d, round(float(v), 2)] for d, v in zip(days, s) if np.isfinite(v)]})
    grid = [round(0.25 * i, 2) for i in range(1, 201)]
    fitc = curve.ns_curve(fit_today, grid)
    rich = sorted([b for b in board if b["resid_z"] is not None], key=lambda b: b["resid_z"])
    top_fly = max(flies, key=lambda f: abs(f["z"] or 0)) if flies else None
    summary = {"date": last, "fund": fund, "best": max(board, key=lambda b: b["ratio"] or -9)["name"] if board else None,
               "cheap": rich[-1]["name"] if rich else None, "rich": rich[0]["name"] if rich else None,
               "fly": top_fly["name"] if top_fly else None, "fly_z": top_fly["z"] if top_fly else None, "generated_kst": generated}
    return {"generated_kst": generated, "date": last, "first": days[0], "n_days": len(days), "fund_key": fund_key, "fund_name": fund_name, "fund": fund, "h_months": 3,
            "prefix": cfg["prefix"],
            "board": board, "flies": flies, "spreads": spreads,
            "fit": {"lam": fit_today["lam"], "b": fit_today["b"], "rmse_bp": fit_today["rmse_bp"], "grid": grid, "y": [round(v, 4) for v in fitc],
                    "pts": [[TENOR[k], float(Y[k][-1])] for k in keys]},
            "resid": {k: [[d, round(float(v), 2)] for d, v in zip(days, resid[k]) if np.isfinite(v)] for k in keys},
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
    if fixture:
        state, gen = json.load(open(fixture, encoding="utf-8")), "fixture"
    else:
        state, gen = json.load(open(SRC, encoding="utf-8")), now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, gen)
    write(out)
    return out["summary"]
