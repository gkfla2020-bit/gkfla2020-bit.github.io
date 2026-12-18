"""화면 견고성: 합성 데이터로 모든 도구를 만든 뒤, 각 시계열의 최신 행 숫자 일부를 비워(null) 화면 스크립트를
돌린다. 원천 하나가 응답하지 않아 값이 비는 날에도 페이지 전체가 멈추지 않는지 본다. node가 없으면 건너뛴다."""
import json, os, random, shutil, subprocess, sys
import pytest

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
DOCS_DIR = "docs" if os.path.isdir(os.path.join(ROOT, "docs")) else os.path.join("..", "lab")
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node 없음")


def blank_latest(o, rnd):
    if isinstance(o, list):
        out = [blank_latest(x, rnd) for x in o]
        if out and isinstance(out[-1], list):
            out[-1] = [None if isinstance(v, (int, float)) and not isinstance(v, bool) and i > 0 and rnd.random() < .5 else v for i, v in enumerate(out[-1])]
        return out
    if isinstance(o, dict):
        return {k: blank_latest(v, rnd) for k, v in o.items()}
    return o


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    t = tmp_path_factory.mktemp("robust")
    d = t / "d"
    shutil.copytree(os.path.join(ROOT, DOCS_DIR), d)
    env = {**os.environ, "MON_DOCS": str(d), "MON_STATE": str(t / "st")}
    env.pop("GITHUB_ACTIONS", None)
    subprocess.run([sys.executable, "update.py", "--fixture"], cwd=ROOT, env=env, capture_output=True, timeout=600)
    return d


def tools(d):
    return sorted(x for x in os.listdir(d) if os.path.exists(os.path.join(d, x, "data", "latest.json")) and os.path.exists(os.path.join(d, x, "app.js")))


def test_pages_survive_blank_latest_values(built, tmp_path):
    bad = []
    for tool in tools(built):
        m = tmp_path / tool
        shutil.copytree(built, m)
        p = m / tool / "data" / "latest.json"
        json.dump(blank_latest(json.load(open(p, encoding="utf-8")), random.Random(7)), open(p, "w", encoding="utf-8"), ensure_ascii=False)
        r = subprocess.run(["node", "tests/smoke.js", tool], cwd=ROOT, env={**os.environ, "MON_DOCS": str(m)}, capture_output=True, text=True, timeout=120)
        last = (r.stdout.strip().splitlines() or [""])[-1]
        if last != f"OK {tool}":
            bad.append(f"{tool}: {(r.stderr.strip().splitlines() or [last])[0][:160]}")
        shutil.rmtree(m)
    assert not bad, "\n".join(bad)
