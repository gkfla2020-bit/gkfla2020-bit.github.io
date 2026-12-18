import json, os, shutil, subprocess, sys
import numpy as np
import pytest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import paths
from monitors import greeks

T = os.path.dirname(__file__)


def _d():
    return greeks.build(json.load(open(os.path.join(T, "fixture_equity.json"))), json.load(open(os.path.join(T, "fixture_ktb.json"))), "fixture")


def test_cone_and_rate():
    d = _d()
    assert [c["w"] for c in d["cone"]] == greeks.WINS
    for c in d["cone"]:
        assert c["min"] <= c["p25"] <= c["med"] <= c["p75"] <= c["max"] and c["min"] <= c["cur"] <= c["max"]
    assert d["rate"] is not None and d["m1"]["p5"] < d["m1"]["med"] < d["m1"]["p95"]


def test_rv20_matches_definition():
    s = json.load(open(os.path.join(T, "fixture_equity.json")))
    k = s["hist"]["kospi"]; px = np.array([k[x] for x in sorted(k)])
    r = np.diff(np.log(px))[-20:]
    assert abs(_d()["summary"]["rv20"] - np.sqrt((r ** 2).mean() * 252) * 100) < 1e-6


@pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")
def test_black_scholes_in_page():
    src = open(os.path.join(paths.PAGES, "greeks", "app.js"), encoding="utf-8").read()
    def grab(n):
        i = src.index("  function " + n + "("); j = src.index("\n  function", i + 5); return src[i:j]
    js = grab("N") + grab("n") + grab("bs") + """
    var c=bs('C',100,100,.5,.2,.03,.01), p=bs('P',100,100,.5,.2,.03,.01), h=1;
    var g=(bs('C',101,100,.5,.2,.03,.01).p-2*c.p+bs('C',99,100,.5,.2,.03,.01).p);
    console.log(JSON.stringify({par:c.p-p.p-(100*Math.exp(-.005)-100*Math.exp(-.015)), d:c.d-p.d-Math.exp(-.005), g:g-c.g,
      vg:(bs('C',100,100,.5,.21,.03,.01).p-c.p)-c.vg, th:(bs('C',100,100,.5-1/365,.2,.03,.01).p-c.p)-c.th, call:c.p}));"""
    out = json.loads(subprocess.check_output(["node", "-e", js]).decode())
    assert abs(out["par"]) < 1e-4 and abs(out["d"]) < 1e-6 and abs(out["g"]) < 1e-3 and abs(out["vg"]) < 2e-3 and abs(out["th"]) < 1e-3
    assert abs(out["call"] - 6.0902) < 1e-3
