import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import usliq

FIX = os.path.join(os.path.dirname(__file__), "fixture_usliq.json")


def _state():
    return json.load(open(FIX))


def test_parse_rates_fields():
    j = {"refRates": [{"effectiveDate": "2026-12-17", "type": "SOFR", "percentRate": 3.62, "percentPercentile99": 3.75, "volumeInBillions": 2900},
                      {"effectiveDate": "2026-12-17", "type": "EFFR", "percentRate": 3.58, "targetRateFrom": 3.5, "targetRateTo": 3.75}]}
    r = usliq.parse_rates(j)
    assert r["SOFR"]["2026-12-17"] == {"r": 3.62, "p99": 3.75, "vol": 2900.0}
    assert r["EFFR"]["2026-12-17"]["lo"] == 3.5 and r["EFFR"]["2026-12-17"]["hi"] == 3.75


def test_parse_rp_sums_and_splits():
    j = {"repo": {"operations": [{"operationDate": "2026-12-17", "operationType": "Reverse Repo", "totalAmtAccepted": 5000000000},
                                 {"operationDate": "2026-12-17", "operationType": "Repo", "totalAmtAccepted": "1,500,000,000"},
                                 {"operationDate": "2026-12-17", "operationType": "Repo", "totalAmtAccepted": 500000000}]}}
    r = usliq.parse_rp(j)
    assert r["rrp"]["2026-12-17"] == 5.0 and r["repo"]["2026-12-17"] == 2.0


def test_parse_soma_billions():
    j = {"soma": {"summary": [{"asOfDate": "2026-12-16", "total": "6500000000000", "bills": "290000000000", "mbs": "2000000000000"}]}}
    r = usliq.parse_soma(j)
    assert r["2026-12-16"]["total"] == 6500.0 and r["2026-12-16"]["bills"] == 290.0


def test_build_range_position_and_spreads():
    s = _state()
    d = usliq.build(s, "fixture")
    b = {x["key"]: x for x in d["board"]}
    lo, hi = d["range"][-1][1], d["range"][-1][2]
    assert abs(b["SOFR"]["pos"] - (b["SOFR"]["last"] - lo) / (hi - lo) * 100) < 0.1
    last = d["date"]
    assert abs(d["spreads"]["sofr_effr"]["last"] - (s["rates"]["SOFR"][last]["r"] - s["rates"]["EFFR"][last]["r"]) * 100) < 0.01


def test_range_carried_through_cuts():
    d = usliq.build(_state(), "fixture")
    # 예시 데이터에는 범위 변경이 여러 번 있다. 마지막 범위는 3.50–3.75
    assert d["range"][-1][1:] == [3.5, 3.75]
    assert len({(r[1], r[2]) for r in d["range"]}) >= 4


def test_spikes_are_month_turns():
    d = usliq.build(_state(), "fixture")
    assert d["spikes"] and all(x["eom"] for x in d["spikes"][:3])
    assert usliq._month_turn("2026-12-30") and usliq._month_turn("2026-12-01") and not usliq._month_turn("2026-12-15")


def test_soma_pace_negative():
    d = usliq.build(_state(), "fixture")
    assert d["soma"]["pace_m"] < 0 and d["rrp"]["last"] < d["rrp"]["peak"]
