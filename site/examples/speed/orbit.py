import math

def orbit(steps):
    x, y, vx, vy, dt = 1.0, 0.0, 0.0, 1.0, 0.0001
    for _ in range(steps):
        r2 = x * x + y * y
        pull = dt / (r2 * math.sqrt(r2))
        vx -= x * pull
        vy -= y * pull
        x += vx * dt
        y += vy * dt
    return x * x + y * y

print("true" if abs(orbit(3000000) - 1.0) < 0.001 else "false")
