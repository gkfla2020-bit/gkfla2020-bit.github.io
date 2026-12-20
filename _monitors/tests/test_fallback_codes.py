"""이름으로 항목을 못 찾을 때 쓰는 예비 코드가 ECOS 항목 목록과 같은지 본다.
기준: 2026-12-20 실행에서 ECOS 817Y002 목록 조회로 이름에 맞춰 찾은 코드(state/ktb.json·money.json codes, 'from': 'list')."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from monitors import ecos, money

LISTED = {"call": "010101000", "cd91": "010502000", "cp91": "010503000", "msb91": "010400000", "msb1y": "010400001",
          "ktb1": "010190000", "ktb2": "010195000", "ktb3": "010200000", "ktb5": "010200001", "ktb10": "010210000",
          "ktb20": "010220000", "ktb30": "010230000", "ktb50": "010240000", "aa3": "010300000", "bbb3": "010320000"}


def test_ecos_fallback_matches_listed_codes():
    for k, code in ecos.FALLBACK.items():
        assert code == LISTED[k], k


def test_money_fallback_matches_listed_codes():
    for k, stat, pat, fb, _ in money.SERIES:
        if stat == "817Y002":
            assert fb == LISTED[k], k
