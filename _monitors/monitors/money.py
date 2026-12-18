"""단기자금·신용 스트레스 모니터: 한국은행 ECOS 시장금리(817Y002)와 기준금리(722Y001)로
단기금리, 자금시장 스프레드(CP−CD, CD−통안, 콜−기준금리), 회사채 신용 스프레드, 종합 스트레스 지수를 계산한다.
2022년 10월 같은 단기자금 경색을 이력 안에서 비교할 수 있게 약 5년치를 받는다."""
from __future__ import annotations
import csv, json, os, re
from datetime import date, timedelta
import numpy as np
from monitors import ecos

from . import paths
STATE = paths.state("money.json")
DOCS = paths.docs("money")

# key, 통계표, 이름 정규식, 예비 코드, 표시 이름
SERIES = [
    ("base", "722Y001", r"기준금리", "0101000", "한국은행 기준금리"),
    ("call", "817Y002", r"^콜금리\(1일.*전체", "010101000", "콜금리(1일)"),
    ("cd91", "817Y002", r"^CD\(91일\)", "010502000", "CD 91일"),
    ("cp91", "817Y002", r"^CP\(91일\)", "010503000", "CP 91일"),
    ("msb91", "817Y002", r"^통안증권\(91일\)", "010400001", "통안채 91일"),
    ("msb1y", "817Y002", r"^통안증권\(1년\)", "010400000", "통안채 1년"),
    ("ktb3", "817Y002", r"^국고채\(3년\)", "010200000", "국고채 3년"),
    ("aa3", "817Y002", r"^회사채\(3년,\s*AA-\)", "010300000", "회사채 3년 AA-"),
    ("bbb3", "817Y002", r"^회사채\(3년,\s*BBB-\)", "010320000", "회사채 3년 BBB-"),
]
NAME = {s[0]: s[4] for s in SERIES}
# 스프레드: key, (a, b), 이름, 무엇을 뜻하는지
SPREADS = [
    ("cp_cd", ("cp91", "cd91"), "CP − CD", "기업 단기자금 조달 부담"),
    ("cd_msb", ("cd91", "msb91"), "CD − 통안 91일", "은행 단기 조달 부담"),
    ("call_base", ("call", "base"), "콜 − 기준금리", "하루짜리 자금 사정"),
    ("aa_ktb", ("aa3", "ktb3"), "AA- − 국고 3년", "우량 회사채 신용 위험"),
    ("bbb_aa", ("bbb3", "aa3"), "BBB- − AA-", "비우량 신용 위험"),
]
STRESS = ["cp_cd", "cd_msb", "aa_ktb", "bbb_aa"]  # 종합 지수에 넣는 스프레드(기준금리 차는 정책 변경 때 튀어 뺀다)
BACKFILL_DAYS = 5 * 365 + 10
Z_WIN = 750  # 약 3년 영업일 창으로 z-점수


def load() -> dict:
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"hist": {}, "codes": {}, "full": {}}


def _seed_from_ktb(state: dict):
    """국고채 모니터가 이미 받은 일별 값(콜, CD, 통안 91일, 국고 3년, 회사채)을 먼저 채워 ECOS 호출을 줄인다."""
    p = paths.state("ktb.json")
    if not os.path.exists(p):
        return 0
    try:
        kh = json.load(open(p, encoding="utf-8")).get("hist", {})
    except ValueError:
        return 0
    n = 0
    for d, row in kh.items():
        for k in ("call", "cd91", "msb91", "ktb3", "aa3", "bbb3"):
            if isinstance(row, dict) and row.get(k) is not None and d not in state["hist"].setdefault(k, {}):
                state["hist"][k][d] = row[k]; n += 1
    return n


def _segments(h: dict, full: bool, today: date) -> list[tuple[date, date]]:
    """받아야 할 구간: 처음이면 5년 전부, 앞쪽이 비었으면 그 앞부분, 그리고 마지막 값 10일 전부터 오늘까지."""
    first = today - timedelta(days=BACKFILL_DAYS)
    if not h:
        return [(first, today)]
    segs = []
    lo = date.fromisoformat(min(h))
    if not full and (lo - first).days > 15:
        segs.append((first, lo - timedelta(days=1)))
    segs.append((date.fromisoformat(max(h)) - timedelta(days=10), today))
    return segs


def fetch(state: dict, today: date) -> list[str]:
    log, lists = [], {}
    seeded = _seed_from_ktb(state)
    if seeded:
        log.append(f"국고채 모니터 상태에서 {seeded}개 값 재사용")
    full = state.setdefault("full", {})
    for k, stat, pat, fb, _ in SERIES:
        if stat not in lists:
            try:
                lists[stat] = [r for r in ecos.items(stat) if r.get("CYCLE") == "D"]
            except RuntimeError:
                lists[stat] = []
        hit = [r for r in lists[stat] if re.search(pat, (r.get("ITEM_NAME") or "").strip())]
        code = hit[0]["ITEM_CODE"] if hit else fb
        state["codes"][k] = f"{stat}/{code}" + ("" if hit else " 예비코드")
        h = state["hist"].setdefault(k, {})
        got, ok = 0, True
        for a, b in _segments(h, full.get(k, False), today):
            try:
                rows = ecos.series(stat, "D", f"{a:%Y%m%d}", f"{b:%Y%m%d}", code)
            except RuntimeError as e:
                log.append(f"{k} 실패({a}~{b}): {str(e)[:100]}")
                ok = False
                continue
            for t, v in rows:
                h[f"{t[:4]}-{t[4:6]}-{t[6:8]}"] = v
            got += len(rows)
        if ok:
            full[k] = True
        log.append(f"{k} {state['codes'][k]}: {got}행 (누적 {len(h)})")
    return log


def _view(H: dict) -> tuple[list[str], dict]:
    """국고 3년이 있는 날을 기준 날짜로 쓰고, 다른 계열은 그날까지의 마지막 값(최대 10일)을 이어 쓴다."""
    dates = sorted(H.get("ktb3", {}))
    out = {}
    for k in NAME:
        h = H.get(k, {})
        ks = sorted(h)
        col, j, last = [], 0, None
        for d in dates:
            while j < len(ks) and ks[j] <= d:
                last = ks[j]; j += 1
            ok = last is not None and (date.fromisoformat(d) - date.fromisoformat(last)).days <= (400 if k == "base" else 10)
            col.append(h[last] if ok else np.nan)
        out[k] = np.array(col, float)
    return dates, out


def _before(dates, ref):
    i = int(np.searchsorted(dates, ref, side="right")) - 1
    return i if i >= 0 else None


def _r(x, n=4):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def build(state: dict, generated: str) -> dict:
    H = state["hist"]
    dates, V = _view(H)
    if len(dates) < 250 or np.isnan(V["cd91"][-60:]).all():
        raise RuntimeError(f"이력 부족(국고 3년 {len(dates)}일)")
    n = len(dates)
    last = dates[-1]
    d0 = date.fromisoformat(last)
    refs = {"1w": (d0 - timedelta(days=7)).isoformat(), "1m": (d0 - timedelta(days=30)).isoformat(),
            "3m": (d0 - timedelta(days=91)).isoformat(), "1y": (d0 - timedelta(days=365)).isoformat()}
    ri = {h: _before(dates, r) for h, r in refs.items()}
    y1 = ri["1y"] or 0
    board = []
    for k in NAME:
        v = V[k]
        idx = np.where(~np.isnan(v))[0]
        if not len(idx):
            continue
        i = idx[-1]
        ch = {"1d": (v[i] - v[idx[-2]]) * 100 if len(idx) > 1 else None}
        for h, j in ri.items():
            ch[h] = (v[i] - v[j]) * 100 if j is not None and np.isfinite(v[j]) else None
        w = v[y1:][~np.isnan(v[y1:])]
        board.append({"key": k, "name": NAME[k], "last": float(v[i]), "date": dates[i], "chg": {h: _r(x, 1) for h, x in ch.items()},
                      "lo1y": float(w.min()), "hi1y": float(w.max()), "code": state.get("codes", {}).get(k)})
    # 스프레드(bp)와 백분위, 이력 최고
    spreads, Z = {}, []
    for key, (a, b), nm, what in SPREADS:
        s = (V[a] - V[b]) * 100
        ok = ~np.isnan(s)
        if ok.sum() < 60:
            continue
        sv = s[ok]
        i = np.where(ok)[0][-1]
        imax = int(np.nanargmax(s))
        prev = {h: (s[j] if j is not None and np.isfinite(s[j]) else None) for h, j in ri.items()}
        spreads[key] = {"name": nm, "what": what, "last": float(s[i]), "pct": float((sv <= s[i]).mean() * 100),
                        "max": float(s[imax]), "max_date": dates[imax], "mean": float(sv.mean()),
                        "chg": {h: _r(s[i] - p, 1) if p is not None else None for h, p in prev.items()},
                        "series": [[d, round(float(x), 1)] for d, x in zip(dates, s) if np.isfinite(x)]}
        if key in STRESS:
            z = np.full(n, np.nan)
            for t in range(n):
                lo = max(0, t - Z_WIN + 1)
                win = s[lo:t + 1]; win = win[~np.isnan(win)]
                if len(win) >= 120 and np.isfinite(s[t]):
                    sd = win.std(ddof=1)
                    z[t] = (s[t] - win.mean()) / sd if sd > 0 else 0.0
            Z.append(z)
    stress = None
    if Z:
        M = np.vstack(Z)
        cnt = (~np.isnan(M)).sum(0)
        tot = np.where(np.isnan(M), 0.0, M).sum(0)
        comp = np.where(cnt >= 2, tot / np.maximum(cnt, 1), np.nan)
        ok = ~np.isnan(comp)
        if ok.sum() > 20:
            cv = comp[ok]
            i = np.where(ok)[0][-1]
            imax = int(np.nanargmax(comp))
            parts = {k: _r(Z[j][i], 2) for j, k in enumerate([k for k in STRESS if k in spreads])}
            stress = {"last": float(comp[i]), "pct": float((cv <= comp[i]).mean() * 100), "max": float(comp[imax]), "max_date": dates[imax],
                      "parts": parts, "series": [[d, round(float(x), 3)] for d, x in zip(dates, comp) if np.isfinite(x)],
                      "level": "높음" if comp[i] >= 1.5 else "주의" if comp[i] >= 0.75 else "보통" if comp[i] > -0.75 else "낮음"}
    rates = {k: [[d, float(x)] for d, x in zip(dates, V[k]) if np.isfinite(x)] for k in ("base", "call", "cd91", "cp91", "msb91", "msb1y")}
    # 시장이 반영한 기준금리 경로: 통안 1년 − 기준금리(양수면 인상, 음수면 인하 쪽)
    path = None
    if len(rates["msb1y"]) and np.isfinite(V["base"][-1]) and np.isfinite(V["msb1y"][-1]):
        path = {"bp": float((V["msb1y"][-1] - V["base"][-1]) * 100), "msb1y": float(V["msb1y"][-1]), "base": float(V["base"][-1])}
    g = {b["key"]: b for b in board}
    summary = {"date": last, "cd91": g.get("cd91", {}).get("last"), "cp91": g.get("cp91", {}).get("last"),
               "cp_cd_bp": spreads.get("cp_cd", {}).get("last"), "aa_ktb_bp": spreads.get("aa_ktb", {}).get("last"),
               "stress": stress["last"] if stress else None, "stress_level": stress["level"] if stress else None, "generated_kst": generated}
    return {"generated_kst": generated, "date": last, "refs": refs, "board": board, "spreads": spreads, "stress": stress,
            "rates": rates, "path": path, "names": NAME, "n_days": n, "first": dates[0], "summary": summary}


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
    json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    out = _clean(out)
    json.dump(out, open(os.path.join(DOCS, "data", "latest.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    json.dump(out["summary"], open(os.path.join(DOCS, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, allow_nan=False)
    keys = list(NAME)
    dates = sorted(set().union(*[state["hist"].get(k, {}).keys() for k in keys]))
    with open(os.path.join(DOCS, "data", "history.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["date"] + [NAME[k] for k in keys])
        for d in dates:
            w.writerow([d] + [state["hist"].get(k, {}).get(d, "") for k in keys])


def run(fixture: str | None = None) -> dict:
    from monitors.http import now_kst
    if fixture:
        state, gen = json.load(open(fixture, encoding="utf-8")), "fixture"
    else:
        state = load()
        for line in fetch(state, now_kst().date()):
            print("  money", line)
        gen = now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, gen)
    write(state, out)
    return out["summary"]
