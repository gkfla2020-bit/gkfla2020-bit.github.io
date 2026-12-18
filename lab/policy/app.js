/* 기준금리 경로 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488', grn: '#16a34a' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, left = POLL, mode = 'live';
  var S = { rng: 9999, side: 1, hs: { kr: 'f3m1y', us: 'f6m6m' } };
  function f(v, n) { return v == null || !isFinite(v) ? '—' : (+v).toLocaleString('en-US', { minimumFractionDigits: n == null ? 2 : n, maximumFractionDigits: n == null ? 2 : n }); }
  function sg(v, n) { if (v == null || !isFinite(v)) return '<span class="zero">—</span>'; var c = v > 0 ? 'pos' : v < 0 ? 'neg' : 'zero'; return '<span class="' + c + '">' + (v > 0 ? '+' : '') + (+v).toFixed(n == null ? 2 : n) + '</span>'; }
  function pl(v, n) { return v == null || !isFinite(v) ? '—' : (v > 0 ? '+' : '') + (+v).toFixed(n == null ? 2 : n); }
  function zs(v) { return v == null ? '—' : pl(v, 2); }
  function day(s) { return Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 864e5; }
  function dstr(x) { return new Date(Math.round(x) * 864e5).toISOString().slice(0, 10); }
  function ym(x) { var s = dstr(x); return s.slice(2, 4) + '/' + s.slice(5, 7); }
  function pts(a, mult) { return (a || []).map(function (p) { return [day(p[0]), p[1] * (mult || 1)]; }); }
  function cut(a, n) { return n >= 9999 ? a : a.slice(-n); }
  function legend(el, items) { el.innerHTML = items.map(function (s) { return '<span><i' + (s.dash ? ' class="dash" style="color:' + s.color + '"' : ' style="background:' + s.color + '"') + '></i>' + s.name + '</span>'; }).join(''); }
  function dateTicks(x0, x1) {
    var out = [], a = new Date(x0 * 864e5), span = x1 - x0, step = span > 700 ? 6 : span > 200 ? 3 : span > 80 ? 1 : 0, y = a.getUTCFullYear(), m = a.getUTCMonth() + 1, x;
    if (!step) { for (x = Math.ceil(x0 / 14) * 14; x <= x1; x += 14) out.push(x); return out; }
    for (; ; m++) { if (m > 12) { m = 1; y++; } x = Date.UTC(y, m - 1, 1) / 864e5; if (x > x1) break; if ((m - 1) % step === 0 && x >= x0) out.push(x); }
    return out;
  }
  function cell(key, v, html) { var c = prevVals[key] !== undefined && prevVals[key] !== v; prevVals[key] = v; return '<td class="' + (c ? 'flash' : '') + '">' + html + '</td>'; }

  function rt(v) { return v == null ? '—' : (Math.round(v * 1000) / 1000).toFixed(Math.round(v * 1000) % 10 ? 3 : 2) + '%'; }
  function fw(k, id) { var r = null; D[k].fwd.forEach(function (x) { if (x.id === id) r = x; }); return r; }
  function mv(x) { return x == null ? '—' : (x.moves > 0 ? '+' : '') + x.moves.toFixed(1) + '번'; }
  function dir(bp) { return bp == null ? '' : bp <= -12.5 ? '인하' : bp >= 12.5 ? '인상' : '동결'; }
  function since(d, ref) { return d ? Math.round(day(ref) - day(d)) : null; }
  function kpis() {
    var k = fw('kr', 'f3m1y'), u = fw('us', 'f6m6m'), kk = fw('kr', 'f1y1y'), uu = fw('us', 'f1y1y');
    var rows = [
      ['한국은행 기준금리', f(D.kr.anchor, 2) + '%', D.kr.last_change ? D.kr.last_change.date + ' ' + pl((D.kr.last_change.to - D.kr.last_change.from) * 100, 0) + 'bp 이후' : '', 'ka'],
      ['한국 3개월→1년 내재', k ? sg(k.move_bp, 0) + 'bp' : '—', k ? '25bp ' + mv(k) + ' · ' + dir(k.move_bp) + ' 쪽' : '', 'km'],
      ['한국 1년→2년 내재', kk ? sg(kk.move_bp, 0) + 'bp' : '—', kk ? '선도 ' + f(kk.rate, 2) + '% · 기간 프리미엄 포함' : '', 'kk'],
      ['연준 정책금리', D.us.range ? f(D.us.range[0], 2) + '–' + f(D.us.range[1], 2) + '%' : f(D.us.anchor, 2) + '%', D.us.anchor_name + (D.us.last_change ? ' · ' + D.us.last_change.date + ' 변경' : ''), 'ua'],
      ['미국 6개월→1년 내재', u ? sg(u.move_bp, 0) + 'bp' : '—', u ? '25bp ' + mv(u) + ' · ' + dir(u.move_bp) + ' 쪽' : '', 'um'],
      ['미국 1년→2년 내재', uu ? sg(uu.move_bp, 0) + 'bp' : '—', uu ? '선도 ' + f(uu.rate, 2) + '%' : '', 'uu']];
    $('kpis').innerHTML = rows.map(function (r) {
      var fl2 = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl2 + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function tape() {
    var items = [];
    [['kr', '한국'], ['us', '미국']].forEach(function (p) { var s = D[p[0]];
      items.push('<span class="it"><span class="n">' + p[1] + ' 정책금리</span><span class="v">' + f(s.anchor, 3) + '%</span>' + s.anchor_name + '</span>');
      s.fwd.forEach(function (x) { items.push('<span class="it"><span class="n">' + p[1] + ' ' + x.name + '</span><span class="v">' + pl(x.move_bp, 0) + 'bp</span>선도 ' + f(x.rate, 2) + '%</span>'); }); });
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function path(k, cid, lgid, infoid, xmax) {
    var s = D[k], series = [{ name: s.anchor_name, color: COL.ink, width: 1.6, dash: true, data: [[0, s.anchor], [xmax, s.anchor]] }];
    var cols = [COL.acc, COL.cy, COL.mg];
    s.fwd.forEach(function (x, i) { series.push({ name: x.name + ' 선도', color: cols[i % 3], width: 3, data: [[x.from, x.rate], [x.to, x.rate]] }); });
    var pts = s.pts.map(function (p) { return { x: p[0], y: p[1], color: COL.gy, r: 3 }; });
    legend($(lgid), series.concat([{ name: '시장 금리(만기별)', color: COL.gy }]));
    ch[cid].set({ series: series, points: pts, xMin: 0, xMax: xmax, xTicks: function () { var o = []; for (var t = 0; t <= xmax; t += (xmax > 2 ? 0.5 : 0.25)) o.push(t); return o; },
      xFmt: function (x) { return x < 1 ? Math.round(x * 12) + 'M' : (Math.round(x * 10) / 10) + 'Y'; }, tipX: function (x) { return x < 1 ? Math.round(x * 12) + '개월 뒤' : (Math.round(x * 10) / 10) + '년 뒤'; },
      yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return v.toFixed(3) + '%'; } });
    var lc = s.last_change, ds = lc ? since(lc.date, s.date) : null, first = s.fwd[0];
    $(infoid).innerHTML = '<span class="k">마지막 변경</span><span>' + (lc ? lc.date + ' · ' + rt(lc.from) + ' → ' + rt(lc.to) + ' · ' + ds + '일 전' : '이력 안에 변경 없음') + '</span>' +
      (first ? '<span class="k">가장 가까운 구간</span><span>' + first.name + ' 선도 ' + f(first.rate, 3) + '%, 지금보다 ' + pl(first.move_bp, 0) + 'bp. ' +
        (Math.abs(first.move_bp) < 12.5 ? '시장은 이 구간에 변화를 거의 담지 않았습니다.' : '25bp ' + Math.abs(first.moves).toFixed(1) + '번 ' + dir(first.move_bp) + '에 가까운 가격입니다.') + '</span>' : '') +
      '<span class="k">기준일</span><span>' + s.date + '</span>';
  }
  function table() {
    var rows = [];
    [['kr', '한국'], ['us', '미국']].forEach(function (p) { D[p[0]].fwd.forEach(function (x) { rows.push([p, x]); }); });
    $('tFw').innerHTML = '<tr><th>나라</th><th>구간</th><th>선도금리 %</th><th>정책금리 대비 bp</th><th>25bp 몇 번</th><th>1M</th><th>1년 z</th></tr>' + rows.map(function (r) {
      var p = r[0], x = r[1], on = S.hs[p[0]] === x.id;
      return '<tr data-k="' + p[0] + ':' + x.id + '" style="cursor:pointer"><td class="nm">' + (on ? '▸ ' : '') + p[1] + '</td><td>' + x.name + '</td>' + cell(p[0] + x.id, x.rate, '<span class="last">' + f(x.rate, 3) + '</span>') +
        '<td><b>' + sg(x.move_bp, 0) + '</b></td><td>' + mv(x) + '</td><td>' + sg(x.d1m, 0) + '</td><td>' + zs(x.z) + '</td></tr>'; }).join('');
  }
  function hist() {
    var k = fw('kr', S.hs.kr), u = fw('us', S.hs.us), s = [];
    if (k) s.push({ name: '한국 ' + k.name, color: COL.acc, width: 1.8, data: cut(pts(k.series), S.rng) });
    if (u) s.push({ name: '미국 ' + u.name, color: COL.cy, width: 1.8, data: cut(pts(u.series), S.rng) });
    legend($('lgHs'), s);
    ch.Hs.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return pl(v, 0) + 'bp'; } });
    $('hsInfo').innerHTML = (k ? '<span class="k">한국 ' + k.name + '</span><span>' + pl(k.move_bp, 0) + 'bp, 1개월 ' + pl(k.d1m, 0) + 'bp</span>' : '') +
      (u ? '<span class="k">미국 ' + u.name + '</span><span>' + pl(u.move_bp, 0) + 'bp, 1개월 ' + pl(u.d1m, 0) + 'bp</span>' : '') +
      (k && u ? '<span class="k">두 나라 차이</span><span>' + (k.move_bp > u.move_bp ? '미국이 한국보다 ' + f(k.move_bp - u.move_bp, 0) + 'bp 더 인하 쪽으로 가격이 잡혀 있습니다.' : '한국이 미국보다 ' + f(u.move_bp - k.move_bp, 0) + 'bp 더 인하 쪽으로 가격이 잡혀 있습니다.') + '</span>' : '');
  }
  function changes() {
    var L = [];
    [['kr', '한국'], ['us', '미국']].forEach(function (p) { (D[p[0]].changes || []).forEach(function (c) { L.push([p[1], c]); }); });
    L.sort(function (a, b) { return a[1].date < b[1].date ? 1 : -1; });
    $('tCh').innerHTML = '<tr><th>날짜</th><th>나라</th><th>변경</th><th>새 금리</th></tr>' + (L.length ? L.slice(0, 10).map(function (r) {
      return '<tr><td class="nm">' + r[1].date + '</td><td>' + r[0] + '</td><td>' + sg((r[1].to - r[1].from) * 100, 0) + 'bp</td><td>' + f(r[1].to, 3) + '%</td></tr>'; }).join('') : '<tr><td class="nm" colspan="4">이력 안에 변경 없음</td></tr>');
    $('chInfo').innerHTML = '<span class="k">읽는 법</span><span>미국은 목표 범위 중간값 기준입니다. 이력이 짧으면 오래된 결정은 빠집니다.</span>';
  }
  function spreads() {
    var k = S.side === 1 ? 'kr' : 'us', L = D[k].spreads, cols = [COL.acc, COL.cy, COL.mg];
    $('tSp').innerHTML = '<tr><th>스프레드</th><th>bp</th><th>1M</th><th>1년 z</th><th>1년 백분위</th></tr>' + L.map(function (x) {
      return '<tr><td class="nm">' + x.name + '</td><td><b>' + sg(x.last, 0) + '</b></td><td>' + sg(x.d1m, 0) + '</td><td>' + zs(x.z) + '</td><td>' + f(x.pct, 0) + '</td></tr>'; }).join('');
    var s = L.map(function (x, i) { return { name: x.name, color: cols[i % 3], width: 1.5, data: pts(x.series) }; });
    legend($('lgSp'), s);
    ch.Sp.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return pl(v, 0) + 'bp'; } });
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.kr.first + '부터'; }
  function all() { palette(); kpis(); tape(); path('kr', 'Kr', 'lgKr', 'krInfo', 3); path('us', 'Us', 'lgUs', 'usInfo', 2); table(); hist(); changes(); spreads(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ['Kr', 'Us', 'Hs', 'Sp'].forEach(function (k) { ch[k] = LabChart.make($('c' + k), {}); });
      seg('rng1', function (n) { S.rng = n; hist(); }); seg('rng2', function (n) { S.side = n; spreads(); });
      $('tFw').addEventListener('click', function (e) { var r = e.target.closest('tr[data-k]'); if (!r) return; var a = r.getAttribute('data-k').split(':'); S.hs[a[0]] = a[1]; table(); hist(); });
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
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName || '') || e.metaKey || e.ctrlKey || e.altKey) return;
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
