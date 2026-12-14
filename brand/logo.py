#!/usr/bin/env python3
"""Brionix logo, drawn from strokes (no typeface involved).

    python3 logo.py <output folder>

The mark is a capital B made of a mast and one full wavelength of a standing wave: two half-wave loops with
nodes at the top, the middle and the bottom.  The thin mirrored loops are the other half of the envelope."""
import math, os, sys, io

INK, SIGNAL, AMBER, PAPER = "#0b1f3a", "#00b3a4", "#ffb020", "#f5f7fa"
N = 160                                      # points along the wave
W = 13.0                                     # stroke of the letters at a cap height of 100
SPLIT, A1, A2, P = 0.47, 34.0, 38.0, 0.6     # the wave: where the middle node sits, width of the two loops, roundness

def wave(mirror=False):
    pts, n = [], N
    for i in range(n + 1):
        t = i / n
        u, a = (t / SPLIT, A1) if t <= SPLIT else ((t - SPLIT) / (1 - SPLIT), A2)
        x = a * math.sin(math.pi * u) ** P
        pts.append((-x if mirror else x, 100 * t))
    return "M" + " L".join("%.1f,%.1f" % q for q in pts)

def stroke(d, colour, w=W):
    return f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="{w:g}" stroke-linecap="round" stroke-linejoin="round"/>'

def mark(fg, accent, ghost=True, w=W):
    """the B; returns (svg, left, right) with left/right the extent of the ink at stroke centre lines"""
    s = (stroke(wave(mirror=True), accent, w * 0.42) if ghost else "") + stroke("M0,100 V0", fg, w) + stroke(wave(), fg, w)
    return s, (-A2 if ghost else 0.0), A2

def word(fg, start="R", o_style="plain", accent=None):
    """the letters after the B (or all of them with start='B'); returns (svg, width)"""
    out, x = [], 0.0
    if start == "B":
        out.append(stroke(f"M{x},100 V0 H{x+30} a25,25 0 0 1 0,50 H{x} M{x+30},50 H{x+34} a25,25 0 0 1 0,50 H{x}", fg)); x += 59 + 27
    out.append(stroke(f"M{x},100 V0 H{x+30} a25,25 0 0 1 0,50 H{x} M{x+28},50 L{x+58},100", fg)); x += 58 + 27          # R
    out.append(stroke(f"M{x},0 V100", fg)); x += 27                                                                    # I
    cx = x + 50                                                                                                       # O
    out.append(stroke(f"M{cx-50},50 a50,50 0 1 0 100,0 a50,50 0 1 0 -100,0", fg))
    if o_style == "fronts":                  # wave fronts leaving the I: circles that all touch at the left
        for r, k in ((32, 0.62), (15, 0.62)):
            c = cx - 50 + r
            out.append(stroke(f"M{c-r},50 a{r},{r} 0 1 0 {2*r},0 a{r},{r} 0 1 0 {-2*r},0", accent or fg, W * k))
    x += 100 + 27
    out.append(stroke(f"M{x},100 V0 L{x+62},100 V0", fg)); x += 62 + 27                                                # N
    out.append(stroke(f"M{x},0 V100", fg)); x += 27                                                                    # I
    out.append(stroke(f"M{x},0 L{x+66},100 M{x+66},0 L{x},100", fg)); x += 66                                          # X
    return "".join(out), x

def omniptt(c_light, c_bold, w_light=9.0, w_bold=15.0, gap=30.0):
    """the product name in capitals: OMNI light, PTT bold"""
    out, x = [], 0.0
    cx = x + 50; out.append(stroke(f"M{cx-50},50 a50,50 0 1 0 100,0 a50,50 0 1 0 -100,0", c_light, w_light)); x += 100 + gap      # O
    out.append(stroke(f"M{x},100 V0 L{x+40},66 L{x+80},0 V100", c_light, w_light)); x += 80 + gap                                 # M
    out.append(stroke(f"M{x},100 V0 L{x+62},100 V0", c_light, w_light)); x += 62 + gap                                            # N
    out.append(stroke(f"M{x},0 V100", c_light, w_light)); x += gap + 6                                                           # I
    out.append(stroke(f"M{x},100 V0 H{x+30} a26,26 0 0 1 0,52 H{x}", c_bold, w_bold)); x += 56 + gap                               # P
    for i in range(2):
        out.append(stroke(f"M{x},0 H{x+64} M{x+32},0 V100", c_bold, w_bold)); x += 64 + gap                                       # T T
    return "".join(out), x - gap

def morse(fg, unit=13.0):
    """the letter B in Morse: dah dit dit dit"""
    s, x = stroke(f"M0,0 H{2*unit}", fg, unit), 2 * unit + 2 * unit
    for i in range(3):
        s += stroke(f"M{x},0 h0.01", fg, unit); x += 2 * unit
    return s, x - 2 * unit

def frame(body, x0, y0, x1, y1, bg=None, pad=16, px=None):
    vb = (x0 - pad, y0 - pad, x1 - x0 + 2 * pad, y1 - y0 + 2 * pad)
    rect = f'<rect x="{vb[0]:g}" y="{vb[1]:g}" width="{vb[2]:g}" height="{vb[3]:g}" fill="{bg}"/>' if bg else ""
    size = f' width="{px}" height="{px * vb[3] / vb[2]:.0f}"' if px else ""
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb[0]:g} {vb[1]:g} {vb[2]:g} {vb[3]:g}"{size}>{rect}{body}</svg>'

def logo(fg, accent, bg=None, ghost=True):
    """the wordmark: the B is the mark, the other letters follow"""
    m, left, right = mark(fg, accent, ghost)
    w, ww = word(fg)
    gap = 27 + 2
    body = m + f'<g transform="translate({right + gap:g},0)">{w}</g>'
    return frame(body, left - (W * 0.21 if ghost else W / 2), -W / 2, right + gap + ww + W / 2, 100 + W / 2, bg)

def lockup(fg, accent, bg=None, ghost=True, pad=16):
    """the logo: the mark, then the name"""
    m, left, right = mark(fg, accent, ghost, 14)
    w, ww = word(fg, "B")
    k, x = 0.58, right + 7 + 30
    body = m + f'<g transform="translate({x:g},{50 - 50 * k:g}) scale({k})">{w}</g>'
    return frame(body, left - (3 if ghost else 7), -7, x + k * (ww + W / 2), 107, bg, pad)

def product(fg, accent, bg=None, ghost=True, pad=16, w_light=11.0, w_bold=19.0):
    """the logo with the product name OmniPTT under the company name"""
    m, left, right = mark(fg, accent, ghost, 14)
    w, ww = word(fg, "B")
    k, k2, x = 0.50, 0.33, right + 7 + 30
    gap = (k * ww / k2 - 426 - 6) / 6                   # letter spacing that makes the product name as wide as the company name
    o, ow = omniptt(accent, accent, w_light, w_bold, gap)
    body = m + f'<g transform="translate({x:g},0) scale({k})">{w}</g><g transform="translate({x:g},{100 - 100 * k2:g}) scale({k2})">{o}</g>'
    return frame(body, left - (3 if ghost else 7), -7, x + k * (ww + W / 2), 107, bg, pad)

def wordmark(fg, accent, bg=None, ghost=True):
    return logo(fg, accent, bg, ghost)

def mark_only(fg, accent, bg=None, ghost=True, pad=16):
    m, left, right = mark(fg, accent, ghost)
    return frame(m, left - W / 2, -W / 2, right + W / 2, 100 + W / 2, bg, pad)

def icon(bg, fg, accent, ghost=True):
    """square app icon / favicon"""
    m, left, right = mark(fg, accent, ghost)
    cx = (left + right) / 2
    body = f'<rect x="-90" y="-90" width="180" height="180" rx="38" fill="{bg}"/><g transform="translate({-cx*1.05:g},-52.5) scale(1.05)">{m}</g>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-90 -90 180 180">{body}</svg>'

def alt_fronts(fg, accent, bg=None):
    w, ww = word(fg, "B", "fronts", accent)
    return frame(w, -W / 2, -W / 2, ww + W / 2, 100 + W / 2, bg)

def alt_morse(fg, accent, bg=None):
    w, ww = word(fg, "B")
    m, mw = morse(accent)
    return frame(w + f'<g transform="translate(0,134)">{m}</g>', -W / 2, -W / 2, ww + W / 2, 140.5, bg)

FILES = {
    "brionix-logo.svg": lambda: lockup(INK, SIGNAL),
    "brionix-logo-on-dark.svg": lambda: lockup("#ffffff", SIGNAL),
    "brionix-logo-mono.svg": lambda: lockup("#000000", "#000000"),
    "brionix-omniptt.svg": lambda: product(INK, SIGNAL),
    "brionix-omniptt-on-dark.svg": lambda: product("#ffffff", SIGNAL),
    "brionix-omniptt-mono.svg": lambda: product("#000000", "#000000"),
    "brionix-mark.svg": lambda: mark_only(INK, SIGNAL),
    "brionix-mark-on-dark.svg": lambda: mark_only("#ffffff", SIGNAL),
    "brionix-mark-mono.svg": lambda: mark_only("#000000", "#000000"),
    "brionix-icon.svg": lambda: icon(INK, "#ffffff", SIGNAL),
    "brionix-icon-small.svg": lambda: icon(INK, "#ffffff", SIGNAL, False),
    "alternatives/brionix-wordmark.svg": lambda: wordmark(INK, SIGNAL),
    "alternatives/brionix-wave-fronts.svg": lambda: alt_fronts(INK, SIGNAL),
    "alternatives/brionix-morse.svg": lambda: alt_morse(INK, SIGNAL),
}

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(os.path.join(out, "alternatives"), exist_ok=True)
    for name, fn in FILES.items():
        open(os.path.join(out, name), "w").write(fn())
    print("%d files written to %s" % (len(FILES), out))
