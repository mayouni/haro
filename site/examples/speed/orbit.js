function orbit(steps) {
  let x = 1, y = 0, vx = 0, vy = 1;
  const dt = 0.0001;
  for (let i = 0; i < steps; i++) {
    const r2 = x * x + y * y;
    const pull = dt / (r2 * Math.sqrt(r2));
    vx -= x * pull;
    vy -= y * pull;
    x += vx * dt;
    y += vy * dt;
  }
  return x * x + y * y;
}
console.log(Math.abs(orbit(3000000) - 1) < 0.001);
