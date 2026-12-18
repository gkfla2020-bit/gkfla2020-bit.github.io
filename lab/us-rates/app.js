/* 미국 금리·신용 모니터 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, cmpH = '1m', n1 = 260, n2 = 260, n3 = 260, left = POLL, mode = 'live';
  var LBL = { m1: 'UST 1M', m3: 'UST 3M', m6: 'UST 6M', y1: 'UST 1Y', y2: 'UST 2Y', y3: 'UST 3Y', y5: 'UST 5Y', y7: 'UST 7Y', y10: 'UST 10Y', y20: 'UST 20Y', y30: 'UST 30Y', ff: 'EFFR', sofr: 'SOFR', r10: 'TIPS 10Y', be10: 'BEI 10Y', f5y5: '5Y5Y', ig: 'IG OAS', bbb: 'BBB OAS', hy: 'HY OAS', usd: 'USD BROAD' };
  var ORDER = ['ff', 'sofr', 'm1', 'm3', 'm6', 'y1', 'y2', 'y3', 'y5', 'y7', 'y10', 'y20', 'y30', 'r10', 'be10', 'f5y5'];
  var SPR = [['10y_2y', '10Y−2Y', 'acc'], ['10y_3m', '10Y−3M', 'cy'], ['30y_5y', '30Y−5Y', 'mg'], ['2y_ff', '2Y−EFFR', 'gy']];
  var CR = [['ig', 'acc'], ['bbb', 'cy'], ['hy', 'red']];

  function f(v, n) { return v == null || !isFinite(v) ? '—' : (+v).toFixed(n == null ? 2 : n); }
  function sg(v, n) { if (v == null || !isFinite(v)) return '<span class="zero">—</span>'; var c = v > 0 ? 'pos' : v < 0 ? 'neg' : 'zero'; return '<span class="' + c + '">' + (v > 0 ? '+' : '') + (+v).toFixed(n == null ? 1 : n) + '</span>'; }
  function day(s) { return Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 864e5; }
  function dstr(x) { return new Date(Math.round(x) * 864e5).toISOString().slice(0, 10); }
  function ym(x) { var s = dstr(x); return s.slice(2, 4) + '/' + s.slice(5, 7); }
  function sx(t) { return Math.sqrt(t); }
  function legend(el, items) { el.innerHTML = items.map(function (s) { return '<span><i' + (s.dash ? ' class="dash" style="color:' + s.color + '"' : ' style="background:' + s.color + '"') + '></i>' + s.name + '</span>'; }).join(''); }
  function dateTicks(x0, x1) {
    var out = [], a = new Date(x0 * 864e5), span = x1 - x0, step = span > 700 ? 6 : span > 200 ? 3 : span > 80 ? 1 : 0, y = a.getUTCFullYear(), m = a.getUTCMonth() + 1, x;
    if (!step) { for (x = Math.ceil(x0 / 14) * 14; x <= x1; x += 14) out.push(x); return out; }
    for (; ; m++) { if (m > 12) { m = 1; y++; } x = Date.UTC(y, m - 1, 1) / 864e5; if (x > x1) break; if ((m - 1) % step === 0 && x >= x0) out.push(x); }
    return out;
  }
  function cell(key, v, html) { var c = prevVals[key] !== undefined && prevVals[key] !== v; prevVals[key] = v; return '<td class="' + (c ? 'flash' : '') + '">' + html + '</td>'; }
  function lastOf(a) { return a && a.length ? a[a.length - 1][1] : null; }
  function d1Of(a) { return a && a.length > 1 ? a[a.length - 1][1] - a[a.length - 2][1] : null; }
  function tsSeries(a, n) { return a.slice(-n).map(function (p) { return [day(p[0]), p[1]]; }); }

  function tape() {
    var b = D.changes.bp, items = ORDER.filter(function (k) { return D.today[k] != null; }).map(function (k) {
      return '<span class="it"><span class="n">' + LBL[k] + '</span><span class="v">' + f(D.today[k]) + '</span>' + sg(b[k]['1d']) + '</span>'; });
    CR.forEach(function (c) { var x = D.credit[c[0]]; if (x) items.push('<span class="it"><span class="n">' + LBL[c[0]] + '</span><span class="v">' + f(x.last, 0) + 'bp</span>' + sg(x.d1) + '</span>'); });
    SPR.forEach(function (s) { var a = D.spreads[s[0]]; if (a.length) items.push('<span class="it"><span class="n">' + s[1] + '</span><span class="v">' + f(lastOf(a), 1) + 'bp</span>' + sg(d1Of(a)) + '</span>'); });
    if (D.today.usd != null) items.push('<span class="it"><span class="n">USD BROAD</span><span class="v">' + f(D.today.usd, 2) + '</span></span>');
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function kpis() {
    var t = D.today, b = D.changes.bp, hy = D.credit.hy;
    var rows = [['연방기금 실효금리', f(t.ff), b.ff['1d'], '%', 'ff'], ['국채 2년', f(t.y2, 2), b.y2['1d'], '%', 'y2'], ['국채 10년', f(t.y10, 2), b.y10['1d'], '%', 'y10'],
      ['10년 − 2년', f(lastOf(D.spreads['10y_2y']), 1), d1Of(D.spreads['10y_2y']), 'bp', 's'], ['10년 실질금리', f(t.r10, 2), b.r10['1d'], '%', 'r'],
      ['하이일드 스프레드', hy ? f(hy.last, 0) : '—', hy ? hy.d1 : null, 'bp', 'hy']];
    $('kpis').innerHTML = rows.map(function (r) {
      var fl = prevVals['k' + r[4]] !== undefined && prevVals['k' + r[4]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[4]] = r[1];
      return '<div class="kpi"><b' + fl + '>' + r[1] + '</b><span>' + r[0] + ' · ' + r[3] + '</span><small>전일 ' + sg(r[2] == null ? null : Math.round(r[2] * 10) / 10) + 'bp</small></div>'; }).join('');
  }
  function monitor() {
    var r = D.changes.ref, hs = [['1d', '1D'], ['1w', '1W'], ['1m', '1M'], ['ytd', 'YTD'], ['1y', '1Y']], grp = { ff: '정책·단기', y1: '국채', r10: '실질·기대인플레이션' };
    $('tMon').innerHTML = '<tr><th>계열</th><th>%</th>' + hs.map(function (h) { return '<th title="기준일 ' + (r[h[0]] || '없음') + '">' + h[1] + '</th>'; }).join('') + '</tr>' +
      ORDER.filter(function (k) { return D.today[k] != null; }).map(function (k) {
        return (grp[k] ? '<tr class="grp"><td colspan="7">' + grp[k] + '</td></tr>' : '') + '<tr><td class="nm" title="' + D.labels[k] + '">' + LBL[k] + '</td>' + cell('m' + k, D.today[k], '<span class="last">' + f(D.today[k]) + '</span>') +
          hs.map(function (h) { return '<td>' + sg(D.changes.bp[k][h[0]]) + '</td>'; }).join('') + '</tr>'; }).join('');
  }
  function curve() {
    var past = D.curve.past[cmpH], nm = { '1w': '1주 전', '1m': '1개월 전', ytd: '전년 말', '1y': '1년 전' }[cmpH];
    var s = [{ name: 'NS 맞춤 곡선', data: D.curve.ns.fit.map(function (p) { return [sx(p[0]), p[1]]; }), color: COL.acc, width: 2 },
             { name: '순간 선도금리', data: D.curve.ns.fwd.map(function (p) { return [sx(p[0]), p[1]]; }), color: COL.cy, width: 1.4, dash: [5, 4] }];
    if (past) {
      var pp = past.pts, lin = D.curve.ns.fit.map(function (q) {
        var t = q[0], v = NaN;
        for (var i = 1; i < pp.length; i++) if (t >= pp[i - 1][0] && t <= pp[i][0]) { v = pp[i - 1][1] + (t - pp[i - 1][0]) / (pp[i][0] - pp[i - 1][0]) * (pp[i][1] - pp[i - 1][1]); break; }
        return [sx(t), v]; });
      s.push({ name: nm + ' ' + past.date, data: lin, color: COL.gy, width: 1.3 });
    }
    legend($('lgCurve'), s.concat([{ name: '금리 ' + D.date, color: COL.ink }]));
    var pts = D.curve.pts.filter(function (p) { return p[1] != null; }).map(function (p) { return { x: sx(p[0]), y: p[1], r: 3.5, color: COL.ink, label: [2, 10, 30].indexOf(p[0]) >= 0 ? p[1].toFixed(2) : '' }; });
    ch.curve.set({ series: s, points: pts, xMin: sx(1 / 12), xMax: sx(30), xTicks: function () { return [1 / 12, 0.5, 1, 2, 3, 5, 7, 10, 20, 30].map(sx); },
      xFmt: function (v) { var t = v * v; return t < 1 ? Math.round(t * 12) + 'M' : Math.round(t) + 'Y'; },
      tipX: function (v) { var t = v * v; return '만기 ' + (t < 1 ? Math.round(t * 12) + '개월' : t.toFixed(t < 10 ? 2 : 1) + '년'); },
      yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return isFinite(v) ? v.toFixed(3) + '%' : '—'; } });
    var ns = D.curve.ns;
    $('nsInfo').innerHTML = '<span class="k">β0 수준</span><span><span class="v">' + f(ns.b[0], 3) + '</span> 아주 긴 만기 쪽 금리</span><span class="k">β1 기울기</span><span><span class="v">' + f(ns.b[1], 3) + '</span> 음수면 단기가 장기보다 낮음</span>' +
      '<span class="k">β2 곡률</span><span><span class="v">' + f(ns.b[2], 3) + '</span> 중간 만기가 부푼 정도</span><span class="k">λ · 오차</span><span><span class="v">' + f(ns.lam, 2) + '년 · ' + f(ns.rmse_bp, 1) + 'bp</span> 맞춤 곡선과 실제 금리의 평균 차이</span>';
  }
  function ts() {
    var ks = [['ff', COL.gy, 1.6], ['y2', COL.acc, 1.5], ['y10', COL.cy, 1.5], ['y30', COL.mg, 1.3]];
    var s = ks.filter(function (k) { return D.series[k[0]].length; }).map(function (k) { return { name: D.labels[k[0]], color: k[1], width: k[2], data: tsSeries(D.series[k[0]], n1) }; });
    legend($('lgTs'), s);
    ch.ts.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return v.toFixed(2) + '%'; } });
  }
  function spr() {
    var s = SPR.filter(function (x) { return D.spreads[x[0]].length; }).map(function (x) { return { name: x[1], color: COL[x[2]], width: 1.5, data: tsSeries(D.spreads[x[0]], n2) }; });
    legend($('lgSp'), s);
    ch.sp.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + 'bp'; } });
    var iv = D.inversion;
    $('invInfo').innerHTML = iv ? '<span class="k">10년−3개월</span><span><span class="v">' + f(iv.now, 1) + 'bp</span> ' + (iv.inverted ? '역전 ' : '정상 ') + iv.days + '영업일째 (' + iv.since + '부터)</span>' +
      '<span class="k">2년−정책금리</span><span><span class="v">' + f(lastOf(D.spreads['2y_ff']), 1) + 'bp</span> 음수면 앞으로 2년간 금리 인하를 반영</span>' : '';
  }
  function credit() {
    var s = CR.filter(function (c) { return D.credit[c[0]]; }).map(function (c) { var x = D.credit[c[0]]; return { name: x.name, color: COL[c[1]], width: 1.6, data: tsSeries(x.series, n3) }; });
    legend($('lgCr'), s);
    ch.cr.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(0) + 'bp'; } });
    if (!s.length) { $('tCr').innerHTML = '<tr><td class="nm">회사채 스프레드는 FRED에서만 받을 수 있어, 이번 갱신에서 받지 못하면 비워 둡니다.</td></tr>'; return; }
    $('tCr').innerHTML = '<tr><th>스프레드</th><th>bp</th><th>1D</th><th>1M</th><th>1Y</th><th>백분위</th></tr>' + CR.map(function (c) {
      var x = D.credit[c[0]]; if (!x) return '';
      var bar = '<span class="rng" role="img" aria-label="' + x.since + '부터 이력 중 ' + Math.round(x.pct) + '번째 백분위"><i style="left:' + Math.round(x.pct) + '%;background:' + COL[c[1]] + '"></i></span>' + Math.round(x.pct);
      return '<tr><td class="nm">' + LBL[c[0]] + '</td>' + cell('c' + c[0], x.last, '<span class="last">' + f(x.last, 0) + '</span>') + '<td>' + sg(x.d1, 0) + '</td><td>' + sg(x.m1, 0) + '</td><td>' + sg(x.y1, 0) + '</td><td>' + bar + '</td></tr>'; }).join('');
  }
  function decomp() {
    var d = D.decomp; if (!d.length) { ch.dc.set({ series: [] }); $('dcInfo').innerHTML = ''; return; }
    var cut = d.slice(-n1);
    var s = [{ name: '10년 명목', color: COL.ink, width: 1.8, data: cut.map(function (p) { return [day(p[0]), p[1]]; }) },
             { name: '실질금리(TIPS)', color: COL.acc, width: 1.5, data: cut.map(function (p) { return [day(p[0]), p[2]]; }) },
             { name: '기대인플레이션', color: COL.cy, width: 1.5, data: cut.map(function (p) { return [day(p[0]), p[3]]; }) }];
    legend($('lgDc'), s);
    ch.dc.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return v.toFixed(2) + '%'; } });
    var a = d[d.length - 1], ref = D.changes.ref['1m'], b = null;
    for (var i = d.length - 1; i >= 0; i--) if (d[i][0] <= ref) { b = d[i]; break; }
    $('dcInfo').innerHTML = '<span class="k">오늘 ' + a[0] + '</span><span>명목 <span class="v">' + f(a[1]) + '%</span> = 실질 <span class="v">' + f(a[2]) + '%</span> + 기대 <span class="v">' + f(a[3]) + '%</span></span>' +
      (b ? '<span class="k">1개월 변화</span><span>명목 ' + sg((a[1] - b[1]) * 100, 0) + 'bp 중 실질 ' + sg((a[2] - b[2]) * 100, 0) + 'bp · 기대 ' + sg((a[3] - b[3]) * 100, 0) + 'bp</span>' : '');
  }
  function pca() {
    var p = D.pca;
    if (!p) { $('pcaNote').textContent = '이력이 40영업일 이상 쌓이면 계산합니다.'; $('tPca').innerHTML = ''; return; }
    var names = ['수준', '기울기', '곡률'], cols = [COL.acc, COL.cy, COL.mg], T = p.keys.map(function (k) { return D.tenor[k]; });
    var s = [0, 1, 2].map(function (j) { return { name: names[j] + ' ' + (p.explained[j] * 100).toFixed(1) + '%', color: cols[j], width: 1.6, data: T.map(function (t, i) { return [sx(t), p.loadings[j][i]]; }) }; });
    legend($('lgPca'), s);
    ch.pca.set({ series: s, yZero: true, xMin: sx(1) - .1, xMax: sx(30) + .1, xTicks: function () { return T.map(sx); }, xFmt: function (v) { return Math.round(v * v) + 'Y'; },
      tipX: function (v) { return '만기 ' + Math.round(v * v) + '년'; }, yFmt: function (v) { return v.toFixed(2); } });
    $('tPca').innerHTML = '<tr><th>성분</th><th>설명</th><th>하루 1σ</th><th>기준일</th></tr>' + [0, 1, 2].map(function (j) {
      return '<tr><td class="nm">' + names[j] + '</td><td>' + (p.explained[j] * 100).toFixed(1) + '%</td><td>' + p.daily_sd_bp[j].toFixed(1) + 'bp</td><td>' + sg(p.today_score[j] / p.daily_sd_bp[j], 2) + 'σ</td></tr>'; }).join('');
    $('pcaNote').textContent = '최근 ' + p.n + '영업일(' + p.from + '부터) 국채 1~30년 일간 변화의 공분산에서 뽑았습니다. 기준일 열은 그날 움직임을 표준편차 단위로 잰 값입니다.';
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function all() { palette(); kpis(); tape(); monitor(); curve(); ts(); spr(); credit(); decomp(); pca(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(b.dataset); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ch.curve = LabChart.make($('cCurve'), {}); ch.ts = LabChart.make($('cTs'), {}); ch.sp = LabChart.make($('cSp'), {}); ch.cr = LabChart.make($('cCr'), {}); ch.dc = LabChart.make($('cDc'), {}); ch.pca = LabChart.make($('cPca'), {});
      seg('cmp', function (o) { cmpH = o.h; curve(); }); seg('rng1', function (o) { n1 = +o.n; ts(); decomp(); }); seg('rng2', function (o) { n2 = +o.n; spr(); }); seg('rng3', function (o) { n3 = +o.n; credit(); });
    }
    if (changed) all();
    var lag = (Date.now() + 9 * 36e5) / 864e5 - day(D.date);
    if (d.generated_kst !== 'fixture' && lag > 6) setLive('err', '갱신 지연 · 기준일 뒤 ' + Math.floor(lag) + '일째 새 값 없음');
    if (d.generated_kst === 'fixture') { mode = 'preview'; setLive('prev', '미리보기 · 합성 예시 데이터'); $('sAuto').textContent = ''; }
  }
  function poll() {
    fetch('data/latest.json?t=' + Date.now(), { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { $('err').style.display = 'none'; if (mode === 'live') setLive('', 'LIVE'); render(d); })
      .catch(function (e) { setLive('err', '연결 끊김'); if (!D) { var el = $('err'); el.style.display = 'block'; el.textContent = '데이터를 불러오지 못했습니다 (' + e.message + '). 5분 뒤 다시 시도합니다.'; } });
    left = POLL;
  }
  function tick() {
    $('clk').textContent = new Date(Date.now() + 9 * 36e5).toISOString().slice(11, 19);
    if (mode === 'live' && !window.MON_INLINE) { left--; $('sAuto').textContent = '다음 확인 ' + Math.floor(left / 60) + ':' + ('0' + left % 60).slice(-2); if (left <= 0) poll(); }
  }
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
    var n = +e.key; if (n >= 1 && n <= 7) { var p = $('p' + n); if (!p) return; p.scrollIntoView({ behavior: 'smooth', block: 'center' });
      [].forEach.call(document.querySelectorAll('.card'), function (x) { x.classList.toggle('focus', x === p); }); }
  });
  document.addEventListener('visibilitychange', function () { if (!document.hidden && mode === 'live' && !window.MON_INLINE && left < POLL - 30) poll(); });
  $('theme').addEventListener('click', function () { var r = document.documentElement, nx = r.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'; r.setAttribute('data-theme', nx); try { localStorage.setItem('theme', nx); } catch (e) {} });
  new MutationObserver(function () { if (D) all(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  window.MON_RENDER = render;
  setInterval(tick, 1000);
  if (!window.MON_INLINE) poll();
})();
