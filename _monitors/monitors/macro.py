"""한국 거시 지표판: 한국은행 100대 통계지표를 매 실행마다 받아 발표 시점별로 쌓고, 핵심 지표 몇 개는 과거 이력까지 받아 그린다."""
from __future__ import annotations
import json, os, re
from datetime import date, timedelta
from monitors import ecos

from . import paths
from .out import write_json, write_state
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = paths.state("macro.json")
DOCS = paths.docs("kr-macro")

# 과거 이력을 받을 핵심 지표: key, 통계표, 주기, 항목 코드(예비), 항목 이름 정규식, 이름, 단위, 변환
CORE = [
    ("base", "722Y001", "M", "0101000", r"기준금리", "한국은행 기준금리", "%", "level"),
    ("cpi", "901Y009", "M", "0", r"^총지수$", "소비자물가 상승률", "% 전년동월비", "yoy12"),
    ("ca", "301Y013", "M", "000000", r"^경상수지$", "경상수지", "백만 달러", "level"),
]


# 금융안정 지표용 추가 계열: key, 통계표, 이름. 항목은 묶음(지역·유형 등)마다 전국·총지수 쪽을 고른다
EXTRA = [("hpi", "901Y149", "주택매매가격지수(기준월 2026.06)"), ("jpi", "901Y150", "주택전세가격지수(기준월 2026.06)")]
PICK = r"^(전국|총지수|종합|전체)$"


def pick_items(rows: list[dict]) -> tuple[str, list[str]]:
    """항목 목록에서 묶음(GRP_CODE)마다 하나씩: 이름이 PICK에 맞는 첫 항목, 없으면 묶음의 첫 항목. 조회 경로 'A/B'와 이름들."""
    groups: dict = {}
    for r in rows:
        groups.setdefault(r.get("GRP_CODE") or "", []).append(r)
    codes, names = [], []
    for g in sorted(groups):
        its = groups[g]
        hit = next((r for r in its if re.search(PICK, (r.get("ITEM_NAME") or "").strip())), its[0])
        codes.append(hit["ITEM_CODE"])
        names.append((hit.get("ITEM_NAME") or "").strip())
    return "/".join(codes), names


def fetch_extra(state: dict, today: str) -> list[str]:
    log = []
    ex = state.setdefault("extra", {})
    end = date.fromisoformat(today)
    for key, stat, name in EXTRA:
        cur = ex.get(key) or {}
        try:
            if not cur.get("path"):
                path, names = pick_items(ecos.items(stat))
                cur = {"stat": stat, "name": name, "path": path, "items": names}
            pts = ecos.series(stat, "M", f"{end.year - 6}01", f"{end:%Y%m}", cur["path"])
            if pts:
                cur["pts"] = [[_norm_cycle(t), v] for t, v in pts]
            ex[key] = cur
            log.append(f"{key} {stat}/{cur['path']} ({'·'.join(cur['items'])}): {len(pts)}행")
        except (RuntimeError, KeyError, IndexError) as e:
            log.append(f"{key} {stat} 실패: {e}")
    return log


# 찾을 통계표 이름: 주택가격(매매·전세·KB), 가계 소득·처분가능소득, 가계부채 비율
TABLE_PAT = r"주택.*가격|주택가격|아파트.*가격|가계.*소득|처분가능소득|가계.*부채|가계신용"


def _norm_cycle(c: str) -> str:
    c = str(c).strip()
    if re.fullmatch(r"\d{8}", c):
        return f"{c[:4]}-{c[4:6]}-{c[6:]}"
    if re.fullmatch(r"\d{6}", c):
        return f"{c[:4]}-{c[4:]}"
    m = re.fullmatch(r"(\d{4})Q(\d)", c)
    if m:
        return f"{m[1]}-Q{m[2]}"
    return c


def _num(v):
    try:
        return float(str(v).replace(",", "").strip())
    except ValueError:
        return None


def load() -> dict:
    if os.path.exists(STATE):
        return json.load(open(STATE, encoding="utf-8"))
    return {"stats": {}, "core": {}}


def fetch(state: dict, today: str) -> list[str]:
    log = []
    try:
        rows = ecos.key_stats()
        log.append(f"100대 지표 {len(rows)}행")
    except RuntimeError as e:
        rows = []
        log.append(f"100대 지표 실패: {e}")
    merge_keystats(state, rows, today)
    for key, stat, cyc, fb, pat, name, unit, how in CORE:
        try:
            its = [r for r in ecos.items(stat) if r.get("CYCLE") == cyc and re.search(pat, r.get("ITEM_NAME", ""))]
            code = its[0]["ITEM_CODE"] if its else fb
            end = date.fromisoformat(today)
            pts = ecos.series(stat, cyc, f"{end.year - 6}01", f"{end:%Y%m}", code)
            if pts:
                state["core"][key] = {"code": code, "from": "list" if its else "fallback", "pts": [[_norm_cycle(t), v] for t, v in pts]}
            log.append(f"{key} {stat}/{code}: {len(pts)}행")
        except RuntimeError as e:
            log.append(f"{key} 실패: {e}")
    log += fetch_extra(state, today)
    # 금융안정 지표용: 주택가격·가계소득 통계표가 ECOS에 어떤 코드로 있는지 찾아 둔다(한 번 다 훑으면 멈춤)
    try:
        scan = ecos.table_scan(state.get("table_scan") or {}, TABLE_PAT)
        state["table_scan"] = scan
        log.append(f"통계표 찾기 {min(scan['next'] - 1, scan['total'] or 0)}/{scan['total']}행, 맞는 표 {len(scan['found'])}개" + (" (끝)" if scan["done"] else ""))
    except RuntimeError as e:
        log.append(f"통계표 찾기 실패: {e}")
    return log


def merge_keystats(state: dict, rows: list[dict], today: str):
    """새 발표 시점이 보이면 이력에 더하고, 처음 본 날을 기록한다."""
    for r in rows:
        nm = (r.get("KEYSTAT_NAME") or "").strip()
        v = _num(r.get("DATA_VALUE"))
        if not nm or v is None:
            continue
        s = state["stats"].setdefault(nm, {"cls": r.get("CLASS_NAME", "").strip(), "unit": (r.get("UNIT_NAME") or "").strip(), "hist": {}, "seen": {}})
        s["cls"] = r.get("CLASS_NAME", s["cls"]).strip()
        s["unit"] = (r.get("UNIT_NAME") or s["unit"]).strip()
        cyc = _norm_cycle(r.get("CYCLE", ""))
        if cyc not in s["hist"]:
            s["seen"][cyc] = today
        s["hist"][cyc] = v


def _yoy(pts):
    d = dict(pts)
    out = []
    for t, v in pts:
        y, m = t.split("-")
        p = d.get(f"{int(y) - 1}-{m}")
        if p:
            out.append([t, round((v / p - 1) * 100, 2)])
    return out


def build(state: dict, generated: str, today: str) -> dict:
    t0 = date.fromisoformat(today)
    recent_cut = (t0 - timedelta(days=14)).isoformat()
    groups, recent = {}, []
    for nm, s in state["stats"].items():
        cyc = sorted(s["hist"])
        last = cyc[-1]
        prev = cyc[-2] if len(cyc) > 1 else None
        item = {"name": nm, "unit": s["unit"], "cycle": last, "value": s["hist"][last],
                "prev_cycle": prev, "prev": s["hist"][prev] if prev else None,
                "seen": s["seen"].get(last), "spark": [[c, s["hist"][c]] for c in cyc[-24:]]}
        item["daily"] = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", last))
        if prev is not None and item["value"] is not None and item["prev"] is not None:
            item["chg"] = round(item["value"] - item["prev"], 6)
            item["chg_pct"] = round((item["value"] / item["prev"] - 1) * 100, 3) if item["prev"] else None
        groups.setdefault(s["cls"] or "기타", []).append(item)
        # 최근 발표: 일별 시세는 매일 바뀌므로 빼고, 월·분기·연 지표 중 새 시점이 2주 안에 보인 것
        if not item["daily"] and item["seen"] and item["seen"] >= recent_cut and prev is not None:
            recent.append(item)
    # 순서는 한국은행 목록 순서(처음 받은 순서)를 그대로 둔다
    recent.sort(key=lambda x: x["seen"], reverse=True)
    core = {}
    for key, stat, cyc, fb, pat, name, unit, how in CORE:
        c = state["core"].get(key)
        if not c:
            continue
        pts = sorted(c["pts"])
        pts = _yoy(pts) if how == "yoy12" else pts
        if pts:
            core[key] = {"name": name, "unit": unit, "pts": pts[-60:], "last": pts[-1], "from": c["from"], "code": f"{stat}/{c['code']}"}
    dates = [it["seen"] for g in groups.values() for it in g if it["seen"]]
    out = {"generated_kst": generated, "date": today, "groups": groups, "recent": recent, "core": core,
           "n": sum(len(g) for g in groups.values()), "tracking_since": min(dates) if dates else None}
    g = {k: v for k, v in core.items()}
    out["summary"] = {"date": today, "n": out["n"], "recent": len(recent),
                      "base": g.get("base", {}).get("last", [None, None])[1], "cpi": g.get("cpi", {}).get("last", [None, None])[1],
                      "cpi_m": g.get("cpi", {}).get("last", [None, None])[0], "generated_kst": generated}
    return out


def write(state: dict, out: dict):
    write_state(STATE, state, ensure_ascii=False, sort_keys=True)
    write_json(DOCS, out, 10)


def run(fixture: str | None = None) -> dict:
    if fixture:
        fx = json.load(open(fixture, encoding="utf-8"))
        state, generated, today = fx["state"], "fixture", fx["today"]
    else:
        state = load()
        today = ecos.now_kst().date().isoformat()
        for line in fetch(state, today):
            print("  macro", line)
        generated = ecos.now_kst().strftime("%Y-%m-%d %H:%M")
    if not state["stats"] and not state["core"]:
        raise RuntimeError("거시 지표를 하나도 받지 못함")
    out = build(state, generated, today)
    write(state, out)
    return out["summary"]
