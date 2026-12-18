/* 금리 상대가치 모니터(국고채·미 국채 공용) — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, N = { rs: 'ktb3', fl: null, spk: null, sp: 9999 }, left = POLL, mode = 'live';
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
  function zs(z) { if (z == null) return '<span class="zero">—</span>'; var c = z >= 1.5 ? 'pos' : z <= -1.5 ? 'neg' : 'zero'; return '<span class="' + c + '">' + (z > 0 ? '+' : '') + z.toFixed(2) + '</span>'; }
  function rc(v) { return v == null ? '—' : v > 0 ? '쌈' : '비쌈'; }
  function bk(k) { for (var i = 0; i < D.board.length; i++) if (D.board[i].key === k) return D.board[i]; return null; }
  function fundName() { return D.fund_name || (D.fund_key === 'cd91' ? 'CD 91일' : '콜 1일'); }
  function PX() { return D && D.prefix != null ? D.prefix : '국고 '; }
  function KP() { return D && D.board.length ? D.board[0].key.replace(/[0-9]+$/, '') : 'ktb'; }

  function tape() {
    var items = D.board.map(function (b) { return '<span class="it"><span class="n">' + PX() + b.name + '</span><span class="v">' + f(b.y, 3) + '</span>손익분기 ' + f(b.be_bp, 1) + 'bp</span>'; });
    D.flies.forEach(function (x) { items.push('<span class="it"><span class="n">' + x.name + ' 플라이</span><span class="v">' + f(x.last, 1) + 'bp</span>z ' + zs(x.z) + '</span>'); });
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function kpis() {
    var s = D.summary, rows = [], best = null, ch3 = null, ri = null;
    D.board.forEach(function (b) { if (b.ratio != null && (!best || b.ratio > best.ratio)) best = b; if (b.resid_z != null) { if (!ch3 || b.resid_z > ch3.resid_z) ch3 = b; if (!ri || b.resid_z < ri.resid_z) ri = b; } });
    rows.push(['조달금리', f(D.fund, 3) + '%', fundName() + ' 기준', 'fd']);
    if (best) rows.push(['위험 대비 캐리 1위', PX() + best.name, '손익분기 ' + f(best.be_bp, 1) + 'bp · 비율 ' + f(best.ratio, 2), 'bs']);
    if (ch3) rows.push(['곡선보다 가장 쌈', PX() + ch3.name, '잔차 ' + sg(ch3.resid, 1) + 'bp · z ' + zs(ch3.resid_z), 'ch']);
    if (ri) rows.push(['곡선보다 가장 비쌈', PX() + ri.name, '잔차 ' + sg(ri.resid, 1) + 'bp · z ' + zs(ri.resid_z), 'ri']);
    var fl = null; D.flies.forEach(function (x) { if (x.z != null && (!fl || Math.abs(x.z) > Math.abs(fl.z))) fl = x; });
    if (fl) rows.push(['가장 치우친 플라이', fl.name, f(fl.last, 1) + 'bp · z ' + zs(fl.z), 'fl']);
    rows.push(['곡선 맞춤 오차', f(D.fit.rmse_bp, 1) + 'bp', '평균제곱근 · 만기 ' + D.fit.pts.length + '개', 'rm']);
    $('kpis').innerHTML = rows.slice(0, 6).map(function (r) {
      var fl2 = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl2 + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function board() {
    $('tCb').innerHTML = '<tr><th>만기</th><th>금리 %</th><th>1M bp</th><th>듀레이션</th><th>캐리</th><th>롤다운</th><th>손익분기</th><th>3M 변동성</th><th>위험 대비</th><th>곡선 잔차</th><th>잔차 z</th></tr>' +
      D.board.map(function (b) {
        return '<tr><td class="nm">' + PX() + b.name + '</td>' + cell('y' + b.key, b.y, '<span class="last">' + f(b.y, 3) + '</span>') + '<td>' + sg(b.d1m, 1) + '</td><td>' + f(b.dur, 2) + '</td>' +
          '<td>' + sg(b.carry_bp, 1) + '</td><td>' + sg(b.roll_bp, 1) + '</td>' + cell('be' + b.key, b.be_bp, '<b>' + sg(b.be_bp, 1) + '</b>') + '<td>' + f(b.vol3m_bp, 1) + '</td><td>' + f(b.ratio, 2) + '</td>' +
          '<td>' + sg(b.resid, 1) + ' <small>' + rc(b.resid) + '</small></td><td>' + zs(b.resid_z) + '</td></tr>'; }).join('');
  }
  function carry() {
    var B = D.board, lab = B.map(function (b) { return b.name; });
    var s = [{ name: '캐리', color: COL.acc, bar: true, data: B.map(function (b, i) { return [i - 0.17, b.carry_bp]; }) },
             { name: '롤다운', color: COL.cy, bar: true, data: B.map(function (b, i) { return [i + 0.17, b.roll_bp]; }) },
             { name: '손익분기(합)', color: COL.ink, width: 1.6, data: B.map(function (b, i) { return [i, b.be_bp]; }) }];
    legend($('lgCr'), s);
    ch.Cr.set({ series: s, yZero: true, xMin: -0.6, xMax: B.length - 0.4, xTicks: function () { return B.map(function (b, i) { return i; }); }, xFmt: function (x) { return lab[Math.round(x)] || ''; },
      tipX: function (x) { return PX() + (lab[Math.round(x)] || ''); }, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + 'bp'; } });
    var best = B.slice().sort(function (a, b) { return (b.ratio || -9) - (a.ratio || -9); })[0];
    $('crInfo').innerHTML = '<span class="k">조달금리</span><span>' + fundName() + ' ' + f(D.fund, 3) + '% · 보유 3개월</span>' +
      (best ? '<span class="k">위험 대비 1위</span><span>' + PX() + best.name + ' · 손익분기 ' + f(best.be_bp, 1) + 'bp는 3개월 변동성 ' + f(best.vol3m_bp, 0) + 'bp의 ' + f(best.ratio * 100, 0) + '%</span>' : '') +
      '<span class="k">읽는 법</span><span>막대 합이 클수록 곡선이 그대로일 때 더 법니다. 긴 만기는 듀레이션이 커서 같은 수익도 bp로 나누면 작아집니다.</span>';
  }
  function fitted() {
    var F = D.fit, s = [{ name: '곡선 맞춤', color: COL.acc, width: 1.8, data: F.grid.map(function (t, i) { return [t, F.y[i]]; }) }];
    var p = F.pts.map(function (q) { var b = null; D.board.forEach(function (x) { if (x.tenor === q[0]) b = x; });
      return { x: q[0], y: q[1], r: 4.5, color: b && b.resid != null ? (b.resid > 0 ? COL.tl : COL.red) : COL.ink, label: b && b.resid_z != null && b.resid != null && Math.abs(b.resid_z) >= 1 ? b.name + ' ' + (b.resid > 0 ? '+' : '') + b.resid.toFixed(1) : '' }; });
    legend($('lgFt'), s.concat([{ name: '곡선보다 쌈(실제 금리가 높음)', color: COL.tl }, { name: '비쌈', color: COL.red }]));
    ch.Ft.set({ series: s, points: p, xFmt: function (v) { return v.toFixed(0) + 'Y'; }, tipX: function (v) { return v.toFixed(2) + '년'; }, yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return v.toFixed(3) + '%'; } });
    $('ftInfo').innerHTML = '<span class="k">맞춤</span><span>Nelson-Siegel · 수준 ' + f(F.b[0], 2) + ' · 기울기 ' + f(F.b[1], 2) + ' · 곡률 ' + f(F.b[2], 2) + ' · λ ' + f(F.lam, 2) + '</span>' +
      '<span class="k">오차</span><span>평균제곱근 ' + f(F.rmse_bp, 2) + 'bp. 점에 붙은 숫자는 잔차 z가 1을 넘는 만기입니다.</span>';
  }
  function resid() {
    var a = D.resid[N.rs] || [], b = bk(N.rs), s = [{ name: PX() + (b ? b.name : '') + ' 잔차', color: COL.mg, width: 1.6, data: pts(a) }];
    var vals = a.slice(-250).map(function (p) { return p[1]; }), m = 0, sd = 0;
    if (vals.length) { m = vals.reduce(function (x, y) { return x + y; }, 0) / vals.length; sd = Math.sqrt(vals.reduce(function (x, y) { return x + (y - m) * (y - m); }, 0) / vals.length); }
    var x0 = a.length ? day(a[0][0]) : 0, x1 = a.length ? day(a[a.length - 1][0]) : 1;
    s.push({ name: '1년 평균 ±1σ', color: COL.gy, width: 1, dash: [4, 4], data: [[x0, m + sd], [x1, m + sd]] }, { name: '', color: COL.gy, width: 1, dash: [4, 4], data: [[x0, m - sd], [x1, m - sd]] });
    legend($('lgRs'), s.slice(0, 2));
    ch.Rs.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return v.toFixed(2) + 'bp'; } });
    $('rsInfo').innerHTML = b ? '<span class="k">' + PX() + b.name + '</span><span><span class="v">' + sg(b.resid, 1) + 'bp</span> z ' + zs(b.resid_z) + ' · ' +
      (b.resid_z == null ? '이력이 더 쌓이면 판단합니다.' : b.resid_z >= 1.5 ? '평소보다 곡선 대비 싼 편입니다.' : b.resid_z <= -1.5 ? '평소보다 곡선 대비 비싼 편입니다.' : '평소 범위 안입니다.') + '</span>' : '<span class="k">이 만기 이력이 없습니다</span><span></span>';
  }
  function flies() {
    if (!N.fl && D.flies.length) N.fl = D.flies[0].id;
    $('tFl').innerHTML = '<tr><th>플라이</th><th>bp</th><th>1M</th><th>z</th><th>1년 범위</th></tr>' + D.flies.map(function (x) {
      var pos = x.hi > x.lo ? (x.last - x.lo) / (x.hi - x.lo) * 100 : 50;
      return '<tr data-k="' + x.id + '" style="cursor:pointer"' + (x.id === N.fl ? ' class="sel"' : '') + '><td class="nm">' + (x.id === N.fl ? '▸ ' : '') + x.name + '</td>' + cell('f' + x.id, x.last, '<span class="last">' + f(x.last, 1) + '</span>') +
        '<td>' + sg(x.d1m, 1) + '</td><td>' + zs(x.z) + '</td><td><span class="rng" role="img" aria-label="1년 범위 안 ' + Math.round(pos) + '%"><i style="left:' + Math.round(pos) + '%;background:' + COL.acc + '"></i></span></td></tr>'; }).join('');
    var x = null; D.flies.forEach(function (q) { if (q.id === N.fl) x = q; });
    var s = x ? [{ name: x.name + ' 플라이', color: COL.acc, width: 1.6, data: pts(x.series) }] : [];
    legend($('lgFl'), s);
    ch.Fl.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + 'bp'; } });
  }
  function spreads() {
    if (!N.spk && D.spreads.length) N.spk = D.spreads[1] ? D.spreads[1].id : D.spreads[0].id;
    $('tSp').innerHTML = '<tr><th>스프레드</th><th>bp</th><th>1M</th><th>1년 z</th><th>1년 백분위</th><th>스티프너 캐리 3M</th></tr>' + D.spreads.map(function (x) {
      return '<tr data-k="' + x.id + '" style="cursor:pointer"><td class="nm">' + (x.id === N.spk ? '▸ ' : '') + x.name + '</td>' + cell('s' + x.id, x.last, '<span class="last">' + f(x.last, 1) + '</span>') +
        '<td>' + sg(x.d1m, 1) + '</td><td>' + zs(x.z) + '</td><td>' + (x.pct == null ? '—' : Math.round(x.pct)) + '</td><td>' + sg(x.steep_carry, 2) + 'bp</td></tr>'; }).join('');
    var x = null; D.spreads.forEach(function (q) { if (q.id === N.spk) x = q; });
    var s = x ? [{ name: x.name, color: COL.tl, width: 1.6, data: pts(cut(x.series, N.sp)) }] : [];
    legend($('lgSp'), s);
    ch.Sp.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + 'bp'; } });
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function all() { palette(); kpis(); tape(); board(); carry(); fitted(); resid(); flies(); spreads(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ['Cr', 'Ft', 'Rs', 'Fl', 'Sp'].forEach(function (k) { ch[k] = LabChart.make($('c' + k), {}); });
      var on = [].filter.call($('rng1').children || [], function (x) { return x.classList && x.classList.contains('on'); })[0]; N.rs = KP() + (on && on.dataset ? on.dataset.n : (KP() === 'y' ? '10' : '3'));
      seg('rng1', function (n) { N.rs = KP() + n; resid(); }); seg('rng3', function (n) { N.sp = n; spreads(); });
      $('tFl').addEventListener('click', function (e) { var r = e.target.closest('tr[data-k]'); if (r) { N.fl = r.getAttribute('data-k'); flies(); } });
      $('tSp').addEventListener('click', function (e) { var r = e.target.closest('tr[data-k]'); if (r) { N.spk = r.getAttribute('data-k'); spreads(); } });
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
    var n = +e.key; if (n >= 1 && n <= 6) { var p = $('p' + n); if (!p) return; p.scrollIntoView({ behavior: 'smooth', block: 'center' });
      [].forEach.call(document.querySelectorAll('.card'), function (x) { x.classList.toggle('focus', x === p); }); }
  });
  document.addEventListener('visibilitychange', function () { if (!document.hidden && mode === 'live' && !window.MON_INLINE && left < POLL - 30) poll(); });
  $('theme').addEventListener('click', function () { var r = document.documentElement, nx = r.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'; r.setAttribute('data-theme', nx); try { localStorage.setItem('theme', nx); } catch (e) {} });
  new MutationObserver(function () { if (D) all(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  window.MON_RENDER = render;
  setInterval(tick, 1000);
  if (!window.MON_INLINE) poll();
})();
