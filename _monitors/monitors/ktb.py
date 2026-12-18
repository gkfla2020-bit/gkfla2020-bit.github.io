"""국고채 수익률 곡선: ECOS에서 새 금리를 받아 state/ktb.json에 더하고 lab/ktb-curve/를 다시 만든다."""
from __future__ import annotations
import argparse, csv, json, os, sys
from datetime import date, timedelta
from monitors import ecos, curve as model

from . import paths
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = paths.state("ktb.json")
DOCS = paths.docs("ktb-curve")
BACKFILL_DAYS = 760   # 처음 실행 때 약 2년치


def load_state() -> dict:
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    return {"codes": {}, "hist": {}}


def fetch(state: dict) -> list[str]:
    log = []
    codes = ecos.item_codes()
    state["codes"] = codes
    hist = state["hist"]
    end = ecos.now_kst().date()
    last = max(hist) if hist else None
    start = (date.fromisoformat(last) - timedelta(days=10)) if last else end - timedelta(days=BACKFILL_DAYS)
    for k, meta in codes.items():
        try:
            rows = ecos.history(meta["code"], start, end)
        except RuntimeError as e:
            log.append(f"{k}: 실패 {e}")
            continue
        for d, v in rows:
            hist.setdefault(d, {})[k] = v
        log.append(f"{k} ({meta['from']} {meta['code']} {meta.get('name') or ''}): {len(rows)}행")
    return log


def build(state: dict, generated: str) -> dict:
    hist = {d: v for d, v in state["hist"].items() if v}
    dates = sorted(hist)
    # 최신일: 국고채 3년과 10년이 모두 있는 마지막 날
    full = [d for d in dates if all(hist[d].get(k) is not None for k in ("ktb3", "ktb10"))]
    if not full:
        raise SystemExit("국고채 3년·10년 데이터가 없습니다")
    last = full[-1]
    keys = [k for k in ecos.KTB if hist[last].get(k) is not None]
    tau = [ecos.TENOR[k] for k in keys]
    y = [hist[last][k] for k in keys]
    fit = model.ns_fit(tau, y)
    grid = [round(0.25 * i, 2) for i in range(1, 201)]  # 0.25~50년
    ch = model.changes(hist, list(ecos.TENOR), last)

    def curve_at(d):
        if not d:
            return None
        ks = [k for k in ecos.KTB if hist[d].get(k) is not None]
        return {"date": d, "pts": [[ecos.TENOR[k], hist[d][k]] for k in ks]}

    past = {h: curve_at(ch["ref"][h]) for h in ("1w", "1m", "ytd", "1y")}

    def series(k, n=520):
        return [[d, hist[d][k]] for d in dates if hist[d].get(k) is not None][-n:]

    def spread(a, b, n=520):
        return [[d, round((hist[d][a] - hist[d][b]) * 100, 1)] for d in dates if hist[d].get(a) is not None and hist[d].get(b) is not None][-n:]

    pca_keys = [k for k in ("ktb1", "ktb3", "ktb5", "ktb10", "ktb20", "ktb30") if hist[last].get(k) is not None]
    out = {
        "generated_kst": generated,
        "date": last,
        "source": "한국은행 ECOS 817Y002 시장금리(일별)",
        "labels": ecos.LABEL,
        "tenor": ecos.TENOR,
        "codes": state.get("codes", {}),
        "today": {k: hist[last].get(k) for k in ecos.TENOR},
        "changes": ch,
        "curve": {"pts": [[t, v] for t, v in zip(tau, y)], "past": past,
                  "ns": {"lam": fit["lam"], "b": fit["b"], "rmse_bp": fit["rmse_bp"],
                         "fit": [[t, round(v, 4)] for t, v in zip(grid, model.ns_curve(fit, grid))],
                         "fwd": [[t, round(v, 4)] for t, v in zip(grid, model.ns_forward(fit, grid))]}},
        "series": {k: series(k) for k in ("ktb3", "ktb10", "ktb30", "cd91", "aa3")},
        "spreads": {"10y_3y": spread("ktb10", "ktb3"), "30y_10y": spread("ktb30", "ktb10"),
                    "aa3_ktb3": spread("aa3", "ktb3"), "ktb3_cd": spread("ktb3", "cd91")},
        "pca": model.pca(hist, pca_keys),
        "duration": [{"k": k, "T": ecos.TENOR[k], "y": hist[last][k], **model.par_duration(hist[last][k], ecos.TENOR[k])} for k in keys],
        "n_days": len(dates), "first": dates[0],
    }
    cur = lambda k: out["today"].get(k)
    sp = lambda a, b: round((cur(a) - cur(b)) * 100, 1) if cur(a) is not None and cur(b) is not None else None
    out["summary"] = {"date": last, "ktb3": cur("ktb3"), "ktb10": cur("ktb10"), "ktb30": cur("ktb30"),
                      "d1_ktb3_bp": ch["bp"]["ktb3"]["1d"], "d1_ktb10_bp": ch["bp"]["ktb10"]["1d"],
                      "s10_3_bp": sp("ktb10", "ktb3"), "credit_aa_bp": sp("aa3", "ktb3"), "generated_kst": generated}
    return out


def write(state: dict, out: dict):
    os.makedirs(os.path.join(DOCS, "data"), exist_ok=True)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    with open(os.path.join(DOCS, "data", "latest.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(DOCS, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(out["summary"], f, ensure_ascii=False, indent=1)
    keys = list(ecos.TENOR)
    with open(os.path.join(DOCS, "data", "history.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(["date"] + [ecos.LABEL[k] for k in keys])
        for d in sorted(state["hist"]):
            w.writerow([d] + ["" if state["hist"][d].get(k) is None else state["hist"][d][k] for k in keys])


def run(fixture: str | None = None) -> dict:
    if fixture:
        with open(fixture, encoding="utf-8") as f:
            state = json.load(f)
        generated = "fixture"
    else:
        state = load_state()
        for line in fetch(state):
            print("  ktb", line)
        generated = ecos.now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, generated)
    write(state, out)
    return out["summary"]
