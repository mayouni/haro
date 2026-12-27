function total(top) {
  let s = 0;
  for (let i = 1; i <= top; i++) {
    if (i % 3 === 0 || i % 5 === 0) s += i;
  }
  return s;
}
console.log(total(20000000));
