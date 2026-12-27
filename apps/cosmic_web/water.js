// Drops of water in one view of the box: they fall along gravity, stop dead against the ground and each other, and roll until they find a level.
// Lengths are in widths of the view. Time is sped up: the strongest pull there is ACCELERATION widths/s^2.
// Each step moves every drop, then pushes apart whatever overlaps, a few times over; a drop's speed is how far it really got, so nothing bounces.
const WATER = { acceleration: 0.8, drag: 2, roll: 5 / 7, size: 0.024, passes: 4, restSpeed: 0.01, restTime: 1 };

function makeWater(volume, n, pull, m, level, count, size = WATER.size) {
  let ground = Float32Array.from(volume), seed = 11;
  const random = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  // The density is stored in 256 steps; averaging neighbours takes out the tiny ledges that leaves, which would catch drops.
  for (let pass = 0; pass < 2; pass++) for (const s of [1, n, n * n]) {
    const next = ground.slice();
    for (let i = s; i < ground.length - s; i++) { const c = ((i / s) | 0) % n; if (c && c < n - 1) next[i] = (ground[i - s] + 2 * ground[i] + ground[i + s]) / 4; }
    ground = next;
  }
  const top = n - 1.001, N = n * n;
  const density = (x, y, z) => {
    const a = Math.max(0, Math.min(top, (x + 0.5) * n - 0.5)), b = Math.max(0, Math.min(top, (y + 0.5) * n - 0.5)), c = Math.max(0, Math.min(top, (z + 0.5) * n - 0.5));
    const i = a | 0, j = b | 0, k = c | 0, u = a - i, v = b - j, w = c - k, g = ground, o = i + n * (j + n * k);
    const p = g[o] + (g[o + 1] - g[o]) * u, q = g[o + n] + (g[o + n + 1] - g[o + n]) * u, r = g[o + N] + (g[o + N + 1] - g[o + N]) * u, s = g[o + N + n] + (g[o + N + n + 1] - g[o + N + n]) * u;
    const low = p + (q - p) * v; return low + (r + (s - r) * v - low) * w;
  };
  const f = [0, 0, 0], b = [0, 0, 0];
  const gravity = (x, y, z, out) => {
    f[0] = x; f[1] = y; f[2] = z;
    for (let k = 0; k < 3; k++) { f[k] = Math.max(0, Math.min(m - 1.001, (f[k] + 0.5) * (m - 1))); b[k] = Math.floor(f[k]); }
    out[0] = out[1] = out[2] = 0;
    for (let c = 0; c < 8; c++) {
      let w = 1, i = 0, stride = 1;
      for (let k = 0; k < 3; k++) { const h = (c >> k) & 1, t = f[k] - b[k]; w *= h ? t : 1 - t; i += (b[k] + h) * stride; stride *= m; }
      for (let k = 0; k < 3; k++) out[k] += w * pull[3 * i + k] / 127 * WATER.acceleration;
    }
  };
  const P = new Float64Array(3 * count), V = new Float64Array(3 * count), drops = [];
  for (let tries = 0; drops.length < count && tries < count * 50; tries++) {
    const x = random() - 0.5, y = random() - 0.5, z = random() - 0.5, i = drops.length;  // evenly through the open space
    if (density(x, y, z) >= level) continue;
    P.set([x, y, z], 3 * i); drops.push({ p: P.subarray(3 * i, 3 * i + 3), state: 'falling', still: 0 });
  }
  const all = drops.length, before = new Float64Array(3 * all), plane = new Float64Array(4 * all), touch = new Uint8Array(all), gone = new Uint8Array(all);
  const g = [0, 0, 0], e = 1.5 / n, radius = size / 2, reach = size * 1.15, cells = size ? Math.floor(1 / reach) : 1;
  const head = new Int32Array(cells ** 3), after = new Int32Array(all), pairs = [];
  const cell = x => Math.max(0, Math.min(cells - 1, Math.floor((x + 0.5) * cells)));
  const neighbours = () => {  // every pair that could touch during this step
    pairs.length = 0; head.fill(-1);
    for (let i = 0; i < all; i++) {
      if (gone[i]) continue;
      const x = P[3 * i], y = P[3 * i + 1], z = P[3 * i + 2], a = cell(x), b = cell(y), c = cell(z);
      for (let w = Math.max(0, c - 1); w <= Math.min(cells - 1, c + 1); w++) for (let v = Math.max(0, b - 1); v <= Math.min(cells - 1, b + 1); v++) for (let u = Math.max(0, a - 1); u <= Math.min(cells - 1, a + 1); u++)
        for (let j = head[u + cells * (v + cells * w)]; j >= 0; j = after[j]) if ((P[3 * j] - x) ** 2 + (P[3 * j + 1] - y) ** 2 + (P[3 * j + 2] - z) ** 2 < reach * reach) pairs.push(i, j);
      const o = a + cells * (b + cells * c); after[i] = head[o]; head[o] = i;
    }
  };
  const step = dt => {
    for (let i = 0; i < all; i++) {
      if (gone[i]) continue;
      const q = 3 * i, o = 4 * i, share = touch[i] ? WATER.roll : 1;
      gravity(P[q], P[q + 1], P[q + 2], g); touch[i] = 0; plane[o + 3] = Infinity;
      for (let k = 0; k < 3; k++) { before[q + k] = P[q + k]; V[q + k] += g[k] * share * dt; P[q + k] += V[q + k] * dt; }
      const x = P[q], y = P[q + 1], z = P[q + 2], over = density(x, y, z) - level;
      if (over < -25) continue;  // clear of the ground
      const a = density(x - e, y, z) - density(x + e, y, z), b = density(x, y - e, z) - density(x, y + e, z), c = density(x, y, z - e) - density(x, y, z + e), slope = Math.hypot(a, b, c) || 1;
      plane[o] = a / slope; plane[o + 1] = b / slope; plane[o + 2] = c / slope;  // the ground near here, as a flat piece
      plane[o + 3] = Math.max(-0.01, -over * 2 * e / slope) - (plane[o] * x + plane[o + 1] * y + plane[o + 2] * z);
    }
    if (size) neighbours();
    for (let pass = 0; pass < WATER.passes; pass++) {
      for (let t = 0; t < pairs.length; t += 2) {
        const i = 3 * pairs[t], j = 3 * pairs[t + 1], x = P[i] - P[j], y = P[i + 1] - P[j + 1], z = P[i + 2] - P[j + 2], d = Math.hypot(x, y, z) || 1e-9;
        if (d >= size) continue;
        const h = (size - d) / d / 2; touch[pairs[t]] = touch[pairs[t + 1]] = 1;
        P[i] += x * h; P[i + 1] += y * h; P[i + 2] += z * h; P[j] -= x * h; P[j + 1] -= y * h; P[j + 2] -= z * h;
      }
      for (let i = 0; i < all; i++) {
        const o = 4 * i, q = 3 * i; if (gone[i] || plane[o + 3] === Infinity) continue;
        const lift = radius - (plane[o] * P[q] + plane[o + 1] * P[q + 1] + plane[o + 2] * P[q + 2] + plane[o + 3]);
        if (lift > 0) { touch[i] = 1; for (let k = 0; k < 3; k++) P[q + k] += plane[o + k] * lift; }
      }
    }
    const slow = Math.exp(-WATER.drag * dt);
    for (let i = 0; i < all; i++) {
      if (gone[i]) continue;
      const q = 3 * i, d = drops[i]; let speed = 0;
      for (let k = 0; k < 3; k++) { V[q + k] = (P[q + k] - before[q + k]) / dt * (touch[i] ? slow : 1); speed += V[q + k] ** 2; }
      if (Math.max(Math.abs(P[q]), Math.abs(P[q + 1]), Math.abs(P[q + 2])) > 0.5) { gone[i] = 1; d.state = 'gone'; continue; }
      d.still = touch[i] && speed < WATER.restSpeed ** 2 ? d.still + dt : 0;
      d.state = d.still > WATER.restTime ? 'resting' : touch[i] ? 'rolling' : 'falling';
    }
  };
  return { drops, step, size, hidden: (p, to) => { for (let t = 0.03; t < 1.8; t += 0.025) { const x = p[0] + to[0] * t, y = p[1] + to[1] * t, z = p[2] + to[2] * t; if (Math.max(Math.abs(x), Math.abs(y), Math.abs(z)) > 0.5) return false; if (density(x, y, z) > level + 3) return true; } return false; } };
}
if (typeof module !== 'undefined') module.exports = { makeWater, WATER };
