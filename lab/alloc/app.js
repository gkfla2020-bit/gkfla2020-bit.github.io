/* 원화 자산배분 백테스터 — 이 사이트 모니터 이력을 다시 계산 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488', grn: '#16a34a' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, left = POLL, mode = 'live';
  var S = { w: {}, rb: 1, rng: 9999, pre: 'user' };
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
  var DEF = {};
  function bond() { return D.ids.indexOf('ktb10') >= 0 ? 'ktb10' : 'ktb3'; }
  function nm(id) { var r = id; D.assets.forEach(function (a) { if (a.id === id) r = a.name; }); return r; }
  function presets() {
    var b = bond(), p = {};
    p.eq = { name: '주식 100', w: { kospi: 100 } };
    p.sf = { name: '60/40', w: {} }; p.sf.w.kospi = 60; p.sf.w[b] = 40;
    p.gl = { name: '글로벌 분산', w: { kospi: 40, ust10: 20, usd: 10 } }; p.gl.w[b] = 30;
    p.ew = { name: '균등', w: {} }; D.ids.forEach(function (i) { if (i !== 'cash') p.ew.w[i] = 1; });
    return p;
  }
  function norm(w) { var s = 0, o = {}; D.ids.forEach(function (i) { s += +w[i] || 0; }); D.ids.forEach(function (i) { o[i] = s > 0 ? (+w[i] || 0) / s : 0; }); return o; }
  function bt(w, rb) {
    var n = D.dates.length, ids = D.ids, W = norm(w), h = {}, V = new Array(n), i, k, t;
    ids.forEach(function (id) { h[id] = W[id]; }); V[0] = 1;
    for (t = 1; t < n; t++) {
      var v = 0;
      for (k = 0; k < ids.length; k++) { i = ids[k]; h[i] *= D.index[i][t] / D.index[i][t - 1]; v += h[i]; }
      V[t] = v;
      if (rb > 0 && t + 1 < n) {
        var m0 = +D.dates[t].slice(5, 7) - 1 + 12 * +D.dates[t].slice(0, 4), m1 = +D.dates[t + 1].slice(5, 7) - 1 + 12 * +D.dates[t + 1].slice(0, 4);
        if (m1 !== m0 && m1 % rb === 0) ids.forEach(function (id) { h[id] = v * W[id]; });
      }
    }
    return V;
  }
  function stats(V, a, b) {
    a = a || 0; b = b == null ? V.length - 1 : b;
    var yrs = (day(D.dates[b]) - day(D.dates[a])) / 365.25, cagr = Math.pow(V[b] / V[a], 1 / yrs) - 1, s = 0, s2 = 0, m = 0, pk = V[a], mdd = 0;
    for (var t = a + 1; t <= b; t++) { var r = V[t] / V[t - 1] - 1; s += r; s2 += r * r; m++; if (V[t] > pk) pk = V[t]; mdd = Math.min(mdd, V[t] / pk - 1); }
    var mu = s / m, vol = Math.sqrt(Math.max(0, s2 / m - mu * mu)) * Math.sqrt(252), rf = D.rf / 100;
    return { cagr: cagr * 100, vol: vol * 100, mdd: mdd * 100, sharpe: vol > 0 ? (cagr - rf) / vol : null, total: (V[b] / V[a] - 1) * 100 };
  }
  function dd(V) { var pk = V[0]; return V.map(function (v) { if (v > pk) pk = v; return (v / pk - 1) * 100; }); }
  function ser(V) { return D.dates.map(function (d, i) { return [day(d), V[i]]; }); }
  function wUI() {
    var P = presets();
    $('pre').innerHTML = Object.keys(P).map(function (k) { return '<button class="sbtn" type="button" data-p="' + k + '"' + (S.pre === k ? ' style="color:var(--accent);border-color:var(--accent)"' : '') + '>' + P[k].name + '</button>'; }).join('');
    $('wts').innerHTML = D.ids.map(function (i) { var v = +S.w[i] || 0;
      return '<div class="wr"><span>' + nm(i) + '</span><input type="range" min="0" max="100" step="5" value="' + v + '" data-w="' + i + '" aria-label="' + nm(i) + ' 비중"><b id="wv_' + i + '">' + v + '</b></div>'; }).join('');
  }
  function wTxt() {
    var W = norm(S.w);
    D.ids.forEach(function (i) { var e = $('wv_' + i); if (e) e.textContent = Math.round(W[i] * 100) + '%'; });
    var rbN = { 0: '안 함', 1: '매월', 3: '분기', 12: '매년' }[S.rb];
    $('wInfo').innerHTML = '<span class="k">지금 비중</span><span>' + D.ids.filter(function (i) { return W[i] > 0; }).map(function (i) { return nm(i) + ' ' + Math.round(W[i] * 100) + '%'; }).join(' · ') + '</span><span class="k">리밸런싱</span><span>' + rbN + '</span>';
  }
  function calc() {
    var P = presets(), mine = bt(S.w, S.rb), b60 = bt(P.sf.w, S.rb), eq = bt(P.eq.w, 0);
    return { mine: mine, sf: b60, eq: eq, P: P };
  }
  function kpis(c) {
    var s = stats(c.mine), last = D.roll_sb.length ? D.roll_sb[D.roll_sb.length - 1][1] : null;
    var rows = [['연 수익률', pl(s.cagr, 1) + '%', D.first + '부터 내 비중', 'c'], ['연 변동성', f(s.vol, 1) + '%', '일별 수익률 기준', 'v'], ['최대 낙폭', f(s.mdd, 1) + '%', '고점 대비 가장 깊게 빠진 폭', 'm'],
      ['샤프 비율', f(s.sharpe, 2), 'CD 91일 연 ' + f(D.rf, 2) + '% 기준', 's'], ['누적 수익', pl(s.total, 1) + '%', '1원 → ' + f(c.mine[c.mine.length - 1], 3) + '원', 't'],
      ['코스피·' + nm(D.sb_bond) + ' 상관', f(last, 2), '최근 63일 일별 수익률', 'r']];
    $('kpis').innerHTML = rows.map(function (r) {
      var fl2 = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl2 + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function tape() {
    var h = D.assets.map(function (a) { var x = D.index[a.id], n = x.length, k = Math.max(0, n - 22); return '<span class="it"><span class="n">' + a.name + '</span><span class="v">' + pl(a.cagr, 1) + '%</span>1M ' + pl((x[n - 1] / x[k] - 1) * 100, 1) + '%</span>'; }).join('');
    $('tape').innerHTML = h + h;
  }
  function growth(c) {
    var n = D.dates.length, a = S.rng >= 9999 ? 0 : Math.max(0, n - S.rng);
    var rb = function (V) { var b = V[a]; return ser(V).slice(a).map(function (p) { return [p[0], p[1] / b]; }); };
    var se = [{ name: '내 포트폴리오', color: COL.acc, width: 2.2, data: rb(c.mine) }, { name: '60/40', color: COL.cy, width: 1.4, data: rb(c.sf) }, { name: '코스피', color: COL.gy, width: 1.2, data: rb(c.eq) }];
    legend($('lgGr'), se);
    ch.Gr.set({ series: se, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return f(v, 3) + '원'; } });
    var s = stats(c.mine, a), t = stats(c.sf, a);
    $('grInfo').innerHTML = '<span class="k">이 구간</span><span>내 포트폴리오 ' + pl(s.total, 1) + '% · 60/40 ' + pl(t.total, 1) + '%</span><span class="k">연 수익률 차이</span><span>' + sg(s.cagr - t.cagr, 2) + '%p</span>';
  }
  function statTab(c) {
    var rows = [['내 포트폴리오', stats(c.mine), true], ['60/40', stats(c.sf)], ['글로벌 분산', stats(bt(c.P.gl.w, S.rb))]];
    D.assets.forEach(function (x) { rows.push([x.name, x]); });
    $('tSt').innerHTML = '<tr><th>구분</th><th>연 수익률</th><th>연 변동성</th><th>최대 낙폭</th><th>샤프</th><th>누적</th></tr>' + rows.map(function (r, i) { var s = r[1];
      return '<tr' + (i === 3 ? ' style="border-top:2px solid var(--border-medium)"' : '') + '><td class="nm">' + (r[2] ? '▸ ' : '') + r[0] + '</td>' + cell('sc' + i, s.cagr, '<b>' + sg(s.cagr, 1) + '</b>') + '<td>' + f(s.vol, 1) + '</td><td>' + f(s.mdd, 1) + '</td><td>' + f(s.sharpe, 2) + '</td><td>' + pl(s.total, 1) + '</td></tr>'; }).join('');
  }
  function draw(c) {
    var m = dd(c.mine), e = dd(c.eq), se = [{ name: '내 포트폴리오', color: COL.acc, width: 1.8, fill: true, data: D.dates.map(function (d, i) { return [day(d), m[i]]; }) }, { name: '코스피', color: COL.gy, width: 1, data: D.dates.map(function (d, i) { return [day(d), e[i]]; }) }];
    legend($('lgDd'), se);
    ch.Dd.set({ series: se, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0) + '%'; }, tipFmt: function (v) { return f(v, 1) + '%'; } });
    var lo = 0, li = 0; m.forEach(function (v, i) { if (v < lo) { lo = v; li = i; } });
    var pk = li; while (pk > 0 && m[pk] < 0) pk--;
    var rec = li; while (rec < m.length && m[rec] < 0) rec++;
    $('ddInfo').innerHTML = '<span class="k">가장 깊은 낙폭</span><span>' + f(lo, 1) + '% · 고점 ' + D.dates[pk] + ' → 바닥 ' + D.dates[li] + '</span><span class="k">회복</span><span>' + (rec < m.length ? D.dates[rec] + ' 고점 회복' : '아직 고점 아래 (' + f(m[m.length - 1], 1) + '%)') + '</span>';
  }
  function heat(v) { var p = Math.round(Math.abs(v) * 70), c = v >= 0 ? 'var(--accent)' : 'var(--down)'; return 'background:color-mix(in srgb,' + c + ' ' + p + '%,transparent);' + (p > 45 ? 'color:#fff' : ''); }
  function corr() {
    $('tCr').innerHTML = '<tr><th></th>' + D.ids.map(function (i) { return '<th>' + nm(i).replace(/\(.*\)/, '') + '</th>'; }).join('') + '</tr>' + D.ids.map(function (a, r) {
      return '<tr><td class="nm">' + nm(a) + '</td>' + D.corr[r].map(function (v, c) { return r === c ? '<td>—</td>' : '<td style="' + heat(v) + '">' + f(v, 2) + '</td>'; }).join('') + '</tr>'; }).join('');
  }
  function roll() {
    var se = [{ name: '코스피 · ' + nm(D.sb_bond), color: COL.acc, width: 1.6, data: pts(D.roll_sb) }, { name: '코스피 · 달러', color: COL.cy, width: 1.6, data: pts(D.roll_su) }];
    legend($('lgRc'), se);
    ch.Rc.set({ series: se, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return pl(v, 2); } });
    var a = D.roll_sb[D.roll_sb.length - 1], b = D.roll_su[D.roll_su.length - 1];
    $('rcInfo').innerHTML = '<span class="k">최근 63일</span><span>코스피·' + nm(D.sb_bond) + ' ' + f(a && a[1], 2) + ' · 코스피·달러 ' + f(b && b[1], 2) + '</span>' +
      '<span class="k">읽는 법</span><span>주식과 채권 상관이 음수면 채권이 주식 하락을 받쳐 주고, 코스피·달러 상관이 음수면 주가가 빠질 때 달러가 오릅니다.</span>';
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function upd() { var c = calc(); wTxt(); kpis(c); growth(c); statTab(c); draw(c); }
  function all() { palette(); if (!Object.keys(S.w).length) { S.w = JSON.parse(JSON.stringify(presets().gl.w)); S.pre = 'gl'; DEF = JSON.parse(JSON.stringify(S.w)); } wUI(); tape(); upd(); corr(); roll(); status(); }
  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ['Gr', 'Dd', 'Rc'].forEach(function (k) { ch[k] = LabChart.make($('c' + k), {}); });
      seg('rng1', function (n) { S.rng = n; growth(calc()); });
      seg('rng2', function (n) { S.rb = n; upd(); });
      $('wts').addEventListener('input', function (e) { var i = e.target && e.target.getAttribute && e.target.getAttribute('data-w'); if (!i) return; S.w[i] = +e.target.value; S.pre = 'user'; wUI(); upd(); });
      $('pre').addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; var k = b.getAttribute('data-p'); S.w = JSON.parse(JSON.stringify(presets()[k].w)); S.pre = k; wUI(); upd(); });
      $('wRst').addEventListener('click', function () { S.w = JSON.parse(JSON.stringify(DEF)); S.pre = 'gl'; wUI(); upd(); });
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
