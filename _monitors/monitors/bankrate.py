"""은행 예대금리 모니터: 한국은행 ECOS 예금은행 가중평균금리(신규취급액 기준, 월).
대출·수신 금리, 예대금리차, 기준금리 대비 가산폭, 기준금리 변화가 대출·예금 금리에 얼마나 옮겨갔는지(전가율)를 본다.
항목 코드는 통계표 항목 목록에서 이름으로 찾고, 못 찾은 항목은 건너뛴다(어느 이름을 썼는지 상태에 남긴다)."""
from __future__ import annotations
import csv, json, os, re
from datetime import date
import numpy as np
from monitors import ecos

from . import paths
STATE = paths.state("bankrate.json")
DOCS = paths.docs("bank-rates")

# key, 통계표, 이름 정규식(공백 제거 후 비교), 표시 이름, 묶음
SERIES = [
    ("base", "722Y001", r"^한국은행기준금리$|^기준금리$", "한국은행 기준금리", "policy"),
    ("loan", "121Y006", r"^대출평균|^총대출", "대출 평균", "loan"),
    ("corp", "121Y006", r"^기업대출$", "기업대출", "loan"),
    ("large", "121Y006", r"^대기업$|^대기업대출$", "대기업", "loan"),
    ("sme", "121Y006", r"^중소기업$|^중소기업대출$", "중소기업", "loan"),
    ("hh", "121Y006", r"^가계대출$", "가계대출", "loan"),
    ("mort", "121Y006", r"^주택담보대출$", "주택담보대출", "loan"),
    ("credit", "121Y006", r"^일반신용대출|^신용대출", "일반신용대출", "loan"),
    ("dep", "121Y002", r"^저축성수신$", "저축성 수신 평균", "dep"),
    ("td", "121Y002", r"^정기예금$", "정기예금", "dep"),
    ("cd_iss", "121Y002", r"^CD$|^양도성예금증서$", "CD 발행", "dep"),
]
NAME = {s[0]: s[3] for s in SERIES}
# 이름으로 못 찾을 때 쓰는 예비 코드. 121Y006은 BECBLA01 대출 평균, 02 기업, 03 가계 순서다(02·03은 실제 실행에서 이름으로 확인).
FALLBACK = {"base": "0101000", "loan": "BECBLA01"}
GROUP = {s[0]: s[4] for s in SERIES}
YEARS = 8


def _norm(t: str) -> str:
    t = str(t).strip()
    return f"{t[:4]}-{t[4:6]}" if re.fullmatch(r"\d{6}", t) else t


def load() -> dict:
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"hist": {}, "codes": {}}


def clean_name(t) -> str:
    """ECOS 항목 이름에서 공백과 끝의 각주 표시('대출평균 1)' → '대출평균')를 뺀다."""
    return re.sub(r"\d+\)$", "", re.sub(r"\s+", "", str(t or "")))


def pick(items: list[dict], pat: str) -> dict | None:
    """월 주기 항목 가운데 이름이 맞는 첫 항목. 같은 이름이 여러 단계에 있으면 위쪽(코드가 짧은) 것."""
    hit = [r for r in items if r.get("CYCLE") == "M" and re.search(pat, clean_name(r.get("ITEM_NAME")))]
    hit.sort(key=lambda r: len(str(r.get("ITEM_CODE", ""))))
    return hit[0] if hit else None


def fetch(state: dict, today: date) -> list[str]:
    log, lists = [], {}
    for k, stat, pat, _, _ in SERIES:
        if stat not in lists:
            try:
                lists[stat] = ecos.items(stat)
            except RuntimeError as e:
                lists[stat] = []
                log.append(f"{stat} 항목 목록 실패: {str(e)[:80]}")
        it = pick(lists[stat], pat)
        if not it and k in FALLBACK:
            it = {"ITEM_CODE": FALLBACK[k], "ITEM_NAME": "예비코드"}
        if not it:
            names = [f"{r.get('ITEM_CODE')} {r.get('ITEM_NAME')}" for r in lists[stat] if r.get("CYCLE") == "M"][:25]
            log.append(f"{k} 항목을 이름으로 못 찾음 ({stat}) · 월 항목: {' | '.join(names)}")
            continue
        code = it["ITEM_CODE"]
        state["codes"][k] = f"{stat}/{code} {clean_name(it.get('ITEM_NAME', ''))}".strip()
        h = state["hist"].setdefault(k, {})
        start = f"{today.year - YEARS}01" if not h else max(h).replace("-", "")[:4] + "01"
        try:
            rows = ecos.series(stat, "M", start, f"{today:%Y%m}", code)
        except RuntimeError as e:
            log.append(f"{k} 실패: {str(e)[:100]}")
            continue
        for t, v in rows:
            h[_norm(t)] = v
        log.append(f"{k} {state['codes'][k]}: {len(rows)}행 (누적 {len(h)})")
    return log


def _months(H):
    ms = sorted(set(H.get("loan", {})) & set(H.get("dep", {})))
    return ms


def _shift(m: str, k: int) -> str:
    y, mo = int(m[:4]), int(m[5:7]) - 1 + k
    y += mo // 12
    return f"{y:04d}-{mo % 12 + 1:02d}"


def _base_at(H, m):
    b = H.get("base", {})
    ks = [x for x in sorted(b) if x <= m]
    return b[ks[-1]] if ks else None


def passthrough(H: dict, months: list[str]) -> dict | None:
    """가장 최근 기준금리 방향 전환점(최고 또는 최저) 이후 기준금리 누적 변화 대비 각 금리의 누적 변화."""
    base = [(m, _base_at(H, m)) for m in months]
    base = [(m, v) for m, v in base if v is not None]
    if len(base) < 13:
        return None
    vals = [v for _, v in base]
    last = vals[-1]
    # 마지막으로 기준금리가 움직인 방향
    i = len(vals) - 1
    while i > 0 and vals[i - 1] == last:
        i -= 1
    if i == 0:
        return None
    up = last > vals[i - 1]
    # 같은 방향 움직임이 시작되기 직전 고점/저점
    j = i - 1
    while j > 0 and ((vals[j - 1] <= vals[j]) if up else (vals[j - 1] >= vals[j])):
        j -= 1
    start = base[j][0]
    db = last - vals[j]
    if abs(db) < 0.2:
        return None
    rows = []
    for k in NAME:
        if k == "base" or start not in H.get(k, {}):
            continue
        h = H[k]
        lk = max(h)
        d = h[lk] - h[start]
        rows.append({"key": k, "name": NAME[k], "from": h[start], "to": h[lk], "chg_bp": round(d * 100, 1), "ratio": round(d / db * 100, 1)})
    return {"start": start, "end": base[-1][0], "base_from": vals[j], "base_to": last, "base_bp": round(db * 100, 1),
            "dir": "인상" if up else "인하", "rows": rows}


def _check_mix(H: dict, months: list[str]):
    """대출 평균은 기업대출과 가계대출의 가중평균이라 둘 사이(±0.3%p)에 있어야 한다.
    항목 코드를 잘못 잡았을 때 엉뚱한 계열로 화면을 덮어쓰지 않도록 최근 12개월을 확인한다."""
    c, h = H.get("corp", {}), H.get("hh", {})
    bad = [m for m in months[-12:] if m in c and m in h
           and not (min(c[m], h[m]) - 0.3 <= H["loan"][m] <= max(c[m], h[m]) + 0.3)]
    if len(bad) > 2:
        raise RuntimeError(f"대출 평균이 기업·가계 대출 금리 사이를 벗어남({', '.join(bad[:3])}…) — 항목 코드 확인 필요")


def build(state: dict, generated: str) -> dict:
    H = state["hist"]
    months = _months(H)
    if len(months) < 24:
        raise RuntimeError(f"대출·수신 금리 이력 부족({len(months)}개월)")
    last = months[-1]
    _check_mix(H, months)
    m1, y1 = _shift(last, -1), _shift(last, -12)
    Hc = dict(H)  # 기준금리는 바뀐 달만 있어도 매달 값으로 이어 쓴다
    Hc["base"] = {m: _base_at(H, m) for m in months if _base_at(H, m) is not None}
    board = []
    for k in NAME:
        h = Hc.get(k, {})
        if not h:
            continue
        lk = last if last in h else max(h)
        v = h[lk]
        b = _base_at(H, lk)
        w = [h[m] for m in h if m > y1]
        board.append({"key": k, "name": NAME[k], "group": GROUP[k], "month": lk, "last": v,
                      "m1": round((v - h[m1]) * 100, 1) if m1 in h else None, "y1": round((v - h[y1]) * 100, 1) if y1 in h else None,
                      "over_base": round((v - b) * 100, 1) if b is not None and k != "base" else None,
                      "lo1y": min(w) if w else None, "hi1y": max(w) if w else None, "code": state.get("codes", {}).get(k)})
    # 예대금리차(신규취급액 기준) = 대출 평균 − 저축성 수신 평균
    gap = [[m, round((H["loan"][m] - H["dep"][m]) * 100, 1)] for m in months]
    gv = np.array([g[1] for g in gap])
    gap_hh = [[m, round((H["hh"][m] - H["dep"][m]) * 100, 1)] for m in months if m in H.get("hh", {})]
    imax, imin = int(gv.argmax()), int(gv.argmin())
    gapinfo = {"last": float(gv[-1]), "m1": float(gv[-1] - gv[-2]), "y1": float(gv[-1] - gv[-13]) if len(gv) > 12 else None,
               "avg": float(gv.mean()), "pct": float((gv <= gv[-1]).mean() * 100), "max": [gap[imax][0], float(gv[imax])], "min": [gap[imin][0], float(gv[imin])],
               "hh_last": gap_hh[-1][1] if gap_hh else None}
    series = {k: [[m, H[k][m]] for m in sorted(H[k]) if m >= months[0]] for k in NAME if H.get(k)}
    # 기준금리를 월 단위로 이어 쓴 선
    series["base"] = [[m, _base_at(H, m)] for m in months if _base_at(H, m) is not None]
    over = {k: [[m, round((H[k][m] - _base_at(H, m)) * 100, 1)] for m in months if m in H.get(k, {}) and _base_at(H, m) is not None] for k in ("loan", "mort", "credit", "dep") if H.get(k)}
    # 최근 13개월 월간 변화(bp) 열지도
    tm = months[-13:]
    heat = {"months": tm[1:], "rows": []}
    for k in NAME:
        h = Hc.get(k)
        if not h:
            continue
        heat["rows"].append({"key": k, "name": NAME[k], "v": [round((h[b] - h[a]) * 100, 1) if a in h and b in h and h[a] is not None and h[b] is not None else None for a, b in zip(tm, tm[1:])]})
    pt = passthrough(H, months)
    g = {b["key"]: b for b in board}
    summary = {"month": last, "loan": g["loan"]["last"], "dep": g["dep"]["last"], "gap_bp": gapinfo["last"],
               "mort": g.get("mort", {}).get("last"), "base": _base_at(H, last), "generated_kst": generated}
    return {"generated_kst": generated, "month": last, "board": board, "gap": gap, "gap_hh": gap_hh, "gapinfo": gapinfo, "series": series,
            "over": over, "heat": heat, "pass": pt, "names": NAME, "n_months": len(months), "first": months[0], "summary": summary}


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
    keys = [k for k in NAME if state["hist"].get(k)]
    ms = sorted(set().union(*[state["hist"][k].keys() for k in keys]))
    with open(os.path.join(DOCS, "data", "history.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["month"] + [NAME[k] for k in keys])
        for m in ms:
            w.writerow([m] + [state["hist"][k].get(m, "") for k in keys])


def run(fixture: str | None = None) -> dict:
    from monitors.http import now_kst
    if fixture:
        state, gen = json.load(open(fixture, encoding="utf-8")), "fixture"
    else:
        state = load()
        for line in fetch(state, now_kst().date()):
            print("  bankrate", line)
        gen = now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, gen)
    write(state, out)
    return out["summary"]
