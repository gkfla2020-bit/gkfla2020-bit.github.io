from datetime import date

from monitors import altsrc


def test_parse_cboe():
    txt = "DATE,OPEN,HIGH,LOW,CLOSE\n12/15/2026,15.1,16.0,14.9,15.5\n12/16/2026,15.5,17.2,15.0,16.8\nbad,1,1,1,1\n"
    assert altsrc.parse_cboe(txt) == {"2026-12-15": 15.5, "2026-12-16": 16.8}


def test_parse_cboe_wrong_header():
    assert altsrc.parse_cboe("<html>error</html>") == {}


def test_parse_coinbase():
    raw = [[1797552000, 1, 2, 1.5, 98000.5, 10], [1797465600, 1, 2, 1.5, 97000.0, 10], ["bad"], [1797379200, 1, 2, 1, 0, 1]]
    assert altsrc.parse_coinbase(raw) == {"2026-12-18": 98000.5, "2026-12-17": 97000.0}


def test_parse_coinbase_error_body():
    assert altsrc.parse_coinbase({"message": "rate limited"}) == {}


def test_coinbase_pages_by_290_days(monkeypatch):
    urls = []
    monkeypatch.setattr(altsrc.http, "get_json", lambda url, **kw: urls.append(url) or [])
    altsrc.coinbase("BTC-USD", date(2025, 1, 1), date(2026, 12, 18))
    assert len(urls) == 3 and "start=2025-01-01" in urls[0] and "end=2026-12-18" in urls[-1]


def test_no_stooq_left():
    assert all(kind in altsrc.SRC_NAME for v in altsrc.ALT.values() for kind, _ in v)


def test_history_falls_back_in_order(monkeypatch):
    calls = []

    def bad_primary(key, start, today):
        calls.append("primary")
        raise RuntimeError("FRED timed out")

    def fake_alt(kind, sym, start, today=None):
        calls.append(kind)
        return {"2026-12-16": 16.8}

    monkeypatch.setattr(altsrc, "_primary", bad_primary)
    monkeypatch.setattr(altsrc, "alt", fake_alt)
    got, tag = altsrc.history("vix", None, date(2026, 12, 18))
    assert calls == ["primary", "cboe"]
    assert tag.startswith("Cboe") and got == {"2026-12-16": 16.8}


def _fred_down(sid, start):
    raise RuntimeError("FRED 응답 없음")


def test_history_alt_only_key(monkeypatch):
    monkeypatch.setattr(altsrc, "fred", _fred_down)
    monkeypatch.setattr(altsrc, "alt", lambda kind, sym, start, today=None: {"2026-12-16": 98000.0})
    got, tag = altsrc.history("btc", "2026-12-10", date(2026, 12, 18))
    assert tag == "Coinbase BTC-USD"


def test_history_all_fail(monkeypatch):
    def boom(*a):
        raise RuntimeError("x")
    monkeypatch.setattr(altsrc, "fred", _fred_down)
    monkeypatch.setattr(altsrc, "alt", boom)
    import pytest
    with pytest.raises(RuntimeError):
        altsrc.history("btc", None, date(2026, 12, 18))


def test_alt_skips_down_source(monkeypatch):
    monkeypatch.setattr(altsrc, "_down", {"coinbase"})
    import pytest
    with pytest.raises(RuntimeError, match="건너뜀"):
        altsrc.alt("coinbase", "BTC-USD", date(2026, 1, 1))


def test_fetch_refetches_when_source_changes(monkeypatch):
    from monitors import xasset
    seen = []

    def hist(k, since, today):
        seen.append((k, since))
        if k == "btc":
            return ({"2026-12-17": 98000.0}, "Coinbase BTC-USD") if since else ({"2026-12-16": 97000.0, "2026-12-17": 98000.0}, "Coinbase BTC-USD")
        raise RuntimeError("없음")

    monkeypatch.setattr(altsrc, "history", hist)
    monkeypatch.setattr(xasset.yahoo, "closes", lambda sym: (_ for _ in ()).throw(RuntimeError("429")))
    old = {"btc": {"2026-12-15": 90000.0, "2026-12-16": 91000.0}, "_src": {"btc": "Yahoo"}}
    data, log = xasset.fetch(old)
    assert ("btc", None) in seen                      # 선물 이력 위에 현물을 잇지 않고 새로 받음
    assert data["btc"] == {"2026-12-16": 97000.0, "2026-12-17": 98000.0}
    assert data["_src"]["btc"] == "Coinbase"


def test_parse_cboe_json():
    j = {"symbol": "_SPX", "data": [{"date": "2026-12-17", "open": 1, "close": 6801.25}, {"date": "2026-12-18", "close": "6810.5"},
                                     {"date": "bad", "close": 1}, {"date": "2026-12-19", "close": None}]}
    assert altsrc.parse_cboe_json(j) == {"2026-12-17": 6801.25, "2026-12-18": 6810.5}
    assert altsrc.parse_cboe_json([]) == {} and altsrc.parse_cboe_json({"x": 1}) == {}


def test_parse_nikkei_shift_jis():
    txt = "データ日付,終値,始値,高値,安値\r\n2026/12/17,\"50,123.45\",1,1,1\r\n2026/12/18,50200.1,1,1,1\r\n本資料は日経の著作物です\r\n"
    assert altsrc.parse_nikkei(txt.encode("cp932")) == {"2026-12-17": 50123.45, "2026-12-18": 50200.1}


def test_nky_falls_back_to_nikkei(monkeypatch):
    monkeypatch.setattr(altsrc, "fred", _fred_down)
    monkeypatch.setattr(altsrc, "_down", set())
    csvb = "データ日付,終値\r\n2026/12/18,50200.1\r\n".encode("cp932")
    monkeypatch.setattr(altsrc.http, "get", lambda url, **kw: csvb if "nikkei" in url else b"")
    got, tag = altsrc.history("nky", "2026-12-15", date(2026, 12, 18))
    assert got == {"2026-12-18": 50200.1} and tag == "닛케이 N225"
    assert "spx" not in altsrc.ALT  # Cboe 차트 JSON은 러너에 403이라 쓰지 않는다
