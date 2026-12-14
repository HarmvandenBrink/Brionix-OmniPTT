#!/usr/bin/python3
"""quick placement check: pad-to-pad gaps between different nets and courtyard overlaps.  usage: precheck.py board.kicad_pcb"""
import sys, pcbnew, itertools
mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
pads = []; cys = []
for f in b.GetFootprints():
    for p in f.Pads():
        if not (p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)): continue
        bb = p.GetBoundingBox(); pads.append((f.GetReference(), p.GetNumber(), p.GetNetname(), mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())))
    bbs = [g.GetBoundingBox() for g in f.GraphicalItems() if g.GetLayer() == pcbnew.F_CrtYd and g.GetClass() != "FP_TEXT"]
    if bbs and f.GetReference() != "U1": cys.append((f.GetReference(), min(mm(q.GetX()) for q in bbs), min(mm(q.GetY()) for q in bbs), max(mm(q.GetRight()) for q in bbs), max(mm(q.GetBottom()) for q in bbs)))
n = 0
for a, c in itertools.combinations(pads, 2):
    if a[0] == c[0] or a[2] == c[2]: continue
    dx = max(a[3] - c[5], c[3] - a[5], 0); dy = max(a[4] - c[6], c[4] - a[6], 0); d = (dx * dx + dy * dy) ** 0.5
    if d < 0.3: print("PAD GAP %.3f  %s.%s (%s)  <->  %s.%s (%s)" % (d, a[0], a[1], a[2], c[0], c[1], c[2])); n += 1
for a, c in itertools.combinations(cys, 2):
    ox = min(a[3], c[3]) - max(a[1], c[1]); oy = min(a[4], c[4]) - max(a[2], c[2])
    if ox > 0.02 and oy > 0.02: print("COURTYARD overlap %s / %s  (%.2f x %.2f)" % (a[0], c[0], ox, oy)); n += 1
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
from matplotlib.path import Path
poly = Path([(D.OX + x, D.OY + y) for x, y in D.OUTLINE])
for p in pads:
    if p[0] in ("J1", "J5", "U1"): continue
    if not all(poly.contains_point(c, radius=-0.4) or poly.contains_point(c, radius=0.4) for c in ((p[3], p[4]), (p[5], p[4]), (p[3], p[6]), (p[5], p[6]))): print("EDGE", p[:3]); n += 1
print("precheck findings:", n)
