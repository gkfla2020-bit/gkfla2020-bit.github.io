"""환율 모니터 예시 데이터(합성). 실제 값이 아니다."""
import json, os
from datetime import date, timedelta
import numpy as np

rng = np.random.default_rng(11)
end = date(2026, 12, 17)
days = [end - timedelta(days=i) for i in range(3 * 365)][::-1]
days = [d for d in days if d.weekday() < 5]
n = len(days)
dx = rng.normal(0, 0.0035, n)                     # 달러지수 하루 수익률
own = rng.normal(0, 0.004, n)                      # 원화 고유 충격
own[-60:] += 0.0006                                # 최근 원화 약세 쏠림
lu = 0.85 * dx + own
P = {
    "dxy": 120 * np.exp(np.cumsum(dx)),
    "usd": 1300 * np.exp(np.cumsum(lu)),
    "jpy": 900 * np.exp(np.cumsum(lu - 0.6 * dx + rng.normal(0, 0.004, n))),
    "eur": 1420 * np.exp(np.cumsum(lu - 0.9 * dx + rng.normal(0, 0.003, n))),
    "cny": 180 * np.exp(np.cumsum(0.8 * lu + rng.normal(0, 0.002, n))),
}
hist = {k: {d.isoformat(): round(float(v[i]), 2 if k != "dxy" else 4) for i, d in enumerate(days)} for k, v in P.items()}
# 달러지수는 한 주 늦게 나온다
for d in list(hist["dxy"])[-5:]:
    del hist["dxy"][d]
k3 = 3.0 + np.cumsum(rng.normal(0, 0.03, n)); k10 = k3 + 0.2 + np.cumsum(rng.normal(0, 0.01, n))
u3 = 4.0 + np.cumsum(rng.normal(0, 0.04, n)); u10 = u3 + 0.3 + np.cumsum(rng.normal(0, 0.01, n))
ds = [d.isoformat() for d in days]
fx = {"hist": hist, "src": {"usd": "ECOS 731Y001/0000001", "jpy": "ECOS 731Y001/0000002", "eur": "ECOS 731Y001/0000003",
                            "cny": "ECOS 731Y001/0000053", "dxy": "FRED DTWEXBGS"},
      "_ktb": {d: {"ktb3": round(float(a), 3), "ktb10": round(float(b), 3)} for d, a, b in zip(ds, k3, k10)},
      "_us": {d: {"y3": round(float(a), 2), "y10": round(float(b), 2)} for d, a, b in zip(ds, u3, u10)}}
json.dump(fx, open(os.path.join(os.path.dirname(__file__), "fixture_fx.json"), "w"), separators=(",", ":"))
print(n, "days")
