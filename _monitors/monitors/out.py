"""도구 결과 파일 쓰기(모든 도구가 같이 쓰는 부분).
- clean: NaN·무한대를 None으로, 실수는 nd자리로 반올림(JSON에 NaN이 들어가 화면이 깨지는 일을 막는다).
- write_json: data/latest.json과 summary.json을 임시 파일에 먼저 쓴 뒤 바꿔 끼운다. 실행 시간 예산에 걸려 도중에 멈춰도
  반쯤 쓴 파일이 남지 않고, 직전 결과가 그대로 남는다. 파일 핸들도 바로 닫는다."""
from __future__ import annotations
import json, math, os, tempfile


def clean(o, nd: int = 4):
    if isinstance(o, float):
        return None if not math.isfinite(o) else round(o, nd)
    if isinstance(o, dict):
        return {k: clean(v, nd) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v, nd) for v in o]
    if type(o).__module__ == "numpy":   # numpy 숫자도 같은 규칙으로
        try:
            return clean(o.item(), nd)
        except (AttributeError, ValueError):
            return o
    return o


def _atomic(path: str, obj, **kw):
    d = os.path.dirname(path)
    os.makedirs(d, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=d, prefix=".tmp-", suffix=".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, **{"ensure_ascii": False, "allow_nan": False, **kw})
        os.chmod(tmp, 0o644)   # mkstemp는 0600으로 만든다
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def write_json(docs_dir: str, out: dict, nd: int = 4) -> dict:
    out = clean(out, nd)
    _atomic(os.path.join(docs_dir, "data", "latest.json"), out, separators=(",", ":"))
    _atomic(os.path.join(docs_dir, "summary.json"), out["summary"], indent=1)
    return out


def write_state(path: str, obj, **kw):
    """쌓아 둔 이력(state)도 같은 방식으로 쓴다. 이력 파일이 반쯤 쓰인 채 남으면 다음 실행에서 과거 이력을 통째로 잃는다."""
    # 이력은 예전처럼 NaN도 그대로 쓴다(읽을 때 파이썬 json이 받아 준다). 화면용 파일만 NaN을 막는다.
    _atomic(path, obj, **{"separators": (",", ":"), "ensure_ascii": True, "allow_nan": True, **kw})
