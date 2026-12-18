"""모든 모니터를 차례로 갱신한다. 한 도구가 실패해도 나머지는 계속한다. 국고채가 먼저(크로스에셋이 그 이력을 쓴다)."""
from __future__ import annotations
import argparse, importlib, json, os, signal, sys, time, traceback
from datetime import datetime, timedelta, timezone
from monitors import paths, quality

ROOT = os.path.dirname(os.path.abspath(__file__))
# (페이지 폴더, 모듈, 예시 데이터). 모듈 파일이 없는 도구는 건너뛴다(블로그에는 공개한 도구만 둔다).
TOOLS = [("ktb-curve", "ktb", "tests/fixture_ktb.json"), ("cross-asset", "xasset", "tests/fixture_xasset.json"),
         ("kr-macro", "macro", "tests/fixture_macro.json"),
         ("us-rates", "usrates", "tests/fixture_usrates.json"),
         ("fx", "fx", "tests/fixture_fx.json"),
         ("money", "money", "tests/fixture_money.json"),
         ("us-liquidity", "usliq", "tests/fixture_usliq.json"),
         ("bank-rates", "bankrate", "tests/fixture_bankrate.json"),
         ("kr-equity", "equity", "tests/fixture_equity.json"),
         ("ktb-rv", "ktbrv", "tests/fixture_ktb.json"),
         ("ktb-scenario", "ktbscen", "tests/fixture_ktb.json"),
         ("greeks", "greeks", "tests/fixture_equity.json"),
         ("ust-rv", "ustrv", "tests/fixture_usrates.json"),
         ("hedge", "hedge", "tests/fixture_fx.json"),
         ("policy", "policy", "tests/fixture_money.json"),
         ("regime", "regime", "tests/fixture_ktb.json"),
         ("credit", "credit", "tests/fixture_money.json"),
         ("alloc", "alloc", "tests/fixture_equity.json"),
         ("signals", "signals", "tests/fixture_signals.json")]  # 시그널 보드는 다른 도구 결과를 읽으므로 맨 끝


class Budget(BaseException):
    """실행 시간 예산을 넘김(다음 실행에서 이어서 받는다)."""


def _alarm(signum, frame):
    raise Budget("실행 시간 예산을 넘겨 이번 실행에서는 멈춤")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", action="store_true", help="합성 예시 데이터로 화면 확인")
    ap.add_argument("--only", nargs="*", help="이 도구만 (예: ktb-curve)")
    a = ap.parse_args()
    hub, fails = {}, []
    sp = paths.docs("status", "data", "latest.json")
    st = (json.load(open(sp, encoding="utf-8")).get("tools") or {}) if os.path.exists(sp) else {}
    now = datetime.now(timezone(timedelta(hours=9))).replace(tzinfo=None)
    # MON_BUDGET(초)을 넘기면 남은 도구는 건너뛰고, 돌던 도구는 멈춘다. 그래도 끝난 도구의 결과는 커밋된다.
    budget = float(os.environ.get("MON_BUDGET") or 0)
    start = time.time()
    use_alarm = budget > 0 and hasattr(signal, "SIGALRM")
    if use_alarm:
        signal.signal(signal.SIGALRM, _alarm)
    for name, modname, fx in TOOLS:
        if a.only and name not in a.only:
            continue
        if not os.path.exists(os.path.join(ROOT, "monitors", modname + ".py")):
            continue
        mod = importlib.import_module("monitors." + modname)
        print(f"== {name}")
        left = budget - (time.time() - start) if budget > 0 else None
        if left is not None and left < min(20, budget / 10):
            print("   예산 초과로 건너뜀(다음 실행에서 갱신)")
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::warning title={name}::실행 시간 예산 초과로 건너뜀")
            continue
        t0, err = time.time(), None
        try:
            if use_alarm:
                signal.alarm(max(1, int(left)))
            hub[name] = mod.run(os.path.join(ROOT, fx) if a.fixture else None)
            print("  ", json.dumps(hub[name], ensure_ascii=False))
        except (Exception, Budget) as e:
            traceback.print_exc()
            fails.append(name)
            err = f"{type(e).__name__}: {e}"
        finally:
            if use_alarm:
                signal.alarm(0)
        st[name] = quality.status(st.get(name), name, err is None, hub.get(name), now, time.time() - t0, err)
        for w in st[name].get("warns") or []:
            print(f"   점검: {w}")
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::warning title={name}::{w}")
        if err and os.environ.get("GITHUB_ACTIONS"):
            print(f"::warning title={name}::실행 실패 {err[:200]}")
    # 상태 페이지가 읽는 도구별 마지막 성공·점검 결과
    order = [t[0] for t in TOOLS]
    st = {k: st[k] for k in sorted(st, key=lambda k: order.index(k) if k in order else 99)
          if os.path.exists(os.path.join(ROOT, "monitors", dict((t[0], t[1]) for t in TOOLS).get(k, "_") + ".py"))}
    # 허브 페이지가 읽는 요약(기존 값 위에 덮어씀)
    p = paths.docs("summary.json")
    os.makedirs(paths.DOCS, exist_ok=True)
    old = json.load(open(p, encoding="utf-8")) if os.path.exists(p) else {}
    old.update(hub)
    xc = quality.cross(old)
    for r in xc:
        if r["state"] == "diff":
            msg = f"{r['label']}: {r['a']} {r['va']} vs {r['b']} {r['vb']} ({r['da']})"
            print(f"   대조 불일치 {msg}")
            if os.environ.get("GITHUB_ACTIONS"):
                print(f"::warning title=대조::{msg}")
    os.makedirs(os.path.dirname(sp), exist_ok=True)
    json.dump({"checked_kst": now.strftime("%Y-%m-%d %H:%M"), "fixture": bool(a.fixture), "tools": st, "cross": xc},
              open(sp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    json.dump(old, open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if fails:
        print("실패:", ", ".join(fails))
    # 전부 실패한 경우만 실패로 끝낸다(일부 실패는 다음 실행에서 다시 시도)
    return 1 if fails and not hub else 0


if __name__ == "__main__":
    sys.exit(main())
