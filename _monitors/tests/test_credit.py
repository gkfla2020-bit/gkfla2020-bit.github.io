import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import paths
from monitors import credit

T = os.path.dirname(__file__)
L = lambda p: json.load(open(os.path.join(T, p)))


def _d():
    return credit.build(L("fixture_money.json"), L("fixture_usrates.json"), "fixture")


def test_spreads_match_inputs():
    d = _d(); m = L("fixture_money.json")["hist"]; u = L("fixture_usrates.json")["hist"]
    by = {s["id"]: s for s in d["segs"]}
    k = max(set(m["aa3"]) & set(m["ktb3"]))
    assert abs(by["aa"]["last"] - (m["aa3"][k] - m["ktb3"][k]) * 100) < 1e-6
    assert abs(by["kprem"]["last"] - (m["bbb3"][k] - m["aa3"][k]) * 100) < 1e-6
    ud = max(x for x in u if u[x].get("ig") is not None and u[x].get("hy") is not None)
    assert abs(by["hy"]["last"] - u[ud]["hy"] * 100) < 1e-6
    assert abs(by["uprem"]["last"] - (u[ud]["hy"] - u[ud]["ig"]) * 100) < 1e-6
    assert abs(by["ig"]["yield"] - (u[ud]["y7"] + u[ud]["ig"])) < 1e-6


def test_breakeven_and_ranges():
    for s in _d()["segs"]:
        assert abs(s["be"] - s["last"] / max(s["dur"] - 1, 0.5)) < 1e-9
        assert s["lo1y"] <= s["last"] <= s["hi1y"] and s["min"] <= s["lo1y"] and s["hi1y"] <= s["max"]
        assert 0 <= s["pct"] <= 100 and 0 <= s["pct1y"] <= 100
        if "dist" in s:
            assert sum(s["dist"]["n"]) > 60 and len(s["dist"]["x"]) == len(s["dist"]["n"])


def test_simulator_formula_matches_breakeven():
    import subprocess
    js = r"""
    var S={h:12,L:0}; function deff(s){return Math.max(0.05,s.dur-S.h/12)}
    function xr(s,d){var t=S.h/12;return s.last*t-deff(s)*d-S.L*t} function beD(s){var t=S.h/12;return (s.last-S.L)*t/deff(s)}
    var s={last:80,dur:6.8}; var b=beD(s); console.log(Math.abs(xr(s,b))<1e-9 && Math.abs(b-80/5.8)<1e-9 ? 'ok':'bad');
    """
    out = subprocess.run(["node", "-e", js], capture_output=True, text=True).stdout.strip()
    assert out == "ok"
    src = open(os.path.join(paths.PAGES, "credit", "app.js"), encoding="utf-8").read()
    assert "function xr(s, d) { var t = S.h / 12; return s.last * t - deff(s) * d - S.L * t; }" in src


def test_short_history_raises():
    try:
        credit.build({"hist": {}}, {"hist": {}}, "x")
    except RuntimeError:
        return
    assert False


def test_no_valid_segment_raises_clear_error():
    import pytest
    from monitors import credit
    # 날짜는 충분하지만 회사채 금리가 전부 비어 있으면 알아볼 수 있는 오류로 멈춘다
    days = [f"2025-{m:02d}-{d:02d}" for m in range(1, 13) for d in range(1, 29)]
    money = {"hist": {"aa3": {x: None for x in days}, "ktb3": {x: 3.0 for x in days}, "bbb3": {}}}
    money["hist"]["aa3"] = {x: float("nan") for x in days}
    with pytest.raises(RuntimeError, match="계산할 스프레드 없음"):
        credit.build(money, {"hist": {}}, "fixture")
