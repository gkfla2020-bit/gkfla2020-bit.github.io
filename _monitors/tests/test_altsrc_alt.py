from datetime import date

from monitors import altsrc


def test_parse_cboe():
    txt = "DATE,OPEN,HIGH,LOW,CLOSE\n12/15/2026,15.1,16.0,14.9,15.5\n12/16/2026,15.5,17.2,15.0,16.8\nbad,1,1,1,1\n"
    assert altsrc.parse_cboe(txt) == {"2026-12-15": 15.5, "2026-12-16": 16.8}


def test_parse_cboe_wrong_header():
    assert altsrc.parse_cboe("<html>error</html>") == {}


def test_parse_stooq():
    txt = "Date,Open,High,Low,Close,Volume\n2026-12-15,6800,6850,6790,6840.5,1000\n2026-12-16,6840,6870,6810,6820.25,900\n2026-12-17,1,1,1,0,0\n"
    assert altsrc.parse_stooq(txt) == {"2026-12-15": 6840.5, "2026-12-16": 6820.25}


def test_parse_stooq_no_data():
    assert altsrc.parse_stooq("No data") == {}


def test_history_falls_back_in_order(monkeypatch):
    calls = []

    def bad_primary(key, start, today):
        calls.append("primary")
        raise RuntimeError("FRED timed out")

    def fake_alt(kind, sym, start):
        calls.append(kind)
        return {"2026-12-16": 16.8}

    monkeypatch.setattr(altsrc, "_primary", bad_primary)
    monkeypatch.setattr(altsrc, "alt", fake_alt)
    got, tag = altsrc.history("vix", None, date(2026, 12, 18))
    assert calls == ["primary", "cboe"]
    assert tag.startswith("Cboe") and got == {"2026-12-16": 16.8}


def test_history_alt_only_key(monkeypatch):
    monkeypatch.setattr(altsrc, "alt", lambda kind, sym, start: {"2026-12-16": 4400.0})
    got, tag = altsrc.history("gold", "2026-12-10", date(2026, 12, 18))
    assert tag == "Stooq xauusd"


def test_history_all_fail(monkeypatch):
    def boom(*a):
        raise RuntimeError("x")
    monkeypatch.setattr(altsrc, "alt", boom)
    import pytest
    with pytest.raises(RuntimeError):
        altsrc.history("hsi", None, date(2026, 12, 18))


def test_alt_skips_down_source(monkeypatch):
    monkeypatch.setattr(altsrc, "_down", {"stooq"})
    import pytest
    with pytest.raises(RuntimeError, match="건너뜀"):
        altsrc.alt("stooq", "^spx", date(2026, 1, 1))


def test_fetch_refetches_when_source_changes(monkeypatch):
    from monitors import xasset
    seen = []

    def hist(k, since, today):
        seen.append((k, since))
        if k == "gold":
            return ({"2026-12-17": 4400.0}, "Stooq xauusd") if since else ({"2026-12-16": 4390.0, "2026-12-17": 4400.0}, "Stooq xauusd")
        raise RuntimeError("없음")

    monkeypatch.setattr(altsrc, "history", hist)
    monkeypatch.setattr(xasset.yahoo, "closes", lambda sym: (_ for _ in ()).throw(RuntimeError("429")))
    old = {"gold": {"2026-12-15": 4500.0, "2026-12-16": 4510.0}, "_src": {"gold": "Yahoo"}}
    data, log = xasset.fetch(old)
    assert ("gold", None) in seen                      # 선물 이력 위에 현물을 잇지 않고 새로 받음
    assert data["gold"] == {"2026-12-16": 4390.0, "2026-12-17": 4400.0}
    assert data["_src"]["gold"] == "Stooq"
