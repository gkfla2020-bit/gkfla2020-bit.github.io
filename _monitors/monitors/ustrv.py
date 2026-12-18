"""미 국채 상대가치 모니터: 미국 금리 모니터가 쌓아 둔 재무부 금리 이력(state/usrates.json)을 다시 읽어
국고채 상대가치와 같은 방식으로 캐리·롤다운, 곡선 맞춤 대비 위치, 버터플라이와 커브 스프레드를 계산한다. 새로 받는 자료는 없다."""
from __future__ import annotations
import json, os
from . import paths, ktbrv
from .usrates import TENOR as UST_TENOR

SRC = paths.state("usrates.json")
DOCS = paths.docs("ust-rv")
TEN = ["y1", "y2", "y3", "y5", "y7", "y10", "y20", "y30"]
FLIES = [("f2_5_10", "2·5·10년", ("y2", "y5", "y10")), ("f2_10_30", "2·10·30년", ("y2", "y10", "y30")),
         ("f5_7_10", "5·7·10년", ("y5", "y7", "y10")), ("f10_20_30", "10·20·30년", ("y10", "y20", "y30"))]
SPREADS = [("s2_10", "10년−2년", "y2", "y10"), ("s5_30", "30년−5년", "y5", "y30"), ("s2_5", "5년−2년", "y2", "y5"),
           ("s10_30", "30년−10년", "y10", "y30")]
CFG = {"ten": TEN, "tenor": {k: UST_TENOR[k] for k in TEN}, "name": {k: f"{int(UST_TENOR[k])}년" for k in TEN},
       "fund": [("sofr", "SOFR"), ("ff", "연방기금 실효금리"), ("m3", "국채 3개월")],
       "flies": FLIES, "spreads": SPREADS, "anchor": ("y2", "y10"), "prefix": "미 국채 ", "ref": ("y10", "y2")}


def build(state: dict, generated: str) -> dict:
    return ktbrv.build_rv(state["hist"], CFG, generated)


def write(out: dict):
    os.makedirs(os.path.join(DOCS, "data"), exist_ok=True)
    out = ktbrv._clean(out)
    json.dump(out, open(os.path.join(DOCS, "data", "latest.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    json.dump(out["summary"], open(os.path.join(DOCS, "summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1, allow_nan=False)


def run(fixture: str | None = None) -> dict:
    from monitors.http import now_kst
    if fixture:
        state, gen = json.load(open(fixture, encoding="utf-8")), "fixture"
    else:
        state, gen = json.load(open(SRC, encoding="utf-8")), now_kst().strftime("%Y-%m-%d %H:%M")
    out = build(state, gen)
    write(out)
    return out["summary"]
