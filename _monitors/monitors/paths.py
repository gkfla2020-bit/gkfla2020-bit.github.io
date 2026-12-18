"""출력 위치. 블로그에서는 페이지를 저장소 맨 위 lab/에, 누적 데이터를 _monitors/state/에 둔다(MON_DOCS·MON_STATE로 바꿀 수 있음)."""
from __future__ import annotations
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.abspath(os.environ.get("MON_DOCS") or os.path.join(ROOT, "..", "lab"))
STATE = os.path.abspath(os.environ.get("MON_STATE") or os.path.join(ROOT, "state"))


def docs(*p: str) -> str:
    return os.path.join(DOCS, *p)


def state(*p: str) -> str:
    return os.path.join(STATE, *p)
