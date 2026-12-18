"""커브 국면 모니터: 국고채와 미국 금리 모니터가 쌓아 둔 이력을 다시 읽어, 기간마다 금리 수준(10년)과 기울기(10년 − 단기)가
어느 쪽으로 움직였는지로 강세·약세 스티프닝·플래트닝 네 국면을 나눈다. 새로 받는 자료는 없다."""
from __future__ import annotations
import json, os
import numpy as np
from . import paths

KTB = paths.state("ktb.json")
USR = paths.state("usrates.json")
DOCS = paths.docs("regime")
WINS = [5, 21, 63]
REG = {"bs": "강세 스티프닝", "bf": "강세 플래트닝", "es": "약세 스티프닝", "ef": "약세 플래트닝"}
MARKETS = [("kr", "국고채", "ktb3", "ktb10", "3년", "10년"), ("us", "미 국채", "y2", "y10", "2년", "10년")]
THR = 2.0   # bp: 이보다 작은 움직임은 '보합'으로 본다


def _cls(dl: float, ds: float) -> str:
    if abs(dl) < THR and abs(ds) < THR:
        return "flat"
    if abs(dl) < THR:
        return "st" if ds > 0 else "fl"
    return ("b" if dl < 0 else "e") + ("s" if ds >= 0 else "f")


NAMES = dict(REG, flat="보합", st="수준 그대로 스티프닝", fl="수준 그대로 플래트닝")


def _market(hist: dict, s: str, l: str, sn: str, ln: str, name: str, mid: str):
    days = [d for d in sorted(hist) if hist[d].get(s) is not None and hist[d].get(l) is not None]
    if len(days) < 300:
        raise RuntimeError(f"{name} 이력 부족({len(days)}일)")
    days = days[-750:]
    L = np.array([hist[d][l] for d in days], float) * 100
    S = L - np.array([hist[d][s] for d in days], float) * 100
    now = []
    for w in WINS:
        dl, ds = float(L[-1] - L[-1 - w]), float(S[-1] - S[-1 - w])
        now.append({"w": w, "dl": dl, "ds": ds, "reg": _cls(dl, ds)})
    w = 21
    dL, dS = L[w:] - L[:-w], S[w:] - S[:-w]
    rd = days[w:]
    regs = [_cls(a, b) for a, b in zip(dL, dS)]
    last250 = regs[-250:]
    share = {k: last250.count(k) / len(last250) * 100 for k in list(REG) + ["flat", "st", "fl"]}
    # 국면 구간: 같은 국면이 이어진 날을 한 덩어리로
    runs, cur = [], None
    for d, r in zip(rd, regs):
        if cur and cur["reg"] == r:
            cur["to"] = d; cur["n"] += 1
        else:
            cur = {"reg": r, "from": d, "to": d, "n": 1}; runs.append(cur)
    trans = {a: {b: 0 for b in REG} for a in REG}
    main = [r["reg"] for r in runs if r["reg"] in REG]
    for a, b in zip(main, main[1:]):
        if a != b:
            trans[a][b] += 1
    avg_len = {k: (float(np.mean([r["n"] for r in runs if r["reg"] == k])) if any(r["reg"] == k for r in runs) else None) for k in NAMES}
    cur_run = runs[-1]
    return {"id": mid, "name": name, "short": sn, "long": ln, "date": days[-1], "first": days[0], "n_days": len(days),
            "level": float(L[-1] / 100), "slope": float(S[-1]), "now": now,
            "share": share, "trans": trans, "avg_len": avg_len, "run": cur_run, "runs": runs[-150:],
            "scatter": [[round(float(a), 1), round(float(b), 1)] for a, b in zip(dL[-250:], dS[-250:])],
            "level_series": [[d, round(float(v) / 100, 3)] for d, v in zip(days, L)],
            "slope_series": [[d, round(float(v), 1)] for d, v in zip(days, S)],
            "reg_series": [[d, r] for d, r in zip(rd, regs)]}


def build(ktb: dict, usr: dict, generated: str) -> dict:
    out = {}
    src = {"kr": ktb.get("hist", {}), "us": usr.get("hist", {})}
    for mid, name, s, l, sn, ln in MARKETS:
        try:
            out[mid] = _market(src[mid], s, l, sn, ln, name, mid)
        except RuntimeError:
            out[mid] = None
    live = [m for m in out.values() if m]
    if not live:
        raise RuntimeError("국면을 나눌 이력이 없음")
    pick = lambda m: (m["now"][1]["reg"] if m else None)
    summary = {"date": max(m["date"] for m in live), "kr": pick(out["kr"]), "us": pick(out["us"]),
               "kr_name": NAMES.get(pick(out["kr"])) if out["kr"] else None, "us_name": NAMES.get(pick(out["us"])) if out["us"] else None,
               "kr_days": out["kr"]["run"]["n"] if out["kr"] else None, "us_days": out["us"]["run"]["n"] if out["us"] else None, "generated_kst": generated}
    return {"generated_kst": generated, "date": summary["date"], "thr": THR, "wins": WINS, "names": NAMES, "markets": [out[m[0]] for m in MARKETS if out[m[0]]], "summary": summary}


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
        ktb, usr, gen = L(fixture), L(os.path.join(b, "fixture_usrates.json")), "fixture"
    else:
        ktb, usr, gen = L(KTB), L(USR), now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(ktb, usr, gen)
    write(out)
    return out["summary"]
