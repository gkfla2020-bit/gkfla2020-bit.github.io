import copy, json, math, os
import numpy as np
import pytest
from monitors import xasset

FIX = os.path.join(os.path.dirname(__file__), "fixture_xasset.json")


@pytest.fixture(scope="module")
def data():
    return json.load(open(FIX))


def _finite(o):
    if isinstance(o, float):
        assert math.isfinite(o)
    elif isinstance(o, dict):
        for v in o.values():
            _finite(v)
    elif isinstance(o, list):
        for v in o:
            _finite(v)


def test_returns_skip_holidays():
    col = np.array([100, np.nan, 110, np.nan, np.nan, 99])
    r = xasset._ret(col, "price")
    assert np.isnan(r[1]) and np.isnan(r[3]) and np.isnan(r[4])
    assert r[2] == pytest.approx(np.log(1.1)) and r[5] == pytest.approx(np.log(99 / 110))
    y = xasset._ret(np.array([3.0, np.nan, 3.05]), "rate")
    assert y[2] == pytest.approx(5.0)  # bp


def test_nancorr_pairs_only_shared_days():
    a = np.array([1, 2, np.nan, 4, 5, 6.] * 5)
    b = np.array([2, 4, 100, 8, 10, 12.] * 5)
    assert xasset._nancorr(a, b, 10) == pytest.approx(1.0)
    assert xasset._nancorr(a[:6], b[:6], 10) is None


def test_erc_equal_risk():
    rng = np.random.default_rng(1)
    X = rng.standard_normal((500, 4)) * [0.01, 0.02, 0.005, 0.015]
    X[:, 1] += X[:, 0]
    C = np.cov(X, rowvar=False)
    w = xasset.erc(C)
    rc = w * (C @ w) / (w @ C @ w)
    assert w.sum() == pytest.approx(1) and (w > 0).all()
    assert np.allclose(rc, 0.25, atol=1e-6)


def test_build_fixture(data):
    out = xasset._clean(xasset.build(copy.deepcopy(data), "fixture"))
    _finite(out)
    json.dumps(out, allow_nan=False)
    b = {x["k"]: x for x in out["board"]}
    assert out["date"] == "2026-12-17"
    assert b["sx5e"]["date"] == "2026-12-16"  # 유럽은 마지막 날 값이 아직 없음
    assert b["ust10"]["dd"] is None and b["usdkrw"]["dd"] is None
    c = out["corr"]["60d"]
    n = len(out["corr"]["keys"])
    for i in range(n):
        for j in range(n):
            assert c[i][j] == c[j][i]
            if c[i][j] is not None:
                assert -1 <= c[i][j] <= 1
    assert 0 <= out["temp"] <= 100
    assert out["port"] and sum(out["port"]["w"]) == pytest.approx(1, abs=1e-5)
    # 코스피 롤링 상관에는 주말 점이 없다
    from datetime import date
    for r in out["rcorr"]:
        assert all(date.fromisoformat(d).weekday() < 5 for d, _ in r["data"])


def test_missing_assets_still_build(data):
    d = copy.deepcopy(data)
    for k in ("btc", "ktb10", "vix", "usdkrw"):
        d.pop(k)
    out = xasset._clean(xasset.build(d, "fixture"))
    _finite(out)
    assert out["port"] is None and out["vix_pct"] is None
    assert "spx" in out["perf"] and "krw" not in out["perf"]["spx"]
    assert all(r["a"] != "kospi" or r["b"] != "ktb10" for r in out["rcorr"])


def test_yahoo_drops_intraday_bar(monkeypatch):
    import time
    from monitors import yahoo, http
    now = int(time.time())

    def fake(url, **kw):
        return {"chart": {"result": [{"meta": {"gmtoffset": 32400, "currentTradingPeriod": {"regular": {"start": now - 3600, "end": now + 3600}}},
                "timestamp": [now - 86400 * 2, now - 86400, now - 600],
                "indicators": {"quote": [{"close": [100, None, 103]}], "adjclose": [{"adjclose": [100, None, 103]}]}}]}}
    monkeypatch.setattr(http, "get_json", fake)
    rows = yahoo.closes("^KS11")
    assert len(rows) == 1 and rows[0][1] == 100.0


def test_asof_ignores_weekend_bitcoin(data):
    """비트코인만 있는 다음 날이 끼어도 기준일은 증시·금리가 마지막으로 관측된 날이다."""
    d = copy.deepcopy(data)
    btc = d.get("btc")
    if not btc:
        pytest.skip("예시 자료에 비트코인 없음")
    from datetime import date, timedelta
    extra = (date.fromisoformat(max(max(v) for k, v in d.items() if isinstance(v, dict) and v and k in dict.fromkeys(x[0] for x in xasset.ASSETS))) + timedelta(days=2)).isoformat()
    btc[extra] = btc[max(btc)] * 1.01
    out = xasset.build(d, "t")
    assert out["date"] != extra
    assert out["summary"]["date"] == out["date"]
    others = [max(v) for k, v in d.items() if k != "btc" and isinstance(v, dict) and v and k in dict.fromkeys(x[0] for x in xasset.ASSETS)]
    assert out["date"] == max(others)
