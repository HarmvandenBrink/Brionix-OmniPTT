#!/usr/bin/python3
"""quick check of the placement, both sides: parts closer together than JLCPCB asks for, solder pads of different nets closer than 0.2 mm, pads at the board's edge.
usage: precheck.py board.kicad_pcb
The distances between packages are those of JLCPCB's page "Minimum Spacing for SMD Components" (read on 22 December 2026), measured here between the outlines of
pads and body.  Parts that are not on that page (sockets, coils, module) are held to 0.2 mm."""
import sys, os, pcbnew, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
from matplotlib.path import Path
mm = pcbnew.ToMM; b = pcbnew.LoadBoard(sys.argv[1]); n = 0
def kind(f):
    s = f.GetFPID().GetLibItemName().wx_str()
    for k, v in (("0603", "0603"), ("0805", "0805"), ("1206", "1206"), ("SOD-123", "SOT"), ("SOT-23", "SOT"), ("SSOP", "SOP"), ("HSOP", "SOP"), ("QFN", "QFN"), ("RPW", "QFN")):
        if k in s: return v
MIN = {("0603", "0603"): 0.18, ("0603", "0805"): 0.18, ("0603", "1206"): 0.25, ("0603", "SOT"): 0.2, ("0603", "SOP"): 0.4, ("0603", "QFN"): 1.0, ("0805", "0805"): 0.18, ("0805", "1206"): 0.25, ("0805", "SOT"): 0.2,
       ("0805", "SOP"): 0.4, ("0805", "QFN"): 1.0, ("1206", "1206"): 0.35, ("1206", "SOT"): 0.2, ("1206", "SOP"): 0.4, ("1206", "QFN"): 1.0, ("SOP", "SOP"): 0.5, ("SOP", "SOT"): 0.4, ("SOT", "SOT"): 0.4, ("QFN", "SOT"): 1.0, ("QFN", "SOP"): 1.0, ("QFN", "QFN"): 1.0}
gap = lambda a, c: (max(a[0] - c[2], c[0] - a[2], 0) ** 2 + max(a[1] - c[3], c[1] - a[3], 0) ** 2) ** 0.5
pads = []; parts = []
for f in b.GetFootprints():
    side = "B" if f.GetLayer() == pcbnew.B_Cu else "F"; ex = []
    for p in f.Pads():
        bb = p.GetBoundingBox(); r = (mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom()))
        for l, s in ((pcbnew.F_Cu, "F"), (pcbnew.B_Cu, "B")):
            if p.IsOnLayer(l): pads.append((f.GetReference(), p.GetNumber(), p.GetNetname(), s, r))
        ex.append(r)
    body = [g.GetBoundingBox() for g in f.GraphicalItems() if g.GetLayer() in (pcbnew.F_Fab, pcbnew.B_Fab) and g.GetClass() not in ("FP_TEXT", "MTEXT")]
    bx = [(mm(q.GetX()) + 0.05, mm(q.GetY()) + 0.05, mm(q.GetRight()) - 0.05, mm(q.GetBottom()) - 0.05) for q in body]
    j = lambda L: (min(q[0] for q in L), min(q[1] for q in L), max(q[2] for q in L), max(q[3] for q in L))
    if f.GetReference() not in ("J5", "H1", "H2"): parts.append((f.GetReference(), side, kind(f), [j(bx)] if kind(f) == "QFN" else ex + ([j(bx)] if bx else [])))      # around the QFNs the distance counts from the body
for a, c in itertools.combinations(parts, 2):
    if a[1] != c[1]: continue
    k = MIN.get((a[2], c[2])) or MIN.get((c[2], a[2])) or 0.2; d = min(gap(p, q) for p in a[3] for q in c[3])
    if d < k - 5e-3: print("CLOSE  %.2f mm instead of %.2f  %s - %s" % (d, k, a[0], c[0])); n += 1
for a, c in itertools.combinations(pads, 2):
    if a[0] == c[0] or a[2] == c[2] or a[3] != c[3]: continue
    d = gap(a[4], c[4])
    if d < 0.2 - 1e-3: print("PAD GAP  %.3f mm  %s.%s (%s) - %s.%s (%s)" % (d, a[0], a[1], a[2], c[0], c[1], c[2])); n += 1
poly = Path([(D.OX + x, D.OY + y) for x, y in D.OUTLINE])
for p in pads:
    r = p[4]
    if p[0] not in ("J1", "J5", "U1") and not all(poly.contains_point(c, radius=-0.4) or poly.contains_point(c, radius=0.4) for c in ((r[0], r[1]), (r[2], r[1]), (r[0], r[3]), (r[2], r[3]))): print("EDGE", p[:3]); n += 1
print("placement findings:", n)
