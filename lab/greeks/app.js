/* 옵션 그릭스 시뮬레이터 — data/latest.json(코스피·실현 변동성·CD 금리)을 읽고 5분마다 새 값이 있는지 확인한다. 옵션 계산은 브라우저 안에서 블랙-숄즈로 한다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() { var c = LabChart.css; COL = { acc: c('--accent', '#2563eb'), cy: '#f59e0b', ink: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), red: '#dc2626', tl: '#0d9488' }; }
  var POLL = 300, D = null, prevVals = {}, ch = {}, left = POLL, mode = 'live';
  var S = { s: 0, w: 5, T: 30, vol: 20, q: 1.5, g: 0 };
  var STR = [
    { name: '콜 매수', legs: [['C', 1, 0]] }, { name: '풋 매수', legs: [['P', 1, 0]] },
    { name: '스트래들 매수', legs: [['C', 1, 0], ['P', 1, 0]] }, { name: '스트랭글 매수', legs: [['C', 1, 1], ['P', 1, -1]] },
    { name: '스트래들 매도', legs: [['C', -1, 0], ['P', -1, 0]] },
    { name: '불 콜 스프레드', legs: [['C', 1, 0], ['C', -1, 1]] }, { name: '베어 풋 스프레드', legs: [['P', 1, 0], ['P', -1, -1]] },
    { name: '콜 버터플라이', legs: [['C', 1, -1], ['C', -2, 0], ['C', 1, 1]] },
    { name: '아이언 콘도르 매도', legs: [['P', 1, -2], ['P', -1, -1], ['C', -1, 1], ['C', 1, 2]] },
    { name: '커버드 콜', legs: [['S', 1, 0], ['C', -1, 1]] }, { name: '칼라(지수+풋 매수+콜 매도)', legs: [['S', 1, 0], ['P', 1, -1], ['C', -1, 1]] }];
  var TN = { C: '콜', P: '풋', S: '지수' };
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
  function N(x) { var t = 1 / (1 + 0.2316419 * Math.abs(x)), d = 0.3989423 * Math.exp(-x * x / 2), p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274)))); return x > 0 ? 1 - p : p; }
  function n(x) { return 0.3989422804 * Math.exp(-x * x / 2); }
  function bs(t, S0, K, T, v, r, q) {
    if (t === 'S') return { p: S0, d: 1, g: 0, vg: 0, th: 0, rh: 0 };
    if (T <= 1e-6 || v <= 0) { var iv = t === 'C' ? Math.max(S0 - K, 0) : Math.max(K - S0, 0); return { p: iv, d: t === 'C' ? (S0 > K ? 1 : 0) : (S0 < K ? -1 : 0), g: 0, vg: 0, th: 0, rh: 0 }; }
    var sq = Math.sqrt(T), d1 = (Math.log(S0 / K) + (r - q + v * v / 2) * T) / (v * sq), d2 = d1 - v * sq, eq = Math.exp(-q * T), er = Math.exp(-r * T), pd = n(d1);
    var g = eq * pd / (S0 * v * sq), vg = S0 * eq * pd * sq / 100, base = -S0 * eq * pd * v / (2 * sq);
    if (t === 'C') return { p: S0 * eq * N(d1) - K * er * N(d2), d: eq * N(d1), g: g, vg: vg, th: (base - r * K * er * N(d2) + q * S0 * eq * N(d1)) / 365, rh: K * T * er * N(d2) / 100 };
    return { p: K * er * N(-d2) - S0 * eq * N(-d1), d: -eq * N(-d1), g: g, vg: vg, th: (base + r * K * er * N(-d2) - q * S0 * eq * N(-d1)) / 365, rh: -K * T * er * N(-d2) / 100 };
  }
  function rate() { return (D.rate == null ? 2.5 : D.rate) / 100; }
  function strikeOf(off) { var x = D.spot * (1 + off * S.w / 100); return Math.round(x / 5) * 5; }
  function legs() { return STR[S.s].legs.map(function (l) { return { t: l[0], q: l[1], K: l[0] === 'S' ? null : strikeOf(l[2]) }; }); }
  function val(L, Sx, Td, vol) { var r = rate(), q = S.q / 100, T = Td / 365, tot = { p: 0, d: 0, g: 0, vg: 0, th: 0, rh: 0 };
    L.forEach(function (l) { var b = bs(l.t, Sx, l.K, T, vol / 100, r, q); for (var k in tot) tot[k] += l.q * b[k]; }); return tot; }
  function entry(L) { return val(L, D.spot, S.T, S.vol).p; }
  function grid() { var a = []; for (var i = 0; i <= 120; i++) a.push(D.spot * (0.75 + 0.5 * i / 120)); return a; }
  function inp(id, set, fmt) { $(id).addEventListener('input', function () { var v = parseFloat(this.value); if (!isFinite(v)) return; set(v); var b = $(id + 'v'); if (b) b.textContent = fmt(v); sim(); }); }
  function setVol(w) { var c = D.cone.filter(function (x) { return x.w === w; })[0]; if (!c) return; S.vol = Math.round(c.cur * 2) / 2; var el = $('gV'); if (el) el.value = S.vol; var b = $('gVv'); if (b) b.textContent = S.vol + '%'; sim(); }
  function pnt(v, d) { return v == null || !isFinite(v) ? '—' : (+v).toLocaleString('en-US', { minimumFractionDigits: d == null ? 1 : d, maximumFractionDigits: d == null ? 1 : d }); }
  function spnt(v, d) { if (v == null || !isFinite(v)) return '<span class="zero">—</span>'; var c = v > 1e-9 ? 'pos' : v < -1e-9 ? 'neg' : 'zero'; return '<span class="' + c + '">' + (v > 0 ? '+' : '') + pnt(v, d) + '</span>'; }

  function legTable(L) {
    var r = rate(), q = S.q / 100;
    $('tLeg').innerHTML = '<tr><th>구분</th><th>수량</th><th>행사가</th><th>가격</th></tr>' + L.map(function (l) {
      var b = bs(l.t, D.spot, l.K, S.T / 365, S.vol / 100, r, q);
      return '<tr><td class="nm">' + TN[l.t] + '</td><td>' + (l.q > 0 ? '매수 ' : '매도 ') + Math.abs(l.q) + '</td><td>' + (l.K == null ? '—' : pnt(l.K, 0)) + '</td><td>' + pnt(b.p, 2) + '</td></tr>'; }).join('') +
      '<tr><td class="nm"><b>순 비용</b></td><td></td><td></td><td><b>' + spnt(entry(L), 2) + '</b></td></tr>';
  }
  function payoff(L) {
    var G = grid(), e = entry(L), half = Math.max(S.T / 2, 0);
    var s = [{ name: '만기', color: COL.ink, width: 1.8, data: G.map(function (x) { return [x, val(L, x, 0, S.vol).p - e]; }) },
             { name: '오늘 (' + S.T + '일 남음)', color: COL.acc, width: 1.8, data: G.map(function (x) { return [x, val(L, x, S.T, S.vol).p - e]; }) }];
    if (S.T >= 4) s.push({ name: '절반 지난 뒤 (' + Math.round(half) + '일)', color: COL.cy, width: 1.3, dash: [5, 4], data: G.map(function (x) { return [x, val(L, x, half, S.vol).p - e]; }) });
    var vl = [{ x: D.spot, label: '지금 ' + pnt(D.spot, 0), color: COL.gy }];
    L.forEach(function (l) { if (l.K != null && !vl.some(function (v) { return v.x === l.K; })) vl.push({ x: l.K, label: '', color: COL.mg }); });
    var m = D.m1, bands = m ? [{ from: D.spot * Math.exp(m.p5 / 100), to: D.spot * Math.exp(m.p95 / 100), color: COL.acc, alpha: .06 }] : [];
    legend($('lgPo'), s.concat([{ name: '과거 1개월 움직임 5~95%', color: COL.acc }]));
    ch.Po.set({ series: s, yZero: true, vlines: vl, bands: bands, xFmt: function (v) { return pnt(v, 0); }, tipX: function (v) { return '코스피 ' + pnt(v, 0) + ' (' + (v / D.spot * 100 - 100).toFixed(1) + '%)'; },
      yFmt: function (v) { return pnt(v, 0); }, tipFmt: function (v) { return (v > 0 ? '+' : '') + pnt(v, 1) + 'pt'; } });
    var ex = s[0].data, mx = -1e18, mn = 1e18, be = [];
    ex.forEach(function (p, i) { if (p[1] > mx) mx = p[1]; if (p[1] < mn) mn = p[1]; if (i && (ex[i - 1][1] < 0) !== (p[1] < 0)) { var a = ex[i - 1], t = a[1] / (a[1] - p[1]); be.push(a[0] + t * (p[0] - a[0])); } });
    var Ln = ex.length, sl = ex[1][1] - ex[0][1], sr = ex[Ln - 1][1] - ex[Ln - 2][1], at = function (v, i) { return Math.abs(ex[i][1] - v) < 1e-6; };
    var upOpen = (sr > 1e-6 && at(mx, Ln - 1)) || (sl < -1e-6 && at(mx, 0)), dnOpen = (sr < -1e-6 && at(mn, Ln - 1)) || (sl > 1e-6 && at(mn, 0));
    $('poInfo').innerHTML = '<span class="k">순 비용</span><span><span class="v">' + spnt(e, 1) + 'pt</span> ' + (e > 0 ? '처음에 내는 돈' : '처음에 받는 돈') + '</span>' +
      '<span class="k">만기 손익분기</span><span>' + (be.length ? be.map(function (x) { return pnt(x, 0) + ' (' + (x / D.spot * 100 - 100).toFixed(1) + '%)'; }).join(', ') : '그림 범위 안에 없음') + '</span>' +
      '<span class="k">만기 최대 이익 / 손실</span><span>' + (upOpen ? '지수가 움직일수록 계속 늘어남' : spnt(mx, 1) + 'pt') + ' / ' + (dnOpen ? '지수가 움직일수록 계속 늘어남' : spnt(mn, 1) + 'pt') + ' (지수 ±25% 안)</span>';
  }
  function greeks(L) {
    var r = rate(), q = S.q / 100, rows = L.map(function (l) { var b = bs(l.t, D.spot, l.K, S.T / 365, S.vol / 100, r, q); return { l: l, b: b }; }), t = val(L, D.spot, S.T, S.vol);
    var row = function (nm, b, k) { return '<tr><td class="nm">' + nm + '</td>' + cell(k + 'p', b.p, pnt(b.p, 2)) + '<td>' + pnt(b.d, 3) + '</td><td>' + pnt(b.g * 1000, 3) + '</td><td>' + pnt(b.vg, 2) + '</td><td>' + spnt(b.th, 2) + '</td><td>' + pnt(b.rh, 2) + '</td></tr>'; };
    $('tGk').innerHTML = '<tr><th>구분</th><th>가치</th><th>델타</th><th>감마 ×1000</th><th>베가</th><th>세타/일</th><th>로</th></tr>' +
      rows.map(function (x, i) { var q2 = x.l.q, sc = {}; for (var k in x.b) sc[k] = q2 * x.b[k]; return row((q2 > 0 ? '+' : '') + q2 + ' ' + TN[x.l.t] + (x.l.K ? ' ' + pnt(x.l.K, 0) : ''), sc, 'g' + i); }).join('') + row('<b>합계</b>', t, 'gt');
  }
  function profile() {
    if (!D) return;
    var L = legs(), G = grid(), key = ['d', 'g', 'vg', 'th'][S.g], nm = ['델타', '감마 ×1000', '베가', '세타/일'][S.g], sc = S.g === 1 ? 1000 : 1, t2 = Math.max(1, Math.round(S.T / 4));
    var s = [{ name: nm + ' · ' + S.T + '일 남음', color: COL.acc, width: 1.8, data: G.map(function (x) { return [x, val(L, x, S.T, S.vol)[key] * sc]; }) },
             { name: nm + ' · ' + t2 + '일 남음', color: COL.red, width: 1.4, dash: [5, 4], data: G.map(function (x) { return [x, val(L, x, t2, S.vol)[key] * sc]; }) }];
    legend($('lgGp'), s);
    ch.Gp.set({ series: s, yZero: true, vlines: [{ x: D.spot, label: '지금', color: COL.gy }], xFmt: function (v) { return pnt(v, 0); }, tipX: function (v) { return '코스피 ' + pnt(v, 0); },
      yFmt: function (v) { return Math.abs(v) >= 10 ? v.toFixed(0) : v.toFixed(2); }, tipFmt: function (v) { return v.toFixed(3); } });
  }
  function heatmap(L) {
    var e = entry(L), sp = [-10, -5, -2, 0, 2, 5, 10], vs = [10, 5, 0, -5, -10], all = [], mx = 0;
    vs.forEach(function (dv) { var row = sp.map(function (ds) { var v = val(L, D.spot * (1 + ds / 100), S.T, Math.max(1, S.vol + dv)).p - e; mx = Math.max(mx, Math.abs(v)); return v; }); all.push(row); });
    var bg = function (v) { if (!mx) return ''; var p = Math.round(Math.min(1, Math.abs(v) / mx) * 60); return ' style="background:color-mix(in srgb,' + (v >= 0 ? 'var(--accent)' : 'var(--down)') + ' ' + p + '%,transparent)' + (p > 40 ? ';color:#fff' : '') + '"'; };
    $('tHm').innerHTML = '<tr><th>변동성 \\ 지수</th>' + sp.map(function (x) { return '<th>' + (x > 0 ? '+' : '') + x + '%</th>'; }).join('') + '</tr>' +
      all.map(function (row, i) { return '<tr><td class="nm">' + (vs[i] > 0 ? '+' : '') + vs[i] + '%p</td>' + row.map(function (v) { return '<td' + bg(v) + '>' + (v > 0 ? '+' : '') + pnt(v, 0) + '</td>'; }).join('') + '</tr>'; }).join('');
  }
  function cone() {
    var C = D.cone, lab = C.map(function (c) { return c.w + '일'; }), X = function (i) { return i; };
    var mk = function (k, nm, col, w, dash) { return { name: nm, color: col, width: w, dash: dash, data: C.map(function (c, i) { return [X(i), c[k]]; }) }; };
    var s = [mk('max', '최고', COL.gy, 1, [3, 3]), mk('p75', '75%', COL.acc, 1.2, [5, 4]), mk('med', '중앙값', COL.acc, 1.8), mk('p25', '25%', COL.acc, 1.2, [5, 4]), mk('min', '최저', COL.gy, 1, [3, 3])];
    var p = C.map(function (c, i) { return { x: X(i), y: c.cur, color: COL.red, r: 5, label: i === 1 ? '지금' : '' }; });
    p.push({ x: X(C.length - 1) + 0.0001, y: S.vol, color: COL.cy, r: 4, label: '시뮬레이터 ' + S.vol + '%' });
    legend($('lgVc'), s.slice(1, 4).concat([{ name: '지금', color: COL.red }, { name: '시뮬레이터 변동성', color: COL.cy }]));
    ch.Vc.set({ series: s, points: p, xMin: -0.3, xMax: C.length - 0.7, xTicks: function () { return C.map(function (c, i) { return i; }); }, xFmt: function (x) { return lab[Math.round(x)] || ''; },
      tipX: function (x) { return (lab[Math.round(x)] || '') + ' 실현 변동성'; }, yFmt: function (v) { return v.toFixed(0) + '%'; }, tipFmt: function (v) { return v.toFixed(1) + '%'; } });
    var c20 = C.filter(function (c) { return c.w === 20; })[0];
    $('vcInfo').innerHTML = (c20 ? '<span class="k">20일 실현</span><span><span class="v">' + f(c20.cur, 1) + '%</span> 이력 ' + Math.round(c20.pct) + '백분위 · 중앙값 ' + f(c20.med, 1) + '%</span>' : '') +
      '<span class="k">읽는 법</span><span>짧은 기간 변동성이 긴 기간보다 높으면 최근 시장이 평소보다 출렁이는 중입니다. 옵션 변동성을 고를 때 이 범위를 기준으로 삼을 수 있습니다.</span>';
  }
  function under() {
    var s = [{ name: '코스피', color: COL.acc, width: 1.6, data: pts(D.spot_series) }];
    legend($('lgUl'), s);
    ch.Ul.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return pnt(v, 0); }, tipFmt: function (v) { return pnt(v, 2); } });
    var r = [{ name: '20일 실현 변동성', color: COL.red, width: 1.5, data: pts(D.rv['20'] || []) }, { name: '60일', color: COL.mg, width: 1.5, data: pts(D.rv['60'] || []) }];
    legend($('lgRv'), r);
    ch.Rv.set({ series: r, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0) + '%'; }, tipFmt: function (v) { return v.toFixed(1) + '%'; } });
  }
  function pts(a) { return a.map(function (p) { return [day(p[0]), p[1]]; }); }
  function kpis(L) {
    var t = val(L, D.spot, S.T, S.vol), c20 = D.cone.filter(function (c) { return c.w === 20; })[0], rows = [
      ['코스피', pnt(D.spot, 2), D.date + ' · ' + sg(D.spot_d1, 2) + '%', 'sp'],
      ['20일 실현 변동성', c20 ? f(c20.cur, 1) + '%' : '—', c20 ? '이력 ' + Math.round(c20.pct) + '백분위' : '', 'rv'],
      ['CD 91일', D.rate == null ? '—' : f(D.rate, 3) + '%', '무위험 금리로 사용', 'r'],
      ['전략 델타', pnt(t.d, 3), STR[S.s].name, 'd'],
      ['베가 (1%p)', pnt(t.vg, 2) + 'pt', '변동성 1%p 상승 때', 'v'],
      ['세타 (1일)', spnt(t.th, 2) + 'pt', '하루 지날 때', 't']];
    $('kpis').innerHTML = rows.map(function (r) {
      var fl2 = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl2 + '>' + r[1] + '</b><span>' + r[0] + '</span><small>' + r[2] + '</small></div>'; }).join('');
  }
  function tape() {
    var items = ['<span class="it"><span class="n">코스피</span><span class="v">' + pnt(D.spot, 2) + '</span>' + sg(D.spot_d1, 2) + '%</span>'];
    D.cone.forEach(function (c) { items.push('<span class="it"><span class="n">' + c.w + '일 변동성</span><span class="v">' + f(c.cur, 1) + '%</span>' + Math.round(c.pct) + '백분위</span>'); });
    if (D.rate != null) items.push('<span class="it"><span class="n">CD 91일</span><span class="v">' + f(D.rate, 3) + '%</span></span>');
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function sim() { if (!D) return; var L = legs(); legTable(L); payoff(L); greeks(L); profile(); heatmap(L); kpis(L); cone(); }
  function status() { $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터'; }
  function all() { palette(); tape(); sim(); under(); status(); $('gWv').textContent = S.w + '%'; $('gTv').textContent = S.T + '일'; var b = $('gVv'); if (b) b.textContent = S.vol + '%'; var el = $('gV'); if (el) el.value = S.vol; }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(+b.dataset.n); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }
  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst; D = d;
    if (first) {
      ['Po', 'Gp', 'Vc', 'Ul', 'Rv'].forEach(function (k) { ch[k] = LabChart.make($('c' + k), {}); });
      seg('rng1', function (n) { S.g = n; profile(); });
      S.vol = Math.round((D.cone.filter(function (c) { return c.w === 20; })[0] || D.cone[0]).cur * 2) / 2;
      $('gStr').innerHTML = STR.map(function (s, i) { return '<option value="' + i + '"' + (i === S.s ? ' selected' : '') + '>' + s.name + '</option>'; }).join('');
      $('gStr').addEventListener('change', function () { var v = +this.value; if (isFinite(v) && STR[v]) { S.s = v; sim(); } });
      inp('gW', function (v) { S.w = v; }, function (v) { return v + '%'; }); inp('gT', function (v) { S.T = v; }, function (v) { return v + '일'; });
      inp('gV', function (v) { S.vol = v; }, function (v) { return v + '%'; });
      $('gQ').addEventListener('input', function () { var v = parseFloat(this.value); if (isFinite(v)) { S.q = v; sim(); } });
      $('gV20').addEventListener('click', function () { setVol(20); }); $('gV60').addEventListener('click', function () { setVol(60); });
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
