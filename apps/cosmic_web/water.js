// Drops of water in one view of the box: they fall along gravity, stop dead against the ground, then roll along it.
// Lengths are in widths of the view. Time is sped up: the strongest pull there is ACCELERATION widths/s^2.
const WATER = { acceleration: 0.8, bounce: 0, drag: 2, roll: 5 / 7, restSpeed: 0.003, restTime: 1 };

function makeWater(volume, n, pull, m, level, count) {
  let ground = Float32Array.from(volume), seed = 11;
  const random = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  // The density is stored in 256 steps; averaging neighbours takes out the tiny ledges that leaves, which would catch drops.
  for (let pass = 0; pass < 2; pass++) for (const s of [1, n, n * n]) {
    const next = ground.slice();
    for (let i = s; i < ground.length - s; i++) { const c = ((i / s) | 0) % n; if (c && c < n - 1) next[i] = (ground[i - s] + 2 * ground[i] + ground[i + s]) / 4; }
    ground = next;
  }
  const density = (x, y, z) => {
    const f = [x, y, z].map(v => Math.max(0, Math.min(n - 1.001, (v + 0.5) * n - 0.5))), b = f.map(Math.floor);
    const u = f[0] - b[0], v = f[1] - b[1], w = f[2] - b[2], i = b[0] + n * (b[1] + n * b[2]), N = n * n, g = ground;
    const row = j => g[j] + (g[j + 1] - g[j]) * u, sheet = j => { const a = row(j); return a + (row(j + n) - a) * v; };
    const a = sheet(i); return a + (sheet(i + N) - a) * w;
  };
  const gravity = (x, y, z, out) => {
    const f = [x, y, z].map(v => Math.max(0, Math.min(m - 1.001, (v + 0.5) * (m - 1)))), b = f.map(Math.floor);
    out[0] = out[1] = out[2] = 0;
    for (let c = 0; c < 8; c++) {
      let w = 1, i = 0, stride = 1;
      for (let k = 0; k < 3; k++) { const h = (c >> k) & 1, t = f[k] - b[k]; w *= h ? t : 1 - t; i += (b[k] + h) * stride; stride *= m; }
      for (let k = 0; k < 3; k++) out[k] += w * pull[3 * i + k] / 127 * WATER.acceleration;
    }
  };
  const drops = [];
  for (let tries = 0; drops.length < count && tries < count * 50; tries++) {
    const p = [random() - 0.5, random() - 0.5, random() - 0.5];  // evenly through the open space
    if (density(...p) < level) drops.push({ p, v: [0, 0, 0], state: 'falling', still: 0 });
  }
  const g = [0, 0, 0], normal = [0, 0, 0], e = 1.5 / n;
  const step = dt => {
    for (const d of drops) {
      if (d.state === 'resting' || d.state === 'gone') continue;
      const { p, v } = d;
      gravity(...p, g);
      const share = d.state === 'rolling' ? WATER.roll : 1;
      for (let k = 0; k < 3; k++) { v[k] += g[k] * share * dt; p[k] += v[k] * dt; }
      if (p.some(x => Math.abs(x) > 0.5)) { d.state = 'gone'; continue; }
      const over = density(...p) - level;
      if (over < -1.5) { d.state = 'falling'; d.still = 0; continue; }  // clear of the ground
      if (over < 0) continue;
      const [x, y, z] = p;
      normal[0] = density(x - e, y, z) - density(x + e, y, z); normal[1] = density(x, y - e, z) - density(x, y + e, z); normal[2] = density(x, y, z - e) - density(x, y, z + e);
      const slope = Math.hypot(...normal) || 1, into = (v[0] * normal[0] + v[1] * normal[1] + v[2] * normal[2]) / slope;
      const lift = Math.min(0.01, over / (slope / (2 * e))), slow = Math.exp(-WATER.drag * dt);
      for (let k = 0; k < 3; k++) {
        p[k] += normal[k] / slope * lift;
        if (into < 0) v[k] -= (1 + WATER.bounce) * into * normal[k] / slope;
        v[k] *= slow;
      }
      d.state = 'rolling';
      d.still = Math.hypot(...v) < WATER.restSpeed ? d.still + dt : 0;
      if (d.still > WATER.restTime) d.state = 'resting';
    }
  };
  return { drops, step, hidden: (p, to) => { for (let t = 0.03; t < 1.8; t += 0.025) { const q = p.map((x, k) => x + to[k] * t); if (q.some(x => Math.abs(x) > 0.5)) return false; if (density(...q) > level + 3) return true; } return false; } };
}
if (typeof module !== 'undefined') module.exports = { makeWater, WATER };
