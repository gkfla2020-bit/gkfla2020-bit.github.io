/* 환헤지 미 국채 vs 국고채 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 시뮬레이터 계산은 브라우저 안에서만 한다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488', grn: '#16a34a' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, left = POLL, mode = 'live';
  var S = { amt: 100, T: 10, h: 100, fx: 0, rng: 9999, pk: 10 };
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
  function bt(T) { var r = null; D.board.forEach(function (b) { if (b.T === T) r = b; }); return r || D.board[D.board.length - 1]; }
  function usName() { return D.us_key === 'sofr' ? 'SOFR' : '연방기금 실효금리'; }

  // 1년 원화 수익률(%): 헤지한 몫은 미 국채 + 헤지 프리미엄, 안 한 몫은 미 국채 이자에 환율 변화가 곱해진다
  function ret(b, h, fx) { var hp = b.ust + D.hedge, un = ((1 + b.ust / 100) * (1 + fx / 100) - 1) * 100; return h / 100 * hp + (1 - h / 100) * un; }
  function beFx(b, h) { if (h >= 100) return null; var need = (b.ktb - h / 100 * (b.ust + D.hedge)) / (1 - h / 100); return ((1 + need / 100) / (1 + b.ust / 100) - 1) * 100; }

  function kpis() {
    var b10 = bt(10), best = D.board.reduce(function (a, b) { return !a || b.pick_bp > a.pick_bp ? b : a; }, null), x = D.fx;
    var rows = [
      ['헤지 프리미엄', pl(D.hedge, 2) + '%p', 'CD 91일 ' + f(D.kr, 2) + ' − ' + usName() + ' ' + f(D.us, 2) + (D.hedge < 0 ? ' · 음수면 비용' : ''), 'hp'],
      ['3개월 스와프포인트', pl(D.swap3m, 2) + '원', '덮인 이자율 평형 근사', 'sw'],
      ['10년 환헤지 픽업', sg(b10.pick_bp, 0) + 'bp', '환헤지 미 국채 ' + f(b10.hedged, 2) + '% vs 국고 ' + f(b10.ktb, 3) + '%', 'p10'],
      ['픽업이 가장 큰 만기', best.name, sg(best.pick_bp, 0) + 'bp', 'bs'],
      ['원/달러', f(x.spot, 2), '1일 ' + pl(x.d1, 2) + '% · 1년 범위 ' + f(x.pct1y, 0) + '% 위치', 'fx'],
      ['환율 변동성 3개월', f(x.rv63, 1) + '%', '연율, 일간 변화 기준', 'rv']];
    $('kpis').innerHTML = rows.map(function (r) {
      var fl2 = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl2 + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function tape() {
    var items = D.board.map(function (b) { return '<span class="it"><span class="n">' + b.name + ' 픽업</span><span class="v">' + pl(b.pick_bp, 0) + 'bp</span>환헤지 ' + f(b.hedged, 2) + '%</span>'; });
    items.push('<span class="it"><span class="n">헤지 프리미엄</span><span class="v">' + pl(D.hedge, 2) + '%p</span>CD − ' + usName() + '</span>');
    items.push('<span class="it"><span class="n">USD/KRW</span><span class="v">' + f(D.fx.spot, 2) + '</span>1년 ' + pl(D.fx.ret1y, 1) + '%</span>');
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function board() {
    $('tBd').innerHTML = '<tr><th>만기</th><th>국고채 %</th><th>미 국채 %</th><th>환헤지 %</th><th>픽업 bp</th><th>1M</th><th>1년 z</th><th>1년 백분위</th><th>비헤지 차이 bp</th><th>비헤지 손익분기</th></tr>' +
      D.board.map(function (b) {
        return '<tr data-k="' + b.T + '" style="cursor:pointer"><td class="nm">' + (b.T === S.T ? '▸ ' : '') + b.name + '</td>' + cell('k' + b.T, b.ktb, f(b.ktb, 3)) + cell('u' + b.T, b.ust, f(b.ust, 2)) +
          '<td><span class="last">' + f(b.hedged, 2) + '</span></td><td><b>' + sg(b.pick_bp, 0) + '</b></td><td>' + sg(b.pick_d1m, 0) + '</td><td>' + zs(b.pick_z) + '</td><td>' + f(b.pick_pct, 0) + '</td>' +
          '<td>' + sg(b.raw_bp, 0) + '</td><td>원화 ' + (b.be_fx >= 0 ? f(b.be_fx, 2) + '% 강세' : f(-b.be_fx, 2) + '% 약세') + '</td></tr>'; }).join('');
  }
  function curves() {
    var s = [{ name: '국고채', color: COL.acc, width: 2, data: D.board.map(function (b) { return [b.T, b.ktb]; }) },
             { name: '미 국채', color: COL.gy, width: 1.6, data: D.board.map(function (b) { return [b.T, b.ust]; }) },
             { name: '환헤지 미 국채', color: COL.cy, width: 2, dash: true, data: D.board.map(function (b) { return [b.T, b.hedged]; }) }];
    legend($('lgCv'), s);
    var Ts = D.board.map(function (b) { return b.T; });
    ch.Cv.set({ series: s, xMin: 1, xMax: 31, xTicks: function () { return Ts; }, xFmt: function (x) { return Math.round(x) + 'Y'; }, tipX: function (x) { return Math.round(x) + '년'; },
      yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return v.toFixed(3) + '%'; } });
    var gap = D.board.map(function (b) { return b.ust - b.ktb; }), avg = gap.reduce(function (a, v) { return a + v; }, 0) / gap.length;
    $('cvInfo').innerHTML = '<span class="k">곡선 사이</span><span>미 국채는 국고채보다 평균 ' + pl(avg * 100, 0) + 'bp, 헤지 프리미엄 ' + pl(D.hedge * 100, 0) + 'bp를 더하면 ' + pl((avg + D.hedge) * 100, 0) + 'bp입니다.</span>' +
      '<span class="k">' + (D.hedge < 0 ? '헤지 비용이 큰 이유' : '헤지로 더 받는 이유') + '</span><span>선물환은 두 나라 단기금리 차이만큼 할인·할증됩니다. 원화 단기금리가 ' + (D.hedge < 0 ? '낮아 달러를 팔고 원화를 받는 쪽이 그 차이를 냅니다.' : '높아 그 차이를 받습니다.') + '</span>';
  }
  function tenorSel() {
    $('smT').innerHTML = D.board.map(function (b) { return '<option value="' + b.T + '"' + (b.T === S.T ? ' selected' : '') + '>' + b.name + '</option>'; }).join('');
  }
  function sim() {
    var b = bt(S.T), xs = [], i, ds = D.fx.dist;
    for (i = -15; i <= 15; i += 0.5) xs.push(i);
    var line = function (h) { return xs.map(function (x) { return [x, ret(b, h, x)]; }); };
    var s = [{ name: '헤지 100%', color: COL.cy, width: 1.4, data: line(100) }, { name: '헤지 0%', color: COL.red, width: 1.4, data: line(0) }];
    if (S.h !== 100 && S.h !== 0) s.push({ name: '헤지 ' + S.h + '%', color: COL.mg, width: 2.4, data: line(S.h) });
    s.push({ name: '국고 ' + b.name, color: COL.acc, width: 1.6, dash: true, data: [[-15, b.ktb], [15, b.ktb]] });
    legend($('lgSm'), s);
    ch.Sm.set({ series: s, yZero: true, bands: ds ? [{ from: ds.p5, to: ds.p95, color: COL.gy, alpha: 0.12 }] : [],
      vlines: [{ x: S.fx, label: '지금 가정 ' + pl(S.fx, 1) + '%', color: COL.mg }],
      xFmt: function (x) { return pl(x, 0) + '%'; }, tipX: function (x) { return '원/달러 1년 ' + pl(x, 1) + '% (' + f(D.fx.spot * (1 + x / 100), 0) + '원)'; },
      yFmt: function (v) { return v.toFixed(0) + '%'; }, tipFmt: function (v) { return pl(v, 2) + '%'; } });
    var r = ret(b, S.h, S.fx), d = r - b.ktb, be = beFx(b, S.h), amt = S.amt;
    $('smInfo').innerHTML = '<span class="k">1년 원화 수익</span><span><span class="v">' + pl(r, 2) + '%</span> · ' + pl(amt * r, 0) + '백만원 (투자금 ' + f(amt, 0) + '억원)</span>' +
      '<span class="k">국고 ' + b.name + ' 대비</span><span>' + sg(d * 100, 0) + 'bp · ' + pl(amt * d, 0) + '백만원</span>' +
      '<span class="k">이 헤지 비율의 손익분기</span><span>' + (be == null ? '환헤지 100%는 환율과 무관합니다. 픽업 ' + pl(b.pick_bp, 0) + 'bp가 그대로 결과입니다.' :
        '원/달러가 1년 동안 ' + pl(be, 2) + '% (' + f(D.fx.spot * (1 + be / 100), 0) + '원) ' + (be >= 0 ? '이상 오르면' : '보다 덜 떨어지면') + ' 국고채보다 낫습니다.') + '</span>' +
      (ds ? '<span class="k">과거 1년 환율 움직임</span><span>하위 5% ' + pl(ds.p5, 1) + '% · 중간값 ' + pl(ds.med, 1) + '% · 상위 5% ' + pl(ds.p95, 1) + '% (' + ds.n + '개 구간)</span>' : '');
  }
  function hist() {
    var b10 = D.series.pick['10'] || [], s = [{ name: '헤지 프리미엄', color: COL.cy, width: 1.6, data: cut(pts(D.series.hedge, 100), S.rng) },
      { name: '10년 환헤지 픽업', color: COL.acc, width: 1.6, data: cut(pts(b10), S.rng) }];
    legend($('lgHp'), s);
    ch.Hp.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return pl(v, 0) + 'bp'; } });
    $('hpInfo').innerHTML = '<span class="k">헤지 프리미엄</span><span><span class="v">' + pl(D.hedge * 100, 0) + 'bp</span> 1개월 ' + sg(D.hedge_d1m, 0) + 'bp · 1년 z ' + zs(D.hedge_z) + ' · 백분위 ' + f(D.hedge_pct, 0) + '</span>';
  }
  function pick() {
    var k = String(S.pk), b = bt(S.pk), s = [{ name: b.name + ' 환헤지 픽업', color: COL.acc, width: 1.8, data: pts(D.series.pick[k]) }];
    if (S.pk === 10) s.push({ name: '10년 비헤지 금리 차이', color: COL.gy, width: 1.2, dash: true, data: pts(D.series.raw10) });
    legend($('lgPk'), s);
    ch.Pk.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return pl(v, 0) + 'bp'; } });
    $('pkInfo').innerHTML = '<span class="k">' + b.name + '</span><span><span class="v">' + pl(b.pick_bp, 0) + 'bp</span> 1년 z ' + zs(b.pick_z) + ' · ' +
      (b.pick_z == null ? '' : Math.abs(b.pick_z) >= 2 ? '지난 1년 평소 범위를 벗어났습니다.' : '지난 1년 평소 범위 안입니다.') + '</span>';
  }
  function fxp() {
    var x = D.fx, sp = pts(D.series.spot), s = [{ name: 'USD/KRW', color: COL.ink, width: 1.6, data: sp }];
    legend($('lgFx'), s.concat([{ name: '1년 범위', color: COL.gy }]));
    var x1 = sp.length ? sp[sp.length - 1][0] : 0;
    ch.Fx.set({ series: s, bands: [{ from: x1 - 365, to: x1, color: COL.gy, alpha: 0.08 }], xTicks: dateTicks, xFmt: ym, tipX: dstr,
      yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return f(v, 2) + '원'; } });
    $('fxInfo').innerHTML = '<span class="k">수익률</span><span>3개월 ' + pl(x.ret3m, 1) + '% · 1년 ' + pl(x.ret1y, 1) + '%</span>' +
      '<span class="k">1년 범위</span><span>' + f(x.lo1y, 0) + ' ~ ' + f(x.hi1y, 0) + '원, 지금은 ' + f(x.pct1y, 0) + '% 위치</span>' +
      '<span class="k">변동성</span><span>3개월 실현 ' + f(x.rv63, 1) + '%. 헤지하지 않은 달러 채권은 이 정도 환율 흔들림을 그대로 받습니다.</span>';
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function ctlText() { $('smHv').textContent = S.h + '%'; $('smFv').textContent = pl(S.fx, 1) + '%'; }
  function all() { palette(); ctlText(); kpis(); tape(); board(); curves(); tenorSel(); sim(); hist(); pick(); fxp(); status(); }

  function onCtl(e) {
    if (!e || !e.target) return;
    var t = e.target, v = parseFloat(t.value);
    if (t.id === 'smA') { S.amt = isFinite(v) ? v : 0; }
    else if (t.id === 'smT') { S.T = +t.value || 10; board(); }
    else if (t.id === 'smH') { if (!isFinite(v)) return; S.h = v; $('smHv').textContent = v + '%'; }
    else if (t.id === 'smF') { if (!isFinite(v)) return; S.fx = v; $('smFv').textContent = pl(v, 1) + '%'; }
    else return;
    sim();
  }
  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ['Cv', 'Sm', 'Hp', 'Pk', 'Fx'].forEach(function (k) { ch[k] = LabChart.make($('c' + k), {}); });
      seg('rng1', function (n) { S.rng = n; hist(); }); seg('rng2', function (n) { S.pk = n; pick(); });
      ['smA', 'smT', 'smH', 'smF'].forEach(function (id) { $(id).addEventListener('input', onCtl); $(id).addEventListener('change', onCtl); });
      $('tBd').addEventListener('click', function (e) { var r = e.target.closest('tr[data-k]'); if (!r) return; S.T = +r.getAttribute('data-k'); board(); tenorSel(); sim(); });
      $('smRst').addEventListener('click', function () { S.amt = 100; S.T = 10; S.h = 100; S.fx = 0; $('smA').value = 100; $('smH').value = 100; $('smF').value = 0; $('smHv').textContent = '100%'; $('smFv').textContent = '0%'; board(); tenorSel(); sim(); });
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
