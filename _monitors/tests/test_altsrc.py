from datetime import date
from monitors import altsrc, xasset


def test_parse_fred_skips_holidays():
    txt = "observation_date,SP500\n2026-12-15,6800.1\n2026-12-16,.\n2026-12-17,6811.5\n"
    assert altsrc.parse_fred(txt) == {"2026-12-15": 6800.1, "2026-12-17": 6811.5}


def test_history_is_incremental(monkeypatch):
    seen = {}
    monkeypatch.setattr(altsrc, "fred", lambda sid, start: seen.setdefault("a", (sid, start)) and {"2026-12-17": 1.0})
    d, tag = altsrc.history("spx", "2026-12-10", date(2026, 12, 18))
    assert seen["a"] == ("SP500", date(2026, 11, 30)) and tag == "FRED SP500"


def test_fetch_prefers_official_then_yahoo(monkeypatch):
    calls = []

    def alt(k, since, today):
        calls.append(("alt", k))
        if k in ("btc", "hsi"):
            raise RuntimeError("없음")
        return {"2026-12-17": 2.0}, "X"

    def yh(sym):
        calls.append(("yahoo", sym))
        if sym == "^HSI":
            raise RuntimeError("^HSI: HTTP Error 429")
        return [("2026-12-17", 3.0)]
    monkeypatch.setattr(altsrc, "history", alt)
    monkeypatch.setattr(xasset.yahoo, "closes", yh)
    old = {"kospi": {"2026-12-16": 1.0}}
    data, log = xasset.fetch(old)
    assert data["kospi"] == {"2026-12-16": 1.0, "2026-12-17": 2.0}   # 지난 저장분 뒤에 이어 붙임
    assert ("yahoo", "^GSPC") not in calls and ("yahoo", "GC=F") not in calls and ("yahoo", "BTC-USD") in calls
    assert ("yahoo", "^STOXX50E") in calls            # 공개 대체 출처가 없는 자산만 Yahoo로 간다
    assert "hsi" not in data and any(l.startswith("hsi 실패") for l in log)


def test_fred_timeout_skips_rest_of_run(monkeypatch):
    from datetime import date
    from monitors import altsrc
    n = {"c": 0}
    def slow(url, **kw):
        n["c"] += 1
        raise RuntimeError("요청 실패: The read operation timed out")
    monkeypatch.delenv("FRED_KEY", raising=False)
    monkeypatch.setattr(altsrc.http, "get", slow)
    monkeypatch.setattr(altsrc, "_down", set())
    for sid in ("SP500", "VIXCLS", "DCOILWTICO"):
        try:
            altsrc.fred(sid, date(2026, 1, 1))
        except RuntimeError:
            pass
    assert n["c"] == 1  # 첫 시간 초과 뒤로는 FRED를 부르지 않는다


def test_fred_api_key_path(monkeypatch):
    from datetime import date
    from monitors import altsrc
    seen = []
    def fake(url, **kw):
        seen.append(url)
        return b'{"observations":[{"date":"2026-12-16","value":"6800.5"},{"date":"2026-12-17","value":"."}]}'
    monkeypatch.setenv("FRED_KEY", "k")
    monkeypatch.setattr(altsrc.http, "get", fake)
    assert altsrc.fred("SP500", date(2026, 12, 1)) == {"2026-12-16": 6800.5}
    assert seen[0].startswith("https://api.stlouisfed.org/fred/series/observations?series_id=SP500")


def test_treasury_parse_and_history(monkeypatch):
    from datetime import date
    from monitors import altsrc
    csvtxt = ('Date,"1 Mo","3 Mo","2 Yr","10 Yr","30 Yr"\n12/16/2026,3.71,3.66,3.30,3.70,4.30\n12/15/2026,3.70,3.66,3.28,N/A,4.28\n').encode()
    monkeypatch.setattr(altsrc.http, "get", lambda url, **kw: csvtxt)
    d, tag = altsrc.history("ust10", "2026-12-10", date(2026, 12, 17))
    assert d == {"2026-12-16": 3.7} and tag == "미 재무부"
