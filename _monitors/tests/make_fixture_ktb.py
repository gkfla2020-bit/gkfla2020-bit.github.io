"""예시(합성) 데이터 — 실제 시장 금리가 아님. 계산 검증용."""
import json, sys, numpy as np
from datetime import date, timedelta
sys.path.insert(0, ".")
from monitors import ecos, curve as model
rng = np.random.default_rng(20261217)
b = np.array([3.0, -0.4, 0.8]); lam = 2.5
hist = {}; d = date(2024, 12, 2)
while d <= date(2026, 12, 16):
    if d.weekday() < 5:
        b = b + rng.normal(0, [0.025, 0.02, 0.03]); b[0] = 0.995 * b[0] + 0.005 * 3.0
        row = {}
        for k in ecos.KTB:
            row[k] = round(float((model.ns_basis(np.array([ecos.TENOR[k]], float), lam) @ b)[0]) + rng.normal(0, 0.006), 3)
        row["cd91"] = round(row["ktb1"] - 0.08 + rng.normal(0, 0.01), 2)
        row["call"] = round(row["cd91"] - 0.2, 2); row["msb91"] = round(row["cd91"] - 0.05, 3)
        row["aa3"] = round(row["ktb3"] + 0.55 + rng.normal(0, 0.01), 3); row["bbb3"] = round(row["aa3"] + 6.3, 3)
        if d.isoformat() == "2026-06-15": row.pop("ktb50")   # 결측 처리 확인용
        hist[d.isoformat()] = row
    d += timedelta(days=1)
json.dump({"codes": {}, "hist": hist, "_note": "synthetic fixture"}, open("tests/fixture_ktb.json", "w"))
print(len(hist))
