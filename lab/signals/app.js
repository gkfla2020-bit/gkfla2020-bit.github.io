/* 시그널 보드 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 색은 블로그 토큰을 따른다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, left = POLL, mode = 'live';
  var TOOL = { 'ktb-curve': '국고채 커브', 'cross-asset': '크로스에셋', 'kr-macro': '한국 거시', 'us-rates': '미국 금리', fx: '환율', money: '단기자금·신용', 'us-liquidity': '달러 유동성', 'bank-rates': '예대금리', 'kr-equity': '증시 수급', 'ktb-rv': '국고채 상대가치', 'ust-rv': '미 국채 상대가치', hedge: '환헤지', policy: '기준금리 경로', regime: '커브 국면', credit: '크레딧', 'covered-call': '커버드콜' };
  var LV = { alert: ['경보', '#dc2626'], watch: ['주의', '#d97706'], info: ['참고', 'var(--text-faint)'] };
  function f(v, n) { return v == null || !isFinite(v) ? '—' : (+v).toLocaleString('en-US', { minimumFractionDigits: n, maximumFractionDigits: n }); }
  function val(c) { if (c.value == null) return '—'; var n = Math.abs(c.value) >= 100 || c.unit === '일' || c.unit === '백분위' ? 0 : c.unit === '%' || c.unit === '%p' ? 2 : 1; return f(c.value, n) + (c.unit && c.unit !== '백분위' ? ' ' + c.unit : c.unit === '백분위' ? ' 백분위' : ''); }
  function badge(l) { return '<span style="display:inline-block;min-width:34px;padding:1px 6px;border:1px solid ' + LV[l][1] + ';color:' + LV[l][1] + ';border-radius:3px;font-size:11px;text-align:center">' + LV[l][0] + '</span>'; }
  function days(a, b) { return Math.round((Date.parse(b) - Date.parse(a)) / 864e5); }
  function link(t) { var n = TOOL[t] || t; return window.MON_INLINE ? n : '<a href="' + ['..', t, ''].join('/') + '">' + n + '</a>'; }  // 미리보기에는 다른 페이지가 없다
  function cell(key, v, html) { var c = prevVals[key] !== undefined && prevVals[key] !== v; prevVals[key] = v; return '<td class="' + (c ? 'flash' : '') + '">' + html + '</td>'; }

  function tape() {
    var items = D.active.length ? D.active.map(function (c) { return '<span class="it"><span class="n">' + LV[c.level][0] + '</span><span class="v">' + c.title + '</span>' + val(c) + '</span>'; })
      : ['<span class="it"><span class="n">신호</span><span class="v">켜진 조건 없음</span></span>'];
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function kpis() {
    var s = D.summary, live = Object.keys(D.cover).filter(function (t) { return D.cover[t].ok; }).length;
    var rows = [['켜진 조건', s.n_on + '개', '전체 ' + D.n_checks + '개 중', 'on'], ['경보', s.n_alert + '개', '빨강 단계', 'al'], ['오늘 새로 켜짐', s.n_new + '개', s.top ? '맨 위: ' + s.top : '', 'nw'],
                ['점검한 조건', D.n_live + '개', '자료 없는 조건 ' + (D.n_checks - D.n_live) + '개', 'lv'], ['자료 있는 모니터', live + '개', '전체 ' + Object.keys(D.cover).length + '개', 'cv']];
    $('kpis').innerHTML = rows.map(function (r) {
      var fl = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function active() {
    if (!D.active.length) { $('act').innerHTML = '<p class="note">지금 켜진 조건이 없습니다. 아래 표에서 각 조건이 기준까지 얼마나 남았는지 볼 수 있습니다.</p>'; return; }
    $('act').innerHTML = '<div class="tw"><table><tr><th>단계</th><th>조건</th><th>지금 값</th><th>기준</th><th>켜진 지</th><th>모니터</th></tr>' + D.active.map(function (c) {
      var d = c.since ? days(c.since, D.date) : null;
      return '<tr><td>' + badge(c.level) + '</td><td class="nm">' + c.title + (c.new ? ' <span class="pos">새로</span>' : '') + '</td>' + cell('a' + c.id, c.value, '<span class="last">' + val(c) + '</span>') +
        '<td>' + c.rule + '</td><td>' + (d == null ? '—' : d === 0 ? '오늘' : d + '일째') + '</td><td>' + link(c.tool) + '</td></tr>'; }).join('') + '</table></div>';
  }
  function cover() {
    $('tCov').innerHTML = '<tr><th>모니터</th><th>기준일</th><th>계산</th></tr>' + Object.keys(D.cover).map(function (t) {
      var c = D.cover[t];
      return '<tr><td class="nm">' + link(t) + '</td><td>' + (c.ok ? c.date || '—' : '<span class="zero">자료 없음</span>') + '</td><td>' + (c.gen === 'fixture' ? '예시' : c.gen ? c.gen.slice(5) : '—') + '</td></tr>'; }).join('');
  }
  function all() {
    var prev = null;
    $('tAll').innerHTML = '<tr><th>모니터</th><th>단계</th><th>조건</th><th>기준</th><th>지금 값</th><th>상태</th><th>기준일</th></tr>' + D.checks.map(function (c) {
      var t = c.tool !== prev ? link(c.tool) : ''; prev = c.tool;
      var st = c.missing ? '<span class="zero">자료 없음</span>' : c.on ? '<b style="color:' + LV[c.level][1] + '">켜짐</b>' : '<span class="zero">꺼짐</span>';
      return '<tr><td class="nm">' + t + '</td><td>' + badge(c.level) + '</td><td class="nm">' + c.title + '</td><td>' + c.rule + '</td>' + cell('c' + c.id, c.value, val(c)) + '<td>' + st + '</td><td>' + (c.asof || '—') + '</td></tr>'; }).join('');
  }
  function log() {
    $('tLog').innerHTML = D.log.length ? '<tr><th>시각</th><th>조건</th><th>변화</th><th>그때 값</th><th>비고</th></tr>' + D.log.map(function (e) {
      return '<tr><td>' + (e.t === 'fixture' ? '예시' : e.t) + '</td><td class="nm">' + e.title + '</td><td>' + (e.ev === '켜짐' ? '<span class="neg">켜짐</span>' : '<span class="pos">꺼짐</span>') + '</td><td>' + (e.v == null ? '—' : e.v) + '</td><td>' + (e.from ? e.from + '부터 이어진 신호' : '') + '</td></tr>'; }).join('')
      : '<tr><td class="nm">아직 기록이 없습니다</td></tr>';
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_checks + '개'; }
  function render_all() { palette(); kpis(); tape(); active(); cover(); all(); log(); status(); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (changed) render_all();
    var lag = (Date.now() + 9 * 36e5) / 864e5 - Date.parse(D.date) / 864e5;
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
    var n = +e.key; if (n >= 1 && n <= 4) { var p = $('p' + n); if (!p) return; p.scrollIntoView({ behavior: 'smooth', block: 'center' });
      [].forEach.call(document.querySelectorAll('.card'), function (x) { x.classList.toggle('focus', x === p); }); }
  });
  document.addEventListener('visibilitychange', function () { if (!document.hidden && mode === 'live' && !window.MON_INLINE && left < POLL - 30) poll(); });
  $('theme').addEventListener('click', function () { var r = document.documentElement, nx = r.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'; r.setAttribute('data-theme', nx); try { localStorage.setItem('theme', nx); } catch (e) {} });
  new MutationObserver(function () { if (D) render_all(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  window.MON_RENDER = render;
  setInterval(tick, 1000);
  if (!window.MON_INLINE) poll();
})();
