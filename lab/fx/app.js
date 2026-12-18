/* 환율 모니터 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, n1 = 260, n2 = 260, n3 = 260, left = POLL, mode = 'live';
  var SHORT = { usd: 'USD/KRW', jpy: 'JPY100/KRW', eur: 'EUR/KRW', cny: 'CNY/KRW', dxy: 'DXY broad', bkt: 'USD basket' };
  var LC = function () { return { usd: COL.ink, jpy: COL.acc, eur: COL.cy, cny: COL.red, dxy: COL.gy, bkt: COL.mg }; };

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
  function dp(k) { return k === 'cny' ? 2 : k === 'dxy' ? 2 : 2; }
  function B(k) { for (var i = 0; i < D.board.length; i++) if (D.board[i].key === k) return D.board[i]; return null; }
  function cutFrom(n) { var u = D.series.usd; return u.length > n ? u[u.length - n][0] : u[0][0]; }

  function tape() {
    var items = D.board.map(function (b) { return '<span class="it"><span class="n">' + SHORT[b.key] + '</span><span class="v">' + f(b.last, dp(b.key)) + '</span>' + sg(b.chg['1d']) + '%</span>'; });
    if (D.diff) items.push('<span class="it"><span class="n">KR−US 10Y</span><span class="v">' + f(D.diff.last10, 0) + 'bp</span></span>');
    if (D.reg) items.push('<span class="it"><span class="n">β USD/KRW·바스켓</span><span class="v">' + f(D.reg.beta, 2) + '</span></span>');
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function kpis() {
    var u = B('usd'), j = B('jpy'), e = B('eur'), c = B('cny');
    var rows = [['원/달러', u, 'usd'], ['원/100엔', j, 'jpy'], ['원/유로', e, 'eur'], ['원/위안', c, 'cny']].filter(function (r) { return r[1]; }).map(function (r) {
      return [r[0], f(r[1].last, 2), '전일 ' + sg(r[1].chg['1d']) + '%', r[2]]; });
    rows.push(['원/달러 20일 변동성', u ? f(u.vol20, 1) + '%' : '—', u && u.vol_pct != null ? '이력 중 ' + Math.round(u.vol_pct) + '백분위' : '', 'v']);
    if (D.diff) rows.push(['한미 10년 금리차', f(D.diff.last10, 0) + 'bp', '1개월 ' + sg(D.diff.m1, 0) + 'bp', 'd']);
    $('kpis').innerHTML = rows.slice(0, 6).map(function (r) {
      var fl = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function board() {
    var r = D.refs, hs = [['1d', '1D'], ['1w', '1W'], ['1m', '1M'], ['3m', '3M'], ['ytd', 'YTD'], ['1y', '1Y']];
    $('tMon').innerHTML = '<tr><th>환율</th><th>기준일</th><th>값</th>' + hs.map(function (h) { return '<th title="기준일 ' + (r[h[0]] || '전 영업일') + '">' + h[1] + '</th>'; }).join('') +
      '<th>52주 위치</th><th>변동성 20일</th><th>60일</th><th>백분위</th></tr>' +
      D.board.map(function (b) {
        var bar = '<span class="rng" role="img" aria-label="52주 최저 ' + f(b.lo52, 2) + ', 최고 ' + f(b.hi52, 2) + ' 사이 ' + Math.round(b.pos52) + '%"><i style="left:' + Math.round(b.pos52) + '%;background:' + LC()[b.key] + '"></i></span>' + Math.round(b.pos52);
        return '<tr><td class="nm" title="' + D.names[b.key] + ' · ' + (D.src[b.key] || '') + '">' + D.names[b.key] + '</td><td>' + b.date.slice(5) + '</td>' + cell('b' + b.key, b.last, '<span class="last">' + f(b.last, dp(b.key)) + '</span>') +
          hs.map(function (h) { return '<td>' + sg(b.chg[h[0]]) + '</td>'; }).join('') + '<td>' + bar + '</td><td>' + f(b.vol20, 1) + '</td><td>' + f(b.vol60, 1) + '</td><td>' + (b.vol_pct == null ? '—' : Math.round(b.vol_pct)) + '</td></tr>'; }).join('');
  }
  function levels() {
    var from = cutFrom(n1), lc = LC();
    var s = D.board.map(function (b) {
      var a = D.series[b.key].filter(function (p) { return p[0] >= from; }); if (!a.length) return null; var b0 = a[0][1];
      return { name: SHORT[b.key], color: lc[b.key], width: b.key === 'usd' ? 2 : 1.4, dash: b.key === 'dxy' || b.key === 'bkt' ? [5, 4] : null, data: a.map(function (p) { return [day(p[0]), p[1] / b0 * 100]; }) }; }).filter(Boolean);
    legend($('lgLv'), s);
    ch.lv.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1); } });
  }
  function heatCol(v) {
    if (v == null) return '';
    var p = Math.round(Math.min(1, Math.abs(v)) * 70);
    return 'background:color-mix(in srgb,' + (v >= 0 ? 'var(--accent)' : 'var(--down)') + ' ' + p + '%,transparent);' + (Math.abs(v) > .55 ? 'color:#fff' : '');
  }
  function corr() {
    var c = D.corr; if (!c) { $('tCor').innerHTML = ''; $('corNote').textContent = '공통 날짜가 40일 이상 쌓이면 계산합니다.'; return; }
    var k = c.keys, M = c.m, sh = { usd: 'USD', jpy: 'JPY', eur: 'EUR', cny: 'CNY', dxy: 'DXY', bkt: 'BKT' };
    $('tCor').innerHTML = '<tr><th></th>' + k.map(function (x) { return '<th title="' + D.names[x] + '">' + sh[x] + '</th>'; }).join('') + '</tr>' +
      k.map(function (a, i) { return '<tr><td class="nm" title="' + D.names[a] + '">' + sh[a] + '</td>' + k.map(function (b, j) {
        if (i === j) return '<td class="d">·</td>'; var v = M[i][j];
        return '<td style="' + heatCol(v) + '" title="' + D.names[a] + ' · ' + D.names[b] + '">' + (v == null ? '—' : v.toFixed(2).replace('0.', '.')) + '</td>'; }).join('') + '</tr>'; }).join('');
    $('corNote').textContent = '최근 1년, 모든 계열이 있는 ' + c.n + '영업일의 하루 로그수익률 상관입니다. 원화 환율끼리 높은 것은 원화 자체가 함께 움직이기 때문입니다.';
  }
  function reg() {
    var r = D.reg; if (!r) { ch.reg.set({ series: [] }); $('regInfo').innerHTML = '<span class="k">유로·엔·위안 이력이 쌓이면 계산합니다</span><span></span>'; return; }
    var s = [{ name: '원/달러 누적', color: COL.ink, width: 2, data: r.cum.map(function (p) { return [day(p[0]), p[1]]; }) },
             { name: '달러 강약으로 설명 (β×바스켓)', color: COL.gy, width: 1.5, dash: [5, 4], data: r.cum.map(function (p) { return [day(p[0]), p[2]]; }) },
             { name: '원화 고유', color: COL.red, width: 1.6, data: r.cum.map(function (p) { return [day(p[0]), p[3]]; }) }];
    legend($('lgReg'), s);
    ch.reg.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0) + '%'; }, tipFmt: function (v) { return (v > 0 ? '+' : '') + v.toFixed(2) + '%'; } });
    var own = Math.abs(r.own_part) > Math.abs(r.dxy_part);
    $('regInfo').innerHTML = '<span class="k">' + r.from + ' → ' + r.to + '</span><span>원/달러 ' + sg(r.total) + '% 중 달러 강약 ' + sg(r.dxy_part) + '% · 원화 고유 ' + sg(r.own_part) + '%</span>' +
      '<span class="k">β · R²</span><span><span class="v">' + f(r.beta, 2) + ' · ' + f(r.r2, 2) + '</span> 하루 변화의 ' + Math.round(r.r2 * 100) + '%를 달러 바스켓이 설명</span>' +
      '<span class="k">읽는 법</span><span>' + (own ? '최근 1년 움직임은 달러 전체보다 원화 쪽 요인이 더 컸습니다.' : '최근 1년 움직임은 주로 달러 전체의 강약을 따랐습니다.') + '</span>';
  }
  function vol() {
    var a = D.vol.usd || [], cut = a.slice(-n2);
    var s = [{ name: '20일', color: COL.ink, width: 1.7, data: cut.map(function (p) { return [day(p[0]), p[1]]; }) },
             { name: '60일', color: COL.acc, width: 1.4, data: cut.filter(function (p) { return p[2] != null; }).map(function (p) { return [day(p[0]), p[2]]; }) }];
    legend($('lgVol'), s);
    ch.vol.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(2) + '%'; } });
    var u = B('usd'), d1 = u.vol20 / Math.sqrt(252);
    $('volInfo').innerHTML = '<span class="k">20일 변동성</span><span><span class="v">' + f(u.vol20, 1) + '%</span> 이력 중 ' + (u.vol_pct == null ? '—' : Math.round(u.vol_pct)) + '백분위</span>' +
      '<span class="k">하루 1σ</span><span><span class="v">±' + f(u.last * d1 / 100, 1) + '원</span> 지금 변동성이면 하루에 이 정도는 흔히 움직입니다</span>';
  }
  function diff() {
    var d = D.diff; if (!d) { ch.df.set({ series: [] }); $('dfInfo').innerHTML = '<span class="k">국고채·미국 국채 이력이 쌓이면 계산합니다</span><span></span>'; return; }
    var from = cutFrom(n3);
    var s = [{ name: '10년', color: COL.ink, width: 1.8, data: d.s['10y'].filter(function (p) { return p[0] >= from; }).map(function (p) { return [day(p[0]), p[1]]; }) },
             { name: '3년', color: COL.acc, width: 1.5, data: d.s['3y'].filter(function (p) { return p[0] >= from; }).map(function (p) { return [day(p[0]), p[1]]; }) }];
    legend($('lgDf'), s);
    ch.df.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(0) + 'bp'; } });
    $('dfInfo').innerHTML = '<span class="k">' + d.date + '</span><span>10년 <span class="v">' + f(d.last10, 0) + 'bp</span> · 3년 <span class="v">' + f(d.last3, 0) + 'bp</span></span>' +
      '<span class="k">변화</span><span>1개월 ' + sg(d.m1, 0) + 'bp · 1년 ' + sg(d.y1, 0) + 'bp</span>' +
      (d.corr_wk != null ? '<span class="k">환율과의 상관</span><span><span class="v">' + f(d.corr_wk, 2) + '</span> 최근 1년 주간 변화 기준(' + d.n_wk + '주). 음수면 금리차가 더 마이너스로 갈 때 원/달러가 오른 편</span>' : '');
  }
  function beta() {
    var r = D.reg; if (!r || !r.roll.length) { ch.beta.set({ series: [] }); return; }
    var s = [{ name: '60영업일 β', color: COL.acc, width: 1.7, data: r.roll.map(function (p) { return [day(p[0]), p[1]]; }) }];
    legend($('lgBeta'), s.concat([{ name: '1년 β ' + f(r.beta, 2), color: COL.gy, dash: true }]));
    ch.beta.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return v.toFixed(2); } });
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function all() { palette(); kpis(); tape(); board(); levels(); corr(); reg(); vol(); diff(); beta(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(b.dataset); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ch.lv = LabChart.make($('cLv'), {}); ch.reg = LabChart.make($('cReg'), {}); ch.vol = LabChart.make($('cVol'), {}); ch.df = LabChart.make($('cDf'), {}); ch.beta = LabChart.make($('cBeta'), {});
      seg('rng1', function (o) { n1 = +o.n; levels(); }); seg('rng2', function (o) { n2 = +o.n; vol(); }); seg('rng3', function (o) { n3 = +o.n; diff(); });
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
