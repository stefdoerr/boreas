#!/usr/bin/env python3
"""
Bake the Boreas "ice chunks" face: a seeded, faceted ice mosaic with a jagged
outline. Same seed -> byte-identical output, so the result is committed.

Writes:
  ice/ice.svg               the shards (dark translucent chunks, facet sheen and
                            shade, cracks, glints) on a transparent background;
                            the drifting light in the stylesheet shows through it
  stylesheet-boreas.css     the block between ICE-OUTLINE-BEGIN/END is rewritten
                            with the jagged outline as a CSS clip-path

Algorithm (ported from the design mockup's iceSVG()):
  - Voronoi cells from a jittered COLS x ROWS grid (seed SEED)
  - each cell gets a dark fill whose alpha is its "thickness" (thicker = less
    light through) and is fanned into facets around an off-centre apex; a facet
    gets a faint sheen or shade from its outward normal . LIGHT
  - cracks: dark stroke, a thin light edge offset down-right, dark stroke on top
  - jagged outline: walk the box edge, pulling each point inward

Run from anywhere:  python3 generate_ice.py
"""

import math
import os
import re

HERE  = os.path.dirname(os.path.abspath(__file__))
SVG   = os.path.join(HERE, "ice", "ice.svg")
STYLE = os.path.join(HERE, "stylesheet-boreas.css")

W, H        = 520, 356        # must match .boreas-pedal size in the stylesheet
SEED        = 23
COLS, ROWS  = 6, 4
LIGHT       = (-0.55, -0.83)  # facet shading light direction (from upper left)


def rng(seed):
    state = [seed]
    def r():
        state[0] = (state[0] * 16807) % 2147483647
        return state[0] / 2147483647
    return r


def clip(poly, a, b, c):
    """Clip a convex polygon to the half-plane a*x + b*y <= c."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]
        fp, fq = a * p[0] + b * p[1] - c, a * q[0] + b * q[1] - c
        if fp <= 0:
            out.append(p)
        if (fp < 0) != (fq < 0) and fp != fq:
            t = fp / (fp - fq)
            out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out


def voronoi(pts):
    cells = []
    for i, p in enumerate(pts):
        cell = [(-2, -2), (W + 2, -2), (W + 2, H + 2), (-2, H + 2)]
        for j, q in enumerate(pts):
            if i != j:
                cell = clip(cell, q[0] - p[0], q[1] - p[1],
                            (q[0] ** 2 + q[1] ** 2 - p[0] ** 2 - p[1] ** 2) / 2)
        cells.append(cell)
    return cells


def f1(v):
    return f"{v:.1f}"


def path(points):
    return "M" + "L".join(f"{f1(x)} {f1(y)}" for x, y in points) + "Z"


def build():
    r = rng(SEED)
    pts = [((x + .5 + (r() - .5) * .8) * W / COLS, (y + .5 + (r() - .5) * .8) * H / ROWS)
           for y in range(ROWS) for x in range(COLS)]
    facets, cracks, glints = [], [], []
    for cell in voronoi(pts):
        cx = sum(p[0] for p in cell) / len(cell)
        cy = sum(p[1] for p in cell) / len(cell)
        ax, ay, thick = cx + (r() - .5) * 18, cy + (r() - .5) * 18, .28 + r() * .42
        facets.append(f'<path d="{path(cell)}" fill="rgba(2,16,38,{thick:.2f})"/>')
        for k, p in enumerate(cell):
            q = cell[(k + 1) % len(cell)]
            mx, my = (p[0] + q[0]) / 2 - ax, (p[1] + q[1]) / 2 - ay
            ln = math.hypot(mx, my) or 1
            lit = (mx / ln) * LIGHT[0] + (my / ln) * LIGHT[1]
            tone = (f"rgba(200,238,255,{lit * .16:.3f})" if lit > 0
                    else f"rgba(0,10,30,{-lit * .22:.3f})")
            facets.append(f'<path d="M{f1(ax)} {f1(ay)}L{f1(p[0])} {f1(p[1])}L{f1(q[0])} {f1(q[1])}Z" fill="{tone}"/>')
        cracks.append(f'<path d="{path(cell)}"/>')
        if r() < .35:
            v = cell[int(r() * len(cell))]
            glints.append(f'<circle cx="{f1(v[0])}" cy="{f1(v[1])}" r="{f1(1 + r() * 1.5)}"/>')

    # jagged outline
    o, step, inset = [], 36, 14
    def push(x, y, nx, ny):
        o.append((x + nx * (3 + r() * inset), y + ny * (3 + r() * inset)))
    x = 18
    while x < W - 18:
        push(x, 0, 0, 1); x += step * (.6 + r() * .8)
    push(W - 6, 6, -1, 1)
    y = 18
    while y < H - 18:
        push(W, y, -1, 0); y += step * (.6 + r() * .8)
    push(W - 6, H - 6, -1, -1)
    x = W - 18
    while x > 18:
        push(x, H, 0, -1); x -= step * (.6 + r() * .8)
    push(6, H - 6, 1, -1)
    y = H - 18
    while y > 18:
        push(0, y, 1, 0); y -= step * (.6 + r() * .8)
    push(6, 6, 1, 1)
    outline = path(o)
    cracks.append(f'<path d="{outline}" stroke-width="2.2"/>')

    c = "".join(cracks)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
           '<defs><filter id="g" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation=".6"/></filter></defs>'
           f'<g fill="none" stroke="rgba(1,8,18,.9)" stroke-width="1.6" stroke-linejoin="round">{c}</g>'
           f'<g stroke="none">{"".join(facets)}</g>'
           f'<g fill="none" stroke="rgba(200,240,255,.5)" stroke-width=".9" stroke-linejoin="round" transform="translate(.7 1)">{c}</g>'
           f'<g fill="none" stroke="rgba(0,10,25,.85)" stroke-width="1.3" stroke-linejoin="round">{c}</g>'
           f'<g fill="#fff" filter="url(#g)" opacity=".85">{"".join(glints)}</g>'
           '</svg>\n')
    return svg, outline, len(pts)


def main():
    svg, outline, n = build()
    os.makedirs(os.path.dirname(SVG), exist_ok=True)
    with open(SVG, "w", encoding="utf-8") as f:
        f.write(svg)
    with open(STYLE, encoding="utf-8") as f:
        css = f.read()
    block = ("/* ICE-OUTLINE-BEGIN (written by generate_ice.py — do not edit) */\n"
             f".boreas-pedal{{{{{{cns}}}}}} .ice-clip {{ clip-path: path('{outline}'); }}\n"
             "/* ICE-OUTLINE-END */")
    new, count = re.subn(r"/\* ICE-OUTLINE-BEGIN.*?/\* ICE-OUTLINE-END \*/", lambda m: block, css, flags=re.DOTALL)
    if count != 1:
        raise SystemExit("stylesheet-boreas.css needs exactly one ICE-OUTLINE-BEGIN/END block")
    if new != css:
        with open(STYLE, "w", encoding="utf-8") as f:
            f.write(new)
    print(f"Wrote {SVG} ({n} chunks, {len(svg)} bytes) and the outline clip-path in {os.path.basename(STYLE)}")


if __name__ == "__main__":
    main()
