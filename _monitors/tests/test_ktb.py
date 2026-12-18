import json, sys, copy
sys.path.insert(0, ".")
from monitors import ktb as update

FIX = json.load(open("tests/fixture_ktb.json"))

def test_partial_last_day():
    st = copy.deepcopy(FIX)
    last = max(st["hist"])
    for k in ("aa3", "ktb50", "cd91"):
        st["hist"][last].pop(k)
    out = update.build(st, "t")
    assert out["date"] == last and out["today"]["aa3"] is None
    assert out["changes"]["bp"]["aa3"]["1d"] is None
    assert all(r["k"] != "ktb50" for r in out["duration"])
    assert out["spreads"]["aa3_ktb3"][-1][0] < last
    assert out["summary"]["credit_aa_bp"] is None

def test_last_day_without_core_series_is_skipped():
    st = copy.deepcopy(FIX)
    last = max(st["hist"])
    st["hist"][last] = {"call": 2.0}          # 콜만 먼저 올라온 날
    out = update.build(st, "t")
    assert out["date"] < last

def test_short_history():
    st = copy.deepcopy(FIX)
    keep = sorted(st["hist"])[-10:]
    st["hist"] = {d: st["hist"][d] for d in keep}
    out = update.build(st, "t")
    assert out["pca"] is None and out["changes"]["ref"]["1y"] is None
    json.dumps(out)  # NaN 없이 직렬화되는지

def test_no_nan_in_output():
    out = update.build(copy.deepcopy(FIX), "t")
    s = json.dumps(out, allow_nan=False)
    assert "NaN" not in s
