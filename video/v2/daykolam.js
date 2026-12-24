/* A new sikku kolam every day (user, 24 Dec 2026): a grid of dots with lines looping round them, drawn from the date.
   Between two neighbouring dots the line either crosses (open) or bends back (closed). The choice is random from the date
   but symmetrical, every dot is joined in, only designs with few separate lines are kept,
   and no design comes back within a year.
   dayKolam('2026-12-28') -> { size, paths: [svg path], dots: [[x, y]], sig }. Same date = same kolam in video and thumbnail. */
(function (root) {
  const DIR = [[1, 0], [0, 1], [-1, 0], [0, -1]];                       // right, down, left, up (screen)
  function rng(str) { let h = 2166136261; for (const c of str) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); }
    return () => { h = Math.imul(h ^ (h >>> 15), 2246822507); h = Math.imul(h ^ (h >>> 13), 3266489909); h ^= h >>> 16; return (h >>> 0) / 4294967296; }; }
  function tryOne(rand, shape, mirror) {
    const m = 3, cells = new Set(), id = (x, y) => x + ',' + y;         // dots at -3..3
    for (let x = -m; x <= m; x++) for (let y = -m; y <= m; y++) {
      const a = Math.abs(x), b = Math.abs(y);
      if (shape === 0 ? a + b <= 3 : shape === 1 ? a + b <= 4 : shape === 2 ? a <= 2 && b <= 2 : (a <= 1 || b <= 1)) cells.add(id(x, y)); }
    const open = new Map(), key = (x, y, d) => { const [dx, dy] = DIR[d]; return (2 * x + dx) + ',' + (2 * y + dy); };   // edge = its midpoint
    const p = .55 + rand() * .25;
    for (const c of cells) { const [x, y] = c.split(',').map(Number);
      for (let d = 0; d < 4; d++) { if (!cells.has(id(x + DIR[d][0], y + DIR[d][1]))) continue;
        const k = key(x, y, d); if (open.has(k)) continue;
        const v = rand() < p; let [a, b] = k.split(',').map(Number);
        for (let i = 0; i < 4; i++) { [a, b] = [-b, a]; open.set(a + ',' + b, v); if (mirror) open.set(-a + ',' + b, v); } } }
    const isOpen = (x, y, d) => open.get(key(x, y, d)) === true;
    const seen = new Set(['0,0']), q = [[0, 0]];                        // every dot joined?
    while (q.length) { const [x, y] = q.pop(); for (let d = 0; d < 4; d++) if (isOpen(x, y, d)) { const n = [x + DIR[d][0], y + DIR[d][1]]; if (!seen.has(id(...n))) { seen.add(id(...n)); q.push(n); } } }
    if (seen.size !== cells.size) return null;
    const G = 100, H = G / 2, R = 31, used = new Set(), paths = [], C = (m + .5) * G + 6;
    for (const c of cells) for (let s0 = 0; s0 < 4; s0++) {
      let [x, y] = c.split(',').map(Number), s = s0, w = 1, d = '';     // w: 1 clockwise, -1 anticlockwise
      const quad = () => id(x, y) + ':' + (w > 0 ? s : (s + 3) % 4);
      if (used.has(quad())) continue;
      while (!used.has(quad())) {
        used.add(quad());
        const e = (s + w + 4) % 4, a = DIR[s], b = DIR[e], oa = isOpen(x, y, s), ob = isOpen(x, y, e);
        const P = (v, o) => [x * G + v[0] * (o ? H : R), y * G + v[1] * (o ? H : R)];
        const p0 = P(a, oa), p1 = P(b, ob), n = v => { const l = Math.hypot(...v); return [v[0] / l, v[1] / l]; };
        const t0 = n(oa ? [b[0] - a[0], b[1] - a[1]] : b), t1 = n(ob ? [b[0] - a[0], b[1] - a[1]] : [-a[0], -a[1]]);
        const L = Math.hypot(p1[0] - p0[0], p1[1] - p0[1]) * .39, f = v => (v + C).toFixed(1);
        if (!d) d = `M${f(p0[0])} ${f(p0[1])}`;
        d += ` C${f(p0[0] + t0[0] * L)} ${f(p0[1] + t0[1] * L)} ${f(p1[0] - t1[0] * L)} ${f(p1[1] - t1[1] * L)} ${f(p1[0])} ${f(p1[1])}`;
        if (ob) { x += b[0]; y += b[1]; s = (e + 2) % 4; w = -w; } else s = e;
      }
      paths.push(d + 'Z');
    }
    return { size: 2 * C, paths, dots: [...cells].map(c => c.split(',').map(v => +v * G + C)), sig: shape + '|' + [...open].filter(e => e[1]).map(e => e[0]).sort().join(' ') };
  }
  // days are drawn in order from 24 Dec 2026, so a day can skip every design of the year before it
  const EPOCH = Date.parse('2026-12-24T00:00:00Z') / 864e5, recent = [], cache = new Map(); let next = 0;
  function draw(i, alt) {
    const rand = rng('gold-pon-' + i + (alt ? 'b' : '')), shape = alt ?? [1, 0, 3, 2][i % 4];     // the outline also changes from one day to the next
    let spare = null;
    for (let t = 0; t < 800; t++) { const k = tryOne(rand, shape, shape === 3 || rand() < (shape === 1 ? .6 : .25)); if (!k) continue;
      if (recent.includes(k.sig)) continue;
      if (k.paths.length <= 6) return k;                                // few separate lines, like a hand-drawn kolam
      if (!spare || k.paths.length < spare.paths.length) spare = k; }
    return spare || draw(i, 1);                                         // this outline is used up for the year: take the richest one
  }
  root.dayKolam = function (day) {
    const i = Math.max(0, Math.round(Date.parse(day + 'T00:00:00Z') / 864e5 - EPOCH));
    for (; next <= i; next++) { const k = draw(next); cache.set(next, k); recent.push(k.sig); if (recent.length > 365) recent.shift(); }
    return cache.get(i);
  };
  root.kolamSvg = (k, px, cls, style) => `<svg class="a ${cls}" style="${style};width:${px}px;height:${px}px" viewBox="0 0 ${k.size} ${k.size}">${k.paths.map(d => `<path pathLength="1" d="${d}"/>`).join('')}${k.dots.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="7"/>`).join('')}</svg>`;
})(typeof window !== 'undefined' ? window : globalThis);
