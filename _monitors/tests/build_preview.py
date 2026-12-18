"""도구 하나를 한 파일짜리 미리보기 HTML로 묶는다(합성 예시 데이터 포함). 사용: python tests/build_preview.py cross-asset OUT.html"""
import os, re, sys
tool, out = sys.argv[1], sys.argv[2]
D = os.environ.get("MON_DOCS") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "lab")
rd = lambda p: open(os.path.join(D, p), encoding="utf-8").read()
h = rd(f"{tool}/index.html")
data = rd(f"{tool}/data/latest.json").replace("</", "<\\/")
h = h.replace('<link rel="stylesheet" href="../assets/base.css">', "<style>" + rd("assets/base.css") + "</style>")
old = '<script src="../assets/chart.js"></script>\n<script src="app.js"></script>'
assert old in h, "script tags"
h = h.replace(old, "<script>window.MON_INLINE=true;</script>\n<script>" + rd("assets/chart.js") + "</script>\n<script>" + rd(f"{tool}/app.js") + "</script>\n<script>MON_RENDER(" + data + ");</script>")
h = re.sub(r"<title>(.*?)</title>", r"<title>\1 (미리보기)</title>", h, count=1)
h = re.sub(r'<span id="links">.*?</span>', "<span>미리보기에는 합성 예시 데이터가 들어 있습니다. 실제 페이지는 매일 받은 시세로 채워집니다.</span>", h, flags=re.S)
h = h.replace('<a href="/">← 블로그</a>', '<a href="https://gkfla2020-bit.github.io/">← 블로그</a>')
assert "../" not in h.replace("../assets", ""), "relative link left"
open(out, "w", encoding="utf-8").write(h)
print(out, len(h))
