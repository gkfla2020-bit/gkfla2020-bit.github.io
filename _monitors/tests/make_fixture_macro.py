"""한국 거시 모니터용 합성 예시 데이터(실제 값 아님). python tests/make_fixture_macro.py"""
import json, math, os, random
from datetime import date, timedelta

random.seed(7)
TODAY = date(2026, 12, 17)
START = date(2026, 11, 18)  # 추적을 시작한 날로 가정

# (분류, 이름, 단위, 주기, 시작값, 걸음 크기, 소수)
SPEC = [
    ("시장금리", "한국은행 기준금리", "%", "D", 2.50, 0, 2), ("시장금리", "콜금리(익일물)", "%", "D", 2.49, .01, 3),
    ("시장금리", "CD수익률(91일)", "%", "D", 2.58, .01, 2), ("시장금리", "국고채수익률(3년)", "%", "D", 2.86, .02, 3),
    ("시장금리", "국고채수익률(10년)", "%", "D", 3.07, .02, 3), ("시장금리", "회사채수익률(3년,AA-)", "%", "D", 3.41, .02, 3),
    ("통화량", "M1(협의통화, 평잔)", "십억원", "M", 1270000, 6000, 1), ("통화량", "M2(광의통화, 평잔)", "십억원", "M", 4300000, 15000, 1),
    ("환율", "원/달러 환율(종가)", "원", "D", 1440.0, 5, 1), ("환율", "원/엔(100엔) 환율(매매기준율)", "원", "D", 925.0, 4, 2),
    ("환율", "원/유로 환율(매매기준율)", "원", "D", 1680.0, 6, 2),
    ("주식", "KOSPI지수", "1980.01.04=100", "D", 3290.0, 30, 2), ("주식", "KOSDAQ지수", "1996.07.01=1000", "D", 1350.0, 15, 2),
    ("물가", "소비자물가지수", "2020=100", "M", 118.4, .25, 2), ("물가", "생산자물가지수", "2020=100", "M", 121.0, .3, 2),
    ("물가", "수입물가지수(원화기준)", "2020=100", "M", 135.0, 1.2, 2),
    ("경기", "경기선행지수순환변동치", "", "M", 100.6, .3, 1), ("경기", "경기동행지수순환변동치", "", "M", 99.4, .2, 1),
    ("경기", "제조업업황실적BSI", "", "M", 71, 2, 0), ("경기", "소비자심리지수", "", "M", 101.0, 1.5, 1),
    ("고용", "실업률", "%", "M", 2.7, .1, 1), ("고용", "고용률", "%", "M", 63.1, .1, 1),
    ("국민소득", "경제성장률(실질, 계절조정 전기대비)", "%", "Q", 0.6, .4, 1), ("국민소득", "1인당 국민총소득", "만원", "A", 5012, 120, 0),
    ("국제수지", "경상수지", "백만달러", "M", 9000, 2500, 1), ("국제수지", "상품수지", "백만달러", "M", 10500, 2500, 1),
    ("무역", "수출금액", "천달러", "M", 61000000, 2500000, 0), ("무역", "수입금액", "천달러", "M", 52000000, 2500000, 0),
]


def cycles(cyc, n):
    out, d = [], TODAY
    if cyc == "D":
        while len(out) < n:
            if d.weekday() < 5:
                out.append(d.strftime("%Y%m%d"))
            d -= timedelta(days=1)
    elif cyc == "M":
        y, m = TODAY.year, TODAY.month - 1
        for _ in range(n):
            if m == 0:
                y, m = y - 1, 12
            out.append(f"{y}{m:02d}"); m -= 1
    elif cyc == "Q":
        y, q = 2026, 3
        for _ in range(n):
            out.append(f"{y}Q{q}"); q -= 1
            if q == 0:
                y, q = y - 1, 4
    else:
        out = [str(2025 - i) for i in range(n)]
    return out[::-1]


def norm(c):
    if len(c) == 8:
        return f"{c[:4]}-{c[4:6]}-{c[6:]}"
    if len(c) == 6 and c.isdigit():
        return f"{c[:4]}-{c[4:]}"
    if "Q" in c:
        return c.replace("Q", "-Q")
    return c


def release(cyc, c):
    """그 시점 값이 나온 날(대략)."""
    if cyc == "D":
        d = date(int(c[:4]), int(c[4:6]), int(c[6:]))
        return (d + timedelta(days=1)).isoformat()
    if cyc == "M":
        y, m = int(c[:4]), int(c[4:])
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
        return date(y, m, random.choice([2, 5, 11, 14, 20])).isoformat()
    if cyc == "Q":
        return "2026-10-23"
    return "2026-03-05"


stats = {}
for cls, nm, unit, cyc, v0, step, nd in SPEC:
    n = {"D": 22, "M": 4, "Q": 3, "A": 2}[cyc]
    cs = cycles(cyc, n)
    hist, seen, v = {}, {}, v0
    for c in cs:
        v = v + random.gauss(0, step) if step else v
        hist[c] = round(v, nd)
        r = release(cyc, c)
        seen[c] = max(r, START.isoformat())
        if r > TODAY.isoformat():
            hist.pop(c); seen.pop(c)
    stats[nm] = {"cls": cls, "unit": unit, "hist": {norm(c): v for c, v in hist.items()}, "seen": {norm(c): v for c, v in seen.items()}}

# 핵심 지표 이력(2020-01 ~ 2026-11, 월)
months = []
y, m = 2020, 1
while (y, m) <= (2026, 11):
    months.append(f"{y}{m:02d}"); m += 1
    if m == 13:
        y, m = y + 1, 1
base = []
for t in months:
    yr, mo = int(t[:4]), int(t[4:])
    lv = {2020: 0.5, 2021: 0.5 if mo < 8 else (0.75 if mo < 11 else 1.0), 2022: 1.25 + 0.25 * min(mo, 9), 2023: 3.5,
          2024: 3.5 if mo < 10 else (3.25 if mo < 11 else 3.0), 2025: 3.0 if mo < 2 else (2.75 if mo < 5 else 2.5), 2026: 2.5}[yr]
    base.append([t, round(min(lv, 3.5), 2)])
cpi, lvl = [], 105.0
for i, t in enumerate(months):
    infl = 0.5 + 4.5 * math.exp(-((i - 30) / 9) ** 2) + 2.0 + 0.3 * math.sin(i / 5)
    lvl *= (1 + infl / 1200)
    cpi.append([t, round(lvl, 2)])
ca = [[t, round(5000 + 4000 * math.sin(i / 4) + random.gauss(0, 2000) + (4000 if i > 55 else 0), 1)] for i, t in enumerate(months)]
core = {"base": {"code": "0101000", "from": "list", "pts": base}, "cpi": {"code": "0", "from": "list", "pts": cpi},
        "ca": {"code": "000000", "from": "fallback", "pts": ca}}
# 상태에는 ECOS TIME 그대로가 아니라 정리한 형식(YYYY-MM)으로 들어간다
for c in core.values():
    c["pts"] = [[f"{t[:4]}-{t[4:]}", v] for t, v in c["pts"]]
out = {"today": TODAY.isoformat(), "state": {"stats": stats, "core": core}}
p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixture_macro.json")
json.dump(out, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(p, len(stats), "지표")
