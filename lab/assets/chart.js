/* LabChart: Canvas2D 차트 도우미 (외부 라이브러리 없음) */
var LabChart = (function () {
  function ok(v) { return v != null && isFinite(v); }  // null은 isFinite(null)===true라 0으로 그려지므로 따로 거른다
  function css(name, fb) {
    var v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
    return v || fb;
  }
  function niceStep(span, n) {
    var raw = span / Math.max(1, n), p = Math.pow(10, Math.floor(Math.log10(raw))), m = raw / p;
    return (m < 1.5 ? 1 : m < 3 ? 2 : m < 7 ? 5 : 10) * p;
  }
  function ticks(lo, hi, n) {
    if (!(hi > lo)) { hi = lo + 1; }
    var s = niceStep(hi - lo, n), out = [], v = Math.ceil(lo / s) * s;
    for (; v <= hi + s * 1e-9; v += s) out.push(Math.abs(v) < s * 1e-9 ? 0 : v);
    return out;
  }
  var all = [];
  function make(canvas, opts) {
    var ch = { canvas: canvas, opts: opts || {}, hover: null };
    var tip = document.createElement('div');
    tip.className = 'lab-tip';
    canvas.parentNode.style.position = 'relative';
    canvas.parentNode.appendChild(tip);
    ch.tip = tip;
    ch.set = function (o) { ch.opts = o; draw(ch); };
    canvas.addEventListener('pointermove', function (e) {
      var r = canvas.getBoundingClientRect();
      ch.hover = { x: e.clientX - r.left, y: e.clientY - r.top };
      draw(ch);
    });
    canvas.addEventListener('pointerleave', function () { ch.hover = null; tip.style.display = 'none'; draw(ch); });
    var ro = new ResizeObserver(function () { draw(ch); });
    ro.observe(canvas);
    all.push(ch);
    return ch;
  }
  function draw(ch) {
    var c = ch.canvas, o = ch.opts, dpr = window.devicePixelRatio || 1;
    var W = c.clientWidth, H = c.clientHeight;
    if (!W || !H) return;
    if (c.width !== Math.round(W * dpr) || c.height !== Math.round(H * dpr)) { c.width = Math.round(W * dpr); c.height = Math.round(H * dpr); }
    var g = c.getContext('2d');
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, W, H);
    var ink = css('--chart-ink', '') || css('--text', '#0a2540'), muted = css('--text-muted', '#64748b'), grid = css('--chart-grid', '') || css('--border-medium', '#e2e8f0');
    var font = css('--chart-font', '12px Inter, system-ui, sans-serif'), bold = css('--chart-font-bold', '600 12px Inter, system-ui, sans-serif');
    var series = o.series || [], scat = o.scatter || [];
    var xs = [], ys = [];
    series.forEach(function (s) { s.data.forEach(function (p) { if (ok(p[1])) { xs.push(p[0]); ys.push(p[1]); } }); });
    scat.forEach(function (s) { s.data.forEach(function (p) { if (ok(p[1])) { xs.push(p[0]); ys.push(p[1]); } }); });
    (o.points || []).forEach(function (p) { xs.push(p.x); ys.push(p.y); });
    if (!xs.length) return;
    var x0 = o.xMin != null ? o.xMin : Math.min.apply(null, xs), x1 = o.xMax != null ? o.xMax : Math.max.apply(null, xs);
    var y0 = Math.min.apply(null, ys), y1 = Math.max.apply(null, ys);
    if (o.yZero) { y0 = Math.min(y0, 0); y1 = Math.max(y1, 0); }
    if (y1 - y0 < 1e-12) { y0 -= 1; y1 += 1; }
    var pad = (y1 - y0) * 0.08; y0 -= pad; y1 += pad;
    if (o.yMax != null) y1 = o.yMax;
    if (o.xPadFrac) { var xp = (x1 - x0) * o.xPadFrac; x0 -= xp; x1 += xp; }
    g.font = font;
    var yt = ticks(y0, y1, Math.max(3, Math.floor(H / 55)));
    var yf = o.yFmt || function (v) { return String(+v.toFixed(4)); };
    var lw = 0; yt.forEach(function (t) { lw = Math.max(lw, g.measureText(yf(t)).width); });
    var L = Math.ceil(lw) + 10, R = 12, T = 10, B = 26;
    var pw = W - L - R, ph = H - T - B;
    function X(v) { return L + (v - x0) / (x1 - x0) * pw; }
    function Y(v) { return T + (1 - (v - y0) / (y1 - y0)) * ph; }
    function Xi(px) { return x0 + (px - L) / pw * (x1 - x0); }
    g.strokeStyle = grid; g.lineWidth = 1; g.fillStyle = muted; g.textAlign = 'right'; g.textBaseline = 'middle';
    yt.forEach(function (t) { var yy = Math.round(Y(t)) + .5; g.beginPath(); g.moveTo(L, yy); g.lineTo(W - R, yy); g.stroke(); g.fillText(yf(t), L - 6, yy); });
    var xf = o.xFmt || function (v) { return String(+v.toFixed(2)); };
    var xt = o.xTicks ? o.xTicks(x0, x1, pw) : ticks(x0, x1, Math.max(2, Math.floor(pw / 90)));
    g.textAlign = 'center'; g.textBaseline = 'top';
    xt.forEach(function (t) { if (t < x0 || t > x1) return; g.fillText(xf(t), X(t), H - B + 7); });
    if (y0 < 0 && y1 > 0) { g.strokeStyle = muted; g.globalAlpha = .55; g.beginPath(); g.moveTo(L, Y(0)); g.lineTo(W - R, Y(0)); g.stroke(); g.globalAlpha = 1; }
    g.save(); g.beginPath(); g.rect(L, T, pw, ph); g.clip();
    (o.bands || []).forEach(function (b) { g.fillStyle = b.color; g.globalAlpha = b.alpha || .08; g.fillRect(X(b.from), T, X(b.to) - X(b.from), ph); g.globalAlpha = 1; });
    (o.vlines || []).forEach(function (v) {
      g.strokeStyle = v.color || muted; g.setLineDash([4, 4]); g.beginPath(); g.moveTo(X(v.x), T); g.lineTo(X(v.x), T + ph); g.stroke(); g.setLineDash([]);
    });
    scat.forEach(function (s) {
      g.fillStyle = s.color; g.globalAlpha = s.alpha || .35;
      s.data.forEach(function (p) { if (!ok(p[1])) return; g.beginPath(); g.arc(X(p[0]), Y(p[1]), s.r || 2, 0, 7); g.fill(); });
      g.globalAlpha = 1;
    });
    series.forEach(function (s) {
      var d = s.data.filter(function (p) { return ok(p[1]); }); if (!d.length) return;
      if (s.bar) {
        var bw = Math.max(1, Math.abs(X(x0 + s.bar) - X(x0)) * 0.8);
        g.fillStyle = s.color; g.globalAlpha = s.alpha || .85;
        d.forEach(function (p) { var ya = Y(Math.max(p[1], 0)), yb = Y(Math.min(p[1], 0)); g.fillRect(X(p[0]) - bw / 2, ya, bw, Math.max(1, yb - ya)); });
        g.globalAlpha = 1; return;
      }
      if (s.fill) {
        g.beginPath(); g.moveTo(X(d[0][0]), Y(s.fillTo || 0));
        d.forEach(function (p) { g.lineTo(X(p[0]), Y(p[1])); });
        g.lineTo(X(d[d.length - 1][0]), Y(s.fillTo || 0)); g.closePath();
        g.fillStyle = s.color; g.globalAlpha = s.fillAlpha || .12; g.fill(); g.globalAlpha = 1;
      }
      g.strokeStyle = s.color; g.lineWidth = s.width || 2; g.setLineDash(s.dash || []);
      g.beginPath(); d.forEach(function (p, i) { if (i) g.lineTo(X(p[0]), Y(p[1])); else g.moveTo(X(p[0]), Y(p[1])); }); g.stroke(); g.setLineDash([]);
    });
    g.restore();
    (o.points || []).forEach(function (p) {
      g.fillStyle = p.color || ink; g.strokeStyle = css('--bg', '#fff'); g.lineWidth = 2;
      g.beginPath(); g.arc(X(p.x), Y(p.y), p.r || 5, 0, 7); g.fill(); g.stroke();
      if (p.label) { g.fillStyle = ink; g.textAlign = X(p.x) > L + pw * .8 ? 'right' : 'left'; g.textBaseline = 'bottom'; g.font = bold; g.fillText(p.label, X(p.x) + (g.textAlign === 'right' ? -8 : 8), Y(p.y) - 4); g.font = font; }
    });
    (o.vlines || []).forEach(function (v) { if (!v.label) return; g.fillStyle = v.color || muted; g.textAlign = 'left'; g.textBaseline = 'top'; g.fillText(v.label, Math.min(X(v.x) + 4, W - R - g.measureText(v.label).width), T + 2); });
    var tip = ch.tip;
    if (ch.hover && ch.hover.x >= L && ch.hover.x <= L + pw && series.length && !o.noHover) {
      var xv = Xi(ch.hover.x), rows = [], best = null;
      series.forEach(function (s) {
        if (s.noTip || !s.data.length) return;
        var bi = 0, bd = Infinity;
        for (var i = 0; i < s.data.length; i++) { var dd = Math.abs(s.data[i][0] - xv); if (dd < bd) { bd = dd; bi = i; } }
        var p = s.data[bi]; if (best == null) best = p[0];
        rows.push('<div><i style="background:' + s.color + '"></i>' + s.name + ' <b>' + (ok(p[1]) ? (o.tipFmt || yf)(p[1]) : '—') + '</b></div>');
      });
      if (best != null) {
        g.strokeStyle = muted; g.globalAlpha = .6; g.beginPath(); g.moveTo(X(best), T); g.lineTo(X(best), T + ph); g.stroke(); g.globalAlpha = 1;
        tip.innerHTML = '<div class="h">' + (o.tipX || xf)(best) + '</div>' + rows.join('');
        tip.style.display = 'block';
        var tx = X(best) + 12; if (tx + tip.offsetWidth > W) tx = X(best) - 12 - tip.offsetWidth;
        tip.style.left = Math.max(0, tx) + 'px'; tip.style.top = (T + 4) + 'px';
      }
    } else if (ch.hover && o.hoverPoint) {
      o.hoverPoint(Xi(ch.hover.x), y0 + (1 - (ch.hover.y - T) / ph) * (y1 - y0), tip, ch.hover);
    }
  }
  new MutationObserver(function () { all.forEach(draw); }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
  return { make: make, css: css };
})();
