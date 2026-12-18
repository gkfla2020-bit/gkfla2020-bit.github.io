/* 국고채 수익률 곡선 모니터 — data/latest.json을 읽고 5분마다 새 값이 있는지 다시 확인한다. 블로그 토큰(--accent 등)으로 색을 정한다 */
(function () {
  var $ = function (id) { return document.getElementById(id); };
  var COL = {};
  function palette() {
    var c = LabChart.css;
    COL = { amb: c('--accent', '#2563eb'), cy: '#f59e0b', wh: c('--text', '#0a2540'), mg: '#8b5cf6', gy: c('--text-faint', '#94a3b8'), gr: c('--up', '#16a34a') };
  }
  var POLL = 300, D = null, prevVals = {}, ch = {}, cmpH = '1m', n1 = 260, n2 = 260, left = POLL, mode = 'live';
  var LBL = { call: 'CALL 1D', cd91: 'CD 91D', msb91: 'MSB 91D', ktb1: 'KTB 1Y', ktb2: 'KTB 2Y', ktb3: 'KTB 3Y', ktb5: 'KTB 5Y', ktb10: 'KTB 10Y', ktb20: 'KTB 20Y', ktb30: 'KTB 30Y', ktb50: 'KTB 50Y', aa3: 'CORP AA- 3Y', bbb3: 'CORP BBB- 3Y' };
  var ORDER = ['call', 'cd91', 'msb91', 'ktb1', 'ktb2', 'ktb3', 'ktb5', 'ktb10', 'ktb20', 'ktb30', 'ktb50', 'aa3', 'bbb3'];
  var SPR = [['10y_3y', '10Y−3Y', '국고 10년−3년', 'amb'], ['30y_10y', '30Y−10Y', '국고 30년−10년', 'mg'], ['aa3_ktb3', 'AA−−KTB3Y', '회사채 AA− − 국고 3년', 'cy'], ['ktb3_cd', 'KTB3Y−CD', '국고 3년−CD', 'gy']];

  function f(v, n) { return v == null || !isFinite(v) ? '—' : (+v).toFixed(n == null ? 3 : n); }
  function sg(v, n) { if (v == null || !isFinite(v)) return '<span class="zero">—</span>'; var c = v > 0 ? 'pos' : v < 0 ? 'neg' : 'zero'; return '<span class="' + c + '">' + (v > 0 ? '+' : '') + (+v).toFixed(n == null ? 1 : n) + '</span>'; }
  function day(s) { return Date.UTC(+s.slice(0, 4), +s.slice(5, 7) - 1, +s.slice(8, 10)) / 864e5; }
  function dstr(x) { return new Date(Math.round(x) * 864e5).toISOString().slice(0, 10); }
  function ym(x) { var s = dstr(x); return s.slice(2, 4) + '/' + s.slice(5, 7); }
  function sx(t) { return Math.sqrt(t); }
  function legend(el, items) { el.innerHTML = items.map(function (s) { return '<span><i' + (s.dash ? ' class="dash" style="color:' + s.color + '"' : ' style="background:' + s.color + '"') + '></i>' + s.name + '</span>'; }).join(''); }
  function dateTicks(x0, x1) {
    var out = [], a = new Date(x0 * 864e5), span = x1 - x0, step = span > 500 ? 6 : span > 200 ? 3 : span > 80 ? 1 : 0, y = a.getUTCFullYear(), m = a.getUTCMonth() + 1, x;
    if (!step) { for (x = Math.ceil(x0 / 14) * 14; x <= x1; x += 14) out.push(x); return out; }
    for (; ; m++) { if (m > 12) { m = 1; y++; } x = Date.UTC(y, m - 1, 1) / 864e5; if (x > x1) break; if ((m - 1) % step === 0 && x >= x0) out.push(x); }
    return out;
  }
  // 값이 바뀐 칸만 잠깐 깜빡이게 한다
  function cell(key, v, html) { var c = prevVals[key] !== undefined && prevVals[key] !== v ? ' flash' : ''; prevVals[key] = v; return '<td class="' + (c ? 'flash' : '') + '">' + html + '</td>'; }

  function tape() {
    var b = D.changes.bp, items = ORDER.filter(function (k) { return D.today[k] != null; }).map(function (k) {
      return '<span class="it"><span class="n">' + LBL[k] + '</span><span class="v">' + f(D.today[k]) + '</span>' + sg(b[k]['1d']) + '</span>';
    });
    SPR.forEach(function (s) { var a = D.spreads[s[0]]; if (a.length) items.push('<span class="it"><span class="n">' + s[1] + '</span><span class="v">' + f(a[a.length - 1][1], 1) + 'bp</span>' + sg(a.length > 1 ? a[a.length - 1][1] - a[a.length - 2][1] : null) + '</span>'); });
    var h = items.join(''); $('tape').innerHTML = h + h;
  }
  function monitor() {
    var r = D.changes.ref, hs = [['1d', '1D'], ['1w', '1W'], ['1m', '1M'], ['ytd', 'YTD'], ['1y', '1Y']];
    $('tMon').innerHTML = '<tr><th>계열</th><th>금리</th>' + hs.map(function (h) { return '<th title="기준일 ' + (r[h[0]] || '없음') + '">' + h[1] + '</th>'; }).join('') + '</tr>' +
      ORDER.filter(function (k) { return D.today[k] != null; }).map(function (k) {
        return '<tr><td class="nm">' + D.labels[k] + '</td>' + cell('m' + k, D.today[k], '<span class="last">' + f(D.today[k]) + '</span>') +
          hs.map(function (h) { return '<td>' + sg(D.changes.bp[k][h[0]]) + '</td>'; }).join('') + '</tr>';
      }).join('');
  }
  function curve() {
    var past = D.curve.past[cmpH], nm = { '1w': '1주 전', '1m': '1개월 전', ytd: '전년 말', '1y': '1년 전' }[cmpH];
    var s = [{ name: 'NS 맞춤 곡선', data: D.curve.ns.fit.map(function (p) { return [sx(p[0]), p[1]]; }), color: COL.amb, width: 2 },
             { name: '순간 선도금리', data: D.curve.ns.fwd.map(function (p) { return [sx(p[0]), p[1]]; }), color: COL.cy, width: 1.4, dash: [5, 4] }];
    if (past) {
      var pp = past.pts, lin = D.curve.ns.fit.map(function (q) {
        var t = q[0], v = NaN;
        for (var i = 1; i < pp.length; i++) if (t >= pp[i - 1][0] && t <= pp[i][0]) { v = pp[i - 1][1] + (t - pp[i - 1][0]) / (pp[i][0] - pp[i - 1][0]) * (pp[i][1] - pp[i - 1][1]); break; }
        return [sx(t), v];
      });
      s.push({ name: nm + ' ' + past.date, data: lin, color: COL.gy, width: 1.3 });
    }
    legend($('lgCurve'), s.concat([{ name: '고시 금리 ' + D.date, color: COL.wh }]));
    var pts = D.curve.pts.map(function (p) { return { x: sx(p[0]), y: p[1], r: 3.5, color: COL.wh, label: p[0] >= 3 && [3, 10, 30].indexOf(p[0]) >= 0 ? p[1].toFixed(3) : '' }; });
    ch.curve.set({ series: s, points: pts, xMin: sx(0.25), xMax: sx(50), xTicks: function () { return [0.25, 1, 2, 3, 5, 10, 20, 30, 50].map(sx); },
      xFmt: function (v) { var t = v * v; return t < 1 ? '3M' : Math.round(t) + 'Y'; },
      tipX: function (v) { var t = v * v; return '만기 ' + (t < 1 ? Math.round(t * 12) + '개월' : t.toFixed(t < 10 ? 2 : 1) + '년'); },
      yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return isFinite(v) ? v.toFixed(3) + '%' : '—'; } });
    var ns = D.curve.ns;
    $('nsInfo').innerHTML = '<span class="k">β0 수준</span><span><span class="v">' + f(ns.b[0]) + '</span> 아주 긴 만기 쪽 금리</span><span class="k">β1 기울기</span><span><span class="v">' + f(ns.b[1]) + '</span> 음수면 단기가 장기보다 낮음</span>' +
      '<span class="k">β2 곡률</span><span><span class="v">' + f(ns.b[2]) + '</span> 중간 만기가 부푼 정도</span><span class="k">λ · 오차</span><span><span class="v">' + f(ns.lam, 2) + '년 · ' + f(ns.rmse_bp, 1) + 'bp</span> 맞춤 곡선과 고시 금리의 평균 차이</span>';
  }
  function ts() {
    var ks = [['ktb3', COL.amb], ['ktb10', COL.cy], ['ktb30', COL.mg], ['cd91', COL.gy]];
    var s = ks.map(function (k) { return { name: D.labels[k[0]], color: k[1], width: 1.4, data: D.series[k[0]].slice(-n1).map(function (p) { return [day(p[0]), p[1]]; }) }; });
    legend($('lgTs'), s);
    ch.ts.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(2); }, tipFmt: function (v) { return v.toFixed(3); } });
  }
  function spr() {
    var s = SPR.map(function (x) { return { name: x[1], color: COL[x[3]], width: 1.6, data: D.spreads[x[0]].slice(-n2).map(function (p) { return [day(p[0]), p[1]]; }) }; });
    legend($('lgSp'), s);
    ch.sp.set({ series: s, xTicks: dateTicks, xFmt: ym, tipX: dstr, yFmt: function (v) { return v.toFixed(0); }, tipFmt: function (v) { return v.toFixed(1) + 'bp'; } });
    $('tSpr').innerHTML = '<tr><th>스프레드</th><th>bp</th><th>1D</th><th>1M</th><th>1Y 최저</th><th>1Y 최고</th><th>범위</th></tr>' + SPR.map(function (x) {
      var a = D.spreads[x[0]]; if (!a.length) return '';
      var y = a.slice(-260).map(function (p) { return p[1]; }), last = y[y.length - 1], lo = Math.min.apply(null, y), hi = Math.max.apply(null, y);
      var m1 = a.length > 21 ? last - a[a.length - 22][1] : null, pos = hi > lo ? (last - lo) / (hi - lo) : 0.5;
      var bar = '<span class="rng" role="img" aria-label="1년 범위 중 ' + (pos * 100).toFixed(0) + '% 위치"><i style="left:' + (pos * 100).toFixed(0) + '%;background:' + COL[x[3]] + '"></i></span>' + (pos * 100).toFixed(0) + '%';
      return '<tr><td class="nm">' + x[2] + '</td>' + cell('s' + x[0], last, '<span class="last">' + f(last, 1) + '</span>') + '<td>' + sg(a.length > 1 ? last - a[a.length - 2][1] : null) + '</td><td>' + sg(m1) + '</td><td>' + f(lo, 1) + '</td><td>' + f(hi, 1) + '</td><td>' + bar + '</td></tr>';
    }).join('');
  }
  function pca() {
    var p = D.pca;
    if (!p) { $('pcaNote').textContent = '이력이 40영업일 이상 쌓이면 계산합니다.'; $('tPca').innerHTML = ''; return; }
    var names = ['수준', '기울기', '곡률'], kn = ['수준', '기울기', '곡률'], cols = [COL.amb, COL.cy, COL.mg], T = p.keys.map(function (k) { return D.tenor[k]; });
    var s = [0, 1, 2].map(function (j) { return { name: names[j] + ' ' + (p.explained[j] * 100).toFixed(1) + '%', color: cols[j], width: 1.6, data: T.map(function (t, i) { return [sx(t), p.loadings[j][i]]; }) }; });
    legend($('lgPca'), s);
    ch.pca.set({ series: s, yZero: true, xMin: sx(1) - .1, xMax: sx(30) + .1, xTicks: function () { return T.map(sx); }, xFmt: function (v) { return Math.round(v * v) + 'Y'; },
      tipX: function (v) { return '만기 ' + Math.round(v * v) + '년'; }, yFmt: function (v) { return v.toFixed(2); } });
    $('tPca').innerHTML = '<tr><th>성분</th><th>설명</th><th>하루 1σ</th><th>기준일</th></tr>' + [0, 1, 2].map(function (j) {
      return '<tr><td class="nm" title="' + kn[j] + '">' + names[j] + '</td><td>' + (p.explained[j] * 100).toFixed(1) + '%</td><td>' + p.daily_sd_bp[j].toFixed(1) + 'bp</td><td>' + sg(p.today_score[j] / p.daily_sd_bp[j], 2) + 'σ</td></tr>';
    }).join('');
    $('pcaNote').textContent = '최근 ' + p.n + '영업일(' + p.from + '부터) 국고채 만기별 일간 변화의 공분산에서 뽑았습니다. TODAY는 기준일 하루 움직임을 표준편차 단위로 잰 값입니다.';
  }
  function dur() {
    $('tDur').innerHTML = '<tr><th>만기</th><th>금리</th><th>Mac D</th><th>Mod D</th><th>볼록성</th><th>DV01 원</th><th>+10bp / −10bp 원</th></tr>' + D.duration.map(function (r) {
      var up = -r.mod * 0.001 + 0.5 * r.conv * 1e-6, dn = r.mod * 0.001 + 0.5 * r.conv * 1e-6;
      return '<tr><td class="nm">' + D.labels[r.k] + '</td><td>' + f(r.y) + '</td><td>' + f(r.mac, 2) + '</td><td>' + f(r.mod, 2) + '</td><td>' + f(r.conv, 1) + '</td><td class="last">' + Math.round(r.dv01_1e8).toLocaleString('ko-KR') +
        '</td><td><span class="neg">' + Math.round(up * 1e8).toLocaleString('ko-KR') + '</span> / <span class="pos">+' + Math.round(dn * 1e8).toLocaleString('ko-KR') + '</span></td></tr>';
    }).join('');
  }
  function status() {
    $('sDate').textContent = D.date; $('sUpd').textContent = D.generated_kst === 'fixture' ? '예시' : D.generated_kst + ' KST'; $('sRows').textContent = D.n_days + '영업일 · ' + D.first + '부터';
  }
  function kpis() {
    var t = D.today, b = D.changes.bp, sp = function (a, c) { return t[a] != null && t[c] != null ? (t[a] - t[c]) * 100 : null; };
    var last = function (k) { var a = D.spreads[k]; return a.length > 1 ? a[a.length - 1][1] - a[a.length - 2][1] : null; };
    var rows = [['국고 3년', f(t.ktb3), b.ktb3['1d'], 'k3'], ['국고 10년', f(t.ktb10), b.ktb10['1d'], 'k10'], ['국고 30년', f(t.ktb30), b.ktb30['1d'], 'k30'],
      ['10년 − 3년', f(sp('ktb10', 'ktb3'), 1), last('10y_3y'), 's1'], ['AA− − 국고3년', f(sp('aa3', 'ktb3'), 1), last('aa3_ktb3'), 's2'], ['CD 91일', f(t.cd91, 2), b.cd91['1d'], 'cd']];
    $('kpis').innerHTML = rows.map(function (r) {
      var fl = prevVals['k' + r[3]] !== undefined && prevVals['k' + r[3]] !== r[1] ? ' style="animation:fl 1.6s ease-out"' : ''; prevVals['k' + r[3]] = r[1];
      return '<div class="kpi"><b' + fl + '>' + r[1] + '</b><span>' + r[0] + (r[3][0] === 's' ? ' · bp' : ' · %') + '</span><small>전일 ' + sg(r[2] == null ? null : Math.round(r[2] * 10) / 10) + '</small></div>';
    }).join('');
  }
  function all() { palette(); kpis(); tape(); monitor(); curve(); ts(); spr(); pca(); dur(); status(); }

  function seg(id, cb) { $(id).addEventListener('click', function (e) { var b = e.target.closest('button'); if (!b) return; [].forEach.call(this.children, function (x) { x.classList.toggle('on', x === b); if (x.setAttribute) x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }); cb(b.dataset); }); }
  function setLive(cls, txt) { $('dot').className = 'dot ' + cls; $('live').textContent = txt; }

  function render(d) {
    var first = !D, changed = !D || d.generated_kst !== D.generated_kst;
    D = d;
    if (first) {
      ch.curve = LabChart.make($('cCurve'), {}); ch.ts = LabChart.make($('cTs'), {}); ch.sp = LabChart.make($('cSp'), {}); ch.pca = LabChart.make($('cPca'), {});
      seg('cmp', function (o) { cmpH = o.h; curve(); }); seg('rng1', function (o) { n1 = +o.n; ts(); }); seg('rng2', function (o) { n2 = +o.n; spr(); });
    }
    if (changed) all();
    // 기준일이 5일 넘게 지났으면(주말·연휴 감안) 상태줄에 지연 표시
    var lag = (Date.now() + 9 * 36e5) / 864e5 - day(D.date);
    if (d.generated_kst !== 'fixture' && lag > 5) setLive('err', '갱신 지연 · 기준일 뒤 ' + Math.floor(lag) + '일째 새 값 없음');
    if (d.generated_kst === 'fixture') { mode = 'preview'; setLive('prev', '미리보기 · 합성 예시 데이터'); $('sAuto').textContent = ''; }
  }
  function poll() {
    fetch('data/latest.json?t=' + Date.now(), { cache: 'no-store' }).then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
      .then(function (d) { $('err').style.display = 'none'; if (mode === 'live') setLive('', 'LIVE'); render(d); })
      .catch(function (e) { setLive('err', '연결 끊김'); if (!D) { var el = $('err'); el.style.display = 'block'; el.textContent = '데이터를 불러오지 못했습니다 (' + e.message + '). 5분 뒤 다시 시도합니다.'; } });
    left = POLL;
  }
  function tick() {
    var now = new Date(Date.now() + 9 * 36e5), hh = now.toISOString().slice(11, 19);
    $('clk').textContent = hh;
    if (mode === 'live' && !window.MON_INLINE) { left--; $('sAuto').textContent = '다음 확인 ' + Math.floor(left / 60) + ':' + ('0' + left % 60).slice(-2); if (left <= 0) poll(); }
  }
  // 숫자키 1~7로 패널 이동
  document.addEventListener('keydown', function (e) {
    if (e.target && /INPUT|TEXTAREA/.test(e.target.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
    var n = +e.key; if (n >= 1 && n <= 7) { var p = $('p' + n); if (!p) return; p.scrollIntoView({ behavior: 'smooth', block: 'center' });
      [].forEach.call(document.querySelectorAll('.card'), function (x) { x.classList.toggle('focus', x === p); }); }
  });
  document.addEventListener('visibilitychange', function () { if (!document.hidden && mode === 'live' && !window.MON_INLINE && left < POLL - 30) poll(); });
  $('theme').addEventListener('click', function () {
    var r = document.documentElement, next = r.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    r.setAttribute('data-theme', next); try { localStorage.setItem('theme', next); } catch (e) {}
  });
  new MutationObserver(function () { if (D) all(); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  window.MON_RENDER = render;
  setInterval(tick, 1000);
  if (!window.MON_INLINE) poll();
})();
