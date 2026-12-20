import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import policy

T = os.path.dirname(__file__)
L = lambda p: json.load(open(os.path.join(T, p)))


def _d(usl=None):
    return policy.build(L("fixture_money.json"), L("fixture_ktb.json"), L("fixture_usrates.json"), L("fixture_usliq.json") if usl is None else usl, "fixture")


def test_forward_reprices_long_rate():
    # 3개월 단리로 굴린 뒤 선도로 굴리면 1년 금리와 같아야 한다
    y3m, y1 = 2.6, 2.4
    f = policy._fwd(y3m, 0.25, y1, 1)
    assert abs((1 + y3m / 100 * 0.25) * (1 + f / 100 * 0.75) - (1 + y1 / 100)) < 1e-12
    f2 = policy._fwd(2.4, 1, 2.8, 2)
    assert abs((1 + 2.4 / 100) * (1 + f2 / 100) - (1 + 2.8 / 100) ** 2) < 1e-12


def test_simple_forward_inside_one_year():
    f = policy._fwd(3.0, 0.25, 3.2, 0.5)
    assert abs((1 + 0.03 * 0.25) * (1 + f / 100 * 0.25) - (1 + 0.032 * 0.5)) < 1e-12


def test_moves_are_forward_minus_anchor():
    d = _d()
    for side in ("kr", "us"):
        s = d[side]
        for x in s["fwd"]:
            assert abs(x["move_bp"] - (x["rate"] - s["anchor"]) * 100) < 1e-6
            assert abs(x["moves"] - x["move_bp"] / 25) < 1e-9
    assert d["kr"]["anchor"] == L("fixture_money.json")["hist"]["base"][max(L("fixture_money.json")["hist"]["base"])]


def test_us_anchor_falls_back_to_effr():
    d = _d(usl={})
    assert d["us"]["kind"] == "effr" and "range" not in d["us"]
    u = L("fixture_usrates.json")["hist"]
    assert abs(d["us"]["anchor"] - u[d["us"]["date"]]["ff"]) < 1e-9


def test_ffill_carries_last_decision():
    out = policy._ffill({"2026-01-05": 2.5, "2026-03-02": 2.25}, ["2026-01-01", "2026-01-05", "2026-02-10", "2026-03-02"])
    assert out == {"2026-01-01": None, "2026-01-05": 2.5, "2026-02-10": 2.5, "2026-03-02": 2.25}


def test_us_range_matches_anchor_when_last_row_has_no_range():
    # 마지막 EFFR 행에 목표 범위가 빠져도, 화면에 보이는 범위는 기준으로 쓴 직전 범위와 같아야 한다
    usl = L("fixture_usliq.json")
    eff = usl["rates"]["EFFR"]
    last = max(d for d in eff if d <= _d()["us"]["date"])
    eff[last] = {k: v for k, v in eff[last].items() if k not in ("lo", "hi")}
    d = _d(usl=usl)
    assert d["us"]["kind"] == "range"
    lo, hi = d["us"]["range"]
    assert lo is not None and hi is not None and abs((lo + hi) / 2 - d["us"]["anchor"]) < 1e-9
