#!/usr/bin/python3
"""Brionix OmniPTT: resistance of the copper that carries the supply currents, worked out from the finished board file.

    /usr/bin/python3 paths.py [board.kicad_pcb]            needs KiCad 7's Python module, numpy, scipy and Pillow

Every layer of a net is cut into squares of 0.05 mm; neighbouring squares are joined by the sheet resistance of the copper, the layers by the plated holes.
One ampere goes in at one group of pads and comes out at another, and the voltage between the two groups is the resistance.  A second figure tells how
crowded the current gets: the narrowest place, as the width of a track of the outer layers' copper that would carry the current as densely."""
import os, sys
import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as la
from PIL import Image, ImageDraw
import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
B = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "hardware", "brionix-omniptt.kicad_pcb"))
STEP = 0.05                                                                    # mm
RHO = 1.72e-5 * (1 + 0.0039 * 40)                                              # ohm mm, copper at 60 degrees
THICK = {pcbnew.F_Cu: 0.035, pcbnew.In1_Cu: 0.0152, pcbnew.In2_Cu: 0.0152, pcbnew.B_Cu: 0.035}      # mm: 1 oz outside, JLCPCB's usual 0.5 oz inside
DEPTH = {pcbnew.F_Cu: 0.0, pcbnew.In1_Cu: 0.21, pcbnew.In2_Cu: 0.99, pcbnew.B_Cu: 1.2}              # mm below the front
PLATING = 0.018                                                                # mm of copper in a hole
X0, Y0, NX, NY = 106.0, 99.5, int(45.0 / STEP), int(33.0 / STEP)

def polys(ps):
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i); yield [(o.CPoint(k).x / 1e6, o.CPoint(k).y / 1e6) for k in range(o.PointCount())], [
            [(ps.Hole(i, h).CPoint(k).x / 1e6, ps.Hole(i, h).CPoint(k).y / 1e6) for k in range(ps.Hole(i, h).PointCount())] for h in range(ps.HoleCount(i))]
def paint(im, ps, v=1):
    d = ImageDraw.Draw(im); px = lambda c: [((x - X0) / STEP - 0.5, (y - Y0) / STEP - 0.5) for x, y in c]
    for out, holes in polys(ps):
        if holes:                                                              # paint on a sheet of its own, so that a hole does not wipe out what lies there already
            t = Image.new("L", im.size, 0); q = ImageDraw.Draw(t); q.polygon(px(out), fill=1)
            for h in holes: q.polygon(px(h), fill=0)
            im.paste(v, (0, 0), t.point(lambda a: 255 * a))
        else: d.polygon(px(out), fill=v)
def disc(im, p, r): u, v = (p.x / 1e6 - X0) / STEP - 0.5, (p.y / 1e6 - Y0) / STEP - 0.5; ImageDraw.Draw(im).ellipse((u - r / STEP, v - r / STEP, u + r / STEP, v + r / STEP), fill=1)
def track(im, t):
    a, b, r = t.GetStart(), t.GetEnd(), t.GetWidth() / 2e6; disc(im, a, r); disc(im, b, r); L = max(np.hypot(b.x - a.x, b.y - a.y) / 1e6, 1e-6)
    nx, ny = -(b.y - a.y) / 1e6 / L * r, (b.x - a.x) / 1e6 / L * r
    ImageDraw.Draw(im).polygon([((x / 1e6 + s * nx - X0) / STEP - 0.5, (y / 1e6 + s * ny - Y0) / STEP - 0.5) for x, y, s in ((a.x, a.y, 1), (b.x, b.y, 1), (b.x, b.y, -1), (a.x, a.y, -1))], fill=1)
def pads(names):
    r = []
    for n in names:
        ref, num = n.split("."); r += [p for f in B.GetFootprints() if f.GetReference() == ref for p in f.Pads() if p.GetNumber() == num]
    assert r, names
    return r

def solve(net, src, dst):
    lay = {}
    for l in THICK:
        im = Image.new("L", (NX, NY), 0)
        for z in B.Zones():
            if z.GetNetname() == net and z.IsOnLayer(l): paint(im, z.GetFilledPolysList(l))
        for t in B.GetTracks():
            if t.GetNetname() == net and t.GetClass() == "PCB_TRACK" and t.GetLayer() == l: track(im, t)
        for f in B.GetFootprints():
            for p in f.Pads():
                if p.GetNetname() == net and p.IsOnLayer(l): paint(im, p.GetEffectivePolygon())
        for t in B.GetTracks():
            if t.GetNetname() == net and t.GetClass() == "PCB_VIA": disc(im, t.GetPosition(), t.GetWidth() / 2e6)
        a = np.array(im) > 0
        if a.any(): lay[l] = a
    idx = {}; n = 0
    for l, a in lay.items():
        m = -np.ones(a.shape, int); k = int(a.sum()); m[a] = np.arange(n, n + k); idx[l] = m; n += k
    I, J, G = [], [], []
    for l, m in idx.items():
        g = THICK[l] / RHO                                                     # conductance of one square
        for a, b in ((m[:, :-1], m[:, 1:]), (m[:-1], m[1:])):
            ok = (a >= 0) & (b >= 0); I.append(a[ok]); J.append(b[ok]); G.append(np.full(ok.sum(), g))
    # plated holes: each is a ring of squares on every layer it touches, joined to the next layer
    holes = [(t.GetPosition(), t.GetDrillValue() / 1e6, t.GetDrillValue() / 1e6) for t in B.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() == net]
    holes += [(p.GetPosition(), p.GetDrillSize().x / 1e6, p.GetDrillSize().y / 1e6) for f in B.GetFootprints() for p in f.Pads() if p.GetNetname() == net and p.GetDrillSize().x and p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH]
    yy, xx = np.mgrid[0:NY, 0:NX]; cx, cy = X0 + (xx + 0.5) * STEP, Y0 + (yy + 0.5) * STEP
    for pos, dx, dy in holes:
        x, y = pos.x / 1e6, pos.y / 1e6; w = ((cx - x) ** 2 / (dx / 2 + 0.05) ** 2 + (cy - y) ** 2 / (dy / 2 + 0.05) ** 2) <= 1
        rings = [(l, idx[l][w & (idx[l] >= 0)]) for l in sorted(idx, key=lambda q: DEPTH[q])]; rings = [(l, r) for l, r in rings if len(r)]
        for (la_, ra), (lb, rb) in zip(rings, rings[1:]):
            g = np.pi * (dx + dy) / 2 * PLATING / (RHO * (DEPTH[lb] - DEPTH[la_])); k = min(len(ra), len(rb))
            I.append(ra[:k]); J.append(rb[:k]); G.append(np.full(k, g / k))
    I, J, G = map(np.concatenate, (I, J, G))
    def cells(ps):
        s = []
        for p in ps:
            for l, m in idx.items():
                if not p.IsOnLayer(l): continue
                im = Image.new("L", (NX, NY), 0); paint(im, p.GetEffectivePolygon()); s.append(m[(np.array(im) > 0) & (m >= 0)])
        return np.unique(np.concatenate(s))
    s, d = cells(pads(src)), cells(pads(dst))
    # the pads are taken as perfect conductors: the solder and the terminal on them spread the current
    big = 1e4; A = sp.coo_matrix((np.concatenate([G, G]), (np.concatenate([I, J]), np.concatenate([J, I]))), shape=(n, n)).tocsr()
    diag = np.asarray(A.sum(1)).ravel(); extra = np.zeros(n); rhs = np.zeros(n); extra[s] = big; rhs[s] = big; extra[d] = big
    keep = diag > 0; M = (sp.diags(diag + extra) - A).tocsr()[keep][:, keep]; v = np.zeros(n); v[keep] = la.spsolve(M.tocsc(), rhs[keep])
    cur = float((big * (1 - v[s])).sum()); worst = 0.0
    for l, m in idx.items():                                                   # current density per mm of width, for 1 A in total
        V = np.where(m >= 0, v[np.maximum(m, 0)], np.nan); g = THICK[l] / RHO
        jx = np.zeros(m.shape); jy = np.zeros(m.shape); dxv = np.nan_to_num(V[:, :-1] - V[:, 1:]) * g; dyv = np.nan_to_num(V[:-1] - V[1:]) * g
        jx[:, :-1] += dxv / 2; jx[:, 1:] += dxv / 2; jy[:-1] += dyv / 2; jy[1:] += dyv / 2
        j = np.hypot(jx, jy) / cur / STEP * (THICK[pcbnew.F_Cu] / THICK[l])
        # mean over 0.4 mm, so that single corners do not count
        k = 8; c = np.cumsum(np.cumsum(np.pad(j, ((1, 0), (1, 0))), 0), 1); a = np.cumsum(np.cumsum(np.pad((m >= 0).astype(float), ((1, 0), (1, 0))), 0), 1)
        q = (c[k:, k:] - c[:-k, k:] - c[k:, :-k] + c[:-k, :-k]) / np.maximum(a[k:, k:] - a[:-k, k:] - a[k:, :-k] + a[:-k, :-k], k * k / 2)
        worst = max(worst, float(q.max()))
    return 1.0 / cur, 1.0 / worst

if __name__ == "__main__":
    total = 0.0
    for name, net, src, dst in (
            ("USB-C socket to the fuse", "/VBUS_USB", ["J1.A4", "J1.A9", "J1.B4", "J1.B9"], ["F1.1"]),
            ("fuse to the converter's bead", "/VBUS_F", ["F1.2"], ["FB13.1"]),
            ("bead to the converter", "/VIN_RAD", ["FB13.2"], ["U10.2", "U10.3"]),
            ("converter to its coil", "/REG_SW", ["U10.8"], ["L2.1"]),
            ("coil to the output capacitors", "/VRAD", ["L2.2"], ["C105.1", "C106.1", "C107.1"]),
            ("output capacitors to the eFuse", "/VRAD", ["C105.1", "C106.1", "C107.1"], ["U9.5"]),
            ("eFuse to its bead", "/RAD_SW", ["U9.6"], ["FB10.1"]),
            ("bead to the terminal", "/RAD_OUT", ["FB10.2"], ["J2.1"]),
            ("ground, terminal to the output capacitors", "GND", ["J2.2", "J2.3"], ["C105.2", "C106.2", "C107.2"]),
            ("ground, converter to the USB-C socket", "GND", ["U10.9"], ["J1.A1", "J1.A12", "J1.B1", "J1.B12"])):
        r, w = solve(net, src, dst); total += r
        print("%-45s %5.1f mOhm   %4.2f V at 3 A   crowded like a track of %.1f mm" % (name, r * 1e3, 3 * r, w))
