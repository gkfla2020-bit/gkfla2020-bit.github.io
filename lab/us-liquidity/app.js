/* 미국 달러 유동성 모니터 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, N = { co: 260, rp: 260, rr: 9999, vo: 260 }, left = POLL, mode = 'live';
  var SHORT = { SOFR: 'SOFR', EFFR: 'EFFR', OBFR: 'OBFR', TGCR: 'TGCR', BGCR: 'BGCR' };
  var LC = function () { return { SOFR: COL.red, EFFR: COL.ink, OBFR: COL.gy, TGCR: COL.acc, BGCR: COL.cy }; };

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
  function rangeAt() { return D.range.length ? D.range[D.range.length - 1] : null; }
  function lastDay() { return day(D.date); }
  function cut(a, n) { if (n >= 9999 || !a.length) return a; var x0 = lastDay() - n * 7 / 5; return a.filter(function (p) { return day(p[0]) >= x0; }); }
  function pts(a) { return a.map(function (p) { return [day(p[0]), p[1]]; }); }
  function bn(v) { return v == null ? '—' : v >= 1000 ? '$' + f(v / 1000, 2) + 'T' : '$' + f(v, v < 10 ? 1 : 0) + 'B'; }

  function tape() {
    var items = D.board.map(function (b) { return '<span class="it"><span class="n">' + SHORT[b.key] + '</span><span class="v">' + f(b.last, 2) + '</span>' + sg(b.chg['1d'], 0) + 'bp</span>'; });
    var r = rangeAt(); if (r) items.unshift('<span class="it"><span class="n">FFR 범위</span><span class="v">' + f(r[1], 2) + '–' + f(r[2], 2) + '</span></span>');
    if (D.rrp) items.push('<span class="it"><span class="n">ON RRP</span><span class="v">' + bn(D.rrp.last) + '</span></span>');
    if (D.soma) items.push('<span class="it"><span class="n">SOMA</span><span class="v">$' + f(D.soma.last.total / 1000, 2) + 'T</span></span>');
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function kpis() {
    var s = B('SOFR'), e = B('EFFR'), r = rangeAt(), sp = D.spreads, rows = [];
    if (r) rows.push(['정책금리 범위', f(r[1], 2) + '–' + f(r[2], 2) + '%', D.range.length > 1 ? '범위 시작 ' + firstOfRange() : '', 'rg']);
    if (s) rows.push(['SOFR', f(s.last, 2) + '%', '범위 위치 ' + (s.pos == null ? '—' : Math.round(s.pos)) + ' · 1개월 ' + sg(s.chg['1m'], 0) + 'bp', 'so']);
    if (e) rows.push(['연방기금 실효', f(e.last, 2) + '%', '범위 위치 ' + (e.pos == null ? '—' : Math.round(e.pos)), 'ef']);
    if (sp.sofr_effr) rows.push(['SOFR − EFFR', sg(sp.sofr_effr.last, 0) + 'bp', '1개월 평균 ' + f(sp.sofr_effr.avg1m, 1) + 'bp', 'se']);
    if (D.rrp) rows.push(['역레포 잔액', bn(D.rrp.last), '1년 ' + sg(D.rrp['1y'], 0) + 'B', 'rr']);
    if (D.soma) rows.push(['연준 보유자산', '$' + f(D.soma.last.total / 1000, 2) + 'T', D.soma.pace_m == null ? '' : '최근 13주 월 ' + sg(D.soma.pace_m, 0) + 'B', 'sm']);
    $('kpis').innerHTML = rows.slice(0, 6).map(function (r) {
      var fl = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function firstOfRange() { var r = D.range, last = r[r.length - 1], i = r.length - 1; while (i > 0 && r[i - 1][1] === last[1] && r[i - 1][2] === last[2]) i--; return r[i][0]; }
  function board() {
    var r = D.refs, hs = [['1d', '1D'], ['1w', '1W'], ['1m', '1M'], ['3m', '3M'], ['1y', '1Y']], lc = LC();
    $('tMon').innerHTML = '<tr><th>금리</th><th>기준일</th><th>값</th>' + hs.map(function (h) { return '<th title="기준일 ' + (r[h[0]] || '전 영업일') + '">' + h[1] + '</th>'; }).join('') +
      '<th>범위 위치</th><th>거래량</th></tr>' +
      D.board.map(function (b) {
        var pos = b.pos == null ? null : Math.max(0, Math.min(100, b.pos));
        var bar = pos == null ? '—' : '<span class="rng" role="img" aria-label="정책금리 범위 안 ' + Math.round(b.pos) + '% 위치"><i style="left:' + Math.round(pos) + '%;background:' + lc[b.key] + '"></i></span>' + Math.round(b.pos);
        return '<tr><td class="nm" title="' + b.name + '">' + b.name + '</td><td>' + b.date.slice(5) + '</td>' + cell('b' + b.key, b.last, '<span class="last">' + f(b.last, 2) + '</span>') +
          hs.map(function (h) { return '<td>' + sg(b.chg[h[0]], 0) + '</td>'; }).join('') + '<td>' + bar + '</td><td>' + (b.vol == null ? '—' : f(b.vol, 0)) + '</td></tr>'; }).join('');
  }
  function corridor() {
    var lc = LC(), s = [];
    var rg = cut(D.range.map(function (p) { return [p[0], p[1], p[2]]; }), N.co);
    s.push({ name: '범위 상단', color: COL.gy, width: 1, dash: [4, 4], data: rg.map(function (p) { return [day(p[0]), p[2]]; }) });
    s.push({ name: '범위 하단', color: COL.gy, width: 1, dash: [4, 4], data: rg.map(function (p) { return [day(p[0]), p[1]]; }) });
    if (D.dist.length) s.push({ name: 'SOFR 99%', color: COL.red, width: 1, dash: [2, 3], data: pts(cut(D.dist.map(function (p) { return [p[0], p[4]]; }), N.co)) });
    ['EFFR', 'TGCR', 'SOFR'].forEach(function (k) { if (D.series[k]) s.push({ name: SHORT[k], color: lc[k], width: k === 'SOFR' ? 1.9 : 1.3, data: pts(cut(D.series[k], N.co)) }); });
    legend($('lgCo'), s.filter(function (x) { return x.name !== '범위 하단'; }).map(function (x) { return x.name === '범위 상단' ? { name: '정책금리 범위', color: COL.gy, dash: true } : x; }));
    ch.co.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return v.toFixed(2) + '%'; } });
  }
  function spreads() {
    var keys = Object.keys(D.spreads);
    $('tSp').innerHTML = '<tr><th>스프레드</th><th>bp</th><th>1M 평균</th><th>백분위</th></tr>' + keys.map(function (k) {
      var s = D.spreads[k];
      return '<tr><td class="nm" title="' + s.what + ' · 이력 최고 ' + f(s.max, 0) + 'bp (' + s.max_date + ')">' + s.name + '</td>' + cell('s' + k, s.last, '<span class="last">' + f(s.last, 0) + '</span>') +
        '<td>' + f(s.avg1m, 1) + '</td><td>' + Math.round(s.pct) + '</td></tr>'; }).join('');
    var a = D.spreads.sofr_lo;
    $('spNote').textContent = a ? '백분위는 받은 이력 전체 기준입니다. SOFR는 지금 범위 하단보다 ' + f(a.last, 0) + 'bp 위, 이력의 ' + Math.round(a.pct) + '백분위입니다. 레포 금리가 하단(역레포 금리)에서 멀어질수록 시중 여윳돈이 줄었다는 뜻입니다.' : '';
  }
  function pressure() {
    var c = { sofr_effr: COL.red, sofr_lo: COL.acc };
    var s = ['sofr_lo', 'sofr_effr'].filter(function (k) { return D.spreads[k]; }).map(function (k) { return { name: D.spreads[k].name, color: c[k], width: 1.6, data: pts(cut(D.spreads[k].series, N.rp)) }; });
    legend($('lgRp'), s);
    ch.rp.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(0) + 'bp'; } });
    $('tSpk').innerHTML = D.spikes.length ? '<tr><th>최근 90일 SOFR가 튄 날</th><th>하단 위 bp</th><th>평소 대비</th><th>월말·월초</th></tr>' + D.spikes.map(function (x) {
      return '<tr><td class="nm">' + x.date + '</td><td>' + f(x.bp, 0) + '</td><td>' + sg(x.over, 0) + '</td><td>' + (x.eom ? '예' : '아니요') + '</td></tr>'; }).join('') : '';
  }
  function rrp() {
    var a = D.rrp, b = D.repo, s = [];
    if (a) s.push({ name: 'ON RRP', color: COL.acc, width: 1.7, data: pts(cut(a.series, N.rr)) });
    if (b) s.push({ name: '상설레포', color: COL.red, width: 1.5, data: pts(cut(b.series, N.rr)) });
    legend($('lgRr'), s);
    ch.rr.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v >= 1000 ? (v / 1000).toFixed(1) + 'T' : v.toFixed(0); }, tipFmt: function (v) { return bn(v); } });
    if (!a) { $('rrInfo').innerHTML = '<span class="k">역레포 자료를 아직 받지 못했습니다</span><span></span>'; return; }
    $('rrInfo').innerHTML = '<span class="k">역레포 ' + a.date + '</span><span><span class="v">' + bn(a.last) + '</span> 1개월 ' + sg(a['1m'], 1) + 'B · 1년 ' + sg(a['1y'], 0) + 'B</span>' +
      '<span class="k">이력 최고</span><span>' + bn(a.peak) + ' (' + a.peak_date + ') 대비 ' + (a.last / a.peak < .01 ? '1% 미만' : Math.round(a.last / a.peak * 100) + '%') + '</span>' +
      (b ? '<span class="k">상설레포 90일</span><span>' + b.used90 + '일 이용 · 최대 $' + f(b.max90, 1) + 'B</span>' : '');
  }
  function soma() {
    var S = D.soma; if (!S) { ch.so.set({ series: [] }); $('soInfo').innerHTML = '<span class="k">보유자산 자료를 아직 받지 못했습니다</span><span></span>'; return; }
    var c = { total: COL.ink, notesbonds: COL.acc, mbs: COL.cy, bills: COL.tl, tips: COL.mg };
    var s = ['total', 'notesbonds', 'mbs', 'bills'].filter(function (k) { return S.series[k] && S.series[k].length; }).map(function (k) { return { name: S.names[k], color: c[k], width: k === 'total' ? 1.9 : 1.3, data: pts(S.series[k]) }; });
    legend($('lgSo'), s);
    ch.so.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return (v / 1000).toFixed(1) + 'T'; }, tipFmt: function (v) { return '$' + f(v, 0) + 'B'; } });
    var w = S.chg['13w'] || {};
    $('soInfo').innerHTML = '<span class="k">' + S.date + '</span><span>합계 <span class="v">$' + f(S.last.total / 1000, 2) + 'T</span> · 최고 $' + f(S.peak[0] / 1000, 2) + 'T (' + S.peak[1] + ')</span>' +
      '<span class="k">최근 13주</span><span>합계 ' + sg(w.total, 0) + 'B · 국채 ' + sg((w.notesbonds || 0) + (w.bills || 0) + (w.tips || 0) + (w.frn || 0), 0) + 'B · MBS ' + sg(w.mbs, 0) + 'B</span>' +
      '<span class="k">속도</span><span>' + (S.pace_m == null ? '—' : (Math.abs(S.pace_m) < 5 ? '보유자산이 거의 그대로입니다.' : '한 달에 약 $' + f(Math.abs(S.pace_m), 0) + 'B씩 ' + (S.pace_m < 0 ? '줄고' : '늘고') + ' 있습니다.')) + '</span>';
  }
  function volume() {
    var c = { SOFR: COL.red, TGCR: COL.acc, EFFR: COL.ink };
    var s = ['SOFR', 'TGCR', 'EFFR'].filter(function (k) { return D.vols[k] && D.vols[k].length; }).map(function (k) { return { name: SHORT[k], color: c[k], width: 1.5, data: pts(cut(D.vols[k], N.vo)) }; });
    legend($('lgVo'), s);
    ch.vo.set({ series: s, yZero: true, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v >= 1000 ? (v / 1000).toFixed(1) + 'T' : v.toFixed(0); }, tipFmt: function (v) { return '$' + f(v, 0) + 'B'; } });
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function all() { palette(); kpis(); tape(); board(); corridor(); spreads(); pressure(); rrp(); soma(); volume(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ch.co = LabChart.make($('cCo'), {}); ch.rp = LabChart.make($('cRp'), {}); ch.rr = LabChart.make($('cRr'), {}); ch.so = LabChart.make($('cSo'), {}); ch.vo = LabChart.make($('cVo'), {});
      seg('rng1', function (n) { N.co = n; corridor(); }); seg('rng2', function (n) { N.rp = n; pressure(); }); seg('rng3', function (n) { N.rr = n; rrp(); }); seg('rng4', function (n) { N.vo = n; volume(); });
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
