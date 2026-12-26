#!/usr/bin/env python3
"""Brionix OmniPTT rev 8: printable case (tray and lid), made with CadQuery.

    pip install cadquery trimesh
    python3 omniptt_case.py            writes STEP, STL and 3MF files next to this script and checks the fit

Coordinates: x and y are board coordinates in millimetres as in hardware/scripts/design.py (origin at the top-left corner of
the board's bounding box, y pointing down on the drawing); in the model y is negated, z is up, and the outside of the
tray's floor is z = 0.  Change the numbers below and run again.

The case follows the outline of the board, with the step in its right edge.  The board lies on two bosses in opposite corners
and on narrow ribs under its edges: there are parts on its back, and the edges are where none stand.  It is held by two
M2.5 x 12 countersunk screws that go through lid and board into the bosses (2.1 mm holes: the screws cut their own thread).  There are two versions: one for a board with the two jack plugs on its edge, where the case ends
flush with that edge so that it does not come between the board and the radio, and one with that side closed for a board
that is wired through the screw terminal only.  Everything prints without supports: the tray on its floor, the lid on its
outer face.  Copyright (c) 2026 Brionix, MIT License."""
import os, sys, json, zipfile
import cadquery as cq

# ---------------------------------------------------------------- the board (from the design files)
W, H = 50.4, 32.0
BOARD = [(6.3, 0), (W - 5, 0), (W - 5, 9.5), (W - 2.75, 11.75), (W, 11.75), (W, H), (6.3, H)]     # outline
PCB_T = 1.2
HOLES = [(9.25, H - 2.95), (42.45, 2.95)]          # M2.5 mounting holes in opposite corners
HOLE_D = [(5.0, 5.5, 2.8), (5.0, 5.5, 2.8)]        # per hole: post under the lid, boss in the tray, radius of the countersink
SOCKETS = [(10.1, 22.63), (17.25, 22.63)]          # centres of the two expansion sockets J3 (I2C) and J4 (serial); bodies 6.3 x 3.15 mm, 4.4 mm high
SOCK_W, SOCK_L = 6.3, 3.15
MODULE_H = 3.25                                    # the module at its tallest (3.1 +/- 0.15 mm)
HOLD, HOLD_GAP = (9.5, 14.5, 3.0, 6.5), 0.3        # pad under the lid above the module's shield and the air between them: this corner has no screw
LEDS = [(27.45 + 2.7 * i, 1.35, n) for i, n in enumerate(("WIFI", "RAD", "RX", "TX", "PWR"))]
BOOT = (42.8, 7.85)
USB_X, USB_W, USB_H = 17.55, 8.94, 3.16            # receptacle: centre, width, height above the board; its face is 1.3 mm outside the edge
TERM_X0, TERM_X1, TERM_Y0, TERM_H = 23.45, 44.55, H - 6.4, 8.45      # screw terminal (8 contacts): body in x, its inner edge in y, height
TERM_PINS = [(25.1 + 2.54 * i, n) for i, n in enumerate(("V+", "GND", "GND", "TXD", "SPK", "MIC", "PT2", "PTT"))]
# parts as boxes for the fit check: (name, x0, x1, y0, y1, height above the board; negative = below the board)
PARTS = [("module", 0.0, 25.5, 0.9, 18.9, 3.25), ("USB-C receptacle", USB_X - 4.5, USB_X + 4.5, H - 6.1, H + 1.3, 3.3), ("screw terminal", TERM_X0, TERM_X1, TERM_Y0, H - 0.2, 8.6),
         ("inductor of the 3.3 V converter", 29.4, 34.6, 6.15, 11.35, 4.2), ("inductor of the radio's converter", 36.1, 43.3, 18.3, 25.1, 3.1),
         ("expansion sockets", 6.9, 20.4, 20.9, 24.3, 4.6), ("small parts", 6.6, 45.1, 0.3, H - 0.3, 2.0), ("small parts, lower right", 45.1, 50.1, 12.1, H - 0.3, 2.0),
         ("terminal pins", 24.0, 43.98, H - 4.4, H - 2.2, -2.4), ("USB shell pins", USB_X - 4.9, USB_X + 4.9, H - 6.6, H - 0.2, -1.0),
         ("plug lands, back", 43.3, 50.3, 13.0, 18.9, -1.3), ("plug lands, back", 43.3, 50.3, 24.8, 30.7, -1.3)]
# every part on the back as its own box, 1.9 mm high (the tallest are the 1206 capacitors with 1.8 mm): board_parts.py is written from the board file
from board_parts import BACK
PARTS += [("back: " + n, x0, x1, y0, y1, -1.9) for n, x0, x1, y0, y1 in BACK]
# ribs and posts under the board, where nothing stands: x0, x1, y0, y1.  Those under an edge grow out of the wall
RIBS = [(6.35, 7.15, 2.0, 25.5), (8.0, 38.5, -0.5, 1.0), (44.45, 45.9, 6.3, 9.0), (24.0, 48.0, H - 0.95, H + 0.5), (46.2, 49.0, 20.6, 23.2)]

# ---------------------------------------------------------------- the case
WALL, FLOOR, LID = 1.6, 1.6, 1.6
GAP = 0.4                                          # board edge to wall
STANDOFF = 3.0                                     # room under the board (the terminal's pins stick out 2.3 mm)
ROOM = 4.8                                         # room above the board; the smaller inductor is 4.0 mm high.  The terminal comes out through the lid
ANT_AIR = 1.8                                      # air between the antenna end of the module (x = 0) and the wall
XI0, XI1, YI0, YI1 = -ANT_AIR, W + GAP, -GAP, H + GAP         # inside of the tray, its bounding box
XR = BOARD[1][0] + GAP                             # inside of the right wall above the step in the board's edge
ZPB = FLOOR + STANDOFF; ZPT = ZPB + PCB_T; ZW = ZPT + ROOM; ZTOP = ZW + LID
FLUSH = W + 0.3                                 # where the case ends on the radio side in the version for the jack plugs
FLUSH_Y0 = 9.0                                     # ... from here down (the step in the board's edge is at y = 11.75)
LIP, LIP_GAP, LIP_W = 1.6, 0.25, 1.2               # rim under the lid that centres it in the tray
SCREW_PILOT, SCREW_FREE = 2.1, 2.9
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
TEXT_DEPTH = 0.4

def box(x0, x1, y0, y1, z0, z1):                   # board coordinates
    return cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, -y1, z0))
def cyl(x, y, d, z0, z1): return cq.Workplane("XY").circle(d / 2).extrude(z1 - z0).translate((x, -y, z0))
def slab(d, z0, z1):
    """the outline of the board, drawn out over the antenna end and grown by d (corners rounded with radius d), from z0 to z1"""
    pts = [(XI0 + GAP, 0)] + BOARD[1:-1] + [(XI0 + GAP, H)]
    return cq.Workplane("XY").polyline([(x, -y) for x, y in pts]).close().offset2D(d, "arc").extrude(z1 - z0).translate((0, 0, z0))
def flush_cut(): return box(FLUSH, XI1 + WALL + 1, FLUSH_Y0, YI1 + WALL + 1, -1, ZTOP + 1)
def text(s, size, x, y, vertical=False):
    t = cq.Workplane("XY").text(s, size, TEXT_DEPTH + 0.01, fontPath=FONT, halign="center", valign="center", combine=False)
    if vertical: t = t.rotate((0, 0, 0), (0, 0, 1), 90)
    return t.translate((x, -y, ZTOP - TEXT_DEPTH))

def logo(cx, cy, width):
    """the Brionix logo with the product name, sunk into the lid: outlines from logo-lid.json (made by ../brand/logo.py and
    make_logo.py), 'width' mm wide, centred on (cx, cy)"""
    out = []
    for pg in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo-lid.json")))["polygons"]:
        solid = lambda pts: cq.Workplane("XY").polyline([(cx + x * width, -(cy + y * width)) for x, y in pts]).close().extrude(TEXT_DEPTH + 0.01)
        s = solid(pg["outer"])
        for h in pg["holes"]: s = s.cut(solid(h))
        out.append(s.translate((0, 0, ZTOP - TEXT_DEPTH)))
    return out

def tray(plugs=True):
    t = slab(GAP + WALL, 0, ZW).faces("<Z").chamfer(0.5)
    t = t.cut(slab(GAP, FLOOR, ZW + 1))
    for (x, y), d in zip(HOLES, HOLE_D): t = t.union(cyl(x, y, d[1], FLOOR - 0.1, ZPB))
    for x0, x1, y0, y1 in RIBS: t = t.union(box(x0, x1, y0, y1, FLOOR - 0.1, ZPB))
    for x, y in HOLES: t = t.cut(cyl(x, y, SCREW_PILOT, -1, ZPB + 1))
    # USB-C: a slot from above, so the board can be lowered in; outside a shallow pocket for the plug's body
    t = t.cut(box(USB_X - 4.9, USB_X + 4.9, YI1 - 0.1, YI1 + WALL + 1, ZPT - 0.2, ZW + 1))
    t = t.cut(box(USB_X - 6.5, USB_X + 6.5, YI1 + WALL - 0.6, YI1 + WALL + 1, ZPT + 1.6 - 3.6, ZW + 1))
    # screw terminal: the wall in front of it ends just above the board, below the wire openings
    t = t.cut(box(USB_X + 4.8, TERM_X1 + 0.5, YI1 - 0.1, YI1 + WALL + 1, ZPT + 0.4, ZW + 1))                # no pillar between this opening and the slot
    if plugs: t = t.cut(flush_cut())                                                                  # the two jack plugs leave through the open side
    return t

def lid(plugs=True):
    l = slab(GAP + WALL, ZW, ZTOP).faces(">Z").chamfer(0.5)
    # rim under the lid: pieces of a ring that follows the wall, left out at the corners and at the openings
    ring = slab(GAP - LIP_GAP, ZW - LIP, ZW + 0.1).cut(slab(GAP - LIP_GAP - LIP_W, ZW - LIP - 1, ZW + 1))
    keep = [(26.5, XR - 3, YI0 - 1, YI0 + 3), (XI0 - 1, XI0 + 3, YI0 + 3, YI1 - 3), (XR - 3, XR + 1, YI0 + 3, 8.0), (XI0 + 3, USB_X - 7.0, YI1 - 3, YI1 + 1), (TERM_X1 + 1.6, XI1 - 2.5, YI1 - 3, YI1 + 1)]
    for x0, x1, y0, y1 in keep: l = l.union(ring.intersect(box(x0, x1, y0, y1, ZW - LIP - 1, ZW + 1)))
    for (x, y), d in zip(HOLES, HOLE_D): l = l.union(cyl(x, y, d[0], ZPT, ZW + 0.1))                 # posts that press the board onto the bosses
    l = l.union(box(LEDS[0][0] - 1.6, LEDS[-1][0] + 1.6, 0.25, 2.45, ZPT + 1.1, ZW + 0.1))             # block around the lights: no light from the neighbour
    l = l.union(box(*HOLD, ZPT + MODULE_H + HOLD_GAP, ZW + 0.1))                                     # pad above the module's shield: keeps the left end of the board down
    l = l.union(box(USB_X - 4.7, USB_X + 4.7, YI1 + 0.05, YI1 + WALL - 0.6, ZPT + USB_H + 0.45, ZW + 0.1))   # closes the slot above the USB-C plug
    l = l.cut(box(USB_X - 6.5, USB_X + 6.5, YI1 + WALL - 0.6, YI1 + WALL + 1, ZW - 0.1, ZPT + 1.6 + 3.6))    # the pocket for the plug's body goes on into the lid
    for (x, y), d in zip(HOLES, HOLE_D):
        l = l.cut(cyl(x, y, SCREW_FREE, ZPT - 1, ZTOP + 1))
        l = l.cut(cq.Workplane("XY").circle(d[2]).workplane(offset=-(d[2] - SCREW_FREE / 2)).circle(SCREW_FREE / 2).loft().translate((x, -y, ZTOP)))   # countersink
    # one window above the two expansion sockets: the plugs go in from above
    l = l.cut(box(SOCKETS[0][0] - SOCK_W / 2 - 0.4, SOCKETS[1][0] + SOCK_W / 2 + 0.4, SOCKETS[0][1] - SOCK_L / 2 - 0.4, SOCKETS[0][1] + SOCK_L / 2 + 0.4, ZW - 1, ZTOP + 1))
    for x, y, _ in LEDS: l = l.cut(cyl(x, y, 1.8, ZPT, ZTOP + 1))
    l = l.cut(cyl(BOOT[0], BOOT[1], 2.4, ZW - 1, ZTOP + 1))
    l = l.cut(box(TERM_X0 - 0.35, TERM_X1 + 0.5, TERM_Y0 - 0.4, YI1 + WALL + 1, ZW - 3, ZTOP + 1))   # the terminal comes out here
    if plugs: l = l.cut(flush_cut())
    labels = logo(12.6, 9.6, 24.0) + [text("USB-C", 2.6, USB_X, 28.6), text("RADIO", 3.0, 47.9, 21.9, True), text("V+ 5-12.5 V", 2.5, 35.8, 15.6), text("BOOT", 2.5, BOOT[0] - 0.4, 11.3),
              text("I2C", 2.5, SOCKETS[0][0], 18.8), text("SER", 2.5, SOCKETS[1][0], 18.8)]
    labels += [text(n, 2.4, x, 3.4 + {"WIFI": 3.7, "RAD": 3.1, "RX": 2.3, "TX": 2.2, "PWR": 3.4}[n], True) for x, y, n in LEDS]
    labels += [text(n, 2.5, x, 21.5, True) for x, n in TERM_PINS]
    for t in labels: l = l.cut(t)
    return l

def parts():
    out = []
    for name, x0, x1, y0, y1, h in PARTS:
        p = box(x0, x1, y0, y1, ZPT, ZPT + h) if h > 0 else box(x0, x1, y0, y1, ZPB + h, ZPB)
        if name == "small parts":                                  # nothing stands at the mounting holes, and the lights are only 0.6 mm high
            for (x, y), d in zip(HOLES, HOLE_D): p = p.cut(cyl(x, y, d[0] + 0.6, 0, 30))
            p = p.cut(box(LEDS[0][0] - 2.2, LEDS[-1][0] + 2.2, 0, 2.6, ZPT + 0.8, 30))
        out.append((name, p))
    pts = [(x, -y) for x, y in BOARD]
    out.append(("board", cq.Workplane("XY").polyline(pts).close().extrude(PCB_T).translate((0, 0, ZPB))))
    return out

# ---------------------------------------------------------------- output
def mesh(shape, tol=0.02):
    import numpy as np, trimesh
    v, f = shape.val().tessellate(tol, 0.15)
    v, i = np.unique(np.round(np.array([(p.x, p.y, p.z) for p in v]), 3), axis=0, return_inverse=True); f = i.reshape(-1)[np.array(f)]       # one corner per place, to 1 um
    f = f[(f[:, 0] != f[:, 1]) & (f[:, 1] != f[:, 2]) & (f[:, 2] != f[:, 0])]                         # triangles that shrank to a line; flat ones stay, their neighbours need them
    m = trimesh.Trimesh(v, f, process=False); m.fix_normals()
    return m
def write_3mf(path, objects):
    """a plain 3MF file: one object per part, placed next to each other on the build plate"""
    res, build = [], []
    for i, (name, m, (dx, dy)) in enumerate(objects, 1):
        v = "".join('<vertex x="%.4f" y="%.4f" z="%.4f"/>' % tuple(p) for p in m.vertices)
        t = "".join('<triangle v1="%d" v2="%d" v3="%d"/>' % tuple(f) for f in m.faces)
        res.append('<object id="%d" type="model" name="%s"><mesh><vertices>%s</vertices><triangles>%s</triangles></mesh></object>' % (i, name, v, t))
        build.append('<item objectid="%d" transform="1 0 0 0 1 0 0 0 1 %.3f %.3f 0"/>' % (i, dx, dy))
    model = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="en-US" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">'
             '<metadata name="Title">Brionix OmniPTT case</metadata><metadata name="Designer">Brionix</metadata><metadata name="LicenseTerms">MIT</metadata>'
             '<resources>%s</resources><build>%s</build></model>' % ("".join(res), "".join(build)))
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                   '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                   '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
        z.writestr("_rels/.rels", '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                   '<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        z.writestr("3D/3dmodel.model", model)

if __name__ == "__main__":
    here = os.path.dirname(os.path.abspath(__file__))
    T, T2, L, L2 = tray(True), tray(False), lid(True), lid(False)
    ok = True
    vol = lambda a, b: (a.intersect(b).val().Volume() if a.intersect(b).vals() else 0.0)
    for cname, c in (("tray", T), ("tray, closed side", T2), ("lid", L), ("lid, closed side", L2)):
        ps = parts(); back = [p for n, p in ps if n.startswith("back: ")]; allback = back[0]
        for p in back[1:]: allback = allback.union(p)                # the parts on the back in one piece first; one by one only if that piece touches
        for pname, p in [(n, p) for n, p in ps if not n.startswith("back: ")] + ([("parts on the back", allback)] if vol(c, allback) <= 0.01 else [(n, p) for n, p in ps if n.startswith("back: ")]):
            v = vol(c, p)
            if v > 0.01: ok = False; print("COLLISION  %s with %s: %.2f mm3" % (cname, pname, v))
    for a, b, n in ((T, L, "tray with lid"), (T2, L2, "tray with lid, closed side")):
        v = vol(a, b)
        if v > 0.01: ok = False; print("COLLISION  %s: %.2f mm3" % (n, v))
    print("fit check:", "no part of the board touches the case, and lid and tray do not overlap" if ok else "see above")
    flip = lambda l: l.rotate((0, 0, 0), (1, 0, 0), 180).translate((0, 0, ZTOP))                      # the lid as it is printed: outer face down
    Lp, L2p = flip(L), flip(L2)
    names = (("omniptt-case-tray", T), ("omniptt-case-lid", Lp), ("omniptt-case-closed-side-tray", T2), ("omniptt-case-closed-side-lid", L2p))
    M = {}
    for name, shape in names:
        cq.exporters.export(shape, os.path.join(here, name + ".step"))
        M[name] = m = mesh(shape); m.export(os.path.join(here, name + ".stl"))
        print("%-30s %5.1f x %4.1f x %4.1f mm, %5.1f cm3, mesh %d triangles, %s" % (name, *m.extents, m.volume / 1000, len(m.faces), "closed" if m.is_watertight else "NOT CLOSED"))
    cx = 128 - (XI0 + XI1) / 2; w = YI1 - YI0 + 2 * WALL                                              # centre of a 256 mm plate
    place = lambda m, row: (cx, 128 + row * (w / 2 + 4) - (m.bounds[0][1] + m.bounds[1][1]) / 2)
    for f, t, l, note in (("omniptt-case.3mf", "omniptt-case-tray", "omniptt-case-lid", ""), ("omniptt-case-closed-side.3mf", "omniptt-case-closed-side-tray", "omniptt-case-closed-side-lid", ", closed side")):
        write_3mf(os.path.join(here, f), [("OmniPTT case - tray" + note, M[t], place(M[t], 1)), ("OmniPTT case - lid%s (outer face down)" % note, M[l], place(M[l], -1))])
    print("outside: %.1f x %.1f x %.1f mm (%.1f mm long with the side closed); the terminal stands %.1f mm above the lid"
          % (FLUSH - XI0 + WALL, w, ZTOP, XI1 - XI0 + 2 * WALL, ZPT + TERM_H - ZTOP))
