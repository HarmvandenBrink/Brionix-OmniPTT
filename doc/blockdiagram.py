#!/usr/bin/env python3
"""Brionix OmniPTT: the block diagram in the README.

    python3 blockdiagram.py            writes img/block-diagram.svg
    python3 blockdiagram.py --png      also img/block-diagram.png (needs cairosvg)
"""
import os, sys

INK, SIGNAL, AMBER, PAPER, GREY = "#0b1f3a", "#00a396", "#d98a00", "#f5f7fa", "#5b6b82"
W, H = 1240, 560
out, labels = [], []


def box(x, y, w, h, title, sub=None, outside=False):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{"#ffffff" if outside else PAPER}" stroke="{GREY if outside else INK}" '
               f'stroke-width="{1.6 if outside else 2}"/>')
    lines = [(title, 16, 700)] + [(s, 13, 400) for s in (sub or [])]
    y0 = y + h / 2 - (len(lines) - 1) * 9
    for i, (t, size, weight) in enumerate(lines):
        out.append(f'<text x="{x + w / 2}" y="{y0 + i * 18 + 5}" font-size="{size}" font-weight="{weight}" fill="{INK if i == 0 else GREY}" text-anchor="middle">{t}</text>')


def line(points, colour=INK, both=False, dashed=False, start=False):
    d = "M" + " L".join("%g,%g" % p for p in points)
    m = "a" + {INK: "i", SIGNAL: "s", AMBER: "p", GREY: "g"}[colour]
    out.append(f'<path d="{d}" fill="none" stroke="{colour}" stroke-width="2.2" stroke-linejoin="round"{" stroke-dasharray=\'6 5\'" if dashed else ""} '
               f'marker-end="url(#{m})"{f" marker-start=\'url(#{m}r)\'" if both else ""}/>')


def label(x, y, text, colour=GREY, anchor="middle"):
    for halo in (True, False):                # a white edge first, so a label can sit on a line
        look = 'fill="#ffffff" stroke="#ffffff" stroke-width="5" stroke-linejoin="round"' if halo else f'fill="{colour}"'
        labels.append(f'<text x="{x}" y="{y}" font-size="12.5" {look} text-anchor="{anchor}">{text}</text>')


defs = "".join(
    f'<marker id="a{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
    f'<marker id="a{k}r" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M10,0 L0,5 L10,10 z" fill="{c}"/></marker>'
    for k, c in (("i", INK), ("s", SIGNAL), ("p", AMBER), ("g", GREY)))

# the board
out.append(f'<rect x="232" y="26" width="802" height="508" rx="16" fill="none" stroke="{INK}" stroke-width="1.6" stroke-dasharray="3 6"/>')
out.append(f'<text x="250" y="52" font-size="14" font-weight="700" fill="{INK}">Brionix OmniPTT board</text>')

# outside the board
box(30, 76, 160, 60, "USB-C charger", ["Power Delivery, 30 W"], outside=True)
box(30, 256, 160, 60, "Browser", ["laptop or phone"], outside=True)
box(30, 424, 160, 60, "Later additions", ["GPS, display, sensor"], outside=True)
box(1100, 226, 120, 120, "Radio", ["UV-5R or", "another K1", "handheld"], outside=True)

# on the board
box(252, 76, 196, 60, "CH224A, 3 A fuse", ["asks for 9 to 20 V"])
box(480, 146, 160, 50, "3.3 V converter")
box(560, 76, 190, 60, "Radio converter", ["set by software"])
box(812, 76, 202, 60, "eFuse", ["on/off, limit, monitor"])
box(446, 256, 228, 60, "ESP32-S3 module", ["Wi-Fi, web server, supervision"])
box(720, 256, 150, 60, "ES8311 codec", ["16 kHz audio"])
box(914, 256, 108, 60, "RF filters", ["in every line"])
box(446, 424, 228, 60, "Expansion sockets", ["J3 for I2C, J4 a serial port"])

# power (amber)
line([(190, 106), (252, 106)], AMBER)
line([(448, 106), (560, 106)], AMBER); label(502, 98, "9 to 20 V", AMBER)
line([(510, 106), (510, 146)], AMBER)
line([(510, 196), (510, 256)], AMBER); label(502, 232, "3.3 V", AMBER, "end")
line([(750, 106), (812, 106)], AMBER)
line([(1014, 106), (1160, 106), (1160, 226)], AMBER); label(1090, 98, "5 to 12.5 V", AMBER); label(1152, 186, "supply", AMBER, "end")

# control and signals (ink)
line([(656, 256), (656, 136)], INK); label(664, 172, "voltage", GREY, "start")
line([(410, 136), (410, 226), (460, 226), (460, 256)], INK, both=True); label(402, 186, "I2C: which voltage", GREY, "end")
line([(913, 136), (913, 226), (668, 226), (668, 256)], INK, both=True); label(905, 216, "on/off, voltage, current, fault", GREY, "end")
line([(674, 286), (720, 286)], INK, both=True); label(697, 276, "I2S")
line([(870, 286), (914, 286)], INK, both=True); label(892, 276, "audio")
line([(620, 316), (620, 366), (968, 366), (968, 316)], INK, both=True); label(790, 358, "PTT, second PTT and the radio's serial port")
line([(1022, 286), (1100, 286)], INK, both=True); label(1068, 270, "K1 plugs"); label(1068, 308, "or cable")
line([(540, 316), (540, 424)], INK, both=True); label(548, 376, "IO4 to IO7", GREY, "start")
line([(446, 454), (190, 454)], GREY, both=True, dashed=True)

# legend
for i, (c, t) in enumerate(((AMBER, "power"), (INK, "signals and control"), (SIGNAL, "network"))):
    out.append(f'<path d="M760,{438 + 22 * i} h44" stroke="{c}" stroke-width="2.6"/>')
    label(814, 442 + 22 * i, t, GREY, "start")

# the network (teal)
line([(190, 286), (446, 286)], SIGNAL, both=True); label(318, 276, "Wi-Fi: HTTPS and WebSocket", SIGNAL)

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="DejaVu Sans, Verdana, Arial, sans-serif">'
       f'<defs>{defs}</defs><rect width="{W}" height="{H}" rx="14" fill="#ffffff"/>{"".join(out)}{"".join(labels)}</svg>')

here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, "img", "block-diagram.svg"), "w") as f:
    f.write(svg)
if "--png" in sys.argv:
    import cairosvg
    cairosvg.svg2png(bytestring=svg.encode(), write_to=os.path.join(here, "img", "block-diagram.png"), output_width=2 * W)
