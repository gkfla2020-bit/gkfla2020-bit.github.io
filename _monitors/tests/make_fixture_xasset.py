"""크로스에셋 합성 예시 데이터: 시장마다 휴일이 다르고(한국·미국·유럽·일본·홍콩), 비트코인은 주말에도 거래한다. 실제 시세가 아니다."""
import json, os
import numpy as np
from datetime import date, timedelta

rng = np.random.default_rng(20261218)
END = date(2026, 12, 17)
START = END - timedelta(days=3 * 365 + 20)
days = [START + timedelta(days=i) for i in range((END - START).days + 1)]

# key: (시작값, 연 변동성, 연 추세, 공통요인 노출[위험, 달러, 금리])
SPEC = {
    "kospi": (2500, .20, .08, [1.0, -.35, 0]), "kosdaq": (800, .27, .03, [1.1, -.3, 0]),
    "spx": (4700, .16, .10, [.9, 0, -.15]), "ndx": (14800, .21, .14, [1.05, 0, -.2]),
    "nky": (33000, .19, .09, [.8, -.2, 0]), "sx5e": (4500, .16, .06, [.85, -.1, 0]), "hsi": (17000, .25, .02, [.9, -.25, 0]),
    "usdkrw": (1300, .08, .02, [-.45, 1.0, 0]), "gold": (2050, .15, .14, [.05, -.4, -.2]), "wti": (75, .33, -.02, [.5, -.2, 0]),
    "btc": (42000, .55, .30, [.7, -.2, 0]), "vix": None, "ust10": None, "ktb10": None,
}
HOL = {  # 시장별 휴일(대략): 날짜 집합
    "KR": {"01-01", "03-01", "05-05", "06-06", "08-15", "10-03", "10-09", "12-25", "12-31"},
    "US": {"01-01", "07-04", "11-27", "12-25", "01-15", "02-19", "05-27", "09-02"},
    "EU": {"01-01", "12-25", "12-26", "05-01"},
    "JP": {"01-01", "01-02", "01-03", "05-03", "05-04", "05-05", "11-03", "11-23", "12-31"},
    "HK": {"01-01", "12-25", "12-26", "07-01", "10-01"},
}
CAL = {"kospi": "KR", "kosdaq": "KR", "ktb10": "KR", "spx": "US", "ndx": "US", "vix": "US", "ust10": "US", "nky": "JP", "sx5e": "EU", "hsi": "HK",
       "usdkrw": "FX", "gold": "US", "wti": "US", "btc": "ALL"}

n = len(days)
F = rng.standard_normal((n, 3))
# 변동성 국면: 중간에 한 번 충격 구간을 둔다
regime = np.ones(n); regime[int(n * .55):int(n * .62)] = 2.4; regime[int(n * .9):] = 1.3
out = {}
risk_path = np.cumsum(F[:, 0] * regime) / np.sqrt(252)
for k, s in SPEC.items():
    if s is None:
        continue
    v0, vol, mu, beta = s
    b = np.array(beta)
    e = rng.standard_normal(n)
    comm = F @ b
    z = (comm + e * np.sqrt(max(.15, 1 - (b ** 2).sum() * .5))) / np.sqrt((b ** 2).sum() + max(.15, 1 - (b ** 2).sum() * .5))
    r = mu / 252 + vol / np.sqrt(252) * z * regime
    out[k] = v0 * np.exp(np.cumsum(r))
out["vix"] = np.clip(15 + 6 * np.convolve(np.abs(F[:, 0]) * regime - 0.8, np.ones(15) / 15, "same") * 3 - risk_path * 0.8, 9, 60)
out["ust10"] = 4.0 + np.cumsum(-0.04 * F[:, 2] + 0.02 * F[:, 0] + 0.03 * rng.standard_normal(n)) * 0.6
out["ktb10"] = 3.3 + np.cumsum(-0.03 * F[:, 2] + 0.015 * F[:, 0] + 0.025 * rng.standard_normal(n)) * 0.55

data = {}
for k, arr in out.items():
    cal = CAL[k]
    rows = {}
    for d, v in zip(days, arr):
        wk = d.weekday() >= 5
        if cal == "ALL":
            pass
        elif cal == "FX":
            if wk:
                continue
        else:
            if wk or d.strftime("%m-%d") in HOL[cal]:
                continue
        rows[d.isoformat()] = round(float(v), 4)
    data[k] = rows
# 마지막 날 일부 시장은 아직 값이 없다(시차): 유럽 지수 마지막 날 비움
data["sx5e"].pop(END.isoformat(), None)
p = os.path.join(os.path.dirname(__file__), "fixture_xasset.json")
json.dump(data, open(p, "w"), separators=(",", ":"), sort_keys=True)
print(p, {k: len(v) for k, v in data.items()})
