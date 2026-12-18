// Independent JS port (Math.fround = float32 steps) of the upper-floor window rhythm of web/src/buildingmat.js facade0; used by wl_check.py.
const f = Math.fround;
const mul = (a, b) => f(f(a) * f(b)), add = (a, b) => f(f(a) + f(b));
const fract = (x) => x - Math.floor(x);
const bh2 = (x, y) => { const d = f(f(f(x) * f(127.1)) + f(f(y) * f(311.7))); return fract(f(f(Math.sin(d)) * f(43758.5453))); };
const GH = [3.9, 3.2, 4.5, 4.4, 3.4];
const bayW = (st, L) => st === 0 ? (L < 4.2 ? L : L < 6.4 ? L * 0.5 : L / 2.7) : st === 1 ? 2.5 : st === 2 ? Math.max(L / Math.max(2, Math.floor(L / 3.5 + 0.5)), 2.6) : st === 3 ? 1.6 : 2.4;
const cases = JSON.parse(process.argv[2]);
const out = cases.map(({ st, seed, fh, L, H }) => {
  const gh = GH[st], res = [];
  let nb0 = Math.max(1, Math.floor(L / bayW(st, L) + 0.5));
  for (let fi = 0; gh + fi * fh < H - 0.9 && fi < 12; fi++) {
    let nb = nb0;
    if (st !== 2) { const h = bh2(add(mul(fi, 1.9), 3), mul(seed, 1.1)); nb = Math.max(1, nb + (h > 0.82 ? 1 : h < 0.14 ? -1 : 0)); }
    for (let bi = 0; bi < nb; bi++) {
      const ix = add(bi, mul(seed, 13)), iy = fi;
      const r = bh2(add(mul(ix, 1.7), seed), add(mul(iy, 2.9), seed));
      const r2 = bh2(add(mul(ix, 3.3), mul(seed, 2)), add(mul(iy, 1.3), mul(seed, 2)));
      res.push([fi, bi, nb, +(r <= 0.22), +(r2 >= (st === 2 ? 0.9 : 0.86))]);
    }
  }
  return res;
});
console.log(JSON.stringify(out));
