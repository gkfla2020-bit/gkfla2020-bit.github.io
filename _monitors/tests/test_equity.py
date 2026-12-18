import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import equity

FIX = os.path.join(os.path.dirname(__file__), "fixture_equity.json")


def _state():
    return json.load(open(FIX))


def test_board_and_changes():
    s = _state()
    d = equity.build(s, "fixture")
    k = s["hist"]["kospi"]; ds = sorted(k)
    assert abs(d["board"][0]["chg"]["1d"] - (k[ds[-1]] / k[ds[-2]] - 1) * 100) < 0.01
    assert d["board"][0]["dd"] <= 0 and d["board"][0]["lo52"] <= d["board"][0]["last"] <= d["board"][0]["hi52"]


def test_flow_sums_and_streak():
    s = _state()
    d = equity.build(s, "fixture")
    f = s["hist"]["frn_k"]; ds = sorted(f); v = [f[x] for x in ds]
    fl = d["flows"]["frn_k"]
    assert abs(fl["sum20"] - sum(v[-20:])) < 1 and abs(fl["last"] - v[-1]) < 1e-6
    sg = np.sign(v[-1]); n = 0
    for x in v[::-1]:
        if np.sign(x) == sg: n += 1
        else: break
    assert fl["streak"] == n * sg
    assert 0 <= fl["pct20"] <= 100


def test_relation_positive_in_fixture():
    # 예시 데이터는 외국인 순매수가 수익률을 끌어올리게 만들었다
    d = equity.build(_state(), "fixture")
    assert d["rel"]["corr"] > 0.2


def test_missing_flows_still_builds():
    s = _state()
    for k in ("frn_k", "frn_q", "tv_k", "cap_k"):
        s["hist"].pop(k)
    d = equity.build(s, "fixture")
    assert d["flows"] == {} and d["rel"] is None and d["turn"] is None
    assert set(d["missing"]) >= {"frn_k", "tv_k"}


def test_short_history_raises():
    s = _state()
    s["hist"]["kospi"] = dict(list(sorted(s["hist"]["kospi"].items()))[-100:])
    try:
        equity.build(s, "fixture")
    except RuntimeError:
        return
    assert False
