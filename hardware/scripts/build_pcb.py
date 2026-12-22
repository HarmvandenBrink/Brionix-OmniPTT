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
    if r[0] in "RCL" or r.startswith("FB"):                   # ... and so are the outlines of the small passives
        for g in f.GraphicalItems():
            if g.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS): g.SetLayer(pcbnew.Eco1_User if q["side"] == "F" else pcbnew.Eco2_User)        # kept in the file, not printed
    fps[r] = f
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
for layer in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu): zone("GND", layer, [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)])
for netname, layer, pts in D.AREAS: zone(netname, dict(F=pcbnew.F_Cu, P=pcbnew.In2_Cu, B=pcbnew.B_Cu)[layer], [(D.OX + x, D.OY + y) for x, y in pts], 1)
def silk(txt, x, y, size=1.0, rot=0, layer=pcbnew.F_SilkS, thick=None, wide=1.0):
    t = pcbnew.PCB_TEXT(b); t.SetText(txt); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size * wide), MM(size))); t.SetTextThickness(MM(thick or size * 0.15)); t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    b.Add(t)
for side, txt, x, y, size, rot, wide in D.TEXT: silk(txt, D.OX + x, D.OY + y, size, rot, pcbnew.F_SilkS if side == "F" else pcbnew.B_SilkS, thick=max(0.15, size * 0.16), wide=wide)
tb = b.GetTitleBlock(); tb.SetTitle("Brionix OmniPTT"); tb.SetRevision("7"); tb.SetCompany("Brionix")
b.GetDesignSettings().SetBoardThickness(MM(1.2))
pcbnew.SaveBoard(dst, b)
def pp(ref, num): return sorted((round(mm(p.GetPosition().x), 3), round(mm(p.GetPosition().y), 3)) for p in fps[ref].Pads() if p.GetNumber() == num)
print('written', dst)
