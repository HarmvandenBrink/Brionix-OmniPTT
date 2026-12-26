#!/usr/bin/python3
"""Brionix OmniPTT: write the boxes of all parts on the back of the board for the fit check of the case.   usage: case_parts.py <board.kicad_pcb> <case/board_parts.py>
A box is the part's drawn outline together with its pads, in board millimetres as seen from the front (the coordinates of design.py)."""
import sys, os, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
b = pcbnew.LoadBoard(sys.argv[1]); mm = pcbnew.ToMM; out = []
for f in sorted(b.GetFootprints(), key=lambda f: f.GetReference()):
    if f.GetLayer() != pcbnew.B_Cu: continue
    xs, ys = [], []
    for p in f.Pads(): bb = p.GetBoundingBox(); xs += [bb.GetLeft(), bb.GetRight()]; ys += [bb.GetTop(), bb.GetBottom()]
    for g in f.GraphicalItems():
        if g.GetLayer() == pcbnew.B_Fab and g.GetClass() == "MGRAPHIC": bb = g.GetBoundingBox(); xs += [bb.GetLeft(), bb.GetRight()]; ys += [bb.GetTop(), bb.GetBottom()]
    out.append((f.GetReference(), round(mm(min(xs)) - D.OX, 2), round(mm(max(xs)) - D.OX, 2), round(mm(min(ys)) - D.OY, 2), round(mm(max(ys)) - D.OY, 2)))
with open(sys.argv[2], "w") as fh:
    fh.write("# Brionix OmniPTT rev %s: every part on the back of the board as a box (name, x0, x1, y0, y1), outline and pads together, in board millimetres as seen from\n"
             "# the front.  Written by hardware/scripts/case_parts.py from the board file; omniptt_case.py checks the tray against these boxes.\nBACK = [\n" % b.GetTitleBlock().GetRevision())
    for i in range(0, len(out), 4): fh.write("    " + " ".join("%r," % (q,) for q in out[i:i + 4]) + "\n")
    fh.write("]\n")
print("%d parts on the back written to %s" % (len(out), sys.argv[2]))
