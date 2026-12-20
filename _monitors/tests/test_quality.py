import json, os, sys
from datetime import date, datetime
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import quality

T = date(2026, 12, 18)


def test_clean_summary_has_no_warnings():
    r = quality.check("ktb-curve", {"date": "2026-12-17", "ktb3": 2.9, "ktb10": 3.1, "ktb30": 3.1, "d1_ktb10_bp": 1, "s10_3_bp": 20}, T)
    assert r["warns"] == [] and r["age_days"] == 1 and not r["stale"]


def test_out_of_range_nan_missing_and_stale():
    r = quality.check("fx", {"date": "2026-12-01", "usd": 13.8, "jpy": float("nan"), "eur": 1600, "usd_d1": 0.1}, T)
    w = " | ".join(r["warns"])
    assert "usd: 13.8" in w and "jpy: 숫자가 아님" in w and "diff10_bp: 빈 값" in w
    assert r["stale"] and "17일 전" in w


def test_month_is_read_as_month_end_and_monthly_window_is_long():
    r = quality.check("bank-rates", {"month": "2026-11", "loan": 4, "dep": 2.5, "gap_bp": 150, "base": 2.5}, T)
    assert r["data_date"] == "2026-11-30" and not r["stale"]
    r = quality.check("bank-rates", {"month": "2026-08", "loan": 4, "dep": 2.5, "gap_bp": 150, "base": 2.5}, T)
    assert r["stale"]


def test_holiday_gap_is_not_stale():
    # 설 연휴처럼 6일 쉬어도 일간 도구는 지연으로 보지 않는다
    assert not quality.check("kr-equity", {"date": "2026-12-12", "kospi": 2500, "kospi_d1": 0}, T)["stale"]


def test_failure_keeps_last_success_and_counts():
    now = datetime(2026, 12, 18, 7, 40)
    s = quality.status(None, "fx", True, {"date": "2026-12-17", "usd": 1400, "jpy": 900, "eur": 1600, "usd_d1": 0, "diff10_bp": -200}, now, 1.2, None)
    s2 = quality.status(s, "fx", False, None, datetime(2026, 12, 29, 9, 40), 0.5, "TimeoutError: x")
    assert s2["last_ok"] == "2026-12-18 07:40" and s2["fails"] == 1 and s2["err"].startswith("TimeoutError")
    assert s2["data_date"] == "2026-12-17" and s2["stale"] and s2["age_days"] == 12
    s3 = quality.status(s2, "fx", True, {"date": "2026-12-29", "usd": 1400, "jpy": 900, "eur": 1600, "usd_d1": 0, "diff10_bp": -200}, datetime(2026, 12, 29, 12, 40), 1, None)
    assert s3["fails"] == 0 and s3["err"] is None and not s3["stale"]


def test_every_tool_has_title_and_fixture_summaries_pass():
    import update
    here = os.path.dirname(os.path.abspath(__file__))
    for name, mod, fx in update.TOOLS:
        assert name in quality.TITLES
    from monitors import paths
    p = os.path.join(paths.PAGES, "summary.json")
    if os.path.exists(p):
        for k, v in json.load(open(p, encoding="utf-8")).items():
            if v.get("generated_kst") == "fixture":
                assert quality.check(k, v, date.fromisoformat((v.get("date") or "2026-12-18")[:10]))["warns"] == [], k


def test_cross_check_flags_disagreement_and_skips_other_dates():
    s = {"ktb-curve": {"date": "2026-12-17", "ktb3": 3.51, "ktb10": 3.645},
         "ktb-scenario": {"date": "2026-12-17", "ktb3": 3.51, "ktb10": 3.70},
         "us-rates": {"date": "2026-12-17", "ff": 4.14}, "us-liquidity": {"date": "2026-12-16", "effr": 4.14}}
    got = {(r["fa"], r["b"]): r["state"] for r in quality.cross(s)}
    assert got[("ktb3", "ktb-scenario")] == "ok"
    assert got[("ktb10", "ktb-scenario")] == "diff"
    assert got[("ff", "us-liquidity")] == "same"
    s["us-liquidity"]["effr"] = 4.33
    assert {(r["fa"], r["b"]): r["state"] for r in quality.cross(s)}[("ff", "us-liquidity")] == "date"
    assert got[("base", "policy")] == "skip"


def test_cross_check_uses_field_dates():
    """크로스에셋 기준일은 비트코인·국고채 때문에 하루 늦을 수 있어도 코스피 항목은 제 관측일로 대조한다."""
    s = {"kr-equity": {"date": "2026-12-17", "kospi_d1": 2.26},
         "cross-asset": {"date": "2026-12-18", "kospi_d1": 2.26, "field_dates": {"kospi_d1": "2026-12-17"}}}
    row = next(r for r in quality.cross(s) if r["fb"] == "kospi_d1")
    assert row["state"] == "ok" and row["db"] == "2026-12-17"


def test_review_record_is_attached_to_status():
    from datetime import datetime
    for k, (d, note) in quality.REVIEW.items():
        assert k in quality.TITLES and len(d) == 10 and note
    p = quality.status({}, "hedge", True, {"date": "2026-12-18"}, datetime(2026, 12, 20, 9, 0), 1.0, None)
    assert p["review"]["date"] == quality.REVIEW["hedge"][0]
    assert quality.status({}, "없는도구", False, None, datetime(2026, 12, 20, 9, 0), 1.0, "x")["review"] is None
