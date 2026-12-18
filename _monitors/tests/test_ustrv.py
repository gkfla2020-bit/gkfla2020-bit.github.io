import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import ustrv

FIX = os.path.join(os.path.dirname(__file__), "fixture_usrates.json")


def test_board_covers_tenors_and_adds_up():
    d = ustrv.build(json.load(open(FIX)), "fixture")
    assert [b["key"] for b in d["board"]] == ustrv.TEN
    for b in d["board"]:
        assert abs(b["carry_bp"] + b["roll_bp"] - b["be_bp"]) < 1e-6
    assert d["fund_key"] == "sofr" and d["prefix"] == "미 국채 "


def test_funding_falls_back_when_sofr_missing():
    s = json.load(open(FIX))
    for v in s["hist"].values():
        v.pop("sofr", None)
    d = ustrv.build(s, "fixture")
    assert d["fund_key"] == "ff"
    last = s["hist"][d["date"]]
    assert abs(d["fund"] - last["ff"]) < 1e-9


def test_2s10s_spread_matches_history():
    s = json.load(open(FIX)); d = ustrv.build(s, "fixture")
    h = s["hist"][d["date"]]
    sp = [x for x in d["spreads"] if x["id"] == "s2_10"][0]
    assert abs(sp["last"] - (h["y10"] - h["y2"]) * 100) < 1e-6
    f = [x for x in d["flies"] if x["id"] == "f2_10_30"][0]
    assert abs(f["last"] - (2 * h["y10"] - h["y2"] - h["y30"]) * 100) < 1e-6
