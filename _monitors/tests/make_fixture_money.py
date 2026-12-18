"""단기자금 모니터 예시 데이터(합성). 2022년 10월 같은 경색 구간을 일부러 넣었다. 실제 값이 아니다."""
import json, os
from datetime import date, timedelta
import numpy as np

rng = np.random.default_rng(5)
end = date(2026, 12, 17)
days = [d for d in (end - timedelta(days=i) for i in range(5 * 365 + 10)) if d.weekday() < 5][::-1]
ds = [d.isoformat() for d in days]
n = len(days)
base = np.array([1.0 if d < date(2022, 1, 14) else 1.25 if d < date(2022, 4, 14) else 1.75 if d < date(2022, 7, 13) else
                 2.5 if d < date(2022, 10, 12) else 3.0 if d < date(2023, 1, 13) else 3.5 if d < date(2024, 10, 11) else
                 3.25 if d < date(2024, 11, 28) else 3.0 if d < date(2025, 2, 25) else 2.75 if d < date(2025, 5, 29) else 2.5 for d in days])
shock = np.array([np.exp(-((d - date(2022, 11, 1)).days / 25.0) ** 2) for d in days])  # 2022년 10~11월 경색
noise = lambda s: np.cumsum(rng.normal(0, s, n)) * 0.2
call = base + 0.03 + rng.normal(0, 0.02, n)
msb91 = base + 0.05 + noise(0.01)
cd91 = msb91 + 0.12 + 0.9 * shock + rng.normal(0, 0.01, n)
cp91 = cd91 + 0.25 + 1.9 * shock + rng.normal(0, 0.015, n)
msb1y = base + 0.1 + noise(0.02)
ktb3 = base + 0.2 + noise(0.03)
aa3 = ktb3 + 0.6 + 0.8 * shock + noise(0.005)
bbb3 = aa3 + 6.0 + 0.5 * shock + noise(0.005)
S = {"base": base, "call": call, "cd91": cd91, "cp91": cp91, "msb91": msb91, "msb1y": msb1y, "ktb3": ktb3, "aa3": aa3, "bbb3": bbb3}
hist = {k: {d: round(float(v), 3) for d, v in zip(ds, a)} for k, a in S.items()}
fx = {"hist": hist, "codes": {k: "예시" for k in S}}
json.dump(fx, open(os.path.join(os.path.dirname(__file__), "fixture_money.json"), "w"), separators=(",", ":"))
print(n)
