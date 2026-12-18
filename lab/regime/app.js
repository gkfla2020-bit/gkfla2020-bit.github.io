/* 커브 국면 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488', grn: '#16a34a' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, left = POLL, mode = 'live';
  var S = { m: 0 };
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


  var RC = {};
  function rcol() { RC = { bs: COL.acc, bf: COL.tl, es: COL.red, ef: COL.cy, flat: COL.gy, st: COL.mg, fl: COL.mg }; }
  function nm(r) { return (D.names || {})[r] || r; }
  function badge(r) { return '<span class="rg" style="border-color:' + (RC[r] || COL.gy) + ';color:' + (RC[r] || COL.gy) + '">' + nm(r) + '</span>'; }
  function M(i) { return D.markets[i] || D.markets[0]; }
  function wn(w) { return w === 5 ? '1주' : w === 21 ? '1개월' : w === 63 ? '3개월' : w + '일'; }
  function kpis() {
    var rows = [];
    D.markets.forEach(function (m) { var n1 = m.now[1];
      rows.push([m.name + ' 1개월 국면', nm(n1.reg), '수준 ' + pl(n1.dl, 0) + 'bp · 기울기 ' + pl(n1.ds, 0) + 'bp', m.id + 'r']);
      rows.push([m.name + ' 같은 국면', m.run.n + '영업일째', m.run.from + '부터 · 평균 ' + f(m.avg_len[m.run.reg], 1) + '일', m.id + 'n']);
      rows.push([m.name + ' ' + m.long + ' / 기울기', f(m.level, 3) + '%', m.long + '−' + m.short + ' ' + pl(m.slope, 0) + 'bp', m.id + 'l']); });
    $('kpis').innerHTML = rows.slice(0, 6).map(function (r) {
      var fl2 = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl2 + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function tape() {
    var items = [];
    D.markets.forEach(function (m) { m.now.forEach(function (n) { items.push('<span class="it"><span class="n">' + m.name + ' ' + wn(n.w) + '</span><span class="v">' + nm(n.reg) + '</span>' + pl(n.dl, 0) + ' / ' + pl(n.ds, 0) + 'bp</span>'); }); });
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function now() {
    var h = '<tr><th>시장</th><th>기간</th><th>국면</th><th>수준 bp</th><th>기울기 bp</th></tr>';
    D.markets.forEach(function (m) { m.now.forEach(function (n, i) {
      h += '<tr><td class="nm">' + (i === 0 ? m.name : '') + '</td><td>' + wn(n.w) + '</td><td>' + badge(n.reg) + '</td>' + cell(m.id + n.w + 'l', n.dl, sg(n.dl, 0)) + cell(m.id + n.w + 's', n.ds, sg(n.ds, 0)) + '</tr>'; }); });
    $('tNow').innerHTML = h;
  }
  function quad() {
    var m = M(S.m), groups = {};
    m.scatter.forEach(function (p) { var r = p[0] < 0 ? (p[1] >= 0 ? 'bs' : 'bf') : (p[1] >= 0 ? 'es' : 'ef'); (groups[r] = groups[r] || []).push(p); });
    var sc = ['bs', 'bf', 'es', 'ef'].filter(function (k) { return groups[k]; }).map(function (k) { return { color: RC[k], r: 2.4, alpha: 0.5, data: groups[k] }; });
    var n1 = m.now[1];
    legend($('lgQd'), ['bs', 'bf', 'es', 'ef'].map(function (k) { return { name: nm(k), color: RC[k] }; }));
    ch.Qd.set({ series: [{ name: '', color: COL.gy, width: 0.6, data: [[0, -1e-9], [0, 1e-9]] }], scatter: sc, points: [{ x: n1.dl, y: n1.ds, color: COL.ink, r: 5, label: '지금' }], yZero: true,
      vlines: [{ x: 0, color: COL.gy }], xFmt: function (v) { return pl(v, 0); }, tipX: function (v) { return '수준 ' + pl(v, 0) + 'bp'; }, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return '기울기 ' + pl(v, 0) + 'bp'; } });
    $('qdInfo').innerHTML = '<span class="k">지금 ' + m.name + '</span><span>최근 1개월 수준 ' + pl(n1.dl, 0) + 'bp, 기울기 ' + pl(n1.ds, 0) + 'bp로 ' + nm(n1.reg) + '입니다. 점 하나가 지난 1년 중 하루의 1개월 변화입니다.</span>';
  }
  function timeline() {
    var m = M(S.m), lv = pts(m.level_series), bands = [];
    m.runs.forEach(function (r) { if (RC[r.reg]) bands.push({ from: day(r.from), to: day(r.to) + 1, color: RC[r.reg], alpha: 0.13 }); });
    var s = [{ name: m.name + ' ' + m.long, color: COL.ink, width: 1.6, data: lv.slice(-260) }];
    legend($('lgTl'), s.concat(['bs', 'bf', 'es', 'ef'].map(function (k) { return { name: nm(k), color: RC[k] }; })));
    ch.Tl.set({ series: s, bands: bands, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return v.toFixed(3) + '%'; } });
    var last = m.runs.slice(-6).reverse().map(function (r) { return r.from.slice(5) + '~' + r.to.slice(5) + ' ' + nm(r.reg); }).join(' · ');
    $('tlInfo').innerHTML = '<span class="k">최근 국면</span><span>' + last + '</span>';
  }
  function mix() {
    var keys = ['bs', 'bf', 'es', 'ef', 'flat', 'st', 'fl'];
    var h = '<tr><th>국면</th>' + D.markets.map(function (m) { return '<th>' + m.name + ' %</th><th>평균 일수</th>'; }).join('') + '</tr>';
    keys.forEach(function (k) { if (!D.markets.some(function (m) { return m.share[k] > 0; })) return;
      h += '<tr><td class="nm">' + badge(k) + '</td>' + D.markets.map(function (m) { return '<td>' + f(m.share[k], 0) + '</td><td>' + (m.avg_len[k] == null ? '—' : f(m.avg_len[k], 1)) + '</td>'; }).join('') + '</tr>'; });
    $('tMix').innerHTML = h;
  }
  function heat(v, mx) { var p = mx ? Math.round(v / mx * 60) : 0; return 'background:color-mix(in srgb,var(--accent) ' + p + '%,transparent);' + (p > 40 ? 'color:#fff' : ''); }
  function trans() {
    var m = M(S.m), K = ['bs', 'bf', 'es', 'ef'], mx = 0;
    K.forEach(function (a) { K.forEach(function (b) { mx = Math.max(mx, m.trans[a][b]); }); });
    $('tTr').innerHTML = '<tr><th>' + m.name + ' 끝난 국면 → 다음</th>' + K.map(function (k) { return '<th>' + nm(k) + '</th>'; }).join('') + '</tr>' + K.map(function (a) {
      return '<tr><td class="nm">' + badge(a) + '</td>' + K.map(function (b) { var v = m.trans[a][b]; return a === b ? '<td>—</td>' : '<td style="' + heat(v, mx) + '">' + v + '</td>'; }).join('') + '</tr>'; }).join('');
  }
  function slope() {
    var cols = [COL.acc, COL.cy], s = D.markets.map(function (m, i) { return { name: m.name + ' ' + m.long + '−' + m.short, color: cols[i % 2], width: 1.6, data: pts(m.slope_series) }; });
    legend($('lgSl'), s);
    ch.Sl.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return pl(v, 0) + 'bp'; } });
    $('slInfo').innerHTML = D.markets.map(function (m) { return '<span class="k">' + m.name + '</span><span>' + m.long + '−' + m.short + ' ' + pl(m.slope, 0) + 'bp · 1개월 ' + pl(m.now[1].ds, 0) + 'bp</span>'; }).join('');
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = M(0).n_days + '영업일 · ' + M(0).first + '부터'; }
  function byM() { quad(); timeline(); trans(); }
  function all() { palette(); rcol(); kpis(); tape(); now(); byM(); mix(); slope(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ['Qd', 'Tl', 'Sl'].forEach(function (k) { ch[k] = LabChart.make($('c' + k), {}); });
      seg('rng1', function (n) { S.m = n - 1; byM(); });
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
