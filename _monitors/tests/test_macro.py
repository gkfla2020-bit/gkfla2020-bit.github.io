import json, os
from monitors import macro

FX = os.path.join(os.path.dirname(__file__), "fixture_macro.json")


def fx():
    return json.load(open(FX, encoding="utf-8"))


def test_norm_cycle():
    assert macro._norm_cycle("20261217") == "2026-12-17"
    assert macro._norm_cycle("202611") == "2026-11"
    assert macro._norm_cycle("2026Q3") == "2026-Q3"
    assert macro._norm_cycle("2025") == "2025"


def test_merge_records_first_seen_and_keeps_history():
    st = {"stats": {}, "core": {}}
    row = {"CLASS_NAME": "고용", "KEYSTAT_NAME": "실업률", "DATA_VALUE": "2.8", "CYCLE": "202610", "UNIT_NAME": "%"}
    macro.merge_keystats(st, [row], "2026-11-12")
    macro.merge_keystats(st, [row], "2026-11-13")          # 같은 시점은 처음 본 날을 바꾸지 않음
    macro.merge_keystats(st, [dict(row, DATA_VALUE="2.7", CYCLE="202611")], "2026-12-10")
    macro.merge_keystats(st, [dict(row, DATA_VALUE="1,234")], "2026-12-11")  # 쉼표 숫자, 같은 시점 값 수정
    s = st["stats"]["실업률"]
    assert s["seen"] == {"2026-10": "2026-11-12", "2026-11": "2026-12-10"}
    assert s["hist"]["2026-10"] == 1234.0 and s["hist"]["2026-11"] == 2.7


def test_merge_skips_blank_values():
    st = {"stats": {}, "core": {}}
    macro.merge_keystats(st, [{"KEYSTAT_NAME": "x", "DATA_VALUE": "", "CYCLE": "202611"}, {"KEYSTAT_NAME": "", "DATA_VALUE": "1"}], "2026-12-01")
    assert st["stats"] == {}


def test_yoy():
    pts = [["2025-01", 100.0], ["2025-02", 101.0], ["2026-01", 102.0], ["2026-02", 102.01]]
    assert macro._yoy(pts) == [["2026-01", 2.0], ["2026-02", 1.0]]


def test_build_recent_excludes_daily_and_first_values():
    f = fx()
    out = macro.build(f["state"], "fixture", f["today"])
    assert out["n"] == len(f["state"]["stats"])
    assert out["recent"] and all(not r["daily"] for r in out["recent"])
    assert all(r["prev"] is not None and r["seen"] >= "2026-12-03" for r in out["recent"])
    assert [r["seen"] for r in out["recent"]] == sorted((r["seen"] for r in out["recent"]), reverse=True)
    cpi = out["core"]["cpi"]
    assert cpi["last"][0] == "2026-11" and len(cpi["pts"]) <= 60 and -5 < cpi["last"][1] < 15
    assert out["summary"]["base"] == out["core"]["base"]["last"][1]
    json.dumps(out, allow_nan=False)


def test_build_first_run_has_no_changes():
    st = {"stats": {}, "core": {}}
    macro.merge_keystats(st, [{"CLASS_NAME": "물가", "KEYSTAT_NAME": "소비자물가지수", "DATA_VALUE": "118.4", "CYCLE": "202611", "UNIT_NAME": "2020=100"}], "2026-12-18")
    out = macro.build(st, "t", "2026-12-18")
    it = out["groups"]["물가"][0]
    assert it["prev"] is None and "chg" not in it and out["recent"] == []
