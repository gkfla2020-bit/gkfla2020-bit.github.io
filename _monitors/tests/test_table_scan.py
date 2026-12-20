"""ECOS 통계표 목록 훑기: 나눠 받아 이어 가고, 이름이 맞는 조회 가능 표만 모은다."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import ecos

ROWS = [{"STAT_CODE": f"T{i:03d}", "STAT_NAME": nm, "CYCLE": "M", "SRCH_YN": yn}
        for i, (nm, yn) in enumerate([("주택매매가격지수(한국부동산원)", "Y"), ("국고채 금리", "Y"), ("가계 처분가능소득", "Y"),
                                      ("주택가격 (분류)", "N")] + [("기타 통계", "Y")] * 21)]


def fake_get(url):
    a, b = [int(x) for x in url.rstrip("/").split("/")[-2:]]
    return {"StatisticTableList": {"list_total_count": len(ROWS), "row": ROWS[a - 1:b]}}


def test_scan_resumes_and_filters(monkeypatch):
    monkeypatch.setattr(ecos, "_get", fake_get)
    monkeypatch.setattr(ecos, "key", lambda: "sample")
    monkeypatch.setattr(ecos.time, "sleep", lambda s: None)
    s = ecos.table_scan({}, r"주택.*가격|소득", max_calls=2)
    assert s["next"] == 21 and not s["done"] and [f[0] for f in s["found"]] == ["T000", "T002"]
    s = ecos.table_scan(s, r"주택.*가격|소득", max_calls=5)
    assert s["done"] and len(s["found"]) == 2
    assert ecos.table_scan(s, r"x", max_calls=5) is not None and ecos.table_scan(s, "x")["found"] == s["found"]
