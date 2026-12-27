function counted(times) {
  const counts = new Map();
  for (let i = 1; i <= times; i++) {
    const key = "key" + String((i * 7919) % 5003);
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return counts;
}
const counts = counted(1000000);
console.log(counts.size);
console.log(counts.get("key42") ?? 0);
