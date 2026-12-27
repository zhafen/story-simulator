// Runs the page's water without a page: a view's volume, gravity and surface level in, where its drops end up out.
const zlib = require('zlib'), { makeWater } = require('./water.js');
const { volume, grid, pull, lattice, level, drops, seconds } = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const g = Buffer.from(pull, 'base64');
const water = makeWater(zlib.gunzipSync(Buffer.from(volume, 'base64')), grid, new Int8Array(g.buffer, g.byteOffset, g.length), lattice, level, drops, 0);  // no size: only where they are drawn to matters here
for (let i = 0; i < seconds * 120; i++) water.step(1 / 120);
process.stdout.write(JSON.stringify(water.drops.map(d => ({ state: d.state, p: Array.from(d.p) }))));
