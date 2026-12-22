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
b = pcbnew.BOARD()
def net(name):
    name = D.pcbnet(name); n = b.FindNet(name)
    if n is None: n = pcbnew.NETINFO_ITEM(b, name); b.Add(n)
    return n
fps = {}
for q in D.P:
    f = pcbnew.FootprintLoad(OWN if q["fp"][0] == "omniptt" else FPL + q["fp"][0] + ".pretty", q["fp"][1])
    f.SetReference(q["ref"]); f.SetValue(q["value"]); f.SetPosition(P(q["x"], q["y"])); f.SetOrientationDegrees(q["rot"])
    f.SetFPID(pcbnew.LIB_ID(q["fp"][0], q["fp"][1]))
    seen = set()
    for p in f.Pads():
        if p.GetNumber() in q["nets"]: p.SetNet(net(q["nets"][p.GetNumber()])); seen.add(p.GetNumber())
    assert seen == set(q["nets"]), (q["ref"], sorted(set(q["nets"]) - seen))
    if q["ref"] == "U1":                                  # the library footprint has 0.2 mm thermal vias in its ground pad; 0.3 mm is the 2-layer minimum at JLCPCB
        for p in f.Pads():
            if p.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and mm(p.GetDrillSize().x) < 0.3: p.SetDrillSize(pcbnew.VECTOR2I(MM(0.3), MM(0.3)))
    f.Value().SetVisible(False)
    r = q["ref"]; f.Reference().SetVisible(False)             # dense board: the references are on the assembly drawing, not on the silkscreen
    if r[0] in "RCL" or r.startswith("FB"):                   # ... and so are the outlines of the small passives
        for g in f.GraphicalItems():
            if g.GetLayer() == pcbnew.F_SilkS: g.SetLayer(pcbnew.Eco1_User)        # kept in the file, not printed
    b.Add(f); fps[r] = f
X0, Y0, X1, Y1 = D.BOARD
OUT = [(D.OX + x, D.OY + y) for x, y in D.OUTLINE]
for (ax, ay), (bx, by) in zip(OUT, OUT[1:] + OUT[:1]):
    s = pcbnew.PCB_SHAPE(b); s.SetShape(pcbnew.SHAPE_T_SEGMENT); s.SetStart(P(ax, ay)); s.SetEnd(P(bx, by)); s.SetLayer(pcbnew.Edge_Cuts); s.SetWidth(MM(0.1)); b.Add(s)
def zone(netname, layer, pts, prio=0, thermal=True):
    z = pcbnew.ZONE(b); z.SetLayer(layer); o = z.Outline(); o.NewOutline()
    for x, y in pts: o.Append(MM(x), MM(y))
    z.SetNet(net(netname)); z.SetLocalClearance(MM(0.25)); z.SetMinThickness(MM(0.2)); z.SetAssignedPriority(prio)
    z.SetPadConnection(pcbnew.ZONE_CONNECTION_THT_THERMAL if thermal else pcbnew.ZONE_CONNECTION_FULL)
    z.SetThermalReliefGap(MM(0.3)); z.SetThermalReliefSpokeWidth(MM(0.8)); z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
    b.Add(z)
for layer in (pcbnew.F_Cu, pcbnew.B_Cu): zone("GND", layer, [(X0, Y0), (X1, Y0), (X1, Y1), (X0, Y1)])
T = pcbnew.F_Cu
# copper areas of the radio supply (top layer): the input of the converter, its switch node (kept small), its output with the way to the eFuse, and the eFuse's
# output.  They carry up to 3 A, and the two power pads of the eFuse lose their heat through them.
def area(netname, *pts): zone(netname, T, [(D.OX + x, D.OY + y) for x, y in pts], 1)
area("VBUS_F", (24.3, 30.4), (26.3, 30.4), (26.3, 33.6), (24.3, 33.6))
area("VIN_RAD", (24.3, 25.1), (29.3, 25.0), (29.3, 27.2), (27.3, 27.2), (27.3, 28.4), (27.9, 28.4), (27.9, 30.4), (26.5, 30.4), (26.5, 28.5), (24.3, 28.5))
area("REG_SW", (33.0, 23.5), (38.4, 23.5), (38.4, 27.7), (35.95, 27.7), (35.95, 24.5), (33.0, 24.5))
area("VRAD", (42.0, 26.0), (50.7, 26.0), (50.7, 28.0), (46.4, 28.0), (46.4, 29.1), (43.25, 29.1), (43.25, 33.6), (44.85, 33.6), (44.85, 35.1), (41.2, 35.1), (41.2, 28.2), (42.0, 27.6))
area("RAD_SW", (47.75, 31.95), (49.5, 31.95), (49.5, 33.3), (48.95, 33.3), (48.95, 35.4), (47.75, 35.4))
def silk(txt, x, y, size=1.0, rot=0, layer=pcbnew.F_SilkS, thick=None):
    t = pcbnew.PCB_TEXT(b); t.SetText(txt); t.SetPosition(P(x, y)); t.SetLayer(layer)
    t.SetTextSize(pcbnew.VECTOR2I(MM(size), MM(size))); t.SetTextThickness(MM(thick or size * 0.15)); t.SetTextAngleDegrees(rot)
    if layer == pcbnew.B_SilkS: t.SetMirrored(True)
    b.Add(t)
B = pcbnew.B_SilkS
import json
LOGO = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "logo.json")))      # outlines made by make_logo.py
def logo(cx, cy, width, layer=pcbnew.F_SilkS):
    """the Brionix logo as filled silkscreen shapes, 'width' mm wide, centred on (cx, cy); mirrored on the bottom side"""
    sx = -width if layer == pcbnew.B_SilkS else width
    for pg in LOGO["polygons"]:
        ps = pcbnew.SHAPE_POLY_SET(); ps.NewOutline()
        for x, y in pg["outer"]: ps.Append(MM(cx + x * sx), MM(cy + y * width))
        for h in pg["holes"]:
            ps.NewHole()
            for x, y in h: ps.Append(MM(cx + x * sx), MM(cy + y * width), 0, ps.HoleCount(0) - 1)
        ps.Fracture(pcbnew.SHAPE_POLY_SET.PM_FAST)
        g = pcbnew.PCB_SHAPE(b); g.SetShape(pcbnew.SHAPE_T_POLY); g.SetPolyShape(ps); g.SetFilled(True); g.SetWidth(0); g.SetLayer(layer); b.Add(g)
def at(x, y): return D.OX + x, D.OY + y
# ---- top side
for i, led in enumerate(D.LEDS): silk(led[7], *at(D.LED_X0 + i * D.LED_DX, 4.05), 0.8)
silk("BOOT", *at(29.0, 4.5), 0.8)
for i, lab in enumerate(D.TB_LABELS): silk(lab, *at(D.TB[0] + 2.54 * i, 32.0 + D.DY), 0.8)
silk("USB-C PD", *at(21.9, 31.0 + D.DY), 0.8)
# names of the plug lands (tip above, ring below): beside the land where there is room; PT2 stands above its land, MIC beside the upper end of its land
silk("SPK", *at(54.35, 30.5), 0.8, rot=90); silk("TXD", *at(53.3, 34.0), 0.8, rot=90); silk("MIC", *at(54.5, 43.45), 0.8, rot=90)
silk("2.5 mm", *at(56.4, 36.2), 0.8); silk("3.5 mm", *at(56.4, 37.8), 0.8); silk("PT2", *at(57.3, 39.45), 0.8)
silk("BRIONIX", *at(33.5, 21.25), 0.9, thick=0.16); silk("OmniPTT r6", *at(33.5, 22.55), 0.8)
# ---- bottom side
logo(*at(31.5, 10.6), 26.0, B)
for i, (txt, size) in enumerate((("Brionix OmniPTT  rev 6", 1.3), ("Wi-Fi remote for a K1 handheld radio", 0.9), ("ESP32-S3 + ES8311 + CH224A + LMR33630", 0.9),
                                 ("Inspired by the AIOC by Simon Kueppers", 0.9), ("MIT License", 0.9), ("Supply: USB-C PD charger, 9 to 20 V", 0.9), ("V+ for the radio: 5 to 12.5 V, set in software", 0.9))):
    silk(txt, *at(29.5, 28.7 + 1.65 * i), size, layer=B, thick=0.25 if size > 1 else None)      # below the thermal vias of the converter U10
for i, lab in enumerate(D.TB_LABELS[:-1]): silk(lab, *at(D.TB[0] + 2.54 * i, 33.3 + D.DY), 0.8, layer=B)      # the last pin's pad overlaps the land marked "3.5: PTT"
silk("J3 I2C: GND 3V3 SDA SCL", *at(15.9, 16.6), 0.8, layer=B); silk("J4 SER: GND 3V3 TXD RXD", *at(15.9, 18.1), 0.8, layer=B)  # pin 1 first: the pin nearest to the module
silk("J3", *at(11.6, D.J3Y), 0.8, rot=90, layer=B); silk("J4", *at(11.6, D.J4Y), 0.8, rot=90, layer=B)
silk("2.5: GND", *at(55.0, 35.6), 0.8, layer=B); silk("3.5: PTT", *at(55.0, 38.3), 0.8, layer=B)
tb = b.GetTitleBlock(); tb.SetTitle("Brionix OmniPTT"); tb.SetRevision("6"); tb.SetCompany("Brionix")
b.GetDesignSettings().SetBoardThickness(MM(1.2))
pcbnew.SaveBoard(dst, b)
def pp(ref, num): return sorted((round(mm(p.GetPosition().x), 3), round(mm(p.GetPosition().y), 3)) for p in fps[ref].Pads() if p.GetNumber() == num)
print('written', dst)
