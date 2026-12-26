#!/usr/bin/python3
"""Brionix OmniPTT: generate the unrouted board from design.py.   usage: build_pcb.py <output.kicad_pcb>"""
import sys, os, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
dst = sys.argv[1]
MM = pcbnew.FromMM; mm = pcbnew.ToMM
def P(x, y): return pcbnew.VECTOR2I(MM(x), MM(y))
FPL = "/usr/share/kicad/footprints/"
OWN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "omniptt.pretty")      # project library (made by make_fp.py)
b = pcbnew.BOARD(); b.SetCopperLayerCount(4)                  # top, solid ground plane, ground with the 3.3 V area and a few crossings, bottom
def net(name):
    name = D.pcbnet(name); n = b.FindNet(name)
    if n is None: n = pcbnew.NETINFO_ITEM(b, name); b.Add(n)
    return n
from shapely.geometry import Polygon, box as sbox
EDGE_IN = Polygon([(D.OX + x, D.OY + y) for x, y in D.OUTLINE]).buffer(-0.2)          # printing stays 0.2 mm inside the outline
fps = {}
for q in D.P:
    f = pcbnew.FootprintLoad(OWN if q["fp"][0] == "omniptt" else FPL + q["fp"][0] + ".pretty", q["fp"][1]); b.Add(f)
    f.SetReference(q["ref"]); f.SetValue(q["value"]); f.SetPosition(P(q["x"], q["y"]))
    if q["side"] == "B": f.Flip(f.GetPosition(), False)
    f.SetOrientationDegrees(q["rot"]); f.SetFPID(pcbnew.LIB_ID(q["fp"][0], q["fp"][1]))
    seen = set()
    for p in list(f.Pads()):
        if q["ref"] == "U10" and p.IsOnLayer(pcbnew.B_Cu) and not p.IsOnLayer(pcbnew.F_Cu): f.Remove(p); continue      # the copper field on the back: small parts stand there; the vias stay
        if p.GetNumber() in q["nets"]: p.SetNet(net(q["nets"][p.GetNumber()])); seen.add(p.GetNumber())
    assert seen == set(q["nets"]), (q["ref"], sorted(set(q["nets"]) - seen))
    if q["ref"] == "U1":                                  # the library footprint has 0.2 mm thermal vias in its ground pad; 0.3 mm is the size used on the rest of the board
        for p in f.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and mm(p.GetDrillSize().x) < 0.3: p.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3)))
    for p in f.Pads():                                    # how the copper areas join the pads
        r, k = q["ref"], p.GetNumber()
        if (r, k) in (("U1", "41"), ("U10", "9"), ("J2", "1")): p.SetZoneConnection(pcbnew.ZONE_CONNECTION_FULL)       # thermal vias and the terminal's supply contact: solid copper
        elif r == "J5" and k == "3": p.SetZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL); p.SetThermalSpokeWidth(MM(0.8)); p.SetThermalGap(MM(0.3))      # soldered by hand
        elif p.GetNetname() == "GND" and ("0603" in q["fp"][1] or q["fp"][1] == "SOT-23") and r not in ("C102", "C104", "C51", "C81", "C57", "R26"):
            p.SetZoneConnection(pcbnew.ZONE_CONNECTION_THERMAL); p.SetThermalSpokeWidth(MM(0.3)); p.SetThermalGap(MM(0.2))    # small parts: spokes, so that both ends melt at the same time and a part can be changed by hand
    f.Value().SetVisible(False)
    r = q["ref"]; f.Reference().SetVisible(False)             # dense board: the references are on the assembly drawings, not on the silkscreen
    small = r[0] in "RCL" or r[:2] in ("FB", "TP") or r == "D11" or r in [d[0] for d in D.LEDS]   # ... and so are the outlines of the small passives, of the test pads and of the lights (the lights' names are printed below them)
    for g in f.GraphicalItems():
        if g.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS): continue
        low = r in ("J3", "J4") and g.GetClass() == "MGRAPHIC" and min(mm(g.GetStart().y), mm(g.GetEnd().y)) > D.OY + 24.0          # the line under the two sockets: their names stand there
        bb = g.GetBoundingBox(); near = not EDGE_IN.contains(sbox(mm(bb.GetLeft()), mm(bb.GetTop()), mm(bb.GetRight()), mm(bb.GetBottom())))     # the corner mark of the terminal lies on the board edge
        if small or low or near: g.SetLayer(pcbnew.Eco1_User if q["side"] == "F" else pcbnew.Eco2_User)        # kept in the file, not printed
        elif g.GetClass() == "MGRAPHIC" and g.GetWidth() < MM(0.15): g.SetWidth(MM(0.15))               # the library draws outlines 0.12 mm wide; JLCPCB prints 0.15 mm and up
    if r[:2] == "TP":                                        # test pads: on the assembly drawing a circle with the name small below it (the library draws the name 1 mm high over the pad)
        for g in f.GraphicalItems():
            if g.GetClass() in ("MTEXT", "FP_TEXT") and g.GetLayer() == pcbnew.F_Fab:
                g.SetTextSize(pcbnew.VECTOR2I(MM(0.5), MM(0.5))); g.SetTextThickness(MM(0.08)); g.SetPosition(P(q["x"], q["y"] + 0.95))
        c = pcbnew.PCB_SHAPE(b); c.SetShape(pcbnew.SHAPE_T_CIRCLE); c.SetCenter(P(q["x"], q["y"])); c.SetEnd(P(q["x"] + 0.5, q["y"])); c.SetLayer(pcbnew.F_Fab); c.SetWidth(MM(0.1)); b.Add(c)
    fps[r] = f
# printed outlines and marks that would lie on a pad of another part (0.15 mm around it) are not printed either: the board house cuts them away anyway
PADS = [(f.GetReference(), p.GetBoundingBox(), p.IsOnLayer(pcbnew.F_Mask), p.IsOnLayer(pcbnew.B_Mask)) for f in fps.values() for p in f.Pads()]
for r, f in fps.items():
    for g in f.GraphicalItems():
        if g.GetLayer() not in (pcbnew.F_SilkS, pcbnew.B_SilkS): continue
        bb = g.GetBoundingBox(); bb.Inflate(MM(0.15)); front = g.GetLayer() == pcbnew.F_SilkS
        if any(r2 != r and (pf if front else pb) and bb.Intersects(pbb) for r2, pbb, pf, pb in PADS): g.SetLayer(pcbnew.Eco1_User if front else pcbnew.Eco2_User)
X0, Y0, X1, Y1 = D.BOARD
OUT = [(D.OX + x, D.OY + y) for x, y in D.OUTLINE]
for (ax, ay), (bx, by) in zip(OUT, OUT[1:] + OUT[:1]):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(ax, ay)); s.SetEnd(P(bx, by)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); b.Add(s)
INNER = (pcbnew.In1_Cu, pcbnew.In2_Cu)
def zone(netname, layer, pts, prio=0, gap=0.2):
    z = pcbnew.ZONE(b); z.SetLayer(layer); o = z.Outline(); o.NewOutline()
    for x, y in pts: o.Append(MM(x), MM(y))
    z.SetNet(net(netname)); z.SetLocalClearance(MM(gap)); z.SetMinThickness(MM(0.2)); z.SetAssignedPriority(prio)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL)                                       # only the pins that are soldered by hand get spokes
    z.SetThermalReliefGap(MM(0.4 if layer in INNER else 0.3)); z.SetThermalReliefSpokeWidth(MM(0.25 if layer in INNER else 0.5)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)
# The ground areas are drawn 0.4 mm inside the outline: no copper of the board comes closer to the edge than that, so that it can also be cut out of a V-scored panel.
# (The board setup allows 0.3 mm, because the shell tabs of the USB-C socket, a footprint of KiCad's library, stand 0.33 mm from the edge.)
INSET = list(Polygon(OUT).buffer(-0.4, join_style=2).exterior.coords)[:-1]
for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu): zone("GND", layer, INSET)
for netname, layer, pts in D.AREAS: zone(netname, dict(F=pcbnew.F_Cu, P=pcbnew.In2_Cu, B=pcbnew.B_Cu)[layer], [(D.OX + x, D.OY + y) for x, y in pts], 1)
def silk(txt, x, y, size=1.0, rot=0, layer=pcbnew.F_SilkS, thick=None, wide=1.0):
    t = pcbnew.PCB_TEXT(b); t.SetText(txt); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size * wide), MM(size))); t.SetTextThickness(MM(thick or size * 0.15)); t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    b.Add(t)
for side, txt, x, y, size, rot, wide in D.TEXT: silk(txt, D.OX + x, D.OY + y, size, rot, pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS, thick=max(0.15, size * 0.16), wide=wide)
tb = b.GetTitleBlock(); tb.SetTitle("Brionix OmniPTT"); tb.SetRevision("8"); tb.SetCompany("Brionix")
b.GetDesignSettings().SetBoardThickness(MM(1.2))
pcbnew.SaveBoard(dst, b)
def pp(ref, num): return sorted((round(mm(p.GetPosition().x), 3), round(mm(p.GetPosition().y), 3)) for p in fps[ref].Pads() if p.GetNumber() == num)
print('written', dst)
