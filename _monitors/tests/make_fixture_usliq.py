"""미국 유동성 모니터 예시 데이터(합성, 실제 값 아님). 뉴욕 연준 API JSON 모양으로 만든 뒤 같은 파서로 읽는다."""
import json, os, sys
from datetime import date, timedelta
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import usliq

rng = np.random.default_rng(8)
end = date(2026, 12, 17)
days = [d for d in (end - timedelta(days=i) for i in range(3 * 365)) if d.weekday() < 5][::-1]
def band(d):
    for cut, lo in ((date(2024, 9, 19), 5.25), (date(2024, 11, 8), 4.75), (date(2024, 12, 19), 4.5), (date(2025, 9, 18), 4.25), (date(2025, 10, 30), 4.0), (date(2025, 12, 11), 3.75)):
        if d < cut:
            return lo
    return 3.5
recs, ops = [], []
for i, d in enumerate(days):
    lo = band(d); hi = lo + 0.25
    eom = (d + timedelta(days=3)).month != d.month
    tight = min(1.0, i / len(days) * 1.6)  # 뒤로 갈수록 준비금이 줄어 레포 금리가 오른다
    sofr = lo + 0.05 + 0.06 * tight + (0.08 if eom else 0) + rng.normal(0, 0.008)
    effr = lo + 0.08 + 0.005 * tight
    ds = d.isoformat()
    recs.append({"effectiveDate": ds, "type": "SOFR", "percentRate": round(sofr, 2), "percentPercentile1": round(sofr - 0.07, 2), "percentPercentile25": round(sofr - 0.02, 2),
                 "percentPercentile75": round(sofr + 0.02, 2), "percentPercentile99": round(sofr + 0.1 + (0.12 if eom else 0), 2), "volumeInBillions": round(2000 + 900 * tight + rng.normal(0, 40))})
    recs.append({"effectiveDate": ds, "type": "EFFR", "percentRate": round(effr, 2), "volumeInBillions": round(95 + rng.normal(0, 5)), "targetRateFrom": lo, "targetRateTo": hi})
    recs.append({"effectiveDate": ds, "type": "OBFR", "percentRate": round(effr - 0.01, 2)})
    recs.append({"effectiveDate": ds, "type": "TGCR", "percentRate": round(sofr - 0.02, 2), "volumeInBillions": round(900 + 300 * tight)})
    recs.append({"effectiveDate": ds, "type": "BGCR", "percentRate": round(sofr - 0.02, 2)})
    rrpv = max(5.0, 2200 * (1 - i / len(days)) ** 3 + rng.normal(0, 15)) * 1e9
    ops.append({"operationDate": ds, "operationType": "Reverse Repo", "totalAmtAccepted": int(rrpv)})
    ops.append({"operationDate": ds, "operationType": "Repo", "totalAmtAccepted": int((15e9 if eom and tight > .6 else 0))})
weeks = [d for d in days if d.weekday() == 2]
soma = []
for j, d in enumerate(weeks):
    t = 8000 - 1500 * j / len(weeks)
    soma.append({"asOfDate": d.isoformat(), "total": str(int(t * 1e9)), "bills": str(int(230e9 + 60e9 * j / len(weeks))), "notesbonds": str(int(t * .58 * 1e9)),
                 "mbs": str(int(t * .31 * 1e9)), "tips": str(int(t * .05 * 1e9)), "frn": str(int(20e9)), "agencies": str(int(2.3e9))})
st = {"rates": usliq.parse_rates({"refRates": recs}), "rrp": {}, "repo": {}, "soma": usliq.parse_soma({"soma": {"summary": soma}})}
got = usliq.parse_rp({"repo": {"operations": ops}}); st["rrp"], st["repo"] = got["rrp"], got["repo"]
json.dump(st, open(os.path.join(os.path.dirname(__file__), "fixture_usliq.json"), "w"), separators=(",", ":"))
print(len(days), len(weeks))
