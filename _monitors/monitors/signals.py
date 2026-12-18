"""시그널 보드: 다른 모니터가 방금 계산한 결과(data/latest.json)를 읽어, 미리 정한 조건에 걸린 것을 한 화면에 모은다.
조건이 처음 켜진 날과 꺼진 날을 상태에 남겨, '오늘 새로 켜짐'과 '계속 켜져 있음'을 구분한다.
값을 새로 받지 않는다. 블로그에 없는 모니터의 조건은 '자료 없음'으로 표시한다."""
from __future__ import annotations
import json, os

from . import paths
STATE = paths.state("signals.json")
DOCS = paths.docs("signals")
LEVELS = {"alert": 3, "watch": 2, "info": 1}


def _load(tool: str):
    p = paths.docs(tool, "data", "latest.json")
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding="utf-8"))
    except ValueError:
        return None


def _board(d, key):
    for b in (d or {}).get("board", []):
        if b.get("key") == key:
            return b
    return {}


def _hb(d, T):
    return next((b for b in (d or {}).get("board", []) if b.get("T") == T), {})


def _fw(d, side, fid):
    return next((x.get("move_bp") for x in ((d or {}).get(side) or {}).get("fwd", []) if x.get("id") == fid), None)


def _mk(d, mid):
    m = next((x for x in (d or {}).get("markets", []) if x.get("id") == mid), None)
    return m["now"][1]["ds"] if m else None


def _sg(d, sid, k):
    s = next((x for x in (d or {}).get("segs", []) if x.get("id") == sid), None)
    return s.get(k) if s else None


def _g(d, *path):
    for k in path:
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


# id, 모니터 폴더, 조건 이름, 단계, 기준 설명, 값 함수(d -> 숫자 또는 None), 켜짐 판단(v -> bool), 값 표시 단위
def _rules():
    return [
        ("ktb_inv", "ktb-curve", "국고채 10년−3년 역전", "alert", "0bp 미만", lambda d: _g(d, "summary", "s10_3_bp"), lambda v: v < 0, "bp"),
        ("ktb_move", "ktb-curve", "국고채 10년 하루 급변", "watch", "±7bp 이상", lambda d: _g(d, "summary", "d1_ktb10_bp"), lambda v: abs(v) >= 7, "bp"),
        ("risk_hot", "cross-asset", "위험 온도 과열", "watch", "80 이상", lambda d: _g(d, "temp"), lambda v: v >= 80, ""),
        ("risk_cold", "cross-asset", "위험 회피 국면", "watch", "20 이하", lambda d: _g(d, "temp"), lambda v: v <= 20, ""),
        ("kr_real", "kr-macro", "실질 기준금리 마이너스", "info", "기준금리 − 물가 < 0",
         lambda d: (_g(d, "summary", "base") - _g(d, "summary", "cpi")) if _g(d, "summary", "base") is not None and _g(d, "summary", "cpi") is not None else None, lambda v: v < 0, "%p"),
        ("kr_cpi", "kr-macro", "물가 목표 크게 웃돎", "watch", "소비자물가 3% 이상", lambda d: _g(d, "summary", "cpi"), lambda v: v >= 3, "%"),
        ("us_inv", "us-rates", "미 국채 10년−2년 역전", "alert", "0bp 미만", lambda d: _g(d, "summary", "s10_2_bp"), lambda v: v < 0, "bp"),
        ("us_move", "us-rates", "미 국채 10년 하루 급변", "watch", "±10bp 이상", lambda d: _g(d, "summary", "d1_y10_bp"), lambda v: abs(v) >= 10, "bp"),
        ("us_hy", "us-rates", "하이일드 스프레드 이력 상단", "watch", "80백분위 이상", lambda d: _g(d, "summary", "hy_pct"), lambda v: v >= 80, "백분위"),
        ("fx_move", "fx", "원/달러 하루 급변", "watch", "±1% 이상", lambda d: _g(_board(d, "usd"), "chg", "1d"), lambda v: abs(v) >= 1, "%"),
        ("fx_high", "fx", "원/달러 52주 고점권", "watch", "52주 위치 95 이상", lambda d: _board(d, "usd").get("pos52"), lambda v: v >= 95, ""),
        ("fx_vol", "fx", "원/달러 변동성 이력 상단", "watch", "20일 변동성 90백분위 이상", lambda d: _board(d, "usd").get("vol_pct"), lambda v: v >= 90, "백분위"),
        ("mm_stress", "money", "국내 단기자금 스트레스", "watch", "지수 0.75 이상(1.5 이상 경보)", lambda d: _g(d, "stress", "last"), lambda v: v >= 0.75, ""),
        ("mm_cpcd", "money", "CP−CD 이력 상단", "watch", "90백분위 이상", lambda d: _g(d, "spreads", "cp_cd", "pct"), lambda v: v >= 90, "백분위"),
        ("usl_sofr", "us-liquidity", "SOFR가 정책금리 범위 상단 쪽", "watch", "범위 위치 75 이상", lambda d: _board(d, "SOFR").get("pos"), lambda v: v >= 75, ""),
        ("usl_rrp", "us-liquidity", "역레포 완충 거의 소진", "info", "500억 달러 미만", lambda d: _g(d, "rrp", "last"), lambda v: v < 50, "십억 달러"),
        ("usl_srf", "us-liquidity", "상설레포 이용 잦음", "watch", "최근 90일 3일 이상", lambda d: _g(d, "repo", "used90"), lambda v: v >= 3, "일"),
        ("eq_move", "kr-equity", "코스피 하루 급변", "watch", "±2% 이상", lambda d: _g(_board(d, "kospi"), "chg", "1d"), lambda v: abs(v) >= 2, "%"),
        ("eq_dd", "kr-equity", "코스피 고점 대비 10% 넘게 하락", "watch", "고점 대비 −10% 이하", lambda d: _board(d, "kospi").get("dd"), lambda v: v <= -10, "%"),
        ("eq_sell", "kr-equity", "외국인 20일 순매도 이력 하단", "watch", "20일 합 5백분위 이하", lambda d: _g(d, "flows", "frn_k", "pct20"), lambda v: v <= 5, "백분위"),
        ("eq_buy", "kr-equity", "외국인 20일 순매수 이력 상단", "info", "20일 합 95백분위 이상", lambda d: _g(d, "flows", "frn_k", "pct20"), lambda v: v >= 95, "백분위"),
        ("rv_fly", "ktb-rv", "국고채 버터플라이 1년 범위 이탈", "info", "|z| 2 이상", lambda d: max([abs(x.get("z") or 0) for x in (d or {}).get("flies", [])] or [None]) if (d or {}).get("flies") else None, lambda v: v >= 2, "σ"),
        ("ust_fly", "ust-rv", "미 국채 버터플라이 1년 범위 이탈", "info", "|z| 2 이상", lambda d: max([abs(x.get("z") or 0) for x in (d or {}).get("flies", [])] or [None]) if (d or {}).get("flies") else None, lambda v: v >= 2, "σ"),
        ("hg_pick", "hedge", "10년 환헤지 픽업이 1년 범위 밖", "info", "|z| 2 이상", lambda d: _g(_hb(d, 10), "pick_z"), lambda v: abs(v) >= 2, "σ"),
        ("hg_cost", "hedge", "헤지 비용이 1년 중 가장 큰 쪽", "watch", "헤지 프리미엄 5백분위 이하", lambda d: (d or {}).get("hedge_pct"), lambda v: v <= 5, "백분위"),
        ("pol_kr", "policy", "한국 시장금리가 1년 안 기준금리 변경을 가격에 담음", "info", "3개월→1년 선도가 기준금리와 ±20bp 이상", lambda d: _fw(d, "kr", "f3m1y"), lambda v: abs(v) >= 20, "bp"),
        ("pol_us", "policy", "미국 시장금리가 1년 안 정책금리 변경을 가격에 담음", "info", "6개월→1년 선도가 정책금리와 ±20bp 이상", lambda d: _fw(d, "us", "f6m6m"), lambda v: abs(v) >= 20, "bp"),
        ("rg_kr", "regime", "국고채 장단기 기울기 1개월 급변", "info", "10년−3년이 1개월에 ±15bp 이상", lambda d: _mk(d, "kr"), lambda v: abs(v) >= 15, "bp"),
        ("rg_us", "regime", "미 국채 장단기 기울기 1개월 급변", "info", "10년−2년이 1개월에 ±15bp 이상", lambda d: _mk(d, "us"), lambda v: abs(v) >= 15, "bp"),
        ("cr_aa", "credit", "국내 AA- 스프레드가 1년 범위 위쪽", "watch", "1년 z 2 이상", lambda d: _sg(d, "aa", "z"), lambda v: v >= 2, "σ"),
        ("cr_hy", "credit", "미국 하이일드 스프레드 1개월 급확대", "watch", "1개월 +50bp 이상", lambda d: _sg(d, "hy", "d1m"), lambda v: v >= 50, "bp"),
        ("bank_gap", "bank-rates", "예대금리차 이력 상단", "info", "90백분위 이상", lambda d: _g(d, "gapinfo", "pct"), lambda v: v >= 90, "백분위"),
    ]


def _date(d):
    return (d or {}).get("date") or (d or {}).get("month")


def load() -> dict:
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"on": {}, "log": []}


def build(state: dict, generated: str, today: str) -> dict:
    cache, checks = {}, []
    for rid, tool, title, level, rule, fv, fon, unit in _rules():
        if tool not in cache:
            cache[tool] = _load(tool)
        d = cache[tool]
        try:
            v = fv(d) if d else None
        except (TypeError, KeyError):
            v = None
        on = bool(v is not None and fon(v))
        lv = level
        if rid == "mm_stress" and v is not None and v >= 1.5:
            lv = "alert"
        prev = state["on"].get(rid)
        if on and not prev:
            state["on"][rid] = {"since": today, "asof": _date(d)}
            state["log"].append({"t": generated, "id": rid, "title": title, "ev": "켜짐", "v": round(v, 2) if isinstance(v, float) else v})
        elif not on and prev and v is not None:
            state["on"].pop(rid, None)
            state["log"].append({"t": generated, "id": rid, "title": title, "ev": "꺼짐", "v": round(v, 2) if isinstance(v, float) else v, "from": prev["since"]})
        checks.append({"id": rid, "tool": tool, "title": title, "level": lv, "rule": rule, "unit": unit, "value": round(v, 2) if isinstance(v, float) else v, "on": on,
                       "asof": _date(d), "since": state["on"].get(rid, {}).get("since"), "new": bool(on and state["on"][rid]["since"] == today), "missing": d is None})
    state["log"] = state["log"][-120:]
    active = sorted([c for c in checks if c["on"]], key=lambda c: (-LEVELS[c["level"]], c["since"] or ""))
    tools = sorted({c["tool"] for c in checks})
    cover = {t: {"date": _date(cache.get(t)), "ok": cache.get(t) is not None, "gen": (cache.get(t) or {}).get("generated_kst")} for t in tools}
    summary = {"date": today, "n_on": len(active), "n_alert": sum(c["level"] == "alert" for c in active), "n_new": sum(c["new"] for c in active),
               "top": active[0]["title"] if active else None, "generated_kst": generated}
    return {"generated_kst": generated, "date": today, "checks": checks, "active": active, "log": list(reversed(state["log"][-40:])),
            "cover": cover, "n_checks": len(checks), "n_live": sum(1 for c in checks if not c["missing"]), "summary": summary}


def write(state: dict, out: dict):
    os.makedirs(os.path.join(DOCS, "data"), exist_ok=True)
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(out, open(os.path.join(DOCS, "data", "latest.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    json.dump(out["summary"], open(os.path.join(DOCS, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def run(fixture: str | None = None) -> dict:
    from monitors.http import now_kst
    if fixture:
        state, gen, today = json.load(open(fixture, encoding="utf-8")), "fixture", "2026-12-18"
    else:
        state, gen, today = load(), now_kst().strftime("%Y-%m-%d %H:%M"), now_kst().date().isoformat()
    out = build(state, gen, today)
    write(state, out)
    return out["summary"]
