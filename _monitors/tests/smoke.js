// 최소 DOM 흉내로 도구 페이지 스크립트를 돌려 런타임 오류와 NaN/undefined 표시를 잡는다. 사용: node tests/smoke.js ktb-curve
const fs = require('fs'), path = require('path');
const tool = process.argv[2], D = process.env.MON_DOCS || path.join(__dirname, '..', '..', 'lab');
function noop() { return new Proxy(function () {}, { get: (t, k) => k === 'measureText' ? () => ({ width: 20 }) : noop(), apply: () => undefined, set: () => true }); }
const els = {};
function el(id) {
  if (els[id]) return els[id];
  const e = { id, value: '', dataset: {}, style: {}, className: '', classList: { toggle() {}, add() {} }, children: [], _h: '',
    set innerHTML(v) { this._h = v; }, get innerHTML() { return this._h; }, textContent: '', clientWidth: 700, clientHeight: 300, width: 0, height: 0,
    parentNode: { style: {}, appendChild() {} }, addEventListener(t, f) { (this._l = this._l || {})[t] = f; }, getContext: () => noop(),
    getBoundingClientRect: () => ({ left: 0, top: 0 }), closest: () => null, offsetWidth: 100, scrollIntoView() {}, setAttribute() {} };
  els[id] = e; return e;
}
const docL = {}, timers = [];
global.window = { devicePixelRatio: 1, MON_INLINE: true };
global.localStorage = { setItem() {}, getItem() {} };
global.document = { getElementById: el, createElement: () => el('tmp' + Math.random()), documentElement: { getAttribute() { return 'light'; }, setAttribute() {} },
  querySelectorAll: () => [el('p1'), el('p2')], addEventListener(t, f) { docL[t] = f; }, hidden: false };
global.getComputedStyle = () => ({ getPropertyValue: () => '' }); global.setInterval = (f) => timers.push(f);
global.ResizeObserver = class { observe() {} }; global.MutationObserver = class { observe() {} };
const src = fs.readFileSync(D + '/assets/chart.js', 'utf8') + '\n;\n' + fs.readFileSync(D + '/' + tool + '/app.js', 'utf8');
new Function('window', src).call(global, global.window);
const data = JSON.parse(fs.readFileSync(D + '/' + tool + '/data/latest.json', 'utf8'));
window.MON_RENDER(data); timers.forEach(f => f());
const txt = h => String(h).replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ').trim();
// 세그먼트 버튼마다 눌러 보기
const html = fs.readFileSync(D + '/' + tool + '/index.html', 'utf8');
const segs = [...html.matchAll(/<div class="seg" id="(\w+)">(.*?)<\/div>/g)];
for (const [, id, body] of segs) for (const [, k, v] of body.matchAll(/data-(\w)="([^"]+)"/g)) els[id]._l.click.call({ children: [] }, { target: { closest: () => ({ dataset: { [k]: v } }) } });
// 고르기 상자는 마지막 항목으로, 표 행 클릭은 첫 행으로
for (const id of Object.keys(els)) if (els[id]._l && els[id]._l.change) { const v = [...els[id].innerHTML.matchAll(/value="([^"]+)"/g)].map(m => m[1]).pop(); els[id]._l.change.call({ value: v }); }
for (const id of Object.keys(els)) if (els[id]._l && els[id]._l.click && !segs.some(s => s[1] === id) && id !== 'theme') { const k = (els[id].innerHTML.match(/data-k="([^"]+)"/) || [])[1]; if (k) els[id]._l.click({ target: { closest: () => ({ getAttribute: () => k }) } }); }
for (const id of Object.keys(els)) if (els[id]._l && els[id]._l.pointermove) els[id]._l.pointermove({ clientX: 350, clientY: 120 });
docL.keydown({ key: '3', target: { tagName: 'BODY' } }); els.theme._l.click();
const d2 = JSON.parse(JSON.stringify(data)); d2.generated_kst = '2026-12-18 07:41'; window.MON_RENDER(d2);
const bad = Object.keys(els).filter(k => /NaN|undefined|\[object/.test(els[k].innerHTML + els[k].textContent));
const ids = [...html.matchAll(/id="(\w+)"/g)].map(m => m[1])
  .filter(id => !new RegExp('<(button|input)[^>]*id="' + id + '"').test(html)).filter(id => !/^(p\d|theme|err|dot|live|tape|links|sAuto|cw|grp|ccy|cmp|rng\d)$/.test(id) && !id.startsWith('c'));
const empty = ids.filter(id => !els[id] || !(els[id].innerHTML || els[id].textContent || (els[id].style && els[id].style.left)));
for (const id of ids) if (els[id]) console.log(id.padEnd(8), txt(els[id].innerHTML || els[id].textContent).slice(0, 150));
console.log('tips:', Object.keys(els).filter(k => k.startsWith('tmp')).map(k => txt(els[k].innerHTML)).filter(Boolean).length, '| segs:', segs.length, '| live:', (els.live || {}).textContent, '| upd:', (els.sUpd || {}).textContent);
if (bad.length || empty.length) { console.log('BAD', bad, 'EMPTY', empty); process.exit(1); }
console.log('OK', tool);
