import json, os, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import paths
from monitors import alloc

T = os.path.dirname(__file__)
L = lambda p: json.load(open(os.path.join(T, p)))


def _d():
    return alloc.build(L("fixture_equity.json"), L("fixture_money.json"), L("fixture_ktb.json"), L("fixture_usrates.json"), L("fixture_fx.json"), "fixture")


def test_bond_return_carry_and_price():
    y = np.array([3.0, 3.0, 3.1])
    r = alloc._bond_ret(y, np.array([1.0, 1.0]), 8.0, 80.0)
    assert abs(r[0] - 0.03 / 365) < 1e-12
    assert abs(r[1] - (0.03 / 365 - 8 * 0.001 + 0.5 * 80 * 0.001 ** 2)) < 1e-12


def test_indices_and_stats():
    d = _d()
    n = len(d["dates"])
    for a in d["assets"]:
        x = d["index"][a["id"]]
        assert len(x) == n and x[0] == 1.0
        assert abs(a["total"] - (x[-1] - 1) * 100) < 1e-3
        assert a["mdd"] <= 0
    # 달러 지수는 원/달러 환율 비율과 같아야 한다
    # 고시일 기준 환율을 코스피 거래일로 하루 당긴 값과 비교한다
    from monitors import altsrc
    eq = L("fixture_equity.json")["hist"]
    fx = altsrc.to_trade_day(L("fixture_fx.json")["hist"]["usd"], alloc._byday(eq).keys())
    assert abs(d["index"]["usd"][-1] - fx[d["dates"][-1]] / fx[d["dates"][0]]) < 1e-5
    c = np.array(d["corr"])
    assert np.allclose(c, c.T) and np.allclose(np.diag(c), 1)


def _js(code):
    src = open(os.path.join(paths.PAGES, "alloc", "app.js"), encoding="utf-8").read()
    a = src.index("  function norm(w)"); b = src.index("  function dd(V)")
    d = json.dumps(alloc._clean(_d()))
    js = "var D=" + d + ";function day(s){return Date.UTC(+s.slice(0,4),+s.slice(5,7)-1,+s.slice(8,10))/864e5}\n" + src[a:b] + "\n" + code
    return subprocess.run(["node", "-e", js], capture_output=True, text=True).stdout.strip()


def test_js_backtest_matches_indices():
    out = _js("""var V=bt({kospi:1},1),x=D.index.kospi,ok=Math.abs(V[V.length-1]-x[x.length-1])<1e-9;
    var H=bt({kospi:50,usd:50},0),y=D.index.usd,ok2=Math.abs(H[H.length-1]-(x[x.length-1]+y[y.length-1])/2)<1e-9;
    var M=bt({kospi:50,usd:50},1),ok3=Math.abs(M[M.length-1]-H[H.length-1])>1e-6;
    var s=stats(V);ok4=Math.abs(s.total-(x[x.length-1]-1)*100)<1e-6;
    console.log(ok&&ok2&&ok3&&ok4?'ok':'bad '+[ok,ok2,ok3,ok4])""")
    assert out == "ok", out


def test_short_history_raises():
    try:
        alloc.build({"hist": {}}, {"hist": {}}, {"hist": {}}, {"hist": {}}, {"hist": {}}, "x")
    except (RuntimeError, TypeError, ValueError):
        return
    assert False
