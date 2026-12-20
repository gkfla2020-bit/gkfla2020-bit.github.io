"""데이터 품질 점검. 각 도구가 낸 요약(summary.json 항목)에서 빈 값, 숫자가 아닌 값,
상식 범위를 벗어난 값, 오래된 기준일을 찾아 상태 페이지(status.json)에 남긴다.
범위는 '틀렸을 가능성이 큰 값'을 잡기 위한 넉넉한 경계이지 시장 전망이 아니다."""
from __future__ import annotations
import math
from datetime import date, datetime

# 상태 페이지에 쓰는 이름
TITLES = {
    "ktb-curve": "국고채 수익률 곡선", "cross-asset": "크로스에셋 리스크", "covered-call": "커버드콜 ETF",
    "kr-macro": "한국 거시", "us-rates": "미국 금리·신용", "fx": "환율", "money": "단기자금·신용",
    "us-liquidity": "미국 달러 유동성", "bank-rates": "은행 예대금리", "kr-equity": "국내 증시 수급",
    "ktb-rv": "국고채 상대가치", "ktb-scenario": "금리 시나리오 손익", "greeks": "옵션 그릭스",
    "ust-rv": "미 국채 상대가치", "hedge": "환헤지 미 국채", "policy": "기준금리 경로",
    "regime": "커브 국면", "credit": "크레딧 스프레드", "alloc": "원화 자산배분", "signals": "시그널 보드",
}

# 요약 항목별 상식 범위 (단위는 각 요약과 같음: %·bp·원 등)
RANGES = {
    "ktb-curve": {"ktb3": (0, 10), "ktb10": (0, 10), "ktb30": (0, 10), "d1_ktb10_bp": (-60, 60), "s10_3_bp": (-200, 300)},
    "cross-asset": {"temp": (0, 100), "kospi_d1": (-15, 15), "spx_d1": (-15, 15), "usdkrw": (800, 2200), "vix": (5, 90)},
    "kr-macro": {"base": (0, 10), "cpi": (-3, 15)},
    "us-rates": {"y2": (0, 12), "y10": (0, 12), "s10_2_bp": (-250, 350), "d1_y10_bp": (-60, 60), "hy_bp": (150, 2500)},
    "fx": {"usd": (800, 2200), "jpy": (500, 1800), "eur": (900, 2400), "usd_d1": (-6, 6), "diff10_bp": (-500, 500)},
    "money": {"cd91": (0, 10), "cp91": (0, 12), "cp_cd_bp": (-100, 500), "aa_ktb_bp": (0, 500)},
    "us-liquidity": {"sofr": (0, 12), "effr": (0, 12), "sofr_effr_bp": (-50, 100), "rrp_bn": (0, 3000), "soma_tn": (3, 12)},
    "bank-rates": {"loan": (0, 15), "dep": (0, 12), "gap_bp": (0, 500), "base": (0, 10)},
    "kr-equity": {"kospi": (500, 20000), "kospi_d1": (-15, 15)},
    "ktb-rv": {"fund": (0, 10), "fly_z": (-6, 6)},
    "ktb-scenario": {"ktb3": (0, 10), "ktb10": (0, 10), "sd10_1m": (1, 80)},
    "greeks": {"spot": (500, 20000), "rv20": (1, 150), "rv60": (1, 150), "rate": (0, 10)},
    "ust-rv": {"fund": (0, 12), "fly_z": (-6, 6)},
    "hedge": {"hedge": (-8, 8), "spot": (800, 2200), "rv63": (0.5, 40)},
    "policy": {"kr_anchor": (0, 10), "us_anchor": (0, 12), "kr_move": (-300, 300), "us_move": (-400, 400)},
    "credit": {"aa": (0, 500), "bbb": (100, 2000), "ig": (30, 600), "hy": (150, 2500)},
    "alloc": {"n_days": (120, 20000), "sb_corr": (-1, 1), "rf": (0, 10)},
    "signals": {"n_on": (0, 100)},
}

# 기준일이 이 일수(달력일)보다 오래되면 '지연'. 월간 통계는 발표가 늦어 길게 둔다.
# 일간은 설·추석 연휴(최대 6일 안팎)에 걸려도 경보가 나지 않도록 7일.
MAX_AGE = {"bank-rates": 75, "kr-macro": 10, "signals": 3}
DEFAULT_AGE = 7


def _num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def data_date(summary: dict) -> date | None:
    """요약의 기준일. 월간은 그 달 말일로 본다."""
    try:
        if summary.get("date"):
            return date.fromisoformat(str(summary["date"])[:10])
        if summary.get("month"):
            y, m = map(int, str(summary["month"])[:7].split("-"))
            ny, nm = (y + 1, 1) if m == 12 else (y, m + 1)
            return date.fromordinal(date(ny, nm, 1).toordinal() - 1)
    except (ValueError, TypeError):
        return None
    return None


def check(tool: str, summary: dict | None, today: date) -> dict:
    """한 도구의 요약을 점검해 {'warns': [...], 'data_date', 'age_days', 'stale'}를 돌려준다."""
    out = {"warns": [], "data_date": None, "age_days": None, "stale": False}
    if not summary:
        out["warns"].append("요약 없음")
        return out
    for k, v in summary.items():
        if _num(v) and (math.isnan(v) or math.isinf(v)):
            out["warns"].append(f"{k}: 숫자가 아님")
    for k, (lo, hi) in RANGES.get(tool, {}).items():
        v = summary.get(k)
        if v is None:
            out["warns"].append(f"{k}: 빈 값")
        elif _num(v) and math.isfinite(v) and not lo <= v <= hi:
            out["warns"].append(f"{k}: {v:g} (범위 {lo:g}~{hi:g} 밖)")
    d = data_date(summary)
    if d is None:
        out["warns"].append("기준일 없음")
    else:
        out["data_date"] = d.isoformat()
        out["age_days"] = (today - d).days
        if out["age_days"] > MAX_AGE.get(tool, DEFAULT_AGE):
            out["stale"] = True
            out["warns"].append(f"기준일이 {out['age_days']}일 전")
        if out["age_days"] < -1:
            out["warns"].append("기준일이 미래")
    return out


# 코드 점검 기록: 도구 코드를 사람이 처음부터 다시 읽고 확인한 날과 결과(자동 점검과 별개). 다시 점검하면 날짜를 바꾼다.
REVIEW = {
    "hedge": ("2026-12-20", "63일 실현 변동성 선이 하루 늦게 찍히던 것 고침"),
    "credit": ("2026-12-20", "계산할 스프레드가 없을 때 알아보기 어려운 오류 대신 이유를 남기게 고침"),
    "policy": ("2026-12-20", "마지막 날 목표 범위가 빠지면 연준 범위가 비어 보이던 것 고침"),
    "money": ("2026-12-20", "통안 91일·1년 예비 코드가 서로 바뀌어 있던 것 고침(화면 값 영향 없음)"),
    "ktb-curve": ("2026-12-20", "회사채 등급 항목 기록 추가, 계산 이상 없음"),
    "kr-macro": ("2026-12-20", "주택가격·소득 통계표 찾기 추가, 계산 이상 없음"),
    "regime": ("2026-12-20", "이상 없음"),
    "ktb-rv": ("2026-12-20", "이상 없음"),
    "ust-rv": ("2026-12-20", "국고채 상대가치와 같은 계산 코드, 이상 없음"),
    "ktb-scenario": ("2026-12-20", "이상 없음"),
    "alloc": ("2026-12-20", "이상 없음"),
    "greeks": ("2026-12-20", "이상 없음"),
    "fx": ("2026-12-20", "이상 없음"),
    "kr-equity": ("2026-12-20", "이상 없음"),
    "us-rates": ("2026-12-20", "이상 없음(하이일드·투자등급 스프레드는 원자료 비어 있음)"),
    "signals": ("2026-12-20", "조건 32개 값이 실제 결과에서 읽히는지 확인, 이상 없음"),
    "cross-asset": ("2026-12-20", "주요 계산(위험 온도)만 확인, 이상 없음"),
    "us-liquidity": ("2026-12-20", "주요 계산(정책금리 범위 위치)만 확인, 이상 없음"),
    "bank-rates": ("2026-12-20", "주요 계산(예대금리차 백분위)만 확인, 이상 없음"),
}


def status(prev: dict, tool: str, ok: bool, summary: dict | None, now: datetime, secs: float, err: str | None) -> dict:
    """status.json의 한 항목. 실패한 실행은 이전 성공 시각과 기준일을 그대로 둔다."""
    p = dict(prev or {})
    stamp = now.strftime("%Y-%m-%d %H:%M")
    p.update({"title": TITLES.get(tool, tool), "last_try": stamp, "ok": ok, "secs": round(secs, 1)})
    rv = REVIEW.get(tool)
    p["review"] = {"date": rv[0], "note": rv[1]} if rv else None
    if ok:
        p["last_ok"] = stamp
        p["err"] = None
        p["fails"] = 0
        p.update(check(tool, summary, now.date()))
    else:
        p["err"] = (err or "알 수 없는 오류")[:300]
        p["fails"] = int(p.get("fails") or 0) + 1
        if p.get("data_date"):
            p["age_days"] = (now.date() - date.fromisoformat(p["data_date"])).days
            p["stale"] = p["age_days"] > MAX_AGE.get(tool, DEFAULT_AGE)
    return p


# 같은 원자료를 서로 다른 모니터가 따로 받아 계산한다. 같은 기준일인데 값이 다르면 어느 한쪽의 받기·계산이 틀린 것이다.
# (모니터 A, 항목, 모니터 B, 항목, 허용 오차, 설명)
CROSS = [
    ("ktb-curve", "ktb3", "ktb-scenario", "ktb3", 0.0005, "국고채 3년(%)"),
    ("ktb-curve", "ktb10", "ktb-scenario", "ktb10", 0.0005, "국고채 10년(%)"),
    ("ktb-curve", "credit_aa_bp", "money", "aa_ktb_bp", 0.15, "회사채 AA− 스프레드(bp)"),
    ("ktb-curve", "credit_aa_bp", "credit", "aa", 0.15, "회사채 AA− 스프레드(bp)"),
    ("kr-macro", "base", "policy", "kr_anchor", 0.0005, "한국은행 기준금리(%)"),
    ("kr-equity", "kospi", "greeks", "spot", 0.01, "코스피 종가"),
    ("kr-equity", "kospi_d1", "cross-asset", "kospi_d1", 0.01, "코스피 하루 변화(%)"),
    ("money", "cd91", "greeks", "rate", 0.0005, "CD 91일(%)"),
    ("money", "cd91", "ktb-rv", "fund", 0.0005, "CD 91일(%)"),
    ("fx", "usd", "cross-asset", "usdkrw", 0.05, "원/달러 매매기준율"),
    ("us-rates", "ff", "us-liquidity", "effr", 0.0005, "연방기금 실효금리(%)"),
]


def cross(summ: dict) -> list[dict]:
    """두 모니터의 요약에서 같은 값을 비교한다. 기준일이 다르면 비교하지 않고 그렇게 표시한다."""
    out = []
    for a, fa, b, fb, tol, label in CROSS:
        sa, sb = summ.get(a) or {}, summ.get(b) or {}
        va, vb = sa.get(fa), sb.get(fb)
        row = {"a": a, "fa": fa, "b": b, "fb": fb, "label": label, "va": va, "vb": vb,
               "da": str((sa.get("field_dates") or {}).get(fa) or data_date(sa) or ""),
               "db": str((sb.get("field_dates") or {}).get(fb) or data_date(sb) or "")}
        if not (_num(va) and _num(vb)):
            row["state"] = "skip"
        elif row["da"] != row["db"]:
            # 기준일 표기가 다른데 값이 같으면 같은 관측을 한쪽은 발표일, 다른 쪽은 거래일로 적은 경우다.
            row["state"] = "same" if abs(float(va) - float(vb)) <= tol else "date"
        else:
            row["state"] = "ok" if abs(float(va) - float(vb)) <= tol else "diff"
        out.append(row)
    return out
