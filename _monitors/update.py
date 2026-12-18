"""모든 모니터를 차례로 갱신한다. 한 도구가 실패해도 나머지는 계속한다. 국고채가 먼저(크로스에셋이 그 이력을 쓴다)."""
from __future__ import annotations
import argparse, importlib, json, os, sys, traceback
from monitors import paths

ROOT = os.path.dirname(os.path.abspath(__file__))
# (페이지 폴더, 모듈, 예시 데이터). 모듈 파일이 없는 도구는 건너뛴다(블로그에는 공개한 도구만 둔다).
TOOLS = [("ktb-curve", "ktb", "tests/fixture_ktb.json"), ("cross-asset", "xasset", "tests/fixture_xasset.json")]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", action="store_true", help="합성 예시 데이터로 화면 확인")
    ap.add_argument("--only", nargs="*", help="이 도구만 (예: ktb-curve)")
    a = ap.parse_args()
    hub, fails = {}, []
    for name, modname, fx in TOOLS:
        if a.only and name not in a.only:
            continue
        if not os.path.exists(os.path.join(ROOT, "monitors", modname + ".py")):
            continue
        mod = importlib.import_module("monitors." + modname)
        print(f"== {name}")
        try:
            hub[name] = mod.run(os.path.join(ROOT, fx) if a.fixture else None)
            print("  ", json.dumps(hub[name], ensure_ascii=False))
        except Exception:
            traceback.print_exc()
            fails.append(name)
    # 허브 페이지가 읽는 요약(기존 값 위에 덮어씀)
    p = paths.docs("summary.json")
    os.makedirs(paths.DOCS, exist_ok=True)
    old = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    old.update(hub)
    json.dump(old, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if fails:
        print("실패:", ", ".join(fails))
    # 전부 실패한 경우만 실패로 끝낸다(일부 실패는 다음 실행에서 다시 시도)
    return 1 if fails and not hub else 0


if __name__ == "__main__":
    sys.exit(main())
