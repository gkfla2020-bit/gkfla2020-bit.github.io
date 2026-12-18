import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import ktbscen

FIX = os.path.join(os.path.dirname(__file__), "fixture_ktb.json")


def _d():
    return ktbscen.build(json.load(open(FIX)), "fixture")


def test_tenors_and_risk():
    d = _d()
    ten = [t["tenor"] for t in d["tenors"]]
    assert ten == sorted(ten)
    mods = [t["mod"] for t in d["tenors"]]
    assert all(a < b for a, b in zip(mods, mods[1:]))
    for t in d["tenors"]:
        assert abs(t["dv01"] - t["mod"] * 1e4) / t["dv01"] < 0.01  # 액면 채권은 가격 ≈ 100


def test_pc_shocks_shape():
    d = _d()
    pcs = [s for s in d["scenarios"] if s["kind"] == "pc"]
    assert len(pcs) == 3 and pcs[0]["explained"] > pcs[1]["explained"] > pcs[2]["explained"]
    assert all(v > 0 for v in pcs[0]["shock"])          # 수준: 모두 같은 방향
    assert pcs[1]["shock"][-1] > pcs[1]["shock"][0]     # 기울기: 장기 쪽이 더 오름
    for s in pcs:
        assert len(s["shock"]) == len(d["tenors"])


def test_historical_episodes_match_history():
    s = json.load(open(FIX)); d = ktbscen.build(s, "fixture")
    keys = [t["key"] for t in d["tenors"]]
    up = [x for x in d["scenarios"] if x["id"] == "up10"][0]
    i10 = keys.index("ktb10")
    assert abs(up["shock"][i10] - (s["hist"][up["to"]]["ktb10"] - s["hist"][up["from"]]["ktb10"]) * 100) < 0.01
    dn = [x for x in d["scenarios"] if x["id"] == "dn10"][0]
    assert dn["shock"][i10] < 0 < up["shock"][i10]
