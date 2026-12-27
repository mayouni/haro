function primes(top) {
  const prime = [];
  for (let i = 0; i <= top; i++) prime.push(true);
  let count = 0;
  for (let i = 2; i <= top; i++) {
    if (prime[i]) {
      count++;
      for (let m = i + i; m <= top; m += i) prime[m] = false;
    }
  }
  return count;
}
console.log(primes(3000000));
