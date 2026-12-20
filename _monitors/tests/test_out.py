import json, math, os
import numpy as np
import pytest
from monitors import out


def test_clean_nan_round_numpy():
    o = out.clean({"a": float("nan"), "b": [1.23456789, float("inf")], "c": np.float64(2.5000001), "d": np.int64(3), "e": "x"}, 4)
    assert o == {"a": None, "b": [1.2346, None], "c": 2.5, "d": 3, "e": "x"}


def test_write_json_creates_files_and_no_nan(tmp_path):
    d = tmp_path / "tool"
    r = out.write_json(str(d), {"x": float("nan"), "summary": {"v": 1.0 / 3}}, 3)
    assert json.load(open(d / "data" / "latest.json")) == {"x": None, "summary": {"v": 0.333}} == r
    assert json.load(open(d / "summary.json")) == {"v": 0.333}
    assert oct(os.stat(d / "summary.json").st_mode & 0o777) == "0o644"
    assert not [p for p in os.listdir(d) if p.startswith(".tmp-")]


def test_interrupted_write_keeps_old_file(tmp_path, monkeypatch):
    p = tmp_path / "st.json"
    out.write_state(str(p), {"hist": [1, 2, 3]})
    real = json.dump

    def boom(obj, f, **kw):
        f.write('{"hist": [1,')   # 반쯤 쓰다가 멈춤(실행 시간 예산 초과 같은 상황)
        raise KeyboardInterrupt
    monkeypatch.setattr(json, "dump", boom)
    with pytest.raises(KeyboardInterrupt):
        out.write_state(str(p), {"hist": [9]})
    monkeypatch.setattr(json, "dump", real)
    assert json.load(open(p)) == {"hist": [1, 2, 3]}
    assert not [x for x in os.listdir(tmp_path) if x.startswith(".tmp-")]


def test_state_keeps_nan_like_before(tmp_path):
    p = tmp_path / "st.json"
    out.write_state(str(p), {"v": float("nan")}, sort_keys=True)
    assert math.isnan(json.load(open(p))["v"])
