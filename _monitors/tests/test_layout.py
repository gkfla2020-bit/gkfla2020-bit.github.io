"""좁은 화면 기본 점검: 모든 페이지에 viewport 설정이 있고, 표는 옆으로 밀어 볼 수 있는 상자(.tw) 안에 있으며,
캔버스 그래프는 접근성 이름(aria-label)을 갖는다. 표가 상자 밖에 있으면 휴대폰에서 페이지 전체가 옆으로 밀린다."""
import os, re
from monitors import paths


def _pages():
    for d in sorted(os.listdir(paths.PAGES)):
        p = os.path.join(paths.PAGES, d, "index.html")
        if os.path.exists(p):
            yield d, open(p, encoding="utf-8").read()


def test_viewport_tables_canvases():
    bad = []
    for d, s in _pages():
        if 'name="viewport"' not in s:
            bad.append(f"{d}: viewport 없음")
        for m in re.finditer(r"<table\b", s):
            before = s[max(0, m.start() - 40):m.start()]
            if 'class="tw"' not in before:
                bad.append(f"{d}: 표가 .tw 밖({s[m.start():m.start() + 30]})")
        for m in re.finditer(r"<canvas\b[^>]*>", s):
            if "aria-label=" not in m.group(0):
                bad.append(f"{d}: 캔버스 이름 없음")
    assert not bad, " / ".join(bad)


def test_app_tables_go_into_tw():
    """app.js가 표를 새로 만들면 그 표도 .tw 상자에 넣어야 한다."""
    bad = []
    for d, _ in _pages():
        p = os.path.join(paths.PAGES, d, "app.js")
        if not os.path.exists(p):
            continue
        js = open(p, encoding="utf-8").read()
        for m in re.finditer(r"'<table", js):
            if "tw" not in js[max(0, m.start() - 60):m.start()]:
                bad.append(f"{d}: app.js가 만든 표")
    assert not bad, " / ".join(bad)
