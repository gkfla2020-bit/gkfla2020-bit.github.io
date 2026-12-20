"""한국은행 ECOS Open API — 시장금리(일별) 817Y002.

공개 sample 키는 한 번에 10행만 주므로 나눠 받는다(ELS 일일 재평가와 같은 방식).
ECOS_KEY 환경변수가 있으면 그 키로 한 번에 받는다(선택).
"""
from __future__ import annotations
import json, os, re, time, urllib.request
from datetime import date, datetime, timedelta, timezone

STAT = "817Y002"
BASE = "https://ecos.bok.or.kr/api"
UA = {"User-Agent": "Mozilla/5.0 (ktb-curve-daily; +https://github.com/gkfla2020-bit)"}

# 받을 계열: (내부 키, 만기(년), 이름 정규식). 코드는 항목 목록에서 이름으로 찾는다.
SERIES = [
    ("call", 1 / 365, r"^콜금리\(1일.*전체"),
    ("cd91", 0.25, r"^CD\(91일\)"),
    ("msb91", 0.25, r"^통안증권\(91일\)"),
    ("ktb1", 1, r"^국고채\(1년\)"),
    ("ktb2", 2, r"^국고채\(2년\)"),
    ("ktb3", 3, r"^국고채\(3년\)"),
    ("ktb5", 5, r"^국고채\(5년\)"),
    ("ktb10", 10, r"^국고채\(10년\)"),
    ("ktb20", 20, r"^국고채\(20년\)"),
    ("ktb30", 30, r"^국고채\(30년\)"),
    ("ktb50", 50, r"^국고채\(50년\)"),
    ("aa3", 3, r"^회사채\(3년,\s*AA-\)"),
    ("bbb3", 3, r"^회사채\(3년,\s*BBB-\)"),
]
KTB = [k for k, _, _ in SERIES if k.startswith("ktb")]
TENOR = {k: t for k, t, _ in SERIES}
LABEL = {"call": "콜금리(1일)", "cd91": "CD 91일", "msb91": "통안채 91일", "aa3": "회사채 3년 AA-", "bbb3": "회사채 3년 BBB-",
         **{k: f"국고채 {k[3:]}년" for k in KTB}}


def key() -> str:
    return os.environ.get("ECOS_KEY", "").strip() or "sample"


def _get(url: str, tries: int = 6) -> dict:
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # 일시 오류는 잠깐 쉬고 다시
            last = e
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"ECOS 요청 실패: {last}")


def _page(kind: str, tail: str, total_key: str) -> list[dict]:
    """sample 키면 10행씩, 개인 키면 1,000행씩 모두 받는다."""
    step = 10 if key() == "sample" else 1000
    first = _get(f"{BASE}/{kind}/{key()}/json/kr/1/{step}/{tail}")
    if kind not in first:  # 데이터 없음 등
        return []
    body = first[kind]
    rows, total = list(body.get("row", [])), int(body.get(total_key, 0))
    a = step + 1
    while a <= total:
        nxt = _get(f"{BASE}/{kind}/{key()}/json/kr/{a}/{min(a + step - 1, total)}/{tail}")
        rows += nxt.get(kind, {}).get("row", [])
        a += step
        time.sleep(0.15)
    return rows


# 이름으로 못 찾을 때 쓰는 예비 코드(ECOS 817Y002에서 알려진 값). 실행 로그에 어느 쪽을 썼는지 남긴다.
FALLBACK = {"call": "010101000", "cd91": "010502000", "msb91": "010400000", "ktb1": "010190000", "ktb2": "010195000",
            "ktb3": "010200000", "ktb5": "010200001", "ktb10": "010210000", "ktb20": "010220000", "ktb30": "010230000",
            "ktb50": "010240000", "aa3": "010300000", "bbb3": "010320000"}


CREDIT_PAT = r"회사채|산금채|은행채|여전채|카드채|공사채"
LAST_CREDIT_ITEMS: list[dict] = []   # 마지막 목록 조회에서 본 신용 채권 항목(어떤 등급·만기가 있는지 기록용)


def item_codes() -> dict[str, dict]:
    """817Y002 항목 목록에서 이름으로 코드를 찾고, 못 찾으면 예비 코드를 쓴다."""
    try:
        items = [r for r in _page("StatisticItemList", STAT, "list_total_count") if r.get("CYCLE", "D") == "D"]
    except RuntimeError:
        items = []
    LAST_CREDIT_ITEMS[:] = [{"code": r.get("ITEM_CODE"), "name": r.get("ITEM_NAME")} for r in items if re.search(CREDIT_PAT, r.get("ITEM_NAME", ""))]
    out = {k: {"code": c, "name": None, "from": "fallback"} for k, c in FALLBACK.items()}
    for k, _, pat in SERIES:
        hit = [r for r in items if re.search(pat, r.get("ITEM_NAME", ""))]
        if hit:
            out[k] = {"code": hit[0]["ITEM_CODE"], "name": hit[0]["ITEM_NAME"], "from": "list"}
    return out


def history(code: str, start: date, end: date) -> list[tuple[str, float]]:
    tail = f"{STAT}/D/{start:%Y%m%d}/{end:%Y%m%d}/{code}"
    out = []
    for r in _page("StatisticSearch", tail, "list_total_count"):
        v = r.get("DATA_VALUE", "").replace(",", "").strip()
        try:
            out.append((f"{r['TIME'][:4]}-{r['TIME'][4:6]}-{r['TIME'][6:8]}", float(v)))
        except (ValueError, KeyError):
            continue
    return out


def now_kst() -> datetime:
    return datetime.now(timezone(timedelta(hours=9)))


def key_stats() -> list[dict]:
    """한국은행 100대 통계지표(최신값). 행마다 CLASS_NAME, KEYSTAT_NAME, DATA_VALUE, CYCLE, UNIT_NAME."""
    return _page("KeyStatisticList", "", "list_total_count")


def table_scan(scan: dict, pat: str, max_calls: int = 40) -> dict:
    """통계표 목록(StatisticTableList)을 훑어 이름이 pat에 맞고 조회 가능한 표를 모은다.
    sample 키는 10행씩만 주므로 실행마다 max_calls번까지만 받고 scan["next"]에 이어 받을 위치를 남긴다.
    scan: {"next": 다음 시작 행, "total": 전체 수, "found": [[코드, 이름, 주기], ...], "done": 끝났는지}"""
    step = 10 if key() == "sample" else 1000
    scan = {"next": 1, "total": None, "found": [], "done": False, **(scan or {})}
    if scan["done"]:
        return scan
    seen = {f[0] for f in scan["found"]}
    for _ in range(max_calls):
        a = scan["next"]
        if scan["total"] is not None and a > scan["total"]:
            scan["done"] = True
            break
        d = _get(f"{BASE}/StatisticTableList/{key()}/json/kr/{a}/{a + step - 1}/")
        body = d.get("StatisticTableList") or {}
        scan["total"] = int(body.get("list_total_count", 0))
        for r in body.get("row", []):
            nm = (r.get("STAT_NAME") or "").strip()
            if r.get("SRCH_YN") == "Y" and re.search(pat, nm) and r.get("STAT_CODE") not in seen:
                scan["found"].append([r.get("STAT_CODE"), nm, r.get("CYCLE")])
                seen.add(r.get("STAT_CODE"))
        scan["next"] = a + step
        if not body.get("row"):
            scan["done"] = True
            break
        time.sleep(0.15)
    if scan["total"] is not None and scan["next"] > scan["total"]:
        scan["done"] = True
    return scan


def items(stat: str) -> list[dict]:
    return _page("StatisticItemList", stat, "list_total_count")


def series(stat: str, cycle: str, start: str, end: str, item: str) -> list[tuple[str, float]]:
    """일반 통계표 조회. start/end는 주기 형식(D: YYYYMMDD, M: YYYYMM, Q: YYYYQn, A: YYYY). 반환 시점은 ECOS TIME 그대로."""
    out = []
    for r in _page("StatisticSearch", f"{stat}/{cycle}/{start}/{end}/{item}", "list_total_count"):
        v = str(r.get("DATA_VALUE", "")).replace(",", "").strip()
        try:
            out.append((r["TIME"], float(v)))
        except (ValueError, KeyError):
            continue
    return out
