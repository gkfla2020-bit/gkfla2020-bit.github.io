import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import signals


def _setup(tmp_path, monkeypatch, files):
    monkeypatch.setattr(signals.paths, "docs", lambda *p: str(tmp_path.joinpath(*p)))
    for tool, d in files.items():
        p = tmp_path / tool / "data"
        p.mkdir(parents=True)
        (p / "latest.json").write_text(json.dumps(d))


def test_turns_on_then_off(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {"ktb-curve": {"date": "2026-12-17", "summary": {"s10_3_bp": -3.0, "d1_ktb10_bp": 1.0}}})
    st = {"on": {}, "log": []}
    out = signals.build(st, "2026-12-18 07:41", "2026-12-18")
    c = {x["id"]: x for x in out["checks"]}
    assert c["ktb_inv"]["on"] and c["ktb_inv"]["new"] and not c["ktb_move"]["on"]
    assert st["on"]["ktb_inv"]["since"] == "2026-12-18" and st["log"][-1]["ev"] == "켜짐"
    (tmp_path / "ktb-curve" / "data" / "latest.json").write_text(json.dumps({"date": "2026-12-19", "summary": {"s10_3_bp": 4.0}}))
    out = signals.build(st, "2026-12-19 07:41", "2026-12-19")
    assert "ktb_inv" not in st["on"] and st["log"][-1]["ev"] == "꺼짐" and st["log"][-1]["from"] == "2026-12-18"


def test_missing_monitor_keeps_state(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {})
    st = {"on": {"usl_rrp": {"since": "2026-11-20"}}, "log": []}
    out = signals.build(st, "t", "2026-12-18")
    c = {x["id"]: x for x in out["checks"]}
    assert c["usl_rrp"]["missing"] and not c["usl_rrp"]["on"]
    assert "usl_rrp" in st["on"] and not st["log"]  # 자료가 없을 때는 꺼진 것으로 기록하지 않는다


def test_stress_escalates_to_alert(tmp_path, monkeypatch):
    _setup(tmp_path, monkeypatch, {"money": {"date": "2026-12-17", "stress": {"last": 1.8}, "spreads": {"cp_cd": {"pct": 99}}}})
    out = signals.build({"on": {}, "log": []}, "t", "2026-12-18")
    a = out["active"]
    assert a[0]["id"] == "mm_stress" and a[0]["level"] == "alert" and out["summary"]["n_alert"] == 1


def test_all_rules_have_known_tools():
    import update
    tools = {t[0] for t in update.TOOLS} - {"signals"}
    ids = [r[0] for r in signals._rules()]
    assert len(ids) == len(set(ids)) and all(r[1] in tools and r[3] in signals.LEVELS for r in signals._rules())
