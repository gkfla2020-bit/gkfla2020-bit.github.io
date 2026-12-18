/* 국고채 금리 시나리오 손익 — data/latest.json(오늘 곡선·충격 재료)을 읽고 5분마다 새 값이 있는지 확인한다. 손익 계산은 브라우저 안에서만 한다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488', grn: '#16a34a' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, left = POLL, mode = 'live', KEY = 'ktbScenBook';
  var S = { mode: 1, par: 25, pc: 0, sig: 2, hid: null, book: null };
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
  function example() { return { ktb3: 100, ktb10: 50, ktb30: -20 }; }
  function save() { try { localStorage.setItem(KEY, JSON.stringify(S.book)); } catch (e) {} }
  function loadBook() { try { var v = JSON.parse(localStorage.getItem(KEY) || 'null'); if (v && typeof v === 'object') return v; } catch (e) {} return example(); }
  function mil(v) { return v == null || !isFinite(v) ? '—' : (v > 0 ? '+' : '') + Math.round(v).toLocaleString('en-US'); }
  function smil(v) { if (v == null || !isFinite(v)) return '<span class="zero">—</span>'; return '<span class="' + (v > 0.5 ? 'pos' : v < -0.5 ? 'neg' : 'zero') + '">' + mil(v) + '</span>'; }
  function face(k) { var v = +S.book[k]; return isFinite(v) ? v : 0; }
  function PCS() { return D.scenarios.filter(function (s) { return s.kind === 'pc'; }); }
  function HS() { return D.scenarios.filter(function (s) { return s.kind === 'hist'; }); }
  function vec(spec) {
    var n = D.tenors.length;
    if (spec.t === 'p') return D.tenors.map(function () { return spec.bp; });
    if (spec.t === 'pc') { var s = PCS()[spec.i]; return s ? s.shock.map(function (v) { return v * spec.sig; }) : D.tenors.map(function () { return 0; }); }
    var h = null; HS().forEach(function (x) { if (x.id === spec.id) h = x; }); return h ? h.shock.slice(0, n) : D.tenors.map(function () { return 0; });
  }
  function cur() { return S.mode === 1 ? { t: 'p', bp: S.par } : S.mode === 2 ? { t: 'pc', i: S.pc, sig: S.sig } : { t: 'h', id: S.hid }; }
  function label(spec) {
    if (spec.t === 'p') return '평행 ' + (spec.bp > 0 ? '+' : '') + spec.bp + 'bp';
    if (spec.t === 'pc') { var s = PCS()[spec.i]; return (s ? s.name : '주성분') + ' ' + (spec.sig > 0 ? '+' : '') + spec.sig + 'σ'; }
    var h = null; HS().forEach(function (x) { if (x.id === spec.id) h = x; }); return h ? h.name : '과거 국면';
  }
  function pnl(dy) {
    var rows = D.tenors.map(function (t, i) { var F = face(t.key), d = dy[i] * 1e-4, px = F * (-t.mod * d + 0.5 * t.conv * d * d) * 100, cy = F * ((t.y - D.fund) / 100 / 12) * 100;
      return { t: t, F: F, dy: dy[i], px: px, cy: cy, dv: F * t.dv01 / 1e4 }; });
    var tot = rows.reduce(function (a, r) { a.px += r.px; a.cy += r.cy; a.dv += r.dv; a.F += r.F; return a; }, { px: 0, cy: 0, dv: 0, F: 0 });
    return { rows: rows, tot: tot };
  }
  function stressList() {
    var L = [];
    [-100, -50, -25, 25, 50, 100].forEach(function (b) { L.push({ t: 'p', bp: b }); });
    PCS().forEach(function (s, i) { L.push({ t: 'pc', i: i, sig: 2 }); L.push({ t: 'pc', i: i, sig: -2 }); });
    HS().forEach(function (h) { L.push({ t: 'h', id: h.id }); });
    return L;
  }
  function keyOf(s) { return s.t === 'p' ? 'p:' + s.bp : s.t === 'pc' ? 'pc:' + s.i + ':' + s.sig : 'h:' + s.id; }
  function pickStress(k) {
    var a = k.split(':');
    if (a[0] === 'p') { S.mode = 1; S.par = +a[1]; } else if (a[0] === 'pc') { S.mode = 2; S.pc = +a[1]; S.sig = +a[2]; } else { S.mode = 3; S.hid = a[1]; }
    [].forEach.call($('rng1').children || [], function (x) { if (x.classList) x.classList.toggle('on', +x.dataset.n === S.mode); });
    controls(); recalc();
  }
  function controls() {
    var h = '';
    if (S.mode === 1) h = '<span>평행 이동</span><input type="range" id="scR" min="-150" max="150" step="5" value="' + S.par + '" aria-label="평행 이동 bp"><b id="scV">' + (S.par > 0 ? '+' : '') + S.par + 'bp</b>';
    else if (S.mode === 2) h = '<select class="in" id="scP" aria-label="주성분 고르기">' + PCS().map(function (s, i) { return '<option value="' + i + '"' + (i === S.pc ? ' selected' : '') + '>' + s.name + '</option>'; }).join('') + '</select>' +
      '<input type="range" id="scR" min="-3" max="3" step="0.5" value="' + S.sig + '" aria-label="주성분 충격 크기 σ"><b id="scV">' + (S.sig > 0 ? '+' : '') + S.sig + 'σ</b>';
    else { if (!S.hid && HS().length) S.hid = HS()[0].id; h = '<select class="in" id="scH" aria-label="과거 국면 고르기">' + HS().map(function (x) { return '<option value="' + x.id + '"' + (x.id === S.hid ? ' selected' : '') + '>' + x.name + ' (' + x.from + '→' + x.to + ')</option>'; }).join('') + '</select>'; }
    $('ctl').innerHTML = h;
  }
  function onCtl(e) {
    if (!e || !e.target) return;
    var t = e.target, id = t.id, v = t.value;
    if (id === 'scR') { var x = parseFloat(v); if (!isFinite(x)) return; if (S.mode === 1) S.par = x; else S.sig = x; var b = $('scV'); if (b) b.textContent = (x > 0 ? '+' : '') + x + (S.mode === 1 ? 'bp' : 'σ'); }
    else if (id === 'scP') S.pc = +v || 0; else if (id === 'scH') S.hid = v; else return;
    recalc();
  }
  function book() {
    $('tBk').innerHTML = '<tr><th>만기</th><th>금리 %</th><th>수정 D</th><th>보유 액면</th><th>DV01 만원</th></tr>' + D.tenors.map(function (t) {
      return '<tr><td class="nm">국고 ' + t.name + '</td>' + cell('y' + t.key, t.y, '<span class="last">' + f(t.y, 3) + '</span>') + '<td>' + f(t.mod, 2) + '</td>' +
        '<td><input class="in" type="number" step="10" data-k="' + t.key + '" value="' + (face(t.key) || '') + '" placeholder="0" aria-label="국고 ' + t.name + ' 보유 액면 억원"></td><td id="dv_' + t.key + '">' + f(face(t.key) * t.dv01 / 1e4, 1) + '</td></tr>'; }).join('');
  }
  function bookInfo(P) {
    var t = P.tot;
    $('bkInfo').innerHTML = '<span class="k">순 액면</span><span><span class="v">' + f(t.F, 0) + '억원</span></span>' +
      '<span class="k">DV01 합계</span><span><span class="v">' + f(t.dv, 1) + '만원</span> 모든 만기 금리가 1bp 오를 때 잃는 돈입니다.</span>';
    P.rows.forEach(function (r) { var el = $('dv_' + r.t.key); if (el) el.textContent = f(r.dv, 1); });
  }
  function scenario(dy, spec) {
    var lab = D.tenors.map(function (t) { return t.name; });
    var s = [{ name: label(spec), color: COL.mg, bar: true, data: dy.map(function (v, i) { return [i, v]; }) }];
    legend($('lgSc'), s);
    ch.Sc.set({ series: s, yZero: true, xMin: -0.6, xMax: dy.length - 0.4, xTicks: function () { return lab.map(function (x, i) { return i; }); }, xFmt: function (x) { return lab[Math.round(x)] || ''; },
      tipX: function (x) { return '국고 ' + (lab[Math.round(x)] || ''); }, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return (v > 0 ? '+' : '') + v.toFixed(1) + 'bp'; } });
    var info = '';
    if (spec.t === 'p') info = '<span class="k">크기 참고</span><span>국고 10년의 1개월 변화 표준편차는 ' + f(D.sd10_1m, 1) + 'bp입니다.</span>';
    else if (spec.t === 'pc') { var p = PCS()[spec.i]; info = p ? '<span class="k">' + p.name + '</span><span>최근 1년 일간 변화의 ' + f(p.explained * 100, 0) + '%를 설명합니다. 1σ는 1개월 기준 점수 ' + f(p.sd1m_bp, 1) + '이고, 만기마다 실린 정도가 다릅니다. ' + (D.pca_from ? D.pca_from + '부터 계산.' : '') + '</span>' : ''; }
    else { var h = null; HS().forEach(function (x) { if (x.id === spec.id) h = x; }); info = h ? '<span class="k">기간</span><span>' + h.from + ' → ' + h.to + ' 동안 실제로 움직인 만큼을 오늘 곡선에 그대로 더했습니다.</span>' : ''; }
    $('scInfo').innerHTML = info || '<span class="k">시나리오 재료가 없습니다</span><span></span>';
  }
  function result(P, spec) {
    var lab = D.tenors.map(function (t) { return t.name; }), on = P.rows.filter(function (r) { return r.F; });
    $('tPl').innerHTML = '<tr><th>만기</th><th>액면 억원</th><th>Δ금리 bp</th><th>가격 손익</th><th>1M 캐리</th><th>합계</th></tr>' +
      (on.length ? on.map(function (r) { return '<tr><td class="nm">국고 ' + r.t.name + '</td><td>' + f(r.F, 0) + '</td><td>' + sg(r.dy, 1) + '</td><td>' + smil(r.px) + '</td><td>' + smil(r.cy) + '</td><td><b>' + smil(r.px + r.cy) + '</b></td></tr>'; }).join('')
        : '<tr><td class="nm" colspan="6">§1에 보유 액면을 넣으면 손익을 계산합니다</td></tr>') +
      '<tr><td class="nm"><b>합계</b></td><td>' + f(P.tot.F, 0) + '</td><td></td><td><b>' + smil(P.tot.px) + '</b></td><td>' + smil(P.tot.cy) + '</td><td><b>' + smil(P.tot.px + P.tot.cy) + '</b></td></tr>';
    var s = [{ name: '가격 손익', color: COL.acc, bar: true, data: P.rows.map(function (r, i) { return [i - 0.17, r.px]; }) },
             { name: '1M 캐리', color: COL.cy, bar: true, data: P.rows.map(function (r, i) { return [i + 0.17, r.cy]; }) }];
    legend($('lgPl'), s);
    ch.Pl.set({ series: s, yZero: true, xMin: -0.6, xMax: P.rows.length - 0.4, xTicks: function () { return lab.map(function (x, i) { return i; }); }, xFmt: function (x) { return lab[Math.round(x)] || ''; },
      tipX: function (x) { return '국고 ' + (lab[Math.round(x)] || ''); }, yFmt: function (v) { return Math.round(v).toLocaleString('en-US'); }, tipFmt: function (v) { return mil(v) + '백만원'; } });
  }
  function stress() {
    var L = stressList(), ck = keyOf(cur());
    var R = L.map(function (s) { return { s: s, v: pnl(vec(s)).tot.px }; });
    $('tSt').innerHTML = '<tr><th>시나리오</th><th>가격 손익</th></tr>' + R.map(function (r) { var k = keyOf(r.s);
      return '<tr data-k="' + k + '" style="cursor:pointer"><td class="nm">' + (k === ck ? '▸ ' : '') + label(r.s) + '</td><td>' + smil(r.v) + '</td></tr>'; }).join('');
    return R;
  }
  function kpis(P, R) {
    var w = null, b = null; R.forEach(function (r) { if (!w || r.v < w.v) w = r; if (!b || r.v > b.v) b = r; });
    var spec = cur(), rows = [
      ['지금 시나리오 손익', smil(P.tot.px + P.tot.cy), label(spec) + ' · 백만원, 1M 캐리 포함', 'now'],
      ['DV01 합계', f(P.tot.dv, 1) + '만원', '1bp 평행 상승 때 손실', 'dv'],
      ['순 액면', f(P.tot.F, 0) + '억원', '매도는 음수', 'fc'],
      ['최악 시나리오', w ? smil(w.v) : '—', w ? label(w.s) : '', 'w'],
      ['최선 시나리오', b ? smil(b.v) : '—', b ? label(b.s) : '', 'b'],
      ['조달금리', f(D.fund, 3) + '%', (D.fund_key === 'cd91' ? 'CD 91일' : '콜 1일') + ' · ' + D.date, 'fd']];
    $('kpis').innerHTML = rows.map(function (r) {
      var fl2 = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl2 + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function tape() {
    var items = D.tenors.map(function (t) { return '<span class="it"><span class="n">국고 ' + t.name + '</span><span class="v">' + f(t.y, 3) + '</span>D ' + f(t.mod, 2) + '</span>'; });
    PCS().forEach(function (s) { items.push('<span class="it"><span class="n">' + s.name + '</span><span class="v">' + f(s.explained * 100, 0) + '%</span>설명력</span>'); });
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function recalc(keepBook) {
    if (!D) return;
    var spec = cur(), dy = vec(spec), P = pnl(dy);
    scenario(dy, spec); result(P, spec); bookInfo(P); var R = stress(); kpis(P, R);
  }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function all() { palette(); if (!S.book) S.book = loadBook(); tape(); book(); controls(); recalc(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ch.Sc = LabChart.make($('cSc'), {}); ch.Pl = LabChart.make($('cPl'), {});
      seg('rng1', function (n) { S.mode = n; controls(); recalc(); });
      $('tBk').addEventListener('input', function (e) { var k = e.target && e.target.getAttribute && e.target.getAttribute('data-k'); if (!k) return; var v = parseFloat(e.target.value); S.book[k] = isFinite(v) ? v : 0; save(); recalc(true); });
      $('ctl').addEventListener('input', onCtl); $('ctl').addEventListener('change', onCtl);
      $('tSt').addEventListener('click', function (e) { var r = e.target.closest('tr[data-k]'); if (r) pickStress(r.getAttribute('data-k')); });
      $('bkEx').addEventListener('click', function () { S.book = example(); save(); book(); recalc(); });
      $('bkClr').addEventListener('click', function () { S.book = {}; save(); book(); recalc(); });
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
    var n = +e.key; if (n >= 1 && n <= 4) { var p = $('p' + n); if (!p) return; p.scrollIntoView({ behavior: 'smooth', block: 'center' });
      [].forEach.call(document.querySelectorAll('.card'), function (x) { x.classList.toggle('focus', x === p); }); }
  });
  document.addEventListener('visibilitychange', function () { if (!document.hidden && mode === 'live' && !window.MON_INLINE && left < POLL - 30) poll(); });
  $('theme').addEventListener('click', function () { var r = document.documentElement, nx = r.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'; r.setAttribute('data-theme', nx); try { localStorage.setItem('theme', nx); } catch (e) {} });
  new MutationObserver(function () { if (D) all(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  window.MON_RENDER = render;
  setInterval(tick, 1000);
  if (!window.MON_INLINE) poll();
})();
