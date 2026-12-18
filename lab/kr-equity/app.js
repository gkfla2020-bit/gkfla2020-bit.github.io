/* 국내 증시 수급 모니터 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488', grn: '#16a34a' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, N = { ix: 260, cf: 260, dd: 9999, tv: 260 }, left = POLL, mode = 'live';
  function f(v, n) { return v == null || !isFinite(v) ? '—' : (+v).toLocaleString('en-US', { minimumFractionDigits: n == null ? 2 : n, maximumFractionDigits: n == null ? 2 : n }); }
  function sg(v, n) { if (v == null || !isFinite(v)) return '<span class="zero">—</span>'; var c = v > 0 ? 'pos' : v < 0 ? 'neg' : 'zero'; return '<span class="' + c + '">' + (v > 0 ? '+' : '') + (+v).toFixed(n == null ? 2 : n) + '</span>'; }
  function day(s) { return Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 864e5; }
  function dstr(x) { return new Date(Math.round(x) * 864e5).toISOString().slice(0, 10); }
  function ym(x) { var s = dstr(x); return s.slice(2, 4) + '/' + s.slice(5, 7); }
  function legend(el, items) { el.innerHTML = items.map(function (s) { return '<span><i' + (s.dash ? ' class="dash" style="color:' + s.color + '"' : ' style="background:' + s.color + '"') + '></i>' + s.name + '</span>'; }).join(''); }
  function dateTicks(x0, x1) {
    var out = [], a = new Date(x0 * 864e5), span = x1 - x0, step = span > 700 ? 6 : span > 200 ? 3 : span > 80 ? 1 : 0, y = a.getUTCFullYear(), m = a.getUTCMonth() + 1, x;
    if (!step) { for (x = Math.ceil(x0 / 14) * 14; x <= x1; x += 14) out.push(x); return out; }
    for (; ; m++) { if (m > 12) { m = 1; y++; } x = Date.UTC(y, m - 1, 1) / 864e5; if (x > x1) break; if ((m - 1) % step === 0 && x >= x0) out.push(x); }
    return out;
  }
  function cell(key, v, html) { var c = prevVals[key] !== undefined && prevVals[key] !== v; prevVals[key] = v; return '<td class="' + (c ? 'flash' : '') + '">' + html + '</td>'; }
  function lastDay() { return day(D.date); }
  function cut(a, n) { if (n >= 9999 || !a.length) return a; var x0 = lastDay() - n * 7 / 5; return a.filter(function (p) { return day(p[0]) >= x0; }); }
  function pts(a) { return a.map(function (p) { return [day(p[0]), p[1]]; }); }
  function amt(v, u) { if (v == null || !isFinite(v)) return '—'; u = u || ''; var a = Math.abs(v);
    if (u === '억원' && a >= 1e4) return (v / 1e4).toLocaleString('en-US', { maximumFractionDigits: 2 }) + '조원';
    return Math.round(v).toLocaleString('en-US') + (u ? u : ''); }
  function samt(v, u) { if (v == null || !isFinite(v)) return '<span class="zero">—</span>'; return '<span class="' + (v > 0 ? 'pos' : v < 0 ? 'neg' : 'zero') + '">' + (v > 0 ? '+' : '') + amt(v, u) + '</span>'; }
  function FL() { return D.flows.frn_k || D.flows.frn_q || null; }

  function tape() {
    var items = D.board.map(function (b) { return '<span class="it"><span class="n">' + b.name + '</span><span class="v">' + f(b.last, 2) + '</span>' + sg(b.chg['1d'], 2) + '%</span>'; });
    Object.keys(D.flows).forEach(function (k) { var x = D.flows[k]; items.push('<span class="it"><span class="n">' + x.name + '</span><span class="v">' + samt(x.last, x.unit) + '</span>20일 ' + samt(x.sum20, x.unit) + '</span>'); });
    items.push('<span class="it"><span class="n">코스피 20일 변동성</span><span class="v">' + f(D.vol20, 1) + '%</span></span>');
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function kpis() {
    var k = D.board[0], q = D.board[1], fl = D.flows.frn_k, rows = [];
    if (k) rows.push(['코스피', f(k.last, 2), '오늘 ' + sg(k.chg['1d'], 2) + '% · 연초 대비 ' + sg(k.chg.ytd, 1) + '%', 'k']);
    if (q) rows.push(['코스닥', f(q.last, 2), '오늘 ' + sg(q.chg['1d'], 2) + '% · 연초 대비 ' + sg(q.chg.ytd, 1) + '%', 'q']);
    if (fl) rows.push(['외국인 20일 순매수', samt(fl.sum20, fl.unit), '코스피 · 이력 ' + Math.round(fl.pct20) + '백분위', 'f20']);
    if (fl) rows.push(['외국인 연속', (fl.streak > 0 ? '순매수 ' : fl.streak < 0 ? '순매도 ' : '') + Math.abs(fl.streak) + '일', '오늘 ' + samt(fl.last, fl.unit), 'st']);
    if (k) rows.push(['코스피 고점 대비', sg(k.dd, 1) + '%', '최고 ' + f(k.hi_all, 0) + ' (' + k.hi_date + ')', 'dd']);
    rows.push(['20일 실현 변동성', f(D.vol20, 1) + '%', '코스피 일간 수익률 · 연율', 'rv']);
    $('kpis').innerHTML = rows.slice(0, 6).map(function (r) {
      var fl2 = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl2 + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function board() {
    var hs = [['1d', '1D'], ['1w', '1W'], ['1m', '1M'], ['3m', '3M'], ['1y', '1Y'], ['ytd', 'YTD']], lc = { kospi: COL.acc, kosdaq: COL.cy };
    $('tIdx').innerHTML = '<tr><th>지수</th><th>값</th>' + hs.map(function (h) { return '<th>' + h[1] + '</th>'; }).join('') + '<th>1년 범위</th><th>고점 대비</th></tr>' +
      D.board.map(function (b) {
        var pos = b.hi52 > b.lo52 ? (b.last - b.lo52) / (b.hi52 - b.lo52) * 100 : 50;
        var bar = '<span class="rng" role="img" aria-label="1년 최저 ' + f(b.lo52, 2) + ', 최고 ' + f(b.hi52, 2) + ' 사이 ' + Math.round(pos) + '%"><i style="left:' + Math.round(pos) + '%;background:' + lc[b.key] + '"></i></span>';
        return '<tr><td class="nm" title="ECOS ' + (D.codes[b.key] || '') + '">' + b.name + '</td>' + cell('b' + b.key, b.last, '<span class="last">' + f(b.last, 2) + '</span>') +
          hs.map(function (h) { return '<td>' + sg(b.chg[h[0]], 2) + '</td>'; }).join('') + '<td>' + bar + '</td><td>' + sg(b.dd, 1) + '%</td></tr>'; }).join('');
  }
  function idx() {
    var lc = { kospi: COL.acc, kosdaq: COL.cy }, s = ['kospi', 'kosdaq'].filter(function (k) { return D.series[k] && D.series[k].length; }).map(function (k) {
      var a = cut(D.series[k], N.ix), b0 = a.length ? a[0][1] : 1;
      return { name: D.names[k], color: lc[k], width: 1.7, data: a.map(function (p) { return [day(p[0]), p[1] / b0 * 100]; }) }; });
    legend($('lgIx'), s.concat([{ name: '100 = 보는 기간 첫날', color: COL.gy, dash: true }]));
    ch.Ix.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1); } });
  }
  function flows() {
    var keys = Object.keys(D.flows);
    if (!keys.length) { $('tFl').innerHTML = '<tr><td class="nm">외국인 순매수 자료를 아직 받지 못했습니다</td></tr>'; $('flInfo').innerHTML = ''; return; }
    var u = D.flows[keys[0]].unit;
    $('tFl').innerHTML = '<tr><th>' + (u ? u : '') + '</th>' + keys.map(function (k) { return '<th>' + (k === 'frn_k' ? '코스피' : '코스닥') + '</th>'; }).join('') + '</tr>' +
      [['last', '오늘'], ['sum5', '5일'], ['sum20', '20일'], ['sum60', '60일'], ['ytd', '연초 이후']].map(function (r) {
        return '<tr><td class="nm">' + r[1] + '</td>' + keys.map(function (k) { return cell('f' + k + r[0], D.flows[k][r[0]], samt(D.flows[k][r[0]], '')); }).join('') + '</tr>'; }).join('') +
      '<tr><td class="nm">연속</td>' + keys.map(function (k) { var s = D.flows[k].streak; return '<td>' + (s > 0 ? '<span class="pos">매수 ' + s + '일</span>' : s < 0 ? '<span class="neg">매도 ' + (-s) + '일</span>' : '—') + '</td>'; }).join('') + '</tr>' +
      '<tr><td class="nm">20일 백분위</td>' + keys.map(function (k) { return '<td>' + Math.round(D.flows[k].pct20) + '</td>'; }).join('') + '</tr>';
    var fl = FL(), p = fl.pct20;
    $('flInfo').innerHTML = '<span class="k">읽는 법</span><span>' + (p >= 90 ? '최근 20일 외국인 매수가 이력 상위 10% 안에 듭니다.' : p <= 10 ? '최근 20일 외국인 매도가 이력 하위 10% 안에 듭니다.' : '최근 20일 외국인 수급은 이력 중간 범위입니다.') + '</span>';
  }
  function cum() {
    var c = { frn_k: COL.acc, frn_q: COL.cy }, s = [], keys = Object.keys(D.flows);
    if (!keys.length) { ch.Cf.set({ series: [] }); legend($('lgCf'), []); return; }
    var fk = D.flows[keys[0]], u = fk.unit;
    var bars = cut(fk.daily, N.cf);
    s.push({ name: fk.name + ' 일별', color: COL.gy, bar: true, data: pts(bars) });
    keys.forEach(function (k) { var a = cut(D.flows[k].cum, N.cf), b0 = a.length ? a[0][1] : 0;
      s.push({ name: D.flows[k].name + ' 누적', color: c[k], width: 1.8, data: a.map(function (p) { return [day(p[0]), p[1] - b0]; }) }); });
    legend($('lgCf'), s);
    ch.Cf.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return amt(v, u); }, tipFmt: function (v) { return amt(v, u); } });
  }
  function rel() {
    var r = D.rel;
    if (!r) { ch.Rel.set({ series: [] }); $('relInfo').innerHTML = '<span class="k">외국인 수급 이력이 1년 넘게 쌓이면 계산합니다</span><span></span>'; return; }
    var u = (D.flows.frn_k || {}).unit, data = r.pts.map(function (p) { return [p[1], p[2]]; }), last = r.pts[r.pts.length - 1];
    ch.Rel.set({ series: [], scatter: [{ color: COL.acc, r: 2.6, alpha: .45, data: data }], points: last ? [{ x: last[1], y: last[2], color: COL.red, r: 5, label: '최근' }] : [],
      noHover: true, xFmt: function (v) { return amt(v, u); }, yFmt: function (v) { return v.toFixed(0) + '%'; } });
    $('relInfo').innerHTML = '<span class="k">상관계수</span><span><span class="v">' + f(r.corr, 2) + '</span> 최근 1년, 20일 단위 ' + r.n + '개 구간</span>' +
      '<span class="k">축</span><span>가로는 외국인 20일 순매수 합, 세로는 같은 20일 코스피 로그 수익률입니다.</span>' +
      '<span class="k">읽는 법</span><span>' + (r.corr >= .5 ? '최근 1년 지수 방향은 외국인 수급과 많이 겹쳤습니다.' : r.corr >= .2 ? '외국인 수급과 지수가 어느 정도 같이 움직였습니다.' : '최근 1년은 외국인 수급만으로 지수 방향을 설명하기 어렵습니다.') + '</span>';
  }
  function dd() {
    var a = cut(D.dd, N.dd), s = [{ name: '코스피 고점 대비 %', color: COL.red, width: 1.5, fill: true, fillAlpha: .1, data: pts(a) }];
    legend($('lgDd'), s);
    ch.Dd.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + '%'; } });
    var rv = cut(D.rv, N.dd), s2 = [{ name: '20일 실현 변동성 %', color: COL.mg, width: 1.5, data: pts(rv) }];
    legend($('lgRv'), s2);
    ch.Rv.set({ series: s2, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + '%'; } });
    var all = D.rv.map(function (p) { return p[1]; }).sort(function (x, y) { return x - y; }), pv = 0;
    all.forEach(function (v) { if (v <= D.vol20) pv++; }); pv = all.length ? pv / all.length * 100 : 50;
    var mn = D.dd.reduce(function (m, p) { return p[1] < m[1] ? p : m; }, [null, 0]), k = D.board[0];
    $('ddInfo').innerHTML = '<span class="k">지금</span><span>고점 대비 ' + sg(k ? k.dd : null, 1) + '% · 변동성 ' + f(D.vol20, 1) + '% (이력 ' + Math.round(pv) + '백분위)</span>' +
      '<span class="k">이력 최대 하락</span><span>' + f(mn[1], 1) + '% (' + (mn[0] || '—') + ')</span>';
  }
  function tv() {
    var t = D.turn;
    if (!t) { ch.Tv.set({ series: [] }); $('tvInfo').innerHTML = '<span class="k">거래대금 자료를 아직 받지 못했습니다</span><span></span>'; return; }
    var s = [{ name: '거래대금 20일 평균', color: COL.acc, width: 1.8, data: pts(cut(t.series, N.tv)) }];
    legend($('lgTv'), s.concat([{ name: '1년 평균 ' + amt(t.avg250, t.unit), color: COL.gy, dash: true }]));
    var d = s[0].data; s.push({ name: '1년 평균', color: COL.gy, width: 1, dash: [4, 4], data: d.length ? [[d[0][0], t.avg250], [d[d.length - 1][0], t.avg250]] : [] });
    ch.Tv.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return amt(v, t.unit); }, tipFmt: function (v) { return amt(v, t.unit); } });
    var ratio = t.avg250 ? t.avg20 / t.avg250 : null;
    $('tvInfo').innerHTML = '<span class="k">오늘</span><span><span class="v">' + amt(t.last, t.unit) + '</span> 20일 평균 ' + amt(t.avg20, t.unit) + '</span>' +
      (t.turn_last != null ? '<span class="k">회전율</span><span>연율 ' + f(t.turn_last, 0) + '%</span>' : '') +
      (ratio ? '<span class="k">1년 평균 대비</span><span>' + (ratio * 100).toFixed(0) + '% · ' + (ratio >= 1.2 ? '거래가 평소보다 많이 붙어 있습니다.' : ratio <= 0.8 ? '거래가 평소보다 한산합니다.' : '평소 수준입니다.') + '</span>' : '');
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function all() { palette(); kpis(); tape(); board(); idx(); flows(); cum(); rel(); dd(); tv(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ['Ix', 'Cf', 'Rel', 'Dd', 'Rv', 'Tv'].forEach(function (k) { ch[k] = LabChart.make($('c' + k), {}); });
      seg('rng1', function (n) { N.ix = n; idx(); }); seg('rng2', function (n) { N.cf = n; cum(); });
      seg('rng3', function (n) { N.dd = n; dd(); }); seg('rng4', function (n) { N.tv = n; tv(); });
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
