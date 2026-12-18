# 마켓 모니터 (/lab/)

블로그의 [/lab/](https://gkfla2020-bit.github.io/lab/) 페이지를 만드는 코드입니다. GitHub Actions(`.github/workflows/market-monitors.yml`)가 영업일 하루 세 번(한국 시간 07:40·09:40·12:40) 공개 데이터를 받아 다시 계산하고, 결과를 `lab/`과 `_monitors/state/`에 커밋합니다.

| 페이지 | 데이터 | 계산 |
|---|---|---|
| `lab/ktb-curve/` 국고채 수익률 곡선 | 한국은행 ECOS 시장금리(일별) | Nelson-Siegel 맞춤, 만기별 변화, 스프레드, 주성분, 듀레이션·DV01 |
| `lab/cross-asset/` 크로스에셋 리스크 | ECOS(코스피·코스닥·원/달러), FRED(미국 지수·금리·유가·VIX·비트코인), 나머지는 Yahoo Finance. 국고채는 위 모니터 이력 | 변동성 백분위, 날짜 기준 상관·롤링 상관, 낙폭, 위험 온도, 원화 위험 균형(ERC)·VaR |

- 폴더 이름이 `_`로 시작해 Jekyll이 사이트에 넣지 않습니다. 페이지는 `lab/`만 공개됩니다.
- ECOS 키가 없으면 공개 샘플 키로 받습니다(호출당 10행이라 처음 이력 채우기가 느립니다). 저장소 Secrets에 `ECOS_KEY`를 넣으면 그 키를 씁니다.
- 미국 국채 금리는 미 재무부에서 받습니다. S&P 500·VIX 같은 해외 지수는 FRED에서 받는데, FRED 그래프 주소가 GitHub Actions에서 응답하지 않을 때가 있습니다. 한 번 시간이 초과되면 그 실행에서는 FRED를 건너뛰고 받은 자산만 표시합니다. 무료 FRED API 키를 Secrets에 `FRED_KEY`로 넣으면 공식 API로 받습니다.
- 한 도구가 실패해도 다른 도구는 계속 갱신하고, 받지 못한 자산은 지난번 값을 유지합니다.

```bash
cd _monitors
pip install -r requirements.txt
python -m pytest -q tests
python update.py --fixture   # 합성 예시 데이터로 화면 확인 (lab/에 씀)
python update.py             # 실제 데이터
node tests/smoke.js ktb-curve
```
