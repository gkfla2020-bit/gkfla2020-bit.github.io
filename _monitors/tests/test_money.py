import json, os, sys
from datetime import date
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import money

FIX = os.path.join(os.path.dirname(__file__), "fixture_money.json")


def _state():
    return json.load(open(FIX))


def test_spread_math():
    s = _state()
    d = money.build(s, "fixture")
    last = d["date"]
    cp, cd = s["hist"]["cp91"][last], s["hist"]["cd91"][last]
    assert abs(d["spreads"]["cp_cd"]["last"] - (cp - cd) * 100) < 0.01
    assert 0 <= d["spreads"]["cp_cd"]["pct"] <= 100


def test_stress_peaks_in_2022_shock():
    d = money.build(_state(), "fixture")
    # 예시 데이터는 2022년 11월 1일 전후로 경색을 넣었다
    assert "2022-09-15" <= d["spreads"]["cp_cd"]["max_date"] <= "2022-12-15"
    assert "2022-09-01" <= d["stress"]["max_date"] <= "2022-12-31"
    assert d["stress"]["max"] > 3 and d["stress"]["level"] in ("낮음", "보통")


def test_base_rate_carried_forward():
    s = _state()
    # 기준금리를 바뀐 날에만 남겨도 다음 변경 전까지 이어 써야 한다
    b = s["hist"]["base"]
    keep, prev = {}, None
    for k in sorted(b):
        if b[k] != prev:
            keep[k] = b[k]; prev = b[k]
    s["hist"]["base"] = keep
    d = money.build(s, "fixture")
    assert d["spreads"]["call_base"]["last"] is not None
    assert len(d["rates"]["base"]) > 1000


def test_segments_backfill_front_once():
    t = date(2026, 12, 18)
    h = {"2024-11-18": 3.0, "2026-12-17": 2.5}
    segs = money._segments(h, False, t)
    assert len(segs) == 2 and segs[0][1] == date(2024, 11, 17) and segs[1][1] == t
    assert len(money._segments(h, True, t)) == 1
    assert money._segments({}, False, t)[0][1] == t


def test_seed_from_ktb(tmp_path, monkeypatch):
    p = tmp_path / "ktb.json"
    p.write_text(json.dumps({"hist": {"2026-12-17": {"cd91": 2.7, "ktb3": 2.9, "ktb10": 3.6}}}))
    monkeypatch.setattr(money.paths, "state", lambda name: str(tmp_path / name))
    st = {"hist": {}, "codes": {}}
    assert money._seed_from_ktb(st) == 2
    assert st["hist"]["cd91"]["2026-12-17"] == 2.7 and "ktb10" not in st["hist"]


def test_short_history_raises():
    s = _state()
    for k in s["hist"]:
        s["hist"][k] = dict(sorted(s["hist"][k].items())[-100:])
    try:
        money.build(s, "fixture")
        assert False
    except RuntimeError:
        pass
