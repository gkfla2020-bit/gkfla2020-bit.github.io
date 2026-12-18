"""국내 증시 수급 예시 데이터(합성, 실제 값 아님). 외국인 순매수가 수익률과 함께 움직이게 만들었다."""
import json, os
from datetime import date, timedelta
import numpy as np
rng = np.random.default_rng(21)
end = date(2026, 12, 17)
days = [d for d in (end - timedelta(days=i) for i in range(3 * 365)) if d.weekday() < 5][::-1]
n = len(days)
flow = rng.normal(0, 3000, n) + np.convolve(rng.normal(0, 1500, n), np.ones(15) / 15, "same") * 3  # 억원
r = 0.0003 + flow / 3000 * 0.004 + rng.normal(0, 0.009, n)
kospi = 2500 * np.exp(np.cumsum(r))
kosdaq = 800 * np.exp(np.cumsum(r * 1.2 + rng.normal(0, .006, n)))
tv = 90000 + 20000 * np.abs(np.convolve(rng.normal(0, 1, n), np.ones(10) / 10, "same")) * 3 + rng.normal(0, 8000, n)  # 억원
cap = kospi / 2500 * 2.1e7  # 억원
fq = rng.normal(0, 800, n)
ds = [d.isoformat() for d in days]
H = {"kospi": kospi, "kosdaq": kosdaq, "tv_k": tv, "tv_q": tv * .7, "cap_k": cap, "frn_k": flow, "frn_q": fq}
st = {"hist": {k: {d: round(float(v), 2) for d, v in zip(ds, a)} for k, a in H.items()}, "codes": {k: "예시" for k in H},
      "units": {"tv_k": "억원", "tv_q": "억원", "cap_k": "억원", "frn_k": "억원", "frn_q": "억원"}, "names_seen": []}
json.dump(st, open(os.path.join(os.path.dirname(__file__), "fixture_equity.json"), "w"), ensure_ascii=False, separators=(",", ":"))
print(n)
