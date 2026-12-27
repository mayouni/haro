function table(side, seed) {
  const rows = [];
  for (let row = 1; row <= side; row++) {
    const line = [];
    for (let col = 1; col <= side; col++) line.push((row * seed + col) % 10);
    rows.push(line);
  }
  return rows;
}
function multiply(a, b) {
  const side = a.length;
  const c = [];
  for (let i = 0; i < side; i++) {
    const line = new Array(side).fill(0);
    for (let k = 0; k < side; k++) {
      const x = a[i][k];
      for (let j = 0; j < side; j++) line[j] += x * b[k][j];
    }
    c.push(line);
  }
  return c;
}
let sum = 0;
for (const row of multiply(table(400, 3), table(400, 7))) for (const x of row) sum += x;
console.log(sum);
