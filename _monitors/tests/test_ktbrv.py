import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import ktbrv, curve

FIX = os.path.join(os.path.dirname(__file__), "fixture_ktb.json")


def _d():
    return ktbrv.build(json.load(open(FIX)), "fixture")


def test_carry_components_add_up():
    for b in _d()["board"]:
        assert abs(b["carry_bp"] + b["roll_bp"] - b["be_bp"]) < 1e-6
        assert abs(b["tot_pct"] / b["dur"] * 100 - b["be_bp"]) < 1e-6


def test_carry_uses_funding_rate():
    s = json.load(open(FIX)); d = ktbrv.build(s, "fixture")
    b = d["board"][2]
    assert abs(b["carry_bp"] - (b["y"] - d["fund"]) * 0.25 / b["dur"] * 100) < 1e-6


def test_flat_curve_has_no_roll_and_no_residual():
    s = json.load(open(FIX))
    for d in s["hist"]:
        for k in list(s["hist"][d]):
            if k.startswith("ktb"):
                s["hist"][d][k] = 3.0
    out = ktbrv.build(s, "fixture")
    for b in out["board"]:
        assert abs(b["roll_bp"]) < 0.05 and abs(b["resid"] or 0) < 0.05
    for f in out["flies"]:
        assert abs(f["last"]) < 1e-6


def test_butterfly_definition():
    s = json.load(open(FIX)); d = ktbrv.build(s, "fixture")
    last = d["date"]; h = s["hist"][last]
    f = [x for x in d["flies"] if x["id"] == "f2_5_10"][0]
    assert abs(f["last"] - (2 * h["ktb5"] - h["ktb2"] - h["ktb10"]) * 100) < 1e-6
    sp = [x for x in d["spreads"] if x["id"] == "s3_10"][0]
    assert abs(sp["last"] - (h["ktb10"] - h["ktb3"]) * 100) < 1e-6
