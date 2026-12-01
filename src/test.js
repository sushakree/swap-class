// ตรวจเครื่องค้นหาแบบอิสระ: จำลองตารางหลังแลกจริงแล้วตรวจชนทุกช่อง + brute force การแลกตรง
const fs = require('fs'), path = require('path');
const make = require('./engine.js'), V = Number(process.argv[2] || 1);
const D = make.applyVersion(JSON.parse(fs.readFileSync(path.join(__dirname, 'data.json'), 'utf8')), V);
const E = make(D);
for (const n of ['ครูสุชาครีย์', 'ครูฉัตรชัย']) console.log('V' + V, n, E.L.filter(x => E.T[x.t].short === n && /ว2[13]102/.test(x.code)).map(x => x.code + ' ' + x.rooms + '@' + x.s).join(' | '));
let bad = 0, tot = 0, mism = 0, dbl = 0, dblOk = 0;
const st = { direct: 0, only3: 0, none: 0 }, ty = {}, none = [];
const roomSlots = ls => ls.flatMap(x => x.rooms.map(r => r + '@' + x.s)).sort();
const base = roomSlots(E.L).join();
if (new Set(roomSlots(E.L)).size !== roomSlots(E.L).length) console.log('ตารางเดิมมีห้องชน!');
function check(o) {
  tot++;
  const ls = E.L.map(x => ({ ...x }));
  o.moves.forEach(m => { ls[m.id].s = m.to; });
  let ok = roomSlots(ls).join() === base && o.teachers.length <= 3;
  const u = new Set(D.fixed.map(f => f.t + '@' + (f.d * 10 + f.p)));
  for (const x of ls) { const k = x.t + '@' + x.s; if (u.has(k)) ok = false; u.add(k); }
  if (!ok) { bad++; console.log('BAD', o.type, o.moves); }
}
for (const x of E.L) {
  const r = E.search(x);
  r.forEach(o => { check(o); ty[o.type] = (ty[o.type] || 0) + 1; });
  const d = r.filter(o => o.direct).length;
  const bf = E.L.filter(y => y.t !== x.t && y.rooms.join() === x.rooms.join() && E.isFree(y.t, x.s) && E.isFree(x.t, y.s)).length;
  if (d !== bf) mism++;
  if (d) st.direct++; else if (r.length) st.only3++; else { st.none++; none.push(E.T[x.t].short + ' ' + x.code + ' ' + x.rooms + ' s' + x.s); }
  if (E.mate(x)) { dbl++; const b = E.search(x, { block: true }); b.forEach(check); if (b.length) dblOk++; }
}
console.log({ lessons: E.L.length, options: tot, bad, bruteMismatch: mism, ...st, ty, dbl, dblOk });
console.log(none.join('\n'));
