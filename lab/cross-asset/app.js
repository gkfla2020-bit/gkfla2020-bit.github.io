/* 크로스에셋 리스크 모니터 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var POLL = 300, D = null, prev = {}, ch = {}, grp = 'eq', ccy = 'local', cw = '60d', left = POLL, mode = 'live';
  var C = {};
  function palette() {
    var c = LabChart.css;
    C = { acc: c('--accent', '#2563eb'), ink: c('--text', '#0a2540'), faint: c('--text-faint', '#94a3b8'), up: c('--up', '#16a34a'), down: c('--down', '#dc2626') };
    C.ser = { kospi: C.acc, kosdaq: '#06b6d4', spx: C.ink, ndx: '#8b5cf6', nky: '#ec4899', sx5e: '#f59e0b', hsi: '#14b8a6', gold: '#ca8a04', wti: '#78716c', btc: '#f97316', usdkrw: '#64748b' };
  }
  var SHORT = { kospi: 'KOSPI', kosdaq: 'KOSDAQ', spx: 'SPX', ndx: 'CCMP', nky: 'NKY', sx5e: 'SX5E', hsi: 'HSI', usdkrw: 'USDKRW', gold: 'GOLD', wti: 'WTI', btc: 'BTC', ust10: 'UST10Y', ktb10: 'KTB10Y', vix: 'VIX' };
  var GROUPS = { eq: ['kospi', 'kosdaq', 'spx', 'ndx', 'nky', 'sx5e', 'hsi'], mix: ['kospi', 'spx', 'gold', 'wti', 'btc', 'usdkrw'] };

  function dp(b) { return b.kind === 'rate' ? 3 : b.k === 'btc' ? 0 : b.k === 'wti' || b.k === 'vix' ? 2 : 2; }
  function num(v, n) { return v == null || !isFinite(v) ? '—' : (+v).toLocaleString('en-US', { minimumFractionDigits: n, maximumFractionDigits: n }); }
  function sg(v, n) { if (v == null || !isFinite(v)) return '<span class="zero">—</span>'; var c = v > 0 ? 'pos' : v < 0 ? 'neg' : 'zero'; return '<span class="' + c + '">' + (v > 0 ? '+' : '') + (+v).toFixed(n == null ? 2 : n) + '</span>'; }
  function chg(b, v) { return sg(v, b.kind === 'rate' ? 1 : 2); }
  function day(s) { return Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 864e5; }
  function dstr(x) { return new Date(Math.round(x) * 864e5).toISOString().slice(0, 10); }
  function ym(x) { var s = dstr(x); return s.slice(2, 4) + '/' + s.slice(5, 7); }
  function dateTicks(x0, x1) { var out = [], a = new Date(x0 * 864e5), y = a.getUTCFullYear(), m = a.getUTCMonth() + 1, x, step = x1 - x0 > 200 ? 2 : 1; for (; ; m++) { if (m > 12) { m = 1; y++; } x = Date.UTC(y, m - 1, 1) / 864e5; if (x > x1) break; if ((m - 1) % step === 0 && x >= x0) out.push(x); } return out; }
  function legend(el, items) { el.innerHTML = items.map(function (s) { return '<span><i style="background:' + s.color + '"></i>' + s.name + '</span>'; }).join(''); }
  function by(k) { for (var i = 0; i < D.board.length; i++) if (D.board[i].k === k) return D.board[i]; return null; }
  function flash(key, v) { var f = prev[key] !== undefined && prev[key] !== v; prev[key] = v; return f ? ' class="flash"' : ''; }
  function old(b) { return b.date !== D.date ? '<span class="old">' + b.date.slice(5) + '</span>' : ''; }

  function kpis() {
    var t = D.temp, items = [['위험 온도', t == null ? '—' : Math.round(t), t == null ? '' : t >= 70 ? '평소보다 높음' : t <= 30 ? '평소보다 낮음' : '보통', 'temp']];
    [['kospi', '코스피'], ['spx', 'S&P 500'], ['usdkrw', '원/달러'], ['vix', 'VIX'], ['ust10', '미 국채 10년 %']].forEach(function (p) {
      var b = by(p[0]); if (!b) return; items.push([p[1], num(b.last, dp(b)), '전일 ' + chg(b, b.d1) + (b.kind === 'rate' ? 'bp' : '%'), p[0]]);
    });
    $('kpis').innerHTML = items.map(function (r) {
      var fl = prev['k' + r[3]] !== undefined && prev['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prev['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>';
    }).join('');
  }
  function tape() {
    var h = D.board.map(function (b) { return '<span class="it"><span class="n">' + SHORT[b.k] + '</span><span class="v">' + num(b.last, dp(b)) + '</span>' + chg(b, b.d1) + '</span>'; }).join('');
    $('tape').innerHTML = h + h;
  }
  function board() {
    var cols = [['d1', '1D'], ['w1', '1W'], ['m1', '1M'], ['ytd', 'YTD'], ['y1', '1Y']], cls = null, rows = [];
    D.board.forEach(function (b) {
      if (b.cls !== cls) { cls = b.cls; rows.push('<tr class="grp"><td colspan="7">' + cls + '</td></tr>'); }
      rows.push('<tr><td class="nm">' + b.name + old(b) + '</td><td' + flash('b' + b.k, b.last) + '><span class="last">' + num(b.last, dp(b)) + '</span></td>' +
        cols.map(function (c) { return '<td>' + chg(b, b[c[0]]) + '</td>'; }).join('') + '</tr>');
    });
    $('tBoard').innerHTML = '<tr><th>자산</th><th>종가</th>' + cols.map(function (c) { return '<th>' + c[1] + '</th>'; }).join('') + '</tr>' + rows.join('');
  }
  function perf() {
    var ks = GROUPS[grp].filter(function (k) { return D.perf[k]; }), s = ks.map(function (k) {
      var p = D.perf[k], a = (ccy === 'krw' && p.krw) ? p.krw : p.local;
      return { name: D.meta[k].name + (ccy === 'krw' && p.krw ? ' (원화)' : ''), data: a.map(function (q) { return [day(q[0]), q[1]]; }), color: C.ser[k] || C.faint, width: k === 'kospi' ? 2.2 : 1.4 };
    });
    legend($('lgPerf'), s);
    ch.perf.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1); } });
  }
  function heatCol(v) {
    if (v == null) return '';
    var p = Math.round(Math.min(1, Math.abs(v)) * 70);
    return 'background:color-mix(in srgb,' + (v >= 0 ? 'var(--accent)' : 'var(--down)') + ' ' + p + '%,transparent);' + (Math.abs(v) > .55 ? 'color:#fff' : '');
  }
  function corr() {
    var k = D.corr.keys, M = D.corr[cw];
    $('tCorr').innerHTML = '<tr><th></th>' + k.map(function (x) { return '<th title="' + D.meta[x].name + '">' + SHORT[x].replace('10Y', '') + '</th>'; }).join('') + '</tr>' +
      k.map(function (a, i) {
        return '<tr><td class="nm" title="' + D.meta[a].name + '">' + SHORT[a] + '</td>' + k.map(function (b, j) {
          if (i === j) return '<td class="d">·</td>';
          var v = M[i][j]; return '<td style="' + heatCol(v) + '" title="' + D.meta[a].name + ' · ' + D.meta[b].name + '">' + (v == null ? '—' : v.toFixed(2).replace('0.', '.')) + '</td>';
        }).join('') + '</tr>';
      }).join('');
  }
  function vol() {
    var t = D.temp; $('tempV').textContent = t == null ? '—' : Math.round(t); $('tempI').style.left = (t == null ? 50 : t) + '%';
    var rows = D.board.filter(function (b) { return b.vol != null && b.kind !== 'level'; }).map(function (b) {
      var z = b.z1, zw = z == null ? 0 : Math.min(1, Math.abs(z) / 3) * 50, zc = z == null ? '' : Math.abs(z) >= 2 ? C.down : C.acc;
      var zb = '<span class="zb" aria-label="z ' + (z == null ? '없음' : z.toFixed(2)) + '"><i style="' + (z < 0 ? 'right:50%' : 'left:50%') + ';width:' + zw + '%;background:' + zc + '"></i></span>';
      var pc = b.vol_pct, pb = '<span class="rng" aria-label="백분위 ' + (pc == null ? '없음' : Math.round(pc)) + '"><i style="left:' + (pc == null ? 0 : pc) + '%;background:' + (pc >= 80 ? C.down : pc <= 20 ? C.up : C.acc) + '"></i></span>';
      return '<tr><td class="nm">' + b.name + '</td><td>' + num(b.vol, 1) + (b.kind === 'rate' ? 'bp' : '%') + '</td><td>' + pb + (pc == null ? '—' : Math.round(pc)) + '</td><td>' + zb + (z == null ? '—' : z.toFixed(1)) + '</td><td>' + (b.dd == null ? '<span class="zero">—</span>' : sg(b.dd, 1)) + '</td></tr>';
    });
    $('tVol').innerHTML = '<tr><th>자산</th><th>변동성</th><th>3년 백분위</th><th>오늘 z</th><th>1년 고점 대비 %</th></tr>' + rows.join('');
  }
  function rc() {
    var cols = [C.acc, C.ink, '#f59e0b'], s = D.rcorr.map(function (r, i) { return { name: r.name, data: r.data.map(function (q) { return [day(q[0]), q[1]]; }), color: cols[i % 3], width: 1.6 }; });
    legend($('lgRc'), s);
    ch.rc.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return v.toFixed(2); } });
  }
  function rv() {
    var s = Object.keys(D.rvol).map(function (k) { return { name: D.meta[k].name, data: D.rvol[k].map(function (q) { return [day(q[0]), q[1]]; }), color: C.ser[k] || C.faint, width: 1.6 }; });
    legend($('lgRv'), s);
    ch.rv.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + '%'; } });
  }
  function port() {
    var p = D.port, el = $('port');
    if (!p) { el.innerHTML = '<p class="note">코스피, S&P 500, 국고채, 금 가운데 세 자산 이상의 1년 이력이 모이면 표시합니다.</p>'; return; }
    var eqp = Math.round(100 / p.names.length);
    var col = [C.acc, C.ink, '#14b8a6', '#ca8a04'];
    function bar(ws, lab) { return '<div class="wbar" role="img" aria-label="' + lab + ': ' + p.names.map(function (n, i) { return n + ' ' + (ws[i] * 100).toFixed(0) + '%'; }).join(', ') + '">' + ws.map(function (w, i) { var v = Math.max(0, w); return '<span style="width:' + (v * 100) + '%;background:' + col[i] + '">' + (v > .07 ? (w * 100).toFixed(0) + '%' : '') + '</span>'; }).join('') + '</div>'; }
    var lg = '<div class="lg">' + p.names.map(function (n, i) { return '<span><i style="background:' + col[i] + '"></i>' + n + '</span>'; }).join('') + '</div>';
    el.innerHTML = lg + '<div class="pcols"><div><div class="ch"><h3>위험 균형 비중</h3></div>' + bar(p.w, '위험 균형 비중') +
      '<div class="ch" style="margin-top:10px"><h3>같은 비중(' + eqp + '%씩)일 때 위험 기여</h3></div>' + bar(p.rc_eq, '같은 비중일 때 위험 기여') + '</div>' +
      '<div><table><tr><th>지표</th><th>위험 균형</th><th>같은 비중</th></tr>' +
      '<tr><td class="nm">연 변동성</td><td class="last">' + num(p.vol, 1) + '%</td><td>' + num(p.vol_eq, 1) + '%</td></tr>' +
      '<tr><td class="nm">하루 VaR 95%</td><td>' + num(p.var95, 2) + '%</td><td>—</td></tr>' +
      '<tr><td class="nm">하루 CVaR 95%</td><td>' + num(p.cvar95, 2) + '%</td><td>—</td></tr>' +
      '<tr><td class="nm">지난 1년 수익률</td><td>' + sg(p.ret1y, 1) + '%</td><td>—</td></tr></table>' +
      '<p class="note">VaR는 지난 ' + p.n + '거래일 실제 수익률을 지금 비중에 대입한 과거 시뮬레이션 값입니다. 1억 원이면 하루 손실이 95% 확률로 약 ' + num(p.var95 * 1e6 / 1e4, 0) + '만 원 안쪽이라는 뜻입니다.</p></div></div>';
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.first + '부터'; }
  function all() { palette(); kpis(); tape(); board(); perf(); corr(); vol(); rc(); rv(); port(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(b.dataset); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ch.perf = LabChart.make($('cPerf'), {}); ch.rc = LabChart.make($('cRc'), {}); ch.rv = LabChart.make($('cRv'), {});
      seg('grp', function (o) { grp = o.g; perf(); }); seg('ccy', function (o) { ccy = o.c; perf(); }); seg('cw', function (o) { cw = o.w; corr(); });
    }
    if (changed) all();
    var lag = (Date.now() + 9 * 36e5) / 864e5 - day(D.date);
    if (d.generated_kst !== 'fixture' && lag > 5) setLive('err', '갱신 지연 · 기준일 뒤 ' + Math.floor(lag) + '일째 새 값 없음');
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
    if (e.target && /INPUT|TEXTAREA/.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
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
