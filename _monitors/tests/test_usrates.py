import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import usrates

FIX = os.path.join(os.path.dirname(__file__), "fixture_usrates.json")


def _data():
    with open(FIX) as f:
        return usrates.build(json.load(f), "fixture")


def test_summary_fields():
    d = _data()
    s = d["summary"]
    for k in ("y2", "y10", "ff", "s10_2_bp", "hy_bp", "hy_pct"):
        assert s[k] is not None
    assert 0 <= s["hy_pct"] <= 100


def test_spread_matches_levels():
    d = _data()
    last = d["spreads"]["10y_2y"][-1][1]
    assert abs(last - (d["today"]["y10"] - d["today"]["y2"]) * 100) < 0.6


def test_credit_changes_are_bp_not_scaled():
    d = _data()
    hy = d["credit"]["hy"]
    assert abs(hy["d1"]) < 100  # 하루 100bp 넘게 움직이면 단위 오류
    assert hy["last"] > 50


def test_decomp_adds_up():
    d = _data()
    for row in d["decomp"][-20:]:
        _, n, r, b = row
        assert abs(n - (r + b)) < 0.15


def test_ns_fit_small_error():
    d = _data()
    assert d["curve"]["ns"]["rmse_bp"] < 10


def test_pca_level_dominates():
    d = _data()
    p = d["pca"]
    assert p and p["explained"][0] > 0.5


def test_fetch_prefers_official_and_derives(monkeypatch):
    from datetime import date
    calls = []
    def tsy(start, today, real=False):
        calls.append(("tsy", real))
        if real:
            return {"2026-12-16": {"r5": 1.2, "r10": 1.6}}
        return {"2026-12-16": {"y2": 3.3, "y5": 3.4, "y10": 3.8, "m3": 3.6}}
    def ny(start, today):
        calls.append(("ny",))
        return {"EFFR": {"2026-12-16": 3.64}, "SOFR": {"2026-12-16": 3.62}}
    def fr(sid, start):
        calls.append(("fred", sid))
        if sid == "BAMLH0A0HYM2":
            return {"2026-12-16": 3.1}
        raise RuntimeError("timed out")
    monkeypatch.setattr(usrates.altsrc, "treasury", tsy)
    monkeypatch.setattr(usrates.altsrc, "nyfed", ny)
    monkeypatch.setattr(usrates.altsrc, "fred", fr)
    st = {"hist": {}}
    usrates.fetch(st, date(2026, 12, 17))
    v = st["hist"]["2026-12-16"]
    assert v["ff"] == 3.64 and v["sofr"] == 3.62 and v["hy"] == 3.1
    assert abs(v["be10"] - 2.2) < 1e-9 and abs(v["f5y5"] - (2 * 2.2 - 2.2)) < 1e-9
    fred_ids = [c[1] for c in calls if c[0] == "fred"]
    assert "DGS10" not in fred_ids and "DFF" not in fred_ids  # 공식 출처로 받은 계열은 FRED를 부르지 않는다
    assert set(fred_ids) >= {"BAMLC0A0CM", "BAMLH0A0HYM2", "DTWEXBGS"}
