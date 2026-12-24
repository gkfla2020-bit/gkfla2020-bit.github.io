---
layout: post
title: "암호화폐 로또 효과 재현: 9,378개 코인으로 검증한 MAX5 이상현상"
date: 2026-11-20
permalink: /research/crypto-lottery-effect-replication-kr/
categories: [research, asset-pricing]
tags: [cryptocurrency, lottery-effect, MAX5, anomaly, replication, portfolio-sort, newey-west, binance-futures]
toc: true
toc_sticky: true
description: "Wu, Tuan-Mu & Yen (2025)의 암호화폐 로또 효과를 9,378개 코인·2018-2025 독립 표본으로 재현. 가치가중 효과는 논문보다 강하게 확인(월 -4.78%, t=-2.22), 주간 확장에서 t=-3.37. EW 효과와 12개월 지속성이 재현되지 않는 원인을 코호트 분해로 규명하고, 선물시장 실거래 가능성까지 검증했다."
---

<style>
    :root {
        --wsj-black: #111111;
        --wsj-gray: #666666;
        --wsj-light: #f5f5f5;
        --wsj-accent: #0080c6;
        --wsj-red: #c41200;
        --wsj-green: #00843d;
        --wsj-orange: #e67e22;
        --serif: 'Georgia', 'Times New Roman', serif;
        --sans: 'Helvetica Neue', Arial, sans-serif;
        --mono: 'SF Mono', 'Fira Code', 'Consolas', monospace;
    }
    .report-container { max-width: 900px; margin: 0 auto; padding: 20px 0; }
    .masthead { border-bottom: 3px solid var(--wsj-black); padding: 15px 0; margin-bottom: 40px; display: flex; justify-content: space-between; }
    .section-label { font-size: 11px; font-weight: 700; letter-spacing: 1.5px; text-transform: uppercase; color: var(--wsj-accent); }
    .date-line { font-size: 13px; color: var(--wsj-gray); }
    .headline { font-family: var(--serif); font-size: 34px; font-weight: 700; line-height: 1.15; margin-bottom: 20px; text-align: center; }
    .deck { font-family: var(--serif); font-size: 18px; color: var(--wsj-gray); text-align: center; font-style: italic; margin-bottom: 40px; }
    .abstract { background: var(--wsj-light); padding: 25px; margin: 30px 0; border-left: 4px solid var(--wsj-accent); }
    .abstract-title { font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--wsj-accent); margin-bottom: 10px; }
    .section-header { font-family: var(--serif); font-size: 26px; font-weight: 700; margin: 50px 0 20px; padding-bottom: 10px; border-bottom: 2px solid var(--wsj-black); }
    .subsection { font-family: var(--serif); font-size: 18px; font-weight: 700; margin: 30px 0 15px; color: var(--wsj-gray); }
    .body-text { font-family: var(--serif); font-size: 17px; line-height: 1.9; margin-bottom: 18px; text-align: justify; }
    .data-table { width: 100%; border-collapse: collapse; font-size: 14px; margin: 20px 0; }
    .data-table th { font-weight: 700; text-transform: uppercase; font-size: 11px; padding: 10px 12px; text-align: left; border-bottom: 2px solid var(--wsj-black); background: var(--wsj-light); }
    .data-table td { padding: 10px 12px; border-bottom: 1px solid #e0e0e0; font-variant-numeric: tabular-nums; }
    .data-table .neg { color: var(--wsj-red); font-weight: 600; }
    .data-table .pos { color: var(--wsj-green); }
    .tstat { color: var(--wsj-gray); font-size: 12px; }
    .fig { margin: 30px 0; text-align: center; }
    .fig img { max-width: 100%; border: 1px solid #e0e0e0; border-radius: 4px; }
    .fig-caption { font-size: 13px; color: var(--wsj-gray); margin-top: 10px; font-style: italic; text-align: left; }
    .key-box { background: #e8f4fd; border-left: 4px solid var(--wsj-accent); padding: 20px 25px; margin: 25px 0; border-radius: 0 8px 8px 0; }
    .key-label { font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--wsj-accent); margin-bottom: 8px; }
    .warning-box { background: #fff3e0; border-left: 4px solid var(--wsj-orange); padding: 20px 25px; margin: 25px 0; }
    .warning-label { font-size: 12px; font-weight: 700; text-transform: uppercase; color: var(--wsj-orange); margin-bottom: 8px; }
    .verdict-pill { display: inline-block; font-size: 11px; font-weight: 700; border-radius: 12px; padding: 2px 10px; color: #fff; vertical-align: 2px; }
    .vp-ok { background: var(--wsj-green); }
    .vp-no { background: var(--wsj-red); }
    .vp-part { background: var(--wsj-orange); }
    .code-block { background: #1e1e1e; color: #d4d4d4; padding: 20px; border-radius: 6px; font-family: var(--mono); font-size: 13px; line-height: 1.7; overflow-x: auto; margin: 20px 0; white-space: pre; }
    .conclusion-box { background: var(--wsj-black); color: white; padding: 35px; margin: 50px 0; }
    .conclusion-box .section-header { color: white; border-bottom-color: #444; margin-top: 0; }
    .conclusion-box .body-text { color: #ccc; }
    @media (max-width: 768px) { .headline { font-size: 26px; } }
</style>

<div class="report-container">
    <div class="masthead">
        <span class="section-label">Asset Pricing · Replication Study</span>
        <span class="date-line">July 30, 2026</span>
    </div>

    <h1 class="headline">암호화폐 로또 효과 재현<br>9,378개 코인으로 검증한 MAX5 이상현상</h1>
    <p class="deck">"복권처럼 급등했던 코인은 그 다음에 하락한다."<br>Wu, Tuan-Mu &amp; Yen (2025)의 결과는 독립 표본에서도 살아남을까?</p>

    <div class="abstract">
        <div class="abstract-title">요약</div>
        <p class="body-text" style="margin-bottom:0;">
        Wu, Tuan-Mu &amp; Yen (2025, <i>Applied Economics Letters</i>)은 급등 폭이 가장 컸던 코인들이 그다음 달에 뒤처진다고 보고했다. 2018년 2월~2025년 12월 자료로 같은 질문을 다시 던졌다. 시가총액에 비례해 돈을 나누면 <strong>상위 그룹의 다음 달 수익률은 하위 그룹보다 월평균 4.78%포인트 낮았다</strong>. 같은 코인에 같은 금액씩 나눠 담았을 때에는 <strong>그 격차가 1.90%포인트로 줄고 통계적으로도 뚜렷하지 않았다</strong>. 종목이 떨어진 것과 다른 종목만큼 오르지 못한 것을 구분해 볼 만하다.
        </p>
    </div>

    <h2 class="section-header">1. 원논문과 재현 설계</h2>

    <p class="body-text">가상의 코인 A가 30일 내내 매일 1%씩 오르면 한 달 수익률은 약 35%다. B가 하루만 30% 오르고 나머지 날은 제자리라면 한 달 수익률은 B가 낮다. 그런데 가장 많이 오른 닷새의 일간 수익률을 평균한 MAX5는 A가 1%, B가 6%다. 이 지표는 꾸준히 오른 코인보다 한 번에 크게 튄 코인을 앞에 놓는다.</p>

    <p class="body-text">원 논문의 기간은 2016년 1월~2022년 4월이다. 재현 자료의 앞부분은 원 논문과 겹치고 2022년 5월부터가 새 기간이다. 수집한 코인은 9,378개지만 매달 전부 들어가지는 않는다. 당시 시총 상위 1,000위와 500만 달러 기준을 모두 충족한 코인은 월평균 691개였다.</p>

    <table class="data-table">
        <tr><th>항목</th><th>원논문</th><th>이 재현</th></tr>
        <tr><td>데이터</td><td>CoinMarketCap — 시총 상위 1,000개 범위 (매월 실표본 12~981개)</td><td>자체 수집 9,378개 코인 — 매월 상위 1,000개 ∩ $5M 재선발 (평균 691개)</td></tr>
        <tr><td>기간</td><td>2016.1 – 2022.4 (76개월)</td><td>2018.2 – 2025.12 (95개월) — 2022.5 이후는 표본외</td></tr>
        <tr><td>신호 / 소팅</td><td>MAX5, 5분위, EW·VW</td><td>동일 + 주간 확장 (MAX1/MAX5 × 산정 2주/4주 × 필터 $1M/$5M)</td></tr>
        <tr><td>검정</td><td>Newey-West t</td><td>동일 (4 lags)</td></tr>
        <tr><td>정제</td><td>미공개</td><td>명시적 규칙: 일수익률 &gt;1000% 및 스파이크-반전 제거 (전체의 0.17%)</td></tr>
    </table>

    <p class="body-text">한 가지 설계 개선이 있다. 시총 필터를 표본 구성 시점에 한 번 적용하는 대신 <strong>매 리밸런싱 시점마다 재적용</strong>해서, 문턱($1M/$5M)을 넘나드는 코인의 진입·이탈을 그대로 반영했다. 매 리밸런싱마다 유니버스 크기도 기록했다 — 주간 기준 413회, 평균 908~1,353개.</p>

    <div class="fig">
        <img src="/assets/lottery-effect/A1_figure1_coin_count.png" alt="유니버스 코인 수 추이">
        <div class="fig-caption">그림 1. 논문 Figure 1 재현 — 시총 $5M 이상·상위 1,000개 캡 기준 유니버스. 원논문과 동일한 S자 성장 후 2021년 말 1,000개 상한 도달.</div>
    </div>

    <h2 id="replication-results" class="section-header">2. 메인 결과: VW는 재현, EW는 미재현</h2>

    <p class="body-text">표의 High − Low는 급등 폭이 가장 컸던 20%에서 가장 작았던 20%의 수익률을 뺀 값이다. 급등 그룹 자체의 손익은 바로 아래 그림에서 따로 읽을 수 있다.</p>

    <div class="evidence-table" role="region" aria-label="원 논문과 재현 결과 비교표" tabindex="0">
{% include papers/replication-results.html %}
</div>

    <div class="fig">
        <img src="/assets/lottery-effect/A2_table2_comparison.png" alt="논문 vs 재현 분위별 수익률">
        <div class="fig-caption">그림 2. 분위별 월간 수익률, 논문(파랑) vs 재현(주황). 가치가중에서 High 분위만 뚜렷하게 음수인 구조가 동일하다 — 로또 효과는 "복권성 최상위 코인의 급락"이 주도한다.</div>
    </div>

    <p class="body-text"><span class="verdict-pill vp-ok">재현 성공</span>&nbsp; 시총가중 그림의 재현 막대를 왼쪽부터 읽으면 다음 달 수익률은 대략 +2.9%, +3.4%, +3.7%, +3.1%, −1.9%다. 가운데 그룹이 가장 높다. −4.78%포인트는 양 끝 막대의 차이이고 급등 그룹의 손실률은 아니다. <span class="verdict-pill vp-no">미재현</span>&nbsp; 같은 금액씩 배분하면 급등 그룹 자체는 약 0.3% 올랐다. 하위 그룹보다는 덜 벌었지만 이 차이의 t값은 −0.95였다. 급등 뒤에 늘 손실이 난다는 식으로 두 결과를 합칠 수 없다.</p>

    <h2 class="section-header">3. 왜 12개월 지속성은 재현되지 않았나</h2>

    <p class="body-text">원 논문은 양 끝 그룹의 누적수익률 차이가 12개월까지 이어졌다고 보고했다. 재현에서는 2~6개월 구간에는 차이가 남았지만 9~12개월에는 뚜렷하지 않았다. 그래서 열두 달을 들고 있었던 그룹을 처음 구성한 시점별로 나눠 보았다.</p>

    <p class="body-text">12개월 VW High−Low를 형성월 코호트로 분해하면:</p>

    <table class="data-table">
        <tr><th>형성월 코호트</th><th>12개월 VW High−Low</th><th>NW t</th></tr>
        <tr><td>2018.2 – 2021.6</td><td class="pos">+0.69</td><td>+1.07</td></tr>
        <tr><td>2021.7 – 2022.4</td><td class="neg">-0.28</td><td>-4.24</td></tr>
        <tr><td>2022.5 – (논문 표본 이후)</td><td class="neg">-0.42</td><td>-2.58</td></tr>
    </table>

    <p class="body-text">2020년에 구성한 고MAX5 그룹에는 뒤이어 크게 오른 종목도 있었다. yearn.finance와 Aave 등 <strong>당시의 개별 종목</strong>이 장기 평균을 얼마나 움직일 수 있는지 보여 주는 사례다. 다만 그해의 영향과 코인 선정 방식의 영향까지 이 비교 하나로 분리할 수는 없다.</p>

    <div class="key-box">
        <div class="key-label">이 재현의 핵심 발견</div>
        <p class="body-text" style="margin-bottom:0;">장기 격차는 <strong>처음 그룹을 구성한 달</strong>에 따라 부호까지 바뀌었다. 재현에 없는 2016~2017년 코호트가 원 논문과의 차이를 얼마나 설명할지는 이 자료에서 직접 계산할 수 없다.</p>
    </div>

    <h2 class="section-header">4. 주간 확장: 논문 설계의 독립 검증</h2>

    <p class="body-text">월간 재현에 더해, 리밸런싱을 주간으로 촘촘히 하고 신호 산정기간(J)과 지표(MAX1/MAX5), 시총 필터($1M/$5M)를 격자 탐색했다. 보유 기간은 1주로 고정했다. 8개 조합 중 주요 4개의 High−Low는 다음과 같다(전체는 그림 3):</p>

    <table class="data-table">
        <tr><th>구성</th><th>EW</th><th>VW</th></tr>
        <tr><td>MAX5 · 산정 2주 · $5M</td><td>+0.0018 <span class="tstat">(0.41)</span></td><td>-0.0021 <span class="tstat">(-0.40)</span></td></tr>
        <tr><td>MAX1 · 산정 4주 · $1M</td><td>-0.0002 <span class="tstat">(-0.04)</span></td><td class="neg">-0.0106** <span class="tstat">(-2.01)</span></td></tr>
        <tr><td>MAX5 · 산정 4주 · $1M</td><td>+0.0016 <span class="tstat">(0.40)</span></td><td class="neg">-0.0144*** <span class="tstat">(-2.87)</span></td></tr>
        <tr><td><strong>MAX5 · 산정 4주 · $5M</strong></td><td>-0.0016 <span class="tstat">(-0.37)</span></td><td class="neg"><strong>-0.0152*** <span class="tstat">(-3.37)</span></strong></td></tr>
    </table>

    <div class="fig">
        <img src="/assets/lottery-effect/B2_highlow_8configs.png" alt="8개 조합 High-Low">
        <div class="fig-caption">그림 3. 8개 조합의 High−Low 주간 수익률. 가치가중(주황) × 산정 4주 조합만 유의하다.</div>
    </div>

    <p class="body-text">같은 다섯 날이라도 비교 범위가 다르다. <strong>14일 중 다섯 날이면 약 36%, 28일 중 다섯 날이면 약 18%다.</strong> 4주 창이 더 극단적인 상승을 고른다는 설명은 가능하다. 다만 여러 설정을 같은 기간에서 비교했기 때문에 가장 잘 나온 조합의 t값을 새로운 표본에서 얻은 검증 성적으로 읽을 수는 없다.</p>

    <div class="fig">
        <img src="/assets/lottery-effect/B4_longshort_cumulative.png" alt="롱숏 전략 누적가치">
        <div class="fig-caption">그림 4. Low−High 롱숏 누적가치 (VW, $5M, 로그축). MAX5·4주 조합만 일관되게 우상향 — 8년 누적 약 72배, 연환산 119%, Sharpe 1.14, 승률 60%. 거래비용 미반영.</div>
    </div>

    <p class="body-text">같은 주간 조합의 시총가중 격차는 2018~2021년 주당 −1.37%포인트였고, <strong>2022~2025년에는 −1.67%포인트(t = −2.91)였다</strong>. 둘째 구간의 처음 네 달은 원 논문과 겹친다. 이 수치 전체가 원 논문 이후의 성적은 아니다.</p>

    <h2 class="section-header">5. 실제로 거래할 수 있는가: 선물시장 검증</h2>

    <p class="body-text">이상현상이 재현됐다면 다음 질문은 자연스럽다 — 왜 차익거래로 사라지지 않았을까? 답을 찾기 위해 바이낸스 USDT 무기한 선물(529개 계약)과 우리 유니버스를 교차시켰다.</p>

    <table class="data-table">
        <tr><th>실행 방식</th><th>VW High−Low</th><th>판정</th></tr>
        <tr><td>원전략 그대로 (전체 유니버스 롱숏)</td><td class="neg">-0.0152 <span class="tstat">(-3.37)</span></td><td>거래 불가 — Q1/Q5 코인 중 선물 존재 비율 5~6%</td></tr>
        <tr><td>교집합 방식: 전체로 소팅 → 선물 있는 것만 거래</td><td class="neg">-0.0147 <span class="tstat">(-1.86)</span></td><td>거래 가능 — 효과 유지, 유의성은 10% 수준으로 약화</td></tr>
        <tr><td>선물 유니버스 안에서만 소팅</td><td>-0.0036 <span class="tstat">(-0.51)</span></td><td>거래 가능하나 효과 소멸</td></tr>
    </table>

    <p class="body-text">어떤 코인끼리 순위를 매겼는지가 결과를 갈랐다. <strong>전체 후보 가운데 선물이 있는 종목을 남기면 주간 격차가 1.47%포인트, 선물 종목끼리 처음부터 순위를 매기면 0.36%포인트였다.</strong> 시장 전체에서 중간인 코인도 선물 상장 코인 사이에서는 급등 그룹에 들 수 있다. 두 목록의 차이만으로 공매도 제약이 원인이라고 단정하지는 못한다.</p>

    <div class="warning-box">
        <div class="warning-label">실전 관점의 정직한 산수</div>
        <p class="body-text" style="margin-bottom:0;">1.47%포인트는 수수료와 펀딩비를 빼기 전의 주간 격차다(t = −1.86). 실제 손익을 계산하려면 각 주의 상장 명단과 그때의 호가가 필요하다. 월요일 신호를 낸 코인의 선물이 화요일에 상장됐다면 월요일 가격에 그 선물을 팔 수는 없다.</p>
    </div>

    <h2 class="section-header">6. 재현 연구에서 배운 것</h2>

    <p class="body-text">재현 판정 요약:</p>

    <table class="data-table">
        <tr><th>원논문의 주장</th><th>판정</th><th>근거</th></tr>
        <tr><td>로또 효과 존재 (VW)</td><td><span class="verdict-pill vp-ok">재현</span></td><td>-4.78%/월 (t=-2.22), 원논문보다 강함</td></tr>
        <tr><td>로또 효과 존재 (EW)</td><td><span class="verdict-pill vp-no">미재현</span></td><td>윈저화 시에만 10% 유의 — 꼬리 노이즈에 민감</td></tr>
        <tr><td>12개월 지속성</td><td><span class="verdict-pill vp-part">부분 재현</span></td><td>2~6개월만 유의. 소멸 원인은 2020 코호트 × 2021 불장</td></tr>
        <tr><td>하위기간 강건성</td><td><span class="verdict-pill vp-ok">재현</span></td><td>표본외(2022.5~)에서 더 유의 (t=-2.91)</td></tr>
    </table>

    <p class="body-text">과정에서 데이터 품질의 교훈도 컸다. 원시 데이터에는 일수익률 +9.4×10<sup>44</sup> 같은 글리치가 있었고, 정제 없이는 High−Low가 +825%로 나오는 완전히 무의미한 결과가 나왔다. 반대로 정제를 강화할수록(일 &gt;300% 컷, 윈저화) 효과는 <em>더 유의해졌다</em>(VW t: -2.22 → -2.83 → -2.93) — 이상치가 만든 가짜 효과가 아니라, 이상치가 가리고 있던 진짜 효과라는 뜻이다.</p>

    <div class="conclusion-box">
        <h2 class="section-header">결론</h2>
        <p class="body-text">이 자료에서 시총 기준으로 가장 크게 튄 코인들은 다음 달에 뒤처졌다. 그러나 가장 덜 튄 그룹이 수익률 1등은 아니었고, 같은 금액씩 나눠 담은 급등 그룹 자체는 소폭 올랐다. 투자 비중, 보유 기간, 당시 선물이 있었던 종목의 범위를 달리하면 같은 로또 효과라는 말도 다른 거래를 가리킨다.</p>
        <p class="body-text" style="margin-bottom:0;">다음 단계: 이중 소팅(size·momentum 통제), Fama-MacBeth 회귀, 그리고 교집합 전략의 페이퍼 트레이딩 검증.</p>
    </div>

    <p class="body-text" style="font-size:14px; color:var(--wsj-gray);">
    참고문헌 — Wu, S.-F., C. Tuan-Mu, and K.-C. Yen. 2025. "Lottery-like Effect and Cryptocurrency." <i>Applied Economics Letters</i>. · Bali, T. G., N. Cakici, and R. F. Whitelaw. 2011. "Maxing Out: Stocks as Lotteries and the Cross-Section of Expected Returns." <i>Journal of Financial Economics</i> 99(2): 427–446. · Zhang, W., Y. Li, X. Xiong, and P. Wang. 2021. "Downside Risk and the Cross-Section of Cryptocurrency Returns." <i>Journal of Banking and Finance</i> 133: 106246.
    </p>
</div>
