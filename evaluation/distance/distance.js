function distance(x, y) {
  if (!x.length || !y.length) return x.length + y.length;
  if (x.length > y.length) [x, y] = [y, x];
  const row = new Int32Array(x.length + 1);
  for (let j = 0; j <= x.length; j++) row[j] = j;
  for (let i = 0; i < y.length; i++) {
    let diag = i, left = i + 1;
    for (let j = 1; j <= x.length; j++) {
      const above = row[j];
      left = Math.min(left + 1, above + 1, diag + (y[i] !== x[j - 1]));
      row[j] = left;
      diag = above;
    }
  }
  return row[x.length];
}

const args = globalThis.Deno ? Deno.args : process.argv.slice(2);
const words = args.map(word => new TextEncoder().encode(word));
const results = [];
for (let i = 0; i < words.length; i++)
  for (let j = i + 1; j < words.length; j++)
    results.push(distance(words[i], words[j]));
console.log(results.join("\n"));
