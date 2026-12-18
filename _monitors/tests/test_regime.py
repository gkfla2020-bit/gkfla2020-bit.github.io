import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import regime

T = os.path.dirname(__file__)
L = lambda p: json.load(open(os.path.join(T, p)))


def _d():
    return regime.build(L("fixture_ktb.json"), L("fixture_usrates.json"), "fixture")


def test_quadrants():
    assert regime._cls(-10, 5) == "bs" and regime._cls(-10, -5) == "bf"
    assert regime._cls(10, 5) == "es" and regime._cls(10, -5) == "ef"
    assert regime._cls(0.5, -1) == "flat" and regime._cls(1, 8) == "st" and regime._cls(-1, -8) == "fl"


def test_share_sums_and_runs_cover_series():
    d = _d()
    for m in d["markets"]:
        assert abs(sum(m["share"].values()) - 100) < 1e-6
        regs = m["reg_series"]
        assert m["run"]["reg"] == regs[-1][1] and m["run"]["to"] == regs[-1][0]
        n = 0
        for r in reversed(regs):
            if r[1] != m["run"]["reg"]:
                break
            n += 1
        assert n == m["run"]["n"]
        assert all(a["reg"] != b["reg"] for a, b in zip(m["runs"], m["runs"][1:]))


def test_now_matches_series():
    d = _d()
    for m in d["markets"]:
        lv, sl = m["level_series"], m["slope_series"]
        for n in m["now"]:
            w = n["w"]
            assert abs(n["dl"] - (lv[-1][1] - lv[-1 - w][1]) * 100) < 0.2
            assert abs(n["ds"] - (sl[-1][1] - sl[-1 - w][1])) < 0.2
            assert n["reg"] == regime._cls(n["dl"], n["ds"])
        assert m["now"][1]["reg"] == m["reg_series"][-1][1]


def test_transitions_skip_same_and_summary():
    d = _d()
    for m in d["markets"]:
        for a in m["trans"]:
            assert m["trans"][a][a] == 0
    s = d["summary"]
    assert s["kr"] == d["markets"][0]["now"][1]["reg"] and s["kr_name"] == regime.NAMES[s["kr"]]
