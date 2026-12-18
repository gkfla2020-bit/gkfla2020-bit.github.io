/* 단기자금·신용 모니터 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, N = { st: 9999, sr: 260, mm: 9999, cr: 9999, pp: 260 }, left = POLL, mode = 'live';
  var SHORT = { base: '기준금리', call: '콜 1일', cd91: 'CD 91D', cp91: 'CP 91D', msb91: '통안 91D', msb1y: '통안 1Y', ktb3: '국고 3Y', aa3: 'AA- 3Y', bbb3: 'BBB- 3Y' };
  var LC = function () { return { base: COL.gy, call: COL.tl, cd91: COL.acc, cp91: COL.red, msb91: COL.cy, msb1y: COL.mg, ktb3: COL.ink, aa3: COL.acc, bbb3: COL.red }; };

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
  function B(k) { for (var i = 0; i < D.board.length; i++) if (D.board[i].key === k) return D.board[i]; return null; }
  function lastDay() { return day(D.date); }
  function cut(a, n) { if (n >= 9999 || !a.length) return a; var x0 = lastDay() - n * 7 / 5; return a.filter(function (p) { return day(p[0]) >= x0; }); }
  function pts(a) { return a.map(function (p) { return [day(p[0]), p[1]]; }); }
  function lvl(s) { return s == null ? '—' : s.level; }
  function lvlCls(l) { return l === '높음' ? 'neg' : l === '주의' ? 'neg' : 'zero'; }

  function tape() {
    var items = D.board.map(function (b) { return '<span class="it"><span class="n">' + SHORT[b.key] + '</span><span class="v">' + f(b.last, 3) + '</span>' + sg(b.chg['1d'], 1) + 'bp</span>'; });
    Object.keys(D.spreads).forEach(function (k) { var s = D.spreads[k]; items.push('<span class="it"><span class="n">' + s.name + '</span><span class="v">' + f(s.last, 1) + 'bp</span></span>'); });
    if (D.stress) items.push('<span class="it"><span class="n">스트레스 지수</span><span class="v">' + f(D.stress.last, 2) + '</span>' + D.stress.level + '</span>');
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function kpis() {
    var st = D.stress, sp = D.spreads, cd = B('cd91'), cp = B('cp91');
    var rows = [];
    if (st) rows.push(['스트레스 지수', f(st.last, 2), '<span class="' + lvlCls(st.level) + '">' + st.level + '</span> · 이력 ' + Math.round(st.pct) + '백분위', 'st']);
    if (cd) rows.push(['CD 91일', f(cd.last, 3) + '%', '1개월 ' + sg(cd.chg['1m'], 1) + 'bp', 'cd']);
    if (cp) rows.push(['CP 91일', f(cp.last, 3) + '%', '1개월 ' + sg(cp.chg['1m'], 1) + 'bp', 'cp']);
    if (sp.cp_cd) rows.push(['CP − CD', f(sp.cp_cd.last, 1) + 'bp', '이력 ' + Math.round(sp.cp_cd.pct) + '백분위', 'cc']);
    if (sp.aa_ktb) rows.push(['AA- − 국고 3년', f(sp.aa_ktb.last, 1) + 'bp', '1개월 ' + sg(sp.aa_ktb.chg['1m'], 1) + 'bp', 'aa']);
    if (D.path) rows.push(['통안 1년 − 기준금리', sg(D.path.bp, 0) + 'bp', D.path.bp < -5 ? '시장은 인하 쪽' : D.path.bp > 5 ? '시장은 인상 쪽' : '동결에 가까움', 'pp']);
    $('kpis').innerHTML = rows.slice(0, 6).map(function (r) {
      var fl = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function board() {
    var r = D.refs, hs = [['1d', '1D'], ['1w', '1W'], ['1m', '1M'], ['3m', '3M'], ['1y', '1Y']], lc = LC();
    $('tMon').innerHTML = '<tr><th>금리</th><th>기준일</th><th>값</th>' + hs.map(function (h) { return '<th title="기준일 ' + (r[h[0]] || '전 영업일') + '">' + h[1] + '</th>'; }).join('') +
      '<th>1년 범위</th><th>최저</th><th>최고</th></tr>' +
      D.board.map(function (b) {
        var pos = b.hi1y > b.lo1y ? (b.last - b.lo1y) / (b.hi1y - b.lo1y) * 100 : 50;
        var bar = '<span class="rng" role="img" aria-label="1년 최저 ' + f(b.lo1y, 3) + ', 최고 ' + f(b.hi1y, 3) + ' 사이 ' + Math.round(pos) + '%"><i style="left:' + Math.round(pos) + '%;background:' + lc[b.key] + '"></i></span>';
        return '<tr><td class="nm" title="' + b.name + ' · ECOS ' + (b.code || '') + '">' + b.name + '</td><td>' + b.date.slice(5) + '</td>' + cell('b' + b.key, b.last, '<span class="last">' + f(b.last, 3) + '</span>') +
          hs.map(function (h) { return '<td>' + sg(b.chg[h[0]], 1) + '</td>'; }).join('') + '<td>' + bar + '</td><td>' + f(b.lo1y, 3) + '</td><td>' + f(b.hi1y, 3) + '</td></tr>'; }).join('');
  }
  function stress() {
    var st = D.stress; if (!st) { ch.st.set({ series: [] }); $('stInfo').innerHTML = '<span class="k">스프레드 이력이 쌓이면 계산합니다</span><span></span>'; return; }
    var a = cut(st.series, N.st), s = [{ name: '스트레스 지수', color: COL.red, width: 1.8, data: pts(a) }];
    legend($('lgSt'), s.concat([{ name: '0 = 평소', color: COL.gy, dash: true }]));
    var vl = []; if (a.length && st.max_date >= a[0][0]) vl.push({ x: day(st.max_date), label: '이력 최고 ' + st.max_date.slice(0, 7), color: COL.gy });
    ch.st.set({ series: s, yZero: true, vlines: vl, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return (v > 0 ? '+' : '') + v.toFixed(2); } });
    var parts = Object.keys(st.parts).map(function (k) { return [k, st.parts[k]]; }).sort(function (x, y) { return (y[1] || 0) - (x[1] || 0); });
    var top = parts[0];
    $('stInfo').innerHTML = '<span class="k">' + D.date + '</span><span><span class="v">' + f(st.last, 2) + '</span> <span class="' + lvlCls(st.level) + '">' + st.level + '</span> · 받은 이력 중 ' + Math.round(st.pct) + '백분위</span>' +
      '<span class="k">이력 최고</span><span>' + f(st.max, 2) + ' (' + st.max_date + ')</span>' +
      (top ? '<span class="k">가장 큰 기여</span><span>' + D.spreads[top[0]].name + ' 점수 ' + sg(top[1], 2) + ' · ' + D.spreads[top[0]].what + '</span>' : '');
  }
  function spreads() {
    var st = D.stress || { parts: {} }, keys = Object.keys(D.spreads);
    $('tSp').innerHTML = '<tr><th>스프레드</th><th>bp</th><th>1M</th><th>백분위</th><th>점수</th></tr>' + keys.map(function (k) {
      var s = D.spreads[k], z = st.parts[k];
      return '<tr><td class="nm" title="' + s.what + ' · 이력 최고 ' + f(s.max, 1) + 'bp (' + s.max_date + ')">' + s.name + '</td>' + cell('s' + k, s.last, '<span class="last">' + f(s.last, 1) + '</span>') +
        '<td>' + sg(s.chg['1m'], 1) + '</td><td>' + Math.round(s.pct) + '</td><td>' + (z == null ? '<span class="zero">—</span>' : sg(z, 2)) + '</td></tr>'; }).join('');
  }
  function shortRates() {
    var lc = LC(), s = ['base', 'call', 'cd91', 'cp91', 'msb91'].filter(function (k) { return D.rates[k] && D.rates[k].length; }).map(function (k) {
      return { name: SHORT[k], color: lc[k], width: k === 'cp91' || k === 'cd91' ? 1.8 : 1.3, dash: k === 'base' ? [5, 4] : null, data: pts(cut(D.rates[k], N.sr)) }; });
    legend($('lgSr'), s);
    ch.sr.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return v.toFixed(3) + '%'; } });
  }
  function mm() {
    var c = { cp_cd: COL.red, cd_msb: COL.acc, call_base: COL.tl };
    var s = ['cp_cd', 'cd_msb', 'call_base'].filter(function (k) { return D.spreads[k]; }).map(function (k) { return { name: D.spreads[k].name, color: c[k], width: k === 'cp_cd' ? 1.8 : 1.4, data: pts(cut(D.spreads[k].series, N.mm)) }; });
    legend($('lgMm'), s);
    ch.mm.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + 'bp'; } });
  }
  function credit() {
    var a = D.spreads.aa_ktb, b = D.spreads.bbb_aa;
    if (!a) { ch.cr.set({ series: [] }); $('crInfo').innerHTML = '<span class="k">회사채 이력이 쌓이면 계산합니다</span><span></span>'; return; }
    var d = cut(a.series, N.cr), s = [{ name: 'AA- − 국고 3년', color: COL.acc, width: 1.8, data: pts(d) }];
    var mean = a.mean; legend($('lgCr'), s.concat([{ name: '이력 평균 ' + f(mean, 0) + 'bp', color: COL.gy, dash: true }]));
    s.push({ name: '평균', color: COL.gy, width: 1, dash: [4, 4], data: d.length ? [[day(d[0][0]), mean], [day(d[d.length - 1][0]), mean]] : [] });
    ch.cr.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + 'bp'; } });
    $('crInfo').innerHTML = '<span class="k">AA- − 국고 3년</span><span><span class="v">' + f(a.last, 1) + 'bp</span> 1년 ' + sg(a.chg['1y'], 1) + 'bp · 이력 최고 ' + f(a.max, 0) + 'bp (' + a.max_date + ')</span>' +
      (b ? '<span class="k">BBB- − AA-</span><span><span class="v">' + f(b.last, 0) + 'bp</span> 1개월 ' + sg(b.chg['1m'], 1) + 'bp · ' + Math.round(b.pct) + '백분위</span>' : '') +
      '<span class="k">읽는 법</span><span>' + (a.pct >= 80 ? '우량 회사채도 국고채보다 평소보다 많이 받고 있습니다.' : a.pct <= 20 ? '우량 회사채 가산금리가 이력 하단입니다. 신용 위험을 적게 쳐 주는 시기입니다.' : '우량 회사채 가산금리는 이력 중간 수준입니다.') + '</span>';
  }
  function policy() {
    var p = D.path, lc = LC();
    var s = ['msb1y', 'base'].filter(function (k) { return D.rates[k] && D.rates[k].length; }).map(function (k) { return { name: SHORT[k], color: lc[k], width: k === 'msb1y' ? 1.8 : 1.4, dash: k === 'base' ? [5, 4] : null, data: pts(cut(D.rates[k], N.pp)) }; });
    legend($('lgPp'), s);
    ch.pp.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return v.toFixed(3) + '%'; } });
    if (!p) { $('ppInfo').innerHTML = '<span class="k">통안 1년·기준금리가 모두 있어야 계산합니다</span><span></span>'; return; }
    var q = p.bp / 25;
    $('ppInfo').innerHTML = '<span class="k">통안 1년 − 기준금리</span><span><span class="v">' + sg(p.bp, 0) + 'bp</span> 통안 ' + f(p.msb1y, 3) + '% · 기준 ' + f(p.base, 2) + '%</span>' +
      '<span class="k">25bp로 환산</span><span>' + (Math.abs(q) < 0.2 ? '1년 안에 기준금리 변화를 거의 반영하지 않은 수준입니다.' : '대략 ' + Math.abs(q).toFixed(1) + '번의 ' + (q < 0 ? '인하' : '인상') + '에 해당하는 차이입니다.') + '</span>';
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function all() { palette(); kpis(); tape(); board(); stress(); spreads(); shortRates(); mm(); credit(); policy(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ch.st = LabChart.make($('cSt'), {}); ch.sr = LabChart.make($('cSr'), {}); ch.mm = LabChart.make($('cMm'), {}); ch.cr = LabChart.make($('cCr'), {}); ch.pp = LabChart.make($('cPp'), {});
      seg('rng1', function (n) { N.st = n; stress(); }); seg('rng2', function (n) { N.sr = n; shortRates(); }); seg('rng3', function (n) { N.mm = n; mm(); });
      seg('rng4', function (n) { N.cr = n; credit(); }); seg('rng5', function (n) { N.pp = n; policy(); });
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
