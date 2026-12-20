/* 모니터 상태 — data/latest.json(update.py가 실행마다 씀)을 읽고 5분마다 다시 확인한다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var POLL = 300, D = null, left = POLL, mode = 'live';
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function state(t) {
    if (!t.ok && !t.last_ok) return ['실패', '#dc2626', 3];
    if (!t.ok) return ['실패 · 이전 값', '#dc2626', 3];
    if (t.stale) return ['지연', '#d97706', 2];
    if (t.warns && t.warns.length) return ['점검 경고', '#d97706', 1];
    return ['정상', '#16a34a', 0];
  }
  function badge(s) { return '<span style="display:inline-block;padding:1px 7px;border:1px solid ' + s[1] + ';color:' + s[1] + ';border-radius:3px;font-size:11px;white-space:nowrap">' + s[0] + '</span>'; }
  function link(k, t) { return window.MON_INLINE ? esc(t.title || k) : '<a href="../' + k + '/">' + esc(t.title || k) + '</a>'; }
  function age(t) {
    // 경과일은 보는 날(서울 날짜) 기준으로 다시 센다. 실행 때 저장한 age_days는 주말·휴일 동안 그대로 멈춰 있다.
    var n = t.age_days;
    if (t.data_date && /^\d{4}-\d{2}-\d{2}/.test(t.data_date)) { var k = new Date(Date.now() + 9 * 36e5).toISOString().slice(0, 10); n = Math.round((Date.parse(k) - Date.parse(t.data_date.slice(0, 10))) / 864e5); }
    return n == null || !isFinite(n) ? '—' : n <= 0 ? '오늘' : n + '일 전'; }
  function stamp(s) { return !s ? '—' : D.fixture ? '예시' : s.slice(5); }
  function render_all() {
    var keys = Object.keys(D.tools), n = [0, 0, 0, 0];
    keys.forEach(function (k) { n[state(D.tools[k])[2]]++; });
    var rows = [['정상', n[0] + '개', '전체 ' + keys.length + '개 중'], ['점검 경고', n[1] + '개', '값이 범위 밖이거나 비어 있음'], ['지연', n[2] + '개', '기준일이 오래됨'], ['실패', n[3] + '개', '이번 실행에서 오류'], ['마지막 점검', D.fixture ? '예시' : D.checked_kst.slice(5), 'KST']];
    $('kpis').innerHTML = rows.map(function (r) { return '<div class="kpi"><b>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
    keys.sort(function (a, b) { return state(D.tools[b])[2] - state(D.tools[a])[2]; });
    $('tSt').innerHTML = '<tr><th>모니터</th><th>상태</th><th>기준일</th><th>경과</th><th>마지막 성공</th><th>마지막 시도</th><th>소요</th><th>연속 실패</th><th>코드 점검</th></tr>' + keys.map(function (k) {
      var t = D.tools[k];
      return '<tr><td class="nm">' + link(k, t) + '</td><td>' + badge(state(t)) + '</td><td>' + (t.data_date || '—') + '</td><td>' + age(t) + '</td><td>' + stamp(t.last_ok) + '</td><td>' + stamp(t.last_try) +
        '</td><td>' + (t.secs == null ? '—' : t.secs.toFixed(1) + '초') + '</td><td>' + (t.fails ? '<span class="neg">' + t.fails + '회</span>' : '<span class="zero">0</span>') + '</td><td>' + (t.review ? '<span title="' + esc(t.review.note) + '">' + t.review.date.slice(5) + '</span>' : '—') + '</td></tr>'; }).join('');
    var bad = keys.filter(function (k) { var t = D.tools[k]; return (t.warns && t.warns.length) || t.err; });
    $('chk').innerHTML = bad.length ? '<div class="tw"><table><tr><th>모니터</th><th>내용</th></tr>' + bad.map(function (k) {
      var t = D.tools[k], items = (t.warns || []).slice(); if (t.err) items.unshift('실행 오류: ' + t.err);
      return '<tr><td class="nm">' + link(k, t) + '</td><td>' + items.map(esc).join('<br>') + '</td></tr>'; }).join('') + '</table></div>'
      : '<p class="note">모든 모니터의 값이 점검을 통과했습니다.</p>';
    var XS = { ok: ['일치', '#16a34a'], diff: ['불일치', '#dc2626'], same: ['값 일치 · 날짜 표기 다름', '#16a34a'], date: ['기준일 달라 비교 안 함', '#6b7280'], skip: ['값 없음', '#6b7280'] };
    var xc = D.cross || [];
    var nm = function (k) { var t = D.tools[k]; return link(k, t || { title: k }); };
    var fmt = function (v) { return v == null ? '—' : typeof v === 'number' ? (Math.abs(v) >= 100 ? v.toFixed(1) : String(+v.toFixed(4))) : esc(v); };
    $('xc').innerHTML = xc.length ? '<div class="tw"><table><tr><th>항목</th><th>모니터 A</th><th>값</th><th>모니터 B</th><th>값</th><th>판정</th></tr>' + xc.map(function (r) {
      var s = XS[r.state] || XS.skip;
      return '<tr><td class="nm">' + esc(r.label) + '</td><td>' + nm(r.a) + '<br><small class="zero">' + esc(r.da || '—') + '</small></td><td>' + fmt(r.va) +
        '</td><td>' + nm(r.b) + '<br><small class="zero">' + esc(r.db || '—') + '</small></td><td>' + fmt(r.vb) + '</td><td>' + badge(s) + '</td></tr>'; }).join('') + '</table></div>'
      : '<p class="note">대조 결과가 아직 없습니다. 다음 실행부터 기록됩니다.</p>';
    var rv = keys.filter(function (k) { return D.tools[k].review; }).sort(function (a, b) { return D.tools[b].review.date < D.tools[a].review.date ? -1 : 1; });
    $('rvw').innerHTML = rv.length ? '<div class="tw"><table><tr><th>모니터</th><th>점검일</th><th>결과</th></tr>' + rv.map(function (k) { var r = D.tools[k].review;
      return '<tr><td class="nm">' + link(k, D.tools[k]) + '</td><td>' + esc(r.date) + '</td><td>' + esc(r.note) + '</td></tr>'; }).join('') + '</table></div>'
      : '<p class="note">점검 기록이 다음 실행부터 나옵니다.</p>';
    $('sDate').textContent = D.fixture ? '예시' : D.checked_kst + ' KST'; $('sRows').textContent = keys.length + '개';
  }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var changed = !D || d.checked_kst !== D.checked_kst; D = d;
    if (changed) render_all();
    if (d.fixture) { mode = 'preview'; setLive('prev', '미리보기 · 합성 예시 데이터'); $('sAuto').textContent = ''; return; }
    var lag = (Date.now() + 9 * 36e5 - Date.parse(d.checked_kst.replace(' ', 'T') + 'Z')) / 864e5;
    if (lag > 4) setLive('err', '실행 멈춤 · 마지막 점검 뒤 ' + Math.floor(lag) + '일째');
  }
  function poll() {
    fetch('data/latest.json?t=' + Date.now(), { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { $('err').style.display = 'none'; if (mode === 'live') setLive('', 'LIVE'); render(d); })
      .catch(function (e) { setLive('err', '연결 끊김'); if (!D) { var el = $('err'); el.style.display = 'block'; el.textContent = '상태를 불러오지 못했습니다 (' + e.message + '). 5분 뒤 다시 시도합니다.'; } });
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
  window.MON_RENDER = render;
  setInterval(tick, 1000);
  if (!window.MON_INLINE) poll();
})();
