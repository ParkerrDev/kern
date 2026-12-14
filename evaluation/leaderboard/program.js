const mode = Number(process.argv[2]), seed = Number(process.argv[3]);
let sum = 0;
if (mode === 0) sum = seed;
if (mode === 1) {
  sum = seed;
  for (let i = 0; i < 3000000; i++) sum = sum * 48271 % 2147483647;
}
if (mode === 2) {
  for (let i = 1; i <= 150000; i++) {
    let a = i + seed, b = 360360;
    while (b) {
      const r = a % b;
      a = b;
      b = r;
    }
    sum += a;
  }
}
if (mode === 3) {
  const n = 1000000 + seed, data = new Uint8Array(n + 1);
  for (let i = 2; i <= n; i++) {
    if (data[i]) continue;
    sum++;
    for (let j = i*i; j <= n; j += i) data[j] = 1;
  }
}
if (mode === 4) {
  const data = require("node:fs").readFileSync(0);
  if (data.length !== 1048576) process.exit(1);
  let prev = seed;
  for (const value of data) {
    sum += Math.abs(value - prev);
    prev = value;
  }
}
console.log(sum);
