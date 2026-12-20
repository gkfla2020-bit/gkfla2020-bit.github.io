"""새 기준 주택가격 표: 묶음마다 전국·총지수 항목을 골라 경로를 만들고 이력을 쌓는다."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import macro

ITEMS = [{"GRP_CODE": "Group1", "ITEM_CODE": "R01", "ITEM_NAME": "서울"}, {"GRP_CODE": "Group1", "ITEM_CODE": "R00", "ITEM_NAME": "전국"},
         {"GRP_CODE": "Group2", "ITEM_CODE": "T1", "ITEM_NAME": "아파트"}, {"GRP_CODE": "Group2", "ITEM_CODE": "T0", "ITEM_NAME": "총지수"}]


def test_pick_items_prefers_nationwide_total():
    assert macro.pick_items(ITEMS) == ("R00/T0", ["전국", "총지수"])
    assert macro.pick_items(ITEMS[:1]) == ("R01", ["서울"])


def test_fetch_extra_stores_series(monkeypatch):
    calls = []
    monkeypatch.setattr(macro.ecos, "items", lambda stat: calls.append(stat) or ITEMS)
    monkeypatch.setattr(macro.ecos, "series", lambda stat, cyc, a, b, item: [("202610", 100.2), ("202611", 100.5)] if item == "R00/T0" else [])
    st = {}
    log = macro.fetch_extra(st, "2026-12-20")
    assert st["extra"]["hpi"]["pts"] == [["2026-10", 100.2], ["2026-11", 100.5]] and st["extra"]["hpi"]["path"] == "R00/T0"
    macro.fetch_extra(st, "2026-12-21")      # 경로를 이미 알면 항목 목록을 다시 받지 않는다
    assert calls.count("901Y149") == 1 and len(log) == 2
