import json, os, sys, time, types
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import update
from monitors import paths


def _fake(tmp_path, monkeypatch, tools, budget):
    root = tmp_path / "root"
    (root / "monitors").mkdir(parents=True)
    for name, fn in tools.items():
        (root / "monitors" / f"{name}.py").write_text("")
        m = types.ModuleType("monitors." + name); m.run = fn
        monkeypatch.setitem(sys.modules, "monitors." + name, m)
    monkeypatch.setattr(update, "ROOT", str(root))
    monkeypatch.setattr(paths, "DOCS", str(tmp_path / "docs"))
    monkeypatch.setenv("MON_BUDGET", str(budget))
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.setattr(sys, "argv", ["update.py"])


def test_budget_stops_slow_tool_and_keeps_others(tmp_path, monkeypatch):
    def slow(fx):
        while True:
            try:
                time.sleep(0.05)
            except Exception:  # 도구 안의 일반 예외 처리가 멈춤을 삼키면 안 된다
                pass
    ok = lambda fx: {"date": "2026-12-17", "usd": 1400, "jpy": 900, "eur": 1600, "usd_d1": 0.1, "diff10_bp": -200}
    _fake(tmp_path, monkeypatch, {"fk_ok": ok, "fk_slow": slow}, 2)
    monkeypatch.setattr(update, "TOOLS", [("fx", "fk_ok", "x"), ("ktb-curve", "fk_slow", "x")])
    t = time.time()
    assert update.main() == 0 and time.time() - t < 6
    st = json.load(open(tmp_path / "docs" / "status" / "data" / "latest.json"))["tools"]
    assert st["fx"]["ok"] and st["fx"]["warns"] == []
    assert not st["ktb-curve"]["ok"] and "예산" in st["ktb-curve"]["err"]
    assert "fx" in json.load(open(tmp_path / "docs" / "summary.json"))


def test_failure_is_recorded_and_previous_success_kept(tmp_path, monkeypatch):
    def boom(fx):
        raise ValueError("ECOS 응답에 행이 없음")
    _fake(tmp_path, monkeypatch, {"fk_boom": boom}, 0)
    monkeypatch.setattr(update, "TOOLS", [("money", "fk_boom", "x")])
    sp = tmp_path / "docs" / "status" / "data"; sp.mkdir(parents=True)
    (sp / "latest.json").write_text(json.dumps({"tools": {"money": {"ok": True, "last_ok": "2026-12-17 07:40", "data_date": "2026-12-16"}}}))
    assert update.main() == 1  # 전부 실패하면 실패로 끝난다
    m = json.load(open(sp / "latest.json"))["tools"]["money"]
    assert m["last_ok"] == "2026-12-17 07:40" and m["fails"] == 1 and m["err"].startswith("ValueError")
