"""허브(/lab/) 카드가 읽는 요약 항목이 예시 데이터로 만든 summary.json에 있는지 본다.
도구 쪽 이름을 바꾸고 허브를 안 고치면 카드가 '—'만 보인다."""
import json, os, re, subprocess, sys
import pytest
from monitors import paths

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _hub():
    src = open(os.path.join(paths.PAGES, "index.html"), encoding="utf-8").read()
    i = src.index("=j['")
    i = src.rfind("var ", 0, i)
    j = src.index("}).catch(", i)
    block = src[i:j]
    return src, block, dict(re.findall(r"\b([A-Za-z])=j\['([\w-]+)'\]", block))


@pytest.fixture(scope="module")
def fixture_summary(tmp_path_factory):
    d = tmp_path_factory.mktemp("hub")
    import shutil
    shutil.copytree(paths.PAGES, d / "docs")
    env = {**os.environ, "MON_DOCS": str(d / "docs"), "MON_STATE": str(d / "state")}
    subprocess.run([sys.executable, "update.py", "--fixture"], cwd=ROOT, env=env, check=True, capture_output=True)
    return json.load(open(d / "docs" / "summary.json", encoding="utf-8"))


def test_hub_fields_exist_in_summaries(fixture_summary):
    _, block, vars_ = _hub()
    assert vars_, "허브에서 도구 변수를 찾지 못함"
    missing = []
    for v, tool in vars_.items():
        s = fixture_summary.get(tool)
        if s is None:
            missing.append(f"{tool}(요약 없음)")
            continue
        used = set(re.findall(r"(?<![\w.'])" + v + r"\.(\w+)", block))
        missing += [f"{tool}.{k}" for k in sorted(used) if k not in s]
    assert not missing, "허브가 읽지만 요약에 없는 항목: " + ", ".join(missing)


def test_every_hub_tool_has_a_page_and_card():
    src, _, vars_ = _hub()
    gone = [t for t in vars_.values() if not os.path.exists(os.path.join(paths.PAGES, t, "index.html"))]
    assert not gone, gone
    # 요약을 못 불러왔을 때 모든 카드가 안내로 바뀌어야 한다(번호를 손으로 적은 목록은 새 카드를 빠뜨린다)
    assert "querySelectorAll('.kv')" in src[src.index("}).catch("):src.index("}).catch(") + 300]
