import json, os, sys
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import fx

FIX = os.path.join(os.path.dirname(__file__), "fixture_fx.json")


def _state():
    return json.load(open(FIX))


def test_board_and_changes():
    d = fx.build(_state(), "fixture")
    keys = [b["key"] for b in d["board"]]
    assert keys[:4] == ["usd", "jpy", "eur", "cny"]
    u = d["board"][0]
    assert abs(u["chg"]["1d"] - (u["last"] / u["prev"] - 1) * 100) < 1e-3
    assert 0 <= u["pos52"] <= 100 and u["vol20"] > 0


def test_regression_recovers_beta():
    d = fx.build(_state(), "fixture")
    assert 0.5 < d["reg"]["beta"] < 1.1  # 예시 데이터는 β=0.85로 만들었다
    r = d["reg"]
    # 곱으로 나눈 분해: (1+전체) ≈ (1+달러 부분)(1+고유 부분)
    assert abs((1 + r["total"] / 100) - (1 + r["dxy_part"] / 100) * (1 + r["own_part"] / 100)) < 0.01


def test_rate_gap_sign():
    s = _state()
    d = fx.build(s, "fixture")
    last = d["diff"]["s"]["10y"][-1]
    dd = last[0]
    assert abs(last[1] - (s["_ktb"][dd]["ktb10"] - s["_us"][dd]["y10"]) * 100) < 0.11


def test_corr_symmetric():
    d = fx.build(_state(), "fixture")
    M = d["corr"]["m"]
    for i in range(len(M)):
        assert abs(M[i][i] - 1) < 1e-6
        for j in range(len(M)):
            assert abs(M[i][j] - M[j][i]) < 1e-9


def test_short_history_raises():
    s = _state()
    s["hist"]["usd"] = dict(list(s["hist"]["usd"].items())[:50])
    with pytest.raises(RuntimeError):
        fx.build(s, "fixture")


def test_no_rate_states_hides_gap(tmp_path, monkeypatch):
    s = _state(); s.pop("_ktb"); s.pop("_us")
    monkeypatch.setattr(fx, "KTB_STATE", str(tmp_path / "none.json"))
    assert fx.build(s, "fixture")["diff"] is None
