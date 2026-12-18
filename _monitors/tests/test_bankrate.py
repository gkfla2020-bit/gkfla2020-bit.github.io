import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import bankrate

FIX = os.path.join(os.path.dirname(__file__), "fixture_bankrate.json")


def _state():
    return json.load(open(FIX))


def test_gap_is_loan_minus_deposit():
    s = _state()
    d = bankrate.build(s, "fixture")
    m = d["month"]
    assert abs(d["gapinfo"]["last"] - (s["hist"]["loan"][m] - s["hist"]["dep"][m]) * 100) < 0.11


def test_base_carried_forward_on_board():
    d = bankrate.build(_state(), "fixture")
    b = d["board"][0]
    assert b["key"] == "base" and b["month"] == d["month"] and b["last"] == 2.5 and b["m1"] == 0


def test_passthrough_finds_last_cycle():
    d = bankrate.build(_state(), "fixture")
    p = d["pass"]
    # 예시 데이터는 2023-02에 3.50%로 정점, 2025-06에 2.50%
    assert p["start"] == "2023-02" and p["dir"] == "인하" and p["base_bp"] == -100
    loan = [r for r in p["rows"] if r["key"] == "loan"][0]
    assert 40 < loan["ratio"] < 130


def test_heat_shape():
    d = bankrate.build(_state(), "fixture")
    assert len(d["heat"]["months"]) == 12 and all(len(r["v"]) == 12 for r in d["heat"]["rows"])


def test_pick_prefers_top_level_name():
    items = [{"CYCLE": "M", "ITEM_CODE": "BECBLA0302", "ITEM_NAME": "주택담보대출"}, {"CYCLE": "M", "ITEM_CODE": "BECBLA03", "ITEM_NAME": "가계대출"},
             {"CYCLE": "Q", "ITEM_CODE": "X", "ITEM_NAME": "가계대출"}, {"CYCLE": "M", "ITEM_CODE": "BECBLA01", "ITEM_NAME": "대출평균 "}]
    assert bankrate.pick(items, r"^가계대출$")["ITEM_CODE"] == "BECBLA03"
    assert bankrate.pick(items, r"^대출평균$|^총대출$")["ITEM_CODE"] == "BECBLA01"
    assert bankrate.pick(items, r"^없는이름$") is None


def test_short_raises():
    s = _state()
    for k in s["hist"]:
        s["hist"][k] = dict(sorted(s["hist"][k].items())[-10:])
    try:
        bankrate.build(s, "fixture")
        assert False
    except RuntimeError:
        pass


def test_loan_average_must_sit_between_corp_and_household():
    import pytest
    ms = [f"2025-{m:02d}" for m in range(1, 13)]
    H = {"corp": {m: 4.2 for m in ms}, "hh": {m: 4.6 for m in ms}, "loan": {m: 4.4 for m in ms}}
    bankrate._check_mix(H, ms)              # 사이에 있으면 통과
    H["loan"] = {m: 2.9 for m in ms}         # 수신 금리 같은 엉뚱한 계열
    with pytest.raises(RuntimeError):
        bankrate._check_mix(H, ms)


def test_pick_strips_footnote_markers():
    from monitors import bankrate
    items = [{"CYCLE": "M", "ITEM_CODE": "BECBLA01", "ITEM_NAME": "대출평균 1)"},
             {"CYCLE": "M", "ITEM_CODE": "BECBLA0302", "ITEM_NAME": "가계대출 2)"},
             {"CYCLE": "M", "ITEM_CODE": "BECBLA0304", "ITEM_NAME": "일반신용대출 3)"}]
    assert bankrate.pick(items, r"^가계대출$")["ITEM_CODE"] == "BECBLA0302"
    assert bankrate.pick(items, r"^일반신용대출|^신용대출")["ITEM_CODE"] == "BECBLA0304"
    assert bankrate.clean_name("대출평균 1)") == "대출평균"
    assert bankrate.clean_name("10년") == "10년"
