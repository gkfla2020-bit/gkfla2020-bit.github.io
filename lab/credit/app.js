/* 크레딧 스프레드 — 이 사이트 단기자금·미국 금리 모니터 이력을 다시 계산 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488', grn: '#16a34a' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, left = POLL, mode = 'live';
  var S = { sid: 'aa', h: 12, ds: 0, L: 0, rng: 9999 };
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
  function sg1(id) { var r = null; D.segs.forEach(function (s) { if (s.id === id) r = s; }); return r || D.segs[0]; }
  function mk(s) { return s.mkt === 'kr' ? '국내' : '미국'; }
  function fn(s) { return mk(s) + ' ' + s.name; }
  function deff(s) { return Math.max(0.05, s.dur - S.h / 12); }
  function xr(s, d) { var t = S.h / 12; return s.last * t - deff(s) * d - S.L * t; }
  function beD(s) { var t = S.h / 12; return (s.last - S.L) * t / deff(s); }
  function pctTxt(p) { return p == null ? '—' : f(p, 0); }
  function kpis() {
    var rows = [];
    ['aa', 'bbb', 'ig', 'hy'].forEach(function (id) { var s = null; D.segs.forEach(function (x) { if (x.id === id) s = x; }); if (!s) return;
      rows.push([fn(s), f(s.last, 0) + 'bp', '1개월 ' + pl(s.d1m, 0) + 'bp · 이력 ' + pctTxt(s.pct) + '백분위', id]); });
    var c = D.cross; if (c && c.corr1m != null) rows.push(['국내 AA− · 미 IG 상관', f(c.corr1m, 2), '1개월 변화 기준, 지난 1년', 'cr']);
    var sel = sg1(S.sid); rows.push([fn(sel) + ' 손익분기', f(sel.be, 0) + 'bp', '1년 보유 중 이만큼 벌어지면 캐리 소진', 'be']);
    $('kpis').innerHTML = rows.slice(0, 6).map(function (r) {
      var fl2 = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl2 + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function tape() {
    var h = D.segs.map(function (s) { return '<span class="it"><span class="n">' + fn(s) + '</span><span class="v">' + f(s.last, 0) + '</span>' + pl(s.d1m, 0) + 'bp 1M</span>'; }).join('');
    $('tape').innerHTML = h + h;
  }
  function board() {
    $('tBd').innerHTML = '<tr><th>구분</th><th>스프레드</th><th>1W</th><th>1M</th><th>3M</th><th>1년 z</th><th>이력 백분위</th><th>1년 범위</th><th>손익분기</th></tr>' +
      D.segs.map(function (s, i) {
        var sep = i > 0 && D.segs[i - 1].mkt !== s.mkt ? ' style="cursor:pointer;border-top:2px solid var(--border-medium)"' : ' style="cursor:pointer"';
        return '<tr data-k="' + s.id + '"' + sep + '><td class="nm">' + (s.id === S.sid ? '▸ ' : '') + fn(s) + '</td>' + cell('l' + s.id, s.last, '<b>' + f(s.last, 0) + '</b>') +
          '<td>' + sg(s.d1w, 0) + '</td><td>' + sg(s.d1m, 0) + '</td><td>' + sg(s.d3m, 0) + '</td><td>' + zs(s.z) + '</td><td>' + pctTxt(s.pct) + '</td>' +
          '<td>' + f(s.lo1y, 0) + '–' + f(s.hi1y, 0) + '</td><td>' + f(s.be, 0) + '</td></tr>'; }).join('');
  }
  function segSel() { $('smS').innerHTML = D.segs.map(function (s) { return '<option value="' + s.id + '"' + (s.id === S.sid ? ' selected' : '') + '>' + fn(s) + '</option>'; }).join(''); }
  function band(s) {
    var d = s.dist; if (!d) return null;
    var xs = [], i, j; for (i = 0; i < d.x.length; i++) for (j = 0; j < d.n[i]; j++) xs.push(d.x[i]);
    if (xs.length < 20) return null;
    var q = function (p) { return xs[Math.min(xs.length - 1, Math.floor(p * xs.length))]; }, k = Math.sqrt(S.h);
    return { lo: q(0.05) * k, hi: q(0.95) * k };
  }
  function sim() {
    var s = sg1(S.sid), lo = -200, hi = 400, b = band(s);
    if (b) { lo = Math.min(lo, Math.floor(b.lo / 10) * 10); hi = Math.max(hi, Math.ceil(b.hi / 10) * 10); }
    var xs = []; for (var x = lo; x <= hi; x += 5) xs.push(x);
    var line = xs.map(function (x) { return [x, xr(s, x)]; });
    var se = [{ name: fn(s) + ' 초과수익', color: COL.acc, width: 2, data: line }];
    legend($('lgSm'), se);
    var be = beD(s);
    ch.Sm.set({ series: se, yZero: true, bands: b ? [{ from: b.lo, to: b.hi, color: COL.gy, alpha: 0.12 }] : [],
      vlines: [{ x: S.ds, label: '가정 ' + pl(S.ds, 0) + 'bp', color: COL.mg }, { x: be, label: '손익분기', color: COL.red }],
      xFmt: function (v) { return pl(v, 0); }, tipX: function (v) { return '스프레드 ' + pl(v, 0) + 'bp'; },
      yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return pl(v, 0) + 'bp'; } });
    var r = xr(s, S.ds), tot = s.yield != null ? s.yield * 100 * S.h / 12 - deff(s) * S.ds - S.L * S.h / 12 : null;
    $('smInfo').innerHTML = '<span class="k">' + S.h + '개월 초과수익</span><span><span class="v">' + pl(r, 0) + 'bp</span> (' + pl(r / 100, 2) + '%)</span>' +
      (tot != null ? '<span class="k">전체 수익(금리 그대로)</span><span>' + pl(tot / 100, 2) + '% · 연 환산 ' + pl(tot / 100 * 12 / S.h, 2) + '%</span>' : '') +
      '<span class="k">손익분기 스프레드 변화</span><span>' + pl(be, 0) + 'bp. ' + (s.dist ? '지난 3년 1개월 변화의 표준편차는 ' + f(s.m1_sd, 1) + 'bp입니다.' : '') + '</span>' +
      '<span class="k">근사 듀레이션</span><span>' + f(s.dur, 1) + '년, 남은 기간 반영 ' + f(deff(s), 2) + '년</span>';
  }
  function hist() {
    var s = sg1(S.sid), d = cut(pts(s.series), S.rng);
    var se = [{ name: fn(s), color: COL.acc, width: 1.6, data: d }];
    if (d.length) se.push({ name: '이력 중간값 ' + f(s.med, 0), color: COL.gy, dash: true, width: 1, data: [[d[0][0], s.med], [d[d.length - 1][0], s.med]] });
    legend($('lgHs'), se);
    ch.Hs.set({ series: se, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return f(v, 0) + 'bp'; } });
    $('hsInfo').innerHTML = '<span class="k">무엇의 차이</span><span>' + s.what + '</span>' +
      '<span class="k">이력 최고 · 최저</span><span>' + f(s.max, 0) + 'bp (' + s.max_d + ') · ' + f(s.min, 0) + 'bp (' + s.min_d + ')</span>' +
      '<span class="k">지금 위치</span><span>' + f(s.last, 0) + 'bp, ' + s.first + ' 이후 ' + pctTxt(s.pct) + '백분위 · 지난 1년 ' + pctTxt(s.pct1y) + '백분위</span>';
  }
  function dist() {
    var s = sg1(S.sid), d = s.dist;
    if (!d) { ch.Ds.set({ series: [] }); $('dsInfo').innerHTML = '<span class="k">분포</span><span>이력이 짧습니다</span>'; return; }
    var bars = d.x.map(function (x, i) { return [x, d.n[i]]; });
    ch.Ds.set({ series: [{ name: '구간 수', color: COL.acc, bar: d.step, data: bars }], vlines: [{ x: d.now, label: '최근 ' + pl(d.now, 0), color: COL.red }],
      xFmt: function (v) { return pl(v, 0); }, tipX: function (v) { return '1개월 변화 ' + pl(v - d.step / 2, 0) + '~' + pl(v + d.step / 2, 0) + 'bp'; }, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(0) + '일'; } });
    $('dsInfo').innerHTML = '<span class="k">최근 1개월</span><span>' + pl(d.now, 0) + 'bp, 지난 이력 1개월 변화 중 ' + pctTxt(s.m1_pct) + '백분위</span>';
  }
  function cross() {
    var c = D.cross;
    if (!c) { ch.Cx.set({ series: [] }); $('cxInfo').innerHTML = '<span class="k">비교</span><span>두 시장 이력이 함께 있는 날이 부족합니다</span>'; return; }
    var se = [{ name: '국내 AA-', color: COL.acc, width: 1.6, data: pts(c.z_aa) }, { name: '미 투자등급', color: COL.cy, width: 1.6, data: pts(c.z_ig) }];
    legend($('lgCx'), se);
    ch.Cx.set({ series: se, yZero: true, bands: [{ from: -2, to: 2, color: COL.gy, alpha: 0.06 }], xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return pl(v, 2) + 'σ'; } });
    $('cxInfo').innerHTML = '<span class="k">지금 차이</span><span>국내 AA-가 미 투자등급보다 ' + pl(c.gap, 2) + 'σ ' + (c.gap >= 0 ? '더 넓은 쪽' : '더 좁은 쪽') + '에 있습니다</span>' +
      '<span class="k">1개월 변화 상관</span><span>' + f(c.corr1m, 2) + ' (지난 1년)</span>';
  }
  function yields() {
    var ys = D.segs.filter(function (s) { return s.yield != null; });
    $('tYd').innerHTML = '<tr><th>구분</th><th>국채 기준</th><th>국채 %</th><th>스프레드 bp</th><th>전체 %</th><th>스프레드 비중</th></tr>' + ys.map(function (s) {
      return '<tr><td class="nm">' + fn(s) + '</td><td>' + s.base_name + '</td><td>' + f(s.base, 2) + '</td><td>' + f(s.last, 0) + '</td><td><b>' + f(s.yield, 2) + '</b></td><td>' + f(s.share, 0) + '%</td></tr>'; }).join('');
    var cols = [COL.acc, COL.red, COL.cy, COL.mg, COL.tl, COL.grn];
    var se = ys.map(function (s, i) { return { name: fn(s), color: cols[i % cols.length], width: 1.4, data: pts(s.yield_series) }; });
    legend($('lgYd'), se);
    ch.Yd.set({ series: se, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(1); }, tipFmt: function (v) { return f(v, 2) + '%'; } });
  }
  function status() { var a = sg1('aa'); $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = a.n + '영업일 · ' + a.first + '부터'; }
  function ctlText() { $('smHv').textContent = S.h + '개월'; $('smDv').textContent = pl(S.ds, 0) + 'bp'; }
  function bySeg() { board(); segSel(); sim(); hist(); dist(); kpis(); }
  function all() { palette(); ctlText(); kpis(); tape(); board(); segSel(); sim(); hist(); dist(); cross(); yields(); status(); }
  function onCtl(e) {
    if (!e || !e.target) return;
    var t = e.target, v = parseFloat(t.value);
    if (t.id === 'smS') { S.sid = t.value; bySeg(); return; }
    else if (t.id === 'smH') { if (!isFinite(v)) return; S.h = v; }
    else if (t.id === 'smD') { if (!isFinite(v)) return; S.ds = v; }
    else if (t.id === 'smL') { S.L = isFinite(v) ? Math.max(0, v) : 0; }
    else return;
    ctlText(); sim();
  }
  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ['Sm', 'Hs', 'Ds', 'Cx', 'Yd'].forEach(function (k) { ch[k] = LabChart.make($('c' + k), {}); });
      seg('rng1', function (n) { S.rng = n; hist(); });
      ['smS', 'smH', 'smD', 'smL'].forEach(function (id) { $(id).addEventListener('input', onCtl); $(id).addEventListener('change', onCtl); });
      $('tBd').addEventListener('click', function (e) { var r = e.target.closest('tr[data-k]'); if (!r) return; S.sid = r.getAttribute('data-k'); bySeg(); });
      $('smRst').addEventListener('click', function () { S.h = 12; S.ds = 0; S.L = 0; $('smH').value = 12; $('smD').value = 0; $('smL').value = 0; ctlText(); sim(); });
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
