import sys, numpy as np
sys.path.insert(0, ".")
from monitors import curve as model

def test_ns_recovers():
    tau = np.array([1, 2, 3, 5, 10, 20, 30, 50.])
    y = model.ns_basis(tau, 2.0) @ np.array([3.1, -0.5, 1.2])
    f = model.ns_fit(tau, y)
    assert abs(f["lam"] - 2.0) < 0.06 and f["rmse_bp"] < 0.05, f
    assert max(abs(a - b) for a, b in zip(f["b"], [3.1, -0.5, 1.2])) < 0.03

def test_forward_flat():
    f = {"lam": 2.0, "b": [3.0, 0, 0]}
    assert all(abs(v - 3) < 1e-12 for v in model.ns_forward(f, [0.5, 5, 30]))

def test_par_duration_matches_bond_js():
    # 10년 6% 액면, 반기: bond.js 검증값 Mac 7.6619, Mod 7.4387, 컨벡시티 68.7748
    r = model.par_duration(6.0, 10)
    assert abs(r["mac"] - 7.6619) < 1e-3 and abs(r["mod"] - 7.4387) < 1e-3 and abs(r["conv"] - 68.7748) < 1e-2
    # 유효듀레이션과 비교
    import numpy as np
    def price(y):
        t = np.arange(1, 21) / 2; cf = np.full(20, 3.0); cf[-1] += 100
        return float((cf * (1 + y / 2) ** (-t * 2)).sum())
    h = 1e-4; P0 = price(.06)
    assert abs((price(.06 - h) - price(.06 + h)) / (2 * h * P0) - r["mod"]) < 1e-4
    assert abs(r["dv01_1e8"] - r["mod"] * 1e4) < 1e-6  # 액면=가격이므로 1억×Mod×1bp

def test_changes_and_asof():
    hist = {"2026-01-02": {"a": 3.0}, "2026-01-05": {"a": 3.1}, "2026-02-05": {"a": 3.25}}
    c = model.changes(hist, ["a"], "2026-02-05")
    assert c["ref"]["1d"] == "2026-01-05" and c["bp"]["a"]["1d"] == 15.0
    assert c["ref"]["1m"] == "2026-01-05" and c["ref"]["1y"] is None and c["bp"]["a"]["1y"] is None

def test_pca_level_first():
    rng = np.random.default_rng(1); keys = list("abcdef"); hist = {}; lv = np.full(6, 3.0)
    for i in range(300):
        lv = lv + rng.normal(0, .05) + rng.normal(0, .015) * np.linspace(-1, 1, 6) + rng.normal(0, .002, 6)
        hist[f"2025-{i:04d}"] = dict(zip(keys, lv))
    p = model.pca(hist, keys)
    assert p["explained"][0] > 0.85 and all(v > 0 for v in p["loadings"][0])
    assert p["loadings"][1][-1] > p["loadings"][1][0]
