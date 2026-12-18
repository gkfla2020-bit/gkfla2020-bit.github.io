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
        if k == "btc":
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
    assert ("yahoo", "^GSPC") not in calls and ("yahoo", "GC=F") in calls and ("yahoo", "BTC-USD") in calls
    assert "hsi" not in data and any(l.startswith("hsi 실패") for l in log)
