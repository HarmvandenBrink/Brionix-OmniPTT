#!/usr/bin/python3
"""Brionix OmniPTT: project footprint library (omniptt.pretty).
ESSOP-10 with exposed pad for the CH224A: KiCad 7's own library only has the version without the pad.
Pad geometry as in KiCad 9's SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm.   usage: make_fp.py <omniptt.pretty>"""
import sys, os, pcbnew
dst = sys.argv[1]; os.makedirs(dst, exist_ok=True)
MM = pcbnew.FromMM
NAME = "SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm"
f = pcbnew.FootprintLoad("/usr/share/kicad/footprints/Package_SO.pretty", "SSOP-10_3.9x4.9mm_P1.00mm")
for p in f.Pads():                                             # same land pattern as the KiCad 9 footprint
    n = int(p.GetNumber()); x = -2.6375 if n <= 5 else 2.6375; y = (n - 3) if n <= 5 else (8 - n)
    p.SetPos0(pcbnew.VECTOR2I(MM(x), MM(y))); p.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); p.SetSize(pcbnew.VECTOR2I(MM(1.675), MM(0.6)))
ep = pcbnew.PAD(f); ep.SetNumber("11"); ep.SetShape(pcbnew.PAD_SHAPE_RECT); ep.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
ep.SetSize(pcbnew.VECTOR2I(MM(2.1), MM(3.3))); ep.SetPos0(pcbnew.VECTOR2I(0, 0)); ep.SetPosition(pcbnew.VECTOR2I(0, 0))
ls = pcbnew.LSET(); ls.AddLayer(pcbnew.F_Cu); ls.AddLayer(pcbnew.F_Mask); ls.AddLayer(pcbnew.F_Paste); ep.SetLayerSet(ls)
ep.SetLocalSolderPasteMarginRatio(-0.1)                         # a little less paste under the body
f.Add(ep)
f.SetFPID(pcbnew.LIB_ID("omniptt", NAME)); f.SetDescription("ESSOP-10 with exposed pad, 3.9 x 4.9 mm, pitch 1 mm (WCH CH224A)")
ms = f.Models(); m = ms.pop(); m.m_Filename = "${KICAD6_3DMODEL_DIR}/Package_SO.3dshapes/" + NAME + ".wrl"; ms.push_back(m)   # the model with the pad (in KiCad 8 and later)
for g in f.GraphicalItems():                                   # the library draws the outline 0.12 mm wide; JLCPCB prints 0.15 mm and up
    if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() == "MGRAPHIC" and g.GetWidth() < MM(0.15): g.SetWidth(MM(0.15))
pcbnew.FootprintSave(dst, f)
print("footprint written:", os.path.join(dst, NAME + ".kicad_mod"))


# ---------------------------------------------------------------- rev 3 footprints (written directly, not derived from a library footprint)
def write(name, body):
    open(os.path.join(sys.argv[1], name + ".kicad_mod"), "w").write(body)

def pad(num, x, y, w, h, layers='"F.Cu" "F.Paste" "F.Mask"', extra=""):
    return '  (pad "%s" smd rect (at %g %g) (size %g %g) (layers %s)%s)\n' % (num, x, y, w, h, layers, extra)

def line(layer, x0, y0, x1, y1, w=0.1):
    return '  (fp_line (start %g %g) (end %g %g) (stroke (width %g) (type solid)) (layer "%s"))\n' % (x0, y0, x1, y1, w, layer)

def rect(layer, x0, y0, x1, y1, w=0.05):
    return "".join(line(layer, *q, w) for q in ((x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)))

def head(name, descr, ref_at, attr="smd"):
    return ('(footprint "%s" (version 20221018) (generator omniptt_make_fp)\n  (layer "F.Cu")\n  (descr "%s")\n  (attr %s)\n'
            '  (fp_text reference "REF**" (at %g %g) (layer "F.SilkS") (effects (font (size 1 1) (thickness 0.15))))\n'
            '  (fp_text value "%s" (at 0 %g) (layer "F.Fab") (effects (font (size 1 1) (thickness 0.15))))\n') % (name, descr, attr, ref_at[0], ref_at[1], name, -ref_at[1])

# Texas Instruments RPW0010A (VQFN-HR, 10 pins, 2 x 2 mm) for the TPS25947 eFuse.
# Land pattern after TI drawing 4225183 (mpqf568): signal lands 0.6 x 0.25 (pins 2, 3, 8, 9) and 0.6 x 0.3 (corner pins 1, 4, 7, 10) in two
# columns 1.8 mm apart, the two power lands 0.3 x 2.4 at x = -0.25 (IN, pin 5) and +0.25 (OUT, pin 6); the corner lands continue to the
# package edge as on the TI drawing (second pad with the same number).  Compared with the footprint for this part in LCSC's library
# (VQFN-10_L2.0-W2.0-P0.45): same arrangement, positions within 0.05 mm.
n = "Texas_RPW0010A_VQFN-HR-10_2x2mm"
b = head(n, "TI RPW0010A VQFN-HR 10 pins 2x2 mm (TPS25947), land pattern after TI drawing 4225183", (0, -2.3))
for num, sx, sy in (("1", -1, -1), ("4", -1, 1), ("7", 1, 1), ("10", 1, -1)):
    b += pad(num, sx * 0.9, sy * 0.725, 0.6, 0.3)
    b += pad(num, sx * 0.75, sy * 1.0375, 0.24, 0.325)
for num, sx, sy in (("2", -1, -1), ("3", -1, 1), ("8", 1, 1), ("9", 1, -1)):
    b += pad(num, sx * 0.9, sy * 0.225, 0.6, 0.25)
b += pad("5", -0.25, 0, 0.3, 2.4, extra=" (solder_paste_margin_ratio -0.08)")
b += pad("6", 0.25, 0, 0.3, 2.4, extra=" (solder_paste_margin_ratio -0.08)")
b += rect("F.Fab", -1, -1, 1, 1, 0.1) + rect("F.CrtYd", -1.45, -1.45, 1.45, 1.45)
b += line("F.SilkS", -1.5, -1.25, -1.5, -1.6, 0.15) + line("F.SilkS", -1.5, -1.6, -1.15, -1.6, 0.15)        # pin 1 corner
b += '  (fp_text user "${REFERENCE}" (at 0 0) (layer "F.Fab") (effects (font (size 0.6 0.6) (thickness 0.09))))\n'       # for the assembly drawing
write(n, b + ")\n")

# Solder lands for the two K1 (Kenwood two-pin) plugs on the board edge: a 2.5 mm and a 3.5 mm stereo jack plug with solder lugs
# (Monacor PG-203P / PG-204P or Adafruit 1798 / 1800), sleeve lug on the back, tip and ring lugs on the front.
# Geometry taken over from the AIOC by Simon Kueppers (MIT licence, see NOTICE.md); the origin is on the board edge at the upper end of the
# plug zone, the board lies towards -x.  Board thickness 1.2 mm.  Pads: 1 speaker (2.5 mm tip), 2 data from the radio (2.5 mm ring),
# 3 ground (2.5 mm sleeve, back), 4 second PTT (3.5 mm tip), 5 microphone (3.5 mm ring), 6 PTT and data to the radio (3.5 mm sleeve, back).
# The courtyard ends 0.15 mm left of the lands: the screw terminal stands right next to them.
n = "K1_Plug_Lands_AIOC"
F = '"F.Cu" "F.Mask"'; B = '"B.Cu" "B.Mask"'
b = head(n, "Solder lands for a 2.5 mm and a 3.5 mm jack plug on the board edge (K1 / Kenwood two-pin), geometry of the AIOC", (-9, 9.5))
b += pad("1", -2.2, 2.25, 3.6, 4.0, F) + pad("2", -2.7, 5.75, 4.6, 2.0, F) + pad("4", -2.2, 14.0, 3.6, 4.0, F) + pad("5", -2.7, 17.425, 4.6, 1.85, F)      # they end 0.4 mm before the edges
b += pad("3", -4.25, 2.75, 5.5, 5.5, B) + pad("6", -4.25, 14.5, 5.5, 5.5, B)
b += rect("F.Fab", -7.0, 0, 0, 18.5, 0.1) + rect("F.CrtYd", -5.15, -0.1, 0, 18.85)
write(n, b + ")\n")
