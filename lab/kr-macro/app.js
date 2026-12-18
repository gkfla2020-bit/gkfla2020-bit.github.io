/* 한국 거시 지표 모니터 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var POLL = 300, D = null, prev = {}, ch = {}, left = POLL, mode = 'live', C = {};
  function palette() { var c = LabChart.css; C = { acc: c('--accent', '#2563eb'), ink: c('--text', '#0a2540'), faint: c('--text-faint', '#94a3b8'), muted: c('--text-muted', '#64748b'), warm: '#f59e0b' }; }
  function num(v, n) { return v == null || !isFinite(v) ? '—' : (+v).toLocaleString('en-US', { minimumFractionDigits: n, maximumFractionDigits: n }); }
  function sg(v, n) { if (v == null || !isFinite(v)) return '<span class="zero">—</span>'; var c = v > 0 ? 'pos' : v < 0 ? 'neg' : 'zero'; return '<span class="' + c + '">' + (v > 0 ? '+' : '') + num(v, n) + '</span>'; }
  function day(s) { return Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, s.length > 7 ? +s.slice(8, 10) : 1) / 864e5; }
  function dstr(x) { return new Date(Math.round(x) * 864e5).toISOString().slice(0, 10); }
  function ymS(x) { return dstr(x).slice(0, 7); }
  function yTicks(x0, x1) { var out = [], y = new Date(x0 * 864e5).getUTCFullYear(), x; for (; ; y++) { x = Date.UTC(y, 0, 1) / 864e5; if (x > x1) break; if (x >= x0) out.push(x); } return out; }
  function yr(x) { return dstr(x).slice(0, 4); }
  function legend(el, items) { el.innerHTML = items.map(function (s) { return '<span><i' + (s.dash ? ' class="dash" style="color:' + s.color + '"' : ' style="background:' + s.color + '"') + '></i>' + s.name + '</span>'; }).join(''); }
  // 값 크기에 맞춰 소수 자리를 정한다(지표마다 단위가 다름)
  function dp(v) { var a = Math.abs(v); return a >= 10000 ? 0 : a >= 100 ? 1 : 2; }
  function val(v) { return num(v, dp(v)); }
  function chg(it) { if (it.chg == null) return '<span class="zero">—</span>'; return /%$/.test(it.unit) || it.unit === '' ? sg(it.chg, 2) : sg(it.chg_pct, 2) + '<span class="u">%</span>'; }
  function cyc(c) { return c.length === 10 ? c.slice(5) : c; }
  function spark(pts) {
    if (!pts || pts.length < 2) return '';
    var ys = pts.map(function (p) { return p[1]; }), lo = Math.min.apply(null, ys), hi = Math.max.apply(null, ys), w = 46, h = 14, sp = hi - lo || 1;
    var d = ys.map(function (y, i) { return (i ? 'L' : 'M') + (i / (ys.length - 1) * w).toFixed(1) + ' ' + (h - 1 - (y - lo) / sp * (h - 2)).toFixed(1); }).join('');
    return '<svg class="spk" width="' + w + '" height="' + h + '" aria-hidden="true"><path d="' + d + '" fill="none" stroke="' + C.acc + '" stroke-width="1.3"/></svg>';
  }
  function all_items() { var a = []; Object.keys(D.groups).forEach(function (g) { a = a.concat(D.groups[g]); }); return a; }
  function core(k) { return D.core[k] || null; }
  function real() {
    var b = core('base'), c = core('cpi'); if (!b || !c) return [];
    var bm = {}; b.pts.forEach(function (p) { bm[p[0]] = p[1]; });
    return c.pts.filter(function (p) { return bm[p[0]] != null; }).map(function (p) { return [p[0], +(bm[p[0]] - p[1]).toFixed(2)]; });
  }

  function kpis() {
    var b = core('base'), c = core('cpi'), ca = core('ca'), r = real(), rl = r.length ? r[r.length - 1] : null;
    var items = [[b ? num(b.last[1], 2) + '%' : '—', '기준금리', b ? b.last[0] : '', 'b'],
      [c ? num(c.last[1], 1) + '%' : '—', '소비자물가 상승률', c ? c.last[0] + ' · 전년동월비' : '', 'c'],
      [rl ? (rl[1] > 0 ? '+' : '') + num(rl[1], 2) + '%p' : '—', '실질 기준금리', rl ? rl[0] + ' · 금리 − 물가' : '', 'r'],
      [ca ? num(ca.last[1] / 100, 1) : '—', '경상수지 · 억 달러', ca ? ca.last[0] : '', 'a'],
      [D.recent.length, '최근 2주 새 발표', '월·분기·연 지표', 'n'],
      [D.n, '추적 지표', D.tracking_since ? D.tracking_since + '부터 쌓는 중' : '', 't']];
    $('kpis').innerHTML = items.map(function (x) { var fl = prev['k' + x[3]] !== undefined && prev['k' + x[3]] !== x[0] ? ' style="animation:fl 1.6s ease-out"' : ''; prev['k' + x[3]] = x[0];
      return '<div class="kpi"><b' + fl + '>' + x[0] + '</b><span>' + x[1] + '</span><small>' + x[2] + '</small></div>'; }).join('');
  }
  function tape() {
    var it = all_items().filter(function (x) { return x.daily; });
    if (!it.length) it = all_items().slice(0, 12);
    var h = it.map(function (x) { return '<span class="it"><span class="n">' + x.name + '</span><span class="v">' + val(x.value) + '</span>' + chg(x) + '</span>'; }).join('');
    $('tape').innerHTML = h + h;
  }
  function pcChart() {
    var b = core('base'), c = core('cpi'), s = [];
    if (c) s.push({ name: '소비자물가 상승률', data: c.pts.map(function (p) { return [day(p[0]), p[1]]; }), color: C.acc, width: 2.2 });
    if (b) s.push({ name: '기준금리', data: b.pts.map(function (p) { return [day(p[0]), p[1]]; }), color: C.ink, width: 1.8 });
    if (s.length) { var xs = s[0].data; s.push({ name: '물가안정목표 2%', data: [[xs[0][0], 2], [xs[xs.length - 1][0], 2]], color: C.muted, width: 1.2, dash: [5, 4], noTip: true }); }
    legend($('lgPc'), s);
    ch.pc.set({ series: s, xTicks: yTicks, xFmt: yr, tipX: ymS, yFmt: function (v) { return v.toFixed(1) + '%'; }, tipFmt: function (v) { return v.toFixed(2) + '%'; } });
  }
  function realChart() {
    var r = real();
    ch.real.set({ series: [{ name: '실질 기준금리', data: r.map(function (p) { return [day(p[0]), p[1]]; }), color: C.acc, width: 2, fill: true, fillAlpha: .1 }], yZero: true,
      xTicks: yTicks, xFmt: yr, tipX: ymS, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return (v > 0 ? '+' : '') + v.toFixed(2) + '%p'; } });
  }
  function caChart() {
    var c = core('ca'); if (!c) { ch.ca.set({ series: [] }); legend($('lgCa'), []); return; }
    var p = c.pts.slice(-36), all = c.pts, ma = [];
    all.forEach(function (x, i) { if (i >= 11) { var s = 0; for (var j = i - 11; j <= i; j++) s += all[j][1]; ma.push([day(x[0]), s / 12 / 100]); } });
    var x0 = day(p[0][0]);
    var s = [{ name: '월별', data: p.map(function (x) { return [day(x[0]), x[1] / 100]; }), color: C.acc, bar: 30, alpha: .75 },
             { name: '12개월 월평균', data: ma.filter(function (x) { return x[0] >= x0; }), color: C.ink, width: 1.8 }];
    legend($('lgCa'), s);
    ch.ca.set({ series: s, yZero: true, xTicks: yTicks, xFmt: yr, tipX: ymS, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + '억 달러'; } });
  }
  function recent() {
    if (!D.recent.length) { $('tRec').innerHTML = '<tr><td class="miss">지난 2주 안에 새로 보인 월·분기·연 지표가 없습니다. 지표는 ' + (D.tracking_since || '첫 실행') + '부터 쌓이므로, 처음 며칠은 비어 있을 수 있습니다.</td></tr>'; return; }
    $('tRec').innerHTML = '<tr><th>지표</th><th>시점</th><th>값</th><th>변화</th><th>확인</th></tr>' + D.recent.slice(0, 14).map(function (x) {
      return '<tr><td class="nm">' + x.name + '</td><td>' + cyc(x.cycle) + '</td><td class="last">' + val(x.value) + '</td><td>' + chg(x) + '</td><td>' + x.seen.slice(5) + '</td></tr>'; }).join('');
  }
  function groups() {
    var cut = D.date ? dstr(day(D.date) - 14) : '';
    $('since').textContent = D.tracking_since ? D.tracking_since + '부터 · ' + D.n + '개' : D.n + '개';
    $('groups').innerHTML = Object.keys(D.groups).map(function (g) {
      return '<div class="grp-b"><h4>' + g + '</h4><table>' + D.groups[g].map(function (x) {
        var nw = !x.daily && x.prev != null && x.seen && x.seen >= cut ? '<span class="new">NEW</span>' : '';
        return '<tr title="' + x.name + ' · ' + x.cycle + (x.unit ? ' · ' + x.unit : '') + '"><td class="nm">' + x.name + nw + '</td><td>' + cyc(x.cycle) + '</td><td class="last">' + val(x.value) + (x.unit && x.unit.length <= 4 ? '<span class="u">' + x.unit + '</span>' : '') +
          '</td><td>' + chg(x) + '</td><td>' + spark(x.spark) + '</td></tr>'; }).join('') + '</table></div>'; }).join('');
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n + '개 지표'; }
  function all() { palette(); kpis(); tape(); status(); pcChart(); realChart(); caChart(); recent(); groups(); }

  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) { ch.pc = LabChart.make($('cPc'), {}); ch.real = LabChart.make($('cReal'), {}); ch.ca = LabChart.make($('cCa'), {}); }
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
    if (e.target && /INPUT|TEXTAREA|SELECT/.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
    var n = +e.key; if (n >= 1 && n <= 5) { var p = $('p' + n); if (!p) return; p.scrollIntoView({ behavior: 'smooth', block: 'center' });
      [].forEach.call(document.querySelectorAll('.card'), function (x) { x.classList.toggle('focus', x === p); }); }
  });
  document.addEventListener('visibilitychange', function () { if (!document.hidden && mode === 'live' && !window.MON_INLINE && left < POLL - 30) poll(); });
  $('theme').addEventListener('click', function () { var r = document.documentElement, nx = r.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'; r.setAttribute('data-theme', nx); try { localStorage.setItem('theme', nx); } catch (e) {} });
  new MutationObserver(function () { if (D) all(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  window.MON_RENDER = render;
  setInterval(tick, 1000);
  if (!window.MON_INLINE) poll();
})();
