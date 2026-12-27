"""Draws the picture of Haro's site: a pirogue on the Niger River at Niamey, at low sun.

Haro takes its name from Harobanda, Softanza's operating system, which is named for the bridge
across the Niger River at Niamey. The picture is drawn here, shape by shape, in the manner of the
AYOUNI book covers: a thick dark outline around patches of flat colour. Nothing is traced or
taken from another picture, so the file it writes is this project's own.

    python -I site/tools/draw_river.py            writes site/assets/img/river.svg and the mark: mark.svg, mark-small.svg,
                                                  and each in one colour, -black and -white

The same seed gives the same file, byte for byte.
"""
import math
import os
import random

W, H = 1600, 900
HORIZON = 430
SUN = (1130, 388)
INK = "#17140f"

SKY = [
    ["#232a63", "#3a2a70", "#6b2a7a"],
    ["#6b2a7a", "#8f3566", "#b4491a"],
    ["#b4491a", "#d9772b", "#e0a12e"],
    ["#e0a12e", "#f0c766", "#f3d28a"],
]
WATER = [
    ["#5fb6bc", "#2f8c99", "#1f7a8c"],
    ["#2f8c99", "#1f7a8c", "#0e6b78"],
    ["#1f7a8c", "#0e6b78", "#0e5a6b"],
    ["#0e6b78", "#0e5a6b", "#0a3f4c"],
    ["#0e5a6b", "#0a3f4c", "#232a63"],
    ["#0a3f4c", "#232a63", "#0e5a6b"],
    ["#0a3f4c", "#232a63", "#1b2150"],
]
GLOW = ["#f0c766", "#e0a12e", "#d9772b", "#f3d28a"]
HULL = ["#b4491a", "#e0a12e", "#f6ecd6", "#232a63", "#2f8c99", "#6b2a7a", "#d9772b", "#f0c766"]


def pts(points):
    return " ".join("%.1f,%.1f" % p for p in points)


def poly(points, fill, width=5, extra=""):
    return ('<polygon points="%s" fill="%s" stroke="%s" stroke-width="%s" stroke-linejoin="round"%s/>'
            % (pts(points), fill, INK, width, extra))


def line(points, width, colour=INK, cap="round"):
    return ('<polyline points="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="%s" '
            'stroke-linejoin="round"/>' % (pts(points), colour, width, cap))


def bezier(p0, p1, p2, t):
    u = 1 - t
    return (u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
            u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])


def sky(rng, out):
    cols, rows = 15, 5
    x0, x1, y0, y1 = -30, W + 30, -30, HORIZON + 6
    grid = []
    for r in range(rows + 1):
        row = []
        for c in range(cols + 1):
            x = x0 + (x1 - x0) * c / cols
            y = y0 + (y1 - y0) * r / rows
            if 0 < c < cols:
                x += rng.uniform(-26, 26)
            if 0 < r < rows:
                y += rng.uniform(-22, 22)
            row.append((x, y))
        grid.append(row)
    for r in range(rows):
        for c in range(cols):
            a, b, d, e = grid[r][c], grid[r][c + 1], grid[r + 1][c + 1], grid[r + 1][c]

            def colour():
                band = min(3, r * 4 // rows + (1 if r == rows - 1 else 0))
                roll = rng.random()
                if roll < 0.16 and band > 0:
                    band -= 1
                elif roll > 0.86 and band < 3:
                    band += 1
                return rng.choice(SKY[band])

            kind = rng.random()
            if kind < 0.45:
                out.append(poly([a, b, d, e], colour()))
            elif kind < 0.72:
                out.append(poly([a, b, d], colour()))
                out.append(poly([a, d, e], colour()))
            else:
                out.append(poly([a, b, e], colour()))
                out.append(poly([b, d, e], colour()))


def sun(out):
    cx, cy = SUN
    out.append('<g clip-path="url(#above)">')
    n = 14
    for i in range(n):
        a0 = 2 * math.pi * i / n
        a1 = 2 * math.pi * (i + 1) / n
        ring = [(cx + 122 * math.cos(a0), cy + 122 * math.sin(a0)),
                (cx + 122 * math.cos(a1), cy + 122 * math.sin(a1)),
                (cx + 84 * math.cos(a1), cy + 84 * math.sin(a1)),
                (cx + 84 * math.cos(a0), cy + 84 * math.sin(a0))]
        out.append(poly(ring, "#d9772b" if i % 2 else "#e0a12e", 4))
    out.append('<circle cx="%d" cy="%d" r="84" fill="#f0c766" stroke="%s" stroke-width="5"/>' % (cx, cy, INK))
    out.append('<circle cx="%d" cy="%d" r="50" fill="#f6ecd6" stroke="%s" stroke-width="5"/>' % (cx, cy, INK))
    out.append('</g>')


def bank(rng, out):
    # the far bank: a low band of greens, two houses, acacias and palms
    top = []
    x = -30
    while x <= W + 30:
        top.append((x, HORIZON - 12 - rng.uniform(0, 16)))
        x += rng.uniform(80, 150)
    cuts = list(range(len(top) - 1))
    greens = ["#1f4d3a", "#2c6638", "#274f2d", "#3f7350"]
    for i in cuts:
        a, b = top[i], top[i + 1]
        out.append(poly([a, b, (b[0], HORIZON + 8), (a[0], HORIZON + 8)], rng.choice(greens), 4))

    def acacia(x, h, rx):
        base = HORIZON - 16
        out.append(line([(x, base), (x - 4, base - h * 0.55), (x - 16, base - h)], 7))
        out.append(line([(x - 4, base - h * 0.55), (x + 16, base - h)], 6))
        out.append('<ellipse cx="%d" cy="%d" rx="%d" ry="%d" fill="#2c6638" stroke="%s" stroke-width="5"/>'
                   % (x, base - h - 6, rx, int(rx * 0.3), INK))
        out.append('<ellipse cx="%d" cy="%d" rx="%d" ry="%d" fill="#3f7350" stroke="%s" stroke-width="3"/>'
                   % (x - rx * 0.3, base - h - 9, int(rx * 0.42), int(rx * 0.14), INK))

    def palm(x, h, lean):
        base = HORIZON - 16
        topx, topy = x + lean, base - h
        out.append(line([(x, base), (x + lean * 0.35, base - h * 0.5), (topx, topy)], 7))
        for ang in (-150, -115, -80, -45, -10, 200):
            rad = math.radians(ang)
            tip = (topx + 46 * math.cos(rad), topy + 46 * math.sin(rad) + 10)
            mid = (topx + 26 * math.cos(rad), topy + 26 * math.sin(rad) - 6)
            out.append(line([(topx, topy), mid, tip], 6, "#1f4d3a"))
        out.append('<circle cx="%.1f" cy="%.1f" r="7" fill="#b4491a" stroke="%s" stroke-width="3"/>' % (topx, topy, INK))

    def house(x, w, wall):
        base = HORIZON - 12
        out.append(poly([(x, base), (x, base - 30), (x + w, base - 30), (x + w, base)], wall, 4))
        out.append(poly([(x - 8, base - 30), (x + w / 2, base - 56), (x + w + 8, base - 30)], "#b4491a", 4))
        out.append(poly([(x + w * 0.4, base), (x + w * 0.4, base - 18), (x + w * 0.62, base - 18), (x + w * 0.62, base)],
                        "#232a63", 3))

    acacia(150, 62, 58)
    house(262, 54, "#f6ecd6")
    house(334, 44, "#e0a12e")
    acacia(452, 48, 44)
    palm(640, 92, 10)
    palm(700, 74, -8)
    acacia(880, 40, 38)
    palm(1392, 84, 9)
    acacia(1506, 58, 54)


def wave(level, x, depth, phase):
    amp = 3 + depth * 2.1
    return level + amp * math.sin(phase + x / (70 + depth * 16)) + 0.4 * amp * math.sin(1.7 * phase + x / 31.0)


def water(rng, out):
    levels = [HORIZON, 462, 500, 546, 604, 676, 764, H + 40]
    phases = [rng.uniform(0, 6.28) for _ in levels]

    def edge(i, xa, xb):
        if i == 0:
            return [(xa, HORIZON), (xb, HORIZON)]
        if i == len(levels) - 1:
            return [(xa, H + 40), (xb, H + 40)]
        steps = max(2, int(abs(xb - xa) / 18))
        return [(xa + (xb - xa) * k / steps, wave(levels[i], xa + (xb - xa) * k / steps, i, phases[i]))
                for k in range(steps + 1)]

    for band in range(len(levels) - 1):
        spacing = 96 + band * 30
        x = -40 - rng.uniform(0, spacing)
        slant = rng.uniform(-18, 18)
        while x < W + 40:
            step = spacing * rng.uniform(0.7, 1.35)
            nxt = x + step
            nslant = rng.uniform(-22, 22)
            top = edge(band, x, nxt)
            bottom = edge(band + 1, x + slant, nxt + nslant)
            centre = (x + nxt) / 2
            reach = 64 + band * 15
            if band < 5 and abs(centre - SUN[0]) < reach and rng.random() < 0.96 - band * 0.08:
                fill = rng.choice(GLOW)
            else:
                fill = rng.choice(WATER[band])
            out.append(poly(top + bottom[::-1], fill, 4))
            x, slant = nxt, nslant


def pirogue(rng, out):
    bow, stern = (800, 590), (1496, 576)
    top_c, bottom_c = (1140, 676), (1140, 800)

    # what it carries: two jars and a bundle, behind the near side
    def jar(cx, base, rx, ry, fill, band):
        body = []
        for k in range(25):
            a = math.pi * 2 * k / 24
            body.append((cx + rx * math.cos(a) * (1 - 0.12 * math.sin(a)), base - ry + ry * math.sin(a)))
        out.append(poly(body, fill, 5))
        out.append(poly([(cx - rx * 0.86, base - ry * 1.12), (cx + rx * 0.86, base - ry * 1.12),
                         (cx + rx * 0.9, base - ry * 0.82), (cx - rx * 0.9, base - ry * 0.82)], band, 4))
        out.append(poly([(cx - rx * 0.42, base - ry * 2.24), (cx + rx * 0.42, base - ry * 2.24),
                         (cx + rx * 0.34, base - ry * 1.9), (cx - rx * 0.34, base - ry * 1.9)], band, 4))
        zig = []
        n = 8
        for k in range(n + 1):
            zig.append((cx - rx * 0.8 + 1.6 * rx * k / n, base - ry * (0.62 if k % 2 else 0.36)))
        out.append(line(zig, 4))

    jar(1024, 652, 46, 42, "#d9772b", "#f6ecd6")
    jar(1124, 660, 40, 38, "#2f8c99", "#f0c766")
    out.append(poly([(1176, 676), (1188, 612), (1250, 606), (1268, 676)], "#f6ecd6", 5))
    out.append(line([(1192, 634), (1262, 630)], 4))
    out.append(line([(1222, 608), (1224, 676)], 4))

    # the boatman, standing at the stern with the pole
    bx = 1362
    out.append(poly([(bx - 26, 506), (bx - 8, 500), (bx - 16, 634), (bx - 52, 634)], "#f6ecd6", 5))
    out.append(poly([(bx - 8, 500), (bx + 12, 500), (bx + 10, 634), (bx - 16, 634)], "#232a63", 5))
    out.append(poly([(bx + 12, 500), (bx + 30, 508), (bx + 52, 634), (bx + 10, 634)], "#f6ecd6", 5))
    out.append(poly([(bx - 40, 588), (bx - 20, 586), (bx - 22, 628), (bx - 46, 630)], "#e0a12e", 4))
    out.append(poly([(bx + 24, 590), (bx + 40, 592), (bx + 46, 632), (bx + 20, 630)], "#b4491a", 4))
    out.append(poly([(bx - 9, 500), (bx + 1, 532), (bx + 12, 500)], "#f0c766", 4))
    out.append('<circle cx="%d" cy="476" r="22" fill="#4a2e1b" stroke="%s" stroke-width="5"/>' % (bx, INK))
    out.append(poly([(bx - 27, 470), (bx - 22, 448), (bx - 2, 438), (bx + 20, 444), (bx + 28, 466), (bx + 4, 458)],
                    "#f6ecd6", 5))
    out.append(poly([(bx + 20, 444), (bx + 40, 452), (bx + 30, 480), (bx + 28, 466)], "#f6ecd6", 4))
    pole = [(1238, 408), (1450, 778)]
    out.append(line(pole, 12))
    out.append(line(pole, 5, "#d9772b"))
    for shoulder, hand in (((bx - 22, 512), (1308, 530)), ((bx + 26, 514), (1336, 579))):
        out.append(line([shoulder, hand], 19))
        out.append(line([shoulder, hand], 10, "#4a2e1b"))

    # the near side of the hull, in patches
    cuts = [0.0]
    while cuts[-1] < 1.0:
        cuts.append(min(1.0, cuts[-1] + rng.uniform(0.07, 0.12)))
    if cuts[-1] - cuts[-2] < 0.05:
        cuts.pop(-2)
    last = None
    for i in range(len(cuts) - 1):
        t0, t1 = cuts[i], cuts[i + 1]
        n = 8
        top = [bezier(bow, top_c, stern, t0 + (t1 - t0) * k / n) for k in range(n + 1)]
        bottom = [bezier(bow, bottom_c, stern, t0 + (t1 - t0) * k / n) for k in range(n + 1)]
        fill = rng.choice([c for c in HULL if c != last])
        last = fill
        shape = top + bottom[::-1]
        out.append(poly(shape, fill, 6))
        roll = rng.random()
        if roll < 0.3:
            out.append('<polygon points="%s" fill="url(#dots)" stroke="none"/>' % pts(shape))
        elif roll < 0.55:
            out.append('<polygon points="%s" fill="url(#stripes)" stroke="none"/>' % pts(shape))
    rim = [bezier(bow, top_c, stern, k / 40) for k in range(41)]
    out.append(line(rim, 9))

    # the water at the hull
    for x0, y0, w in ((880, 722, 92), (1040, 748, 120), (1226, 750, 110), (1384, 726, 84), (746, 664, 60), (1500, 650, 64)):
        out.append(line([(x0, y0), (x0 + w * 0.25, y0 - 7), (x0 + w * 0.5, y0), (x0 + w * 0.75, y0 - 7), (x0 + w, y0)],
                        5, "#f6ecd6"))


def birds(out):
    for x, y, s in ((330, 150, 1.0), (404, 118, 0.8), (262, 206, 0.7), (468, 176, 0.6)):
        out.append(line([(x - 22 * s, y - 6 * s), (x - 9 * s, y - 13 * s), (x, y), (x + 9 * s, y - 13 * s),
                         (x + 22 * s, y - 6 * s)], 5))


def river_svg():
    rng = random.Random(2026)
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" role="img" '
           'aria-labelledby="river-title" preserveAspectRatio="xMidYMid slice">' % (W, H),
           '<title id="river-title">A pirogue on the Niger River at Niamey, at low sun: a boatman stands at '
           'the stern with a pole, two jars and a bundle ride in the boat, and the far bank carries houses, '
           'acacias and palms</title>',
           '<defs>',
           '<clipPath id="above"><rect x="0" y="0" width="%d" height="%d"/></clipPath>' % (W, HORIZON),
           '<clipPath id="frame"><rect x="0" y="0" width="%d" height="%d"/></clipPath>' % (W, H),
           '<pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">'
           '<circle cx="4" cy="4" r="2.2" fill="%s"/><circle cx="12" cy="12" r="2.2" fill="%s"/></pattern>' % (INK, INK),
           '<pattern id="stripes" width="14" height="14" patternUnits="userSpaceOnUse" patternTransform="rotate(38)">'
           '<rect x="0" y="0" width="4" height="14" fill="%s"/></pattern>' % INK,
           '</defs>',
           '<g clip-path="url(#frame)">',
           '<rect x="0" y="0" width="%d" height="%d" fill="#0e5a6b"/>' % (W, H)]
    sky(rng, out)
    sun(out)
    birds(out)
    water(rng, out)
    bank(rng, out)
    pirogue(rng, out)
    out.append('</g></svg>')
    return "\n".join(out) + "\n"


# The mark. The Principal chose it on 2026-12-27 ("A better option from Gemini AI"): an image that joins two of the three this
# desk had put to him, the pirogue and the sun with its image on the river. It is redrawn here as a drawing a browser keeps
# sharp at every size: a disc; above, the low sun in three rings; below, the river, lighter in its middle where the sun's
# image lies, and cut by three ripples; and on the river the pirogue, its two jars, its boatman and his pole. The ripples
# and the air above the pirogue's side are clear, so the page shows through them. Its colours are the image's.
MARK_WARM = ("#d45837", "#e68035", "#eca337")   # the sun's rings, from the rim inward
MARK_SUN = "#f8e9c8"
MARK_NAVY = "#0c2028"                            # the pirogue, the jars, the boatman, the pole
MARK_DEEP, MARK_SEA = "#12414d", "#2c7386"       # the river: its rim and its middle
MARK_TOP = "M8.5 33.9Q14.5 37.6 22 38.6H46Q53.5 37.6 59.6 33.9"   # the pirogue's side, from one tip to the other


def _mark_chord(y):
    return math.sqrt(900 - (y - 32) ** 2)


def _mark_sun():
    rings = "".join('<path d="M%s 32a%s %s 0 0 1 %s 0z" fill="%s"/>\n' % (32 - r, r, r, 2 * r, c)
                    for r, c in zip((30, 22.6, 15.5), MARK_WARM))
    return rings + '<circle cx="32" cy="32" r="8.6" fill="%s"/>\n' % MARK_SUN


def _mark_river(top, cuts, boat, mid, low):
    def ripple(y, start):
        return "M%s %sq7-2.2 14 0" % (start, y) + "t14 0" * 5
    x, y1 = _mark_chord(top), cuts[0][0]
    x1 = _mark_chord(y1)
    xm, xl = math.sqrt(mid * mid - (y1 - 32) ** 2), math.sqrt(max(mid * mid - (low - 32) ** 2, 0))
    mask = '<mask id="river" maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64"><rect width="64" height="64" fill="#fff"/>'
    mask += "".join('<path d="%s" stroke="#000" stroke-width="%s" fill="none"/>' % (ripple(y, start), w) for y, w, start in cuts)
    if boat:
        mask += '<path d="%sZ" stroke="#000" stroke-width=".8"/>' % MARK_TOP
    mask += "</mask>\n"
    body = '<path d="M%.2f %sH%.2fA30 30 0 0 1 %.2f %sz" fill="%s"/>' % (32 - x, top, 32 + x, 32 - x, top, MARK_DEEP)
    body += '<path d="M%.2f %sH%.2fA30 30 0 0 1 %.2f %sH%.2fA30 30 0 0 1 %.2f %sz" fill="%s"/>' % (
        32 - x, top, 32 + x, 32 + x1, y1, 32 - x1, 32 - x, top, MARK_SEA)
    body += '<path d="M%.2f %sH%.2fA%s %s 0 0 1 %.2f %sH%.2fA%s %s 0 0 1 %.2f %sz" fill="%s"/>' % (
        32 - xm, y1, 32 + xm, mid, mid, 32 + xl, low, 32 - xl, mid, mid, 32 - xm, y1, MARK_SEA)
    return mask + '<g mask="url(#river)">%s</g>\n' % body


def _mark_jar(cx, cy, r, rim, rim_w, neck_w):
    return ('<circle cx="%s" cy="%s" r="%s"/><rect x="%.2f" y="%s" width="%s" height="1.15" rx=".45"/>'
            '<rect x="%.2f" y="%s" width="%s" height="%.2f"/>' % (cx, cy, r, cx - rim_w / 2, rim, rim_w, cx - neck_w / 2, rim + .9, neck_w, cy - r - rim))


def mark_svg():
    hull = MARK_TOP + "C58.2 38.6 54.2 41.2 49 42.5C44 43.8 40 45 35 44.4C30 43.8 26 44.6 21 43.6C15 42.3 10.6 39.4 8.5 33.9Z"
    boat = '<g fill="%s">\n<path d="%s"/>\n' % (MARK_NAVY, hull)
    boat += _mark_jar(24.35, 35.2, 3.25, 29.75, 5.3, 2.6) + _mark_jar(31.7, 35.85, 2.75, 31.5, 4.4, 2.2) + "\n"
    boat += '<circle cx="48.4" cy="19.2" r="2.2"/><path d="M45.2 38.8L45.6 27.6Q45.6 23.1 48.3 22.9Q50.9 23.1 50.8 28.6L50.4 38.8Z"/>\n</g>\n'
    boat += '<path d="M47.2 24.4L45 27.2" stroke="%s" stroke-width="2.2" stroke-linecap="round"/>\n' % MARK_NAVY
    boat += '<path d="M49 7.2L41.6 38.6" stroke="%s" stroke-width="1.75" stroke-linecap="round"/>\n' % MARK_NAVY
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="Haro">\n' + _mark_sun()
            + _mark_river(33.9, ((39.6, 1.7, -3), (47.6, 2.2, -9), (54.2, 2.4, -2)), True, 25.0, 53.2) + boat + "</svg>\n")


def mark_small_svg():
    # the mark where it is small, a browser's tab and the workbench's bar: the sun, the river and two ripples, as the
    # image itself draws its smallest size
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="Haro">\n' + _mark_sun()
            + _mark_river(34.2, ((41.2, 2.9, -4), (49.6, 3.1, -11)), False, 24.0, 49.6) + "</svg>\n")


def mark_mono_svg(colour, small=False):
    # The mark in one colour, for a ground where its colours do not read (the Principal, 2026-12-27: "Use this version of
    # the logo also, when required, in black and white versions, especially when bachground does not fit with the coloured
    # version", with the one-colour drawing of his image). A disc of one colour, and cut out of it, so the ground shows
    # through: the low sun, the line of the horizon, the pirogue's underside, the ripples, the pole, and a line around the
    # boatman. Small, it keeps the sun, the horizon and two ripples.
    def cut(d, w):
        return '<path d="%s" stroke="#000" stroke-width="%s" stroke-linecap="round" stroke-linejoin="round" fill="none"/>' % (d, w)

    def ripple(y, start):
        return "M%s %sq7-2.2 14 0" % (start, y) + "t14 0" * 5
    robe = "M45.2 39.4L45.6 27.6Q45.6 23.1 48.3 22.9Q50.9 23.1 50.8 28.6L50.4 39.4Z"
    mask = '<mask id="cut" maskUnits="userSpaceOnUse" x="0" y="0" width="64" height="64"><rect width="64" height="64" fill="#fff"/>\n'
    if small:
        mask += '<path d="M21.5 32a10.5 10.5 0 0 1 21 0z"/><path d="M0 32h64v2.5h-64z"/>'
        mask += cut(ripple(41.4, -4), 3) + cut(ripple(49.8, -11), 3.2)
    else:
        # the sun, the horizon's line from rim to rim, and the thin air between that line and the pirogue's side, which
        # in one colour stands higher than in the coloured mark: the pirogue is one dark shape under the line
        mask += '<path d="M22.8 32a9.2 9.2 0 0 1 18.4 0z"/><path d="M0 32h64v2.4h-64z"/><path d="M8.5 32.5H59.6V33.4Q44 35.3 32 35.3Q20 35.3 8.5 33.4Z"/>\n'
        # the boatman and the foot of his pole stay, so they stand dark in that air
        mask += '<path d="%s" fill="#fff"/><path d="M43.3 31.4L42.5 35.6" stroke="#fff" stroke-width="1.75"/>\n' % robe
        # the ripple under the pirogue, from one tip to the other, which draws its underside; and two more
        mask += cut("M7.4 34.6C10 38.8 15 41.6 21 43C26 44 30 43.2 35 43.8C40 44.4 44 43.2 49 41.9C54.6 40.5 58.8 38.2 60.6 34.6", 2.3)
        mask += cut(ripple(48.2, -9), 2.5) + cut(ripple(54.6, -2), 2.7) + "\n"
        # above the horizon the boatman and the pole are drawn by a clear line, as the sky around them is the mark's one colour
        mask += cut("M45.55 31.6L45.6 27.6Q45.6 23.1 48.3 22.9Q50.9 23.1 50.8 28.6L50.7 31.6", 1.05)
        mask += '<circle cx="48.4" cy="19.2" r="2.2" stroke="#000" stroke-width="1.05" fill="none"/>'
        mask += cut("M49 7.2L43.35 31.2", 1.35)
    mask += "\n</mask>\n"
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" role="img" aria-label="Haro">\n' + mask
            + '<circle cx="32" cy="32" r="30" fill="%s" mask="url(#cut)"/>\n</svg>\n' % colour)


MARK_BLACK, MARK_WHITE = MARK_NAVY, "#f6ecd6"    # "black" is the mark's own ink; "white" is the site's pale ground colour


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    img = os.path.join(here, "..", "assets", "img")
    os.makedirs(img, exist_ok=True)
    marks = (("mark.svg", mark_svg()), ("mark-small.svg", mark_small_svg()),
             ("mark-black.svg", mark_mono_svg(MARK_BLACK)), ("mark-white.svg", mark_mono_svg(MARK_WHITE)),
             ("mark-small-black.svg", mark_mono_svg(MARK_BLACK, True)), ("mark-small-white.svg", mark_mono_svg(MARK_WHITE, True)))
    for name, text in (("river.svg", river_svg()),) + marks:
        with open(os.path.join(img, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("wrote", name, len(text), "bytes")


if __name__ == "__main__":
    main()
