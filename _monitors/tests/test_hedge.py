import json, os, sys, subprocess, re
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import paths
from monitors import hedge

T = os.path.dirname(__file__)
L = lambda p: json.load(open(os.path.join(T, p)))


def _d(ktb=None, us=None, fx=None):
    return hedge.build(ktb or L("fixture_ktb.json"), us or L("fixture_usrates.json"), fx or L("fixture_fx.json"), "fixture")


def test_hedged_yield_and_pickup_definition():
    k, u = L("fixture_ktb.json"), L("fixture_usrates.json")
    d = _d(k, u)
    kd, ud = k["hist"][d["date"]], u["hist"][d["date"]]
    assert abs(d["hedge"] - (kd["cd91"] - ud["sofr"])) < 1e-9
    for b in d["board"]:
        assert abs(b["hedged"] - (b["ust"] + d["hedge"])) < 1e-9
        assert abs(b["pick_bp"] - (b["hedged"] - b["ktb"]) * 100) < 1e-6
        assert abs(b["raw_bp"] - (b["ust"] - b["ktb"]) * 100) < 1e-6


def test_swap_points_sign_follows_rate_gap():
    d = _d()
    # 원화 금리가 낮으면 선물환이 현물보다 싸다(스와프포인트 음수)
    assert (d["swap3m"] < 0) == (d["hedge"] < 0)
    expect = d["fx"]["spot"] * ((1 + d["kr"] / 400) / (1 + d["us"] / 400) - 1)
    assert abs(d["swap3m"] - expect) < 1e-6


def test_falls_back_to_effr_without_sofr():
    u = L("fixture_usrates.json")
    for v in u["hist"].values():
        v.pop("sofr", None)
    d = _d(us=u)
    assert d["us_key"] == "ff" and abs(d["us"] - u["hist"][d["date"]]["ff"]) < 1e-9


def test_simulator_breakeven_matches_ktb():
    src = open(os.path.join(paths.PAGES, "hedge", "app.js"), encoding="utf-8").read()
    fn = re.search(r"function ret\(b, h, fx\) \{.*?\}\n", src, re.S).group(0) + re.search(r"function beFx\(b, h\) \{.*?\}\n", src, re.S).group(0)
    js = "var D={hedge:-1.1};" + fn + """
var b={ust:4.2,ktb:3.0},out=[];[0,30,50,90].forEach(function(h){var x=beFx(b,h);out.push(Math.abs(ret(b,h,x)-b.ktb));});
out.push(Math.abs(ret(b,100,7)-(4.2-1.1)));console.log(JSON.stringify(out));"""
    r = json.loads(subprocess.check_output(["node", "-e", js]).decode())
    assert max(r) < 1e-9


def test_rolling_vol_series_ends_on_last_day():
    # 63일 실현 변동성 선이 마지막 날까지 이어지고, 마지막 값이 마지막 63일 수익률로 계산된 값인지
    import numpy as np
    d = _d()
    s = d["series"]["rv63"]
    assert s[-1][0] == d["date"]
    sp = [v for _, v in d["series"]["spot"]]
    r = np.diff(np.log(np.array(sp)))[-63:]
    assert abs(s[-1][1] - float(np.sqrt((r ** 2).mean() * 252) * 100)) < 0.006   # 소수 2자리 반올림 안쪽
