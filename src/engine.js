// เครื่องค้นหาการแลกคาบ — slot = วัน*10 + คาบ
function makeEngine(data) {
  const L = data.lessons.map((x, i) => ({ ...x, id: i, s: x.d * 10 + x.p }));
  const T = data.teachers;
  const tAt = T.map(() => new Map()), fixedAt = T.map(() => new Map()), rAt = new Map();
  for (const x of L) {
    tAt[x.t].set(x.s, x);
    for (const r of x.rooms) { if (!rAt.has(r)) rAt.set(r, new Map()); rAt.get(r).set(x.s, x); }
  }
  for (const f of data.fixed) fixedAt[f.t].set(f.d * 10 + f.p, f.text);
  const isFree = (t, s) => !tAt[t].has(s) && !fixedAt[t].has(s);
  const key = x => x.rooms.join(',');
  const byRooms = new Map();
  for (const x of L) { if (!byRooms.has(key(x))) byRooms.set(key(x), []); byRooms.get(key(x)).push(x); }
  const teachersOf = mv => [...new Set([...mv.keys()].map(i => L[i].t))];

  // ตรวจสถานะสุดท้าย: ครูไม่ชน ห้องไม่ชน ห้องไม่มีคาบหายหรือเกิน
  function valid(mv) {
    const tu = new Set(), from = new Set(), to = new Set();
    for (const [i, s] of mv) {
      const x = L[i];
      if (s === x.s || fixedAt[x.t].has(s)) return false;
      const o = tAt[x.t].get(s);
      if (o && !mv.has(o.id)) return false;
      if (tu.has(x.t + '@' + s)) return false;
      tu.add(x.t + '@' + s);
      for (const r of x.rooms) {
        from.add(r + '@' + x.s);
        if (to.has(r + '@' + s)) return false;
        to.add(r + '@' + s);
      }
    }
    if (from.size !== to.size) return false;
    for (const k of to) if (!from.has(k)) return false;
    return true;
  }
  // กลุ่มคาบเล็กที่สุดที่ต้องสลับพร้อมกันระหว่างสองช่วงเวลา (รวมห้องเรียนรวมและครูที่ติดสอน)
  function chain(x, s2) {
    const s1 = x.s, mv = new Map([[x.id, s2]]), q = [x];
    while (q.length) {
      const y = q.pop(), to = mv.get(y.id);
      for (const o of [tAt[y.t].get(to), ...y.rooms.map(r => rAt.get(r).get(to))])
        if (o && !mv.has(o.id)) { mv.set(o.id, to === s1 ? s2 : s1); q.push(o); }
    }
    return mv;
  }
  // อีกครึ่งของคาบคู่ (วิชา/ห้องเดียวกัน ติดกัน ไม่คร่อมพักเที่ยง)
  const mate = x => [x.s - 1, x.s + 1].map(s => tAt[x.t].get(s))
    .find(y => y && y.code === x.code && key(y) === key(x) && Math.min(x.p, y.p) !== 4);
  const splits = mv => [...mv].filter(([i, s]) => {
    const m = mate(L[i]);
    return m && !(mv.has(m.id) && mv.get(m.id) - s === m.s - L[i].s);
  }).length;

  function search(x, opt = {}) {
    const out = new Map(), A = x.t;
    const add = (mv, type, steps) => {
      const ts = teachersOf(mv);
      if (ts.length < 2 || ts.length > 3 || !valid(mv)) return;
      if (opt.avoidDay != null && [...mv].some(([i, s]) => L[i].t === A && Math.floor(s / 10) === opt.avoidDay)) return;
      const k = [...mv].map(m => m.join('>')).sort().join('|');
      if (out.has(k)) return;
      const moves = [...mv].map(([id, to]) => ({ id, to }));
      const sameDay = moves.filter(m => Math.floor(m.to / 10) === L[m.id].d).length;
      out.set(k, { type, moves, teachers: [A, ...ts.filter(t => t !== A)], direct: type === 'direct', steps,
        splits: splits(mv), score: moves.length * 10 + splits(mv) * 3 - sameDay });
    };
    const swap = (a, b) => new Map([[a.id, b.s], [b.id, a.s]]);
    if (opt.block) {
      const m = mate(x);
      if (!m) return [];
      const a = x.s < m.s ? x : m, b = a === x ? m : x;
      for (let d = 0; d < 5; d++) for (const p of [1, 2, 3, 5]) {
        const s = d * 10 + p;
        if ([s, s + 1].some(v => v === a.s || v === b.s)) continue;
        const mv = new Map([...chain(a, s), ...chain(b, s + 1)]);
        add(mv, teachersOf(mv).length === 2 && mv.size === 4 ? 'direct' : 'joint');
      }
    } else {
      const same = byRooms.get(key(x)).filter(y => y.t !== A);
      for (const y of same) add(swap(x, y), 'direct');
      for (let d = 0; d < 5; d++) for (let p = 1; p <= 7; p++) {
        const s = d * 10 + p;
        if (s !== x.s) add(chain(x, s), 'joint');
      }
      for (const y of same) for (const z of same)
        if (y.t !== z.t) add(new Map([[x.id, y.s], [y.id, z.s], [z.id, x.s]]), 'cycle');
      // แลก 2 ครั้ง: เคลียร์คาบที่ติดอยู่ก่อน แล้วจึงแลกคาบที่ขอ
      for (const y of same) {
        const blocks = [tAt[A].get(y.s), tAt[y.t].get(x.s)].filter(Boolean);
        if (blocks.length !== 1) continue;
        const k = blocks[0];
        for (const z of byRooms.get(key(k)))
          if (z.t !== k.t && z !== x && z !== y && z.s !== x.s && z.s !== y.s && valid(swap(k, z)))
            add(new Map([...swap(k, z), ...swap(x, y)]), 'two', [[k.id, z.id], [x.id, y.id]]);
      }
    }
    return [...out.values()].sort((a, b) => a.score - b.score);
  }

  function freeList(x, results, slots = [x.s]) {
    return T.map((t, i) => i).filter(i => i !== x.t && slots.every(s => isFree(i, s))).map(i => ({
      t: i,
      n: results.filter(o => o.direct && o.teachers.includes(i)).length,
      n3: results.filter(o => !o.direct && o.teachers.includes(i)).length,
      inRoom: L.filter(y => y.t === i && y.rooms.some(r => x.rooms.includes(r))),
    })).sort((a, b) => b.n - a.n || b.inRoom.length - a.inRoom.length || b.n3 - a.n3);
  }
  return { L, T, tAt, fixedAt, rAt, isFree, valid, search, freeList, mate };
}
// V1 = ครูสุชาครีย์สอนวิทย์ ม.1/1-2 (ตามไฟล์ V2.pdf), V2 = สอนวิทย์ ม.3/1-2 โดยสลับกับครูฉัตรชัย (คาบตรงกันทั้ง 6 คาบ)
function applyVersion(data, v) {
  if (v !== 2) return data;
  const a = data.teachers.findIndex(t => t.short === 'ครูสุชาครีย์'), b = data.teachers.findIndex(t => t.short === 'ครูฉัตรชัย');
  return { ...data, lessons: data.lessons.map(x =>
    x.t === a && x.code === 'ว21102' ? { ...x, t: b } : x.t === b && x.code === 'ว23102' ? { ...x, t: a } : x) };
}
if (typeof module !== 'undefined') { module.exports = makeEngine; module.exports.applyVersion = applyVersion; }
