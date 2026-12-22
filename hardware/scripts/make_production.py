#!/usr/bin/python3
"""Brionix OmniPTT: production files for JLCPCB (Gerber + drill zip, BOM, CPL) and a full parts list.
usage: make_production.py <board.kicad_pcb> <output-dir>"""
import sys, os, csv, re, subprocess, zipfile, collections, shutil, tempfile, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
board, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True); name = "brionix-omniptt"
# JLCPCB places its own drawing of every part.  The direction that drawing has at 0 degrees, and the point of it that is placed, are not
# always KiCad's.  For these footprints, with the parts of this board, JLCPCB's placement preview showed on 14 December 2026 (rev 5; the converter U10 of
# rev 6 was compared with JLCPCB's own drawing of the part on 22 December 2026: same direction, same centre):
JLC_TURN = {"SOT-23": 180, "TSOT-23-6": 180, "SOT-23-6": -90, "SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm": -90,            # degrees to add to KiCad's rotation
            "QFN-20-1EP_3x3mm_P0.4mm_EP1.65x1.65mm": -90, "JST_SH_BM04B-SRSS-TB_1x04-1MP_P1.00mm_Vertical": 180}
JLC_POINT = {"ESP32-S3-WROOM-1": "centres",                                                                           # placed at the middle of the pad centres ...
             "USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal": "box"}                                        # ... or of the box around all pads, not at KiCad's origin
# Parts on the back: JLCPCB wants the same x and y as for the front (not mirrored) and the angle as somebody sees it who looks at the back: 180 degrees minus
# KiCad's angle, and then the part's own correction from the table above (the rule of the JLCPCB plugins for KiCad; not yet compared with JLCPCB's preview).
tmp = tempfile.mkdtemp()
subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "-o", tmp + "/", "--layers", "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts", "--subtract-soldermask", board], check=True, stdout=subprocess.DEVNULL)
subprocess.run(["kicad-cli", "pcb", "export", "drill", "-o", tmp + "/", "--format", "excellon", "--excellon-units", "mm", "--excellon-separate-th", "--generate-map", "--map-format", "gerberx2", board], check=True, stdout=subprocess.DEVNULL)
with zipfile.ZipFile(os.path.join(out, "GERBER-%s.zip" % name), "w", zipfile.ZIP_DEFLATED) as z:
    for f in sorted(os.listdir(tmp)): z.write(os.path.join(tmp, f), f)
files = sorted(os.listdir(tmp)); shutil.rmtree(tmp)
b = pcbnew.LoadBoard(board); mm = pcbnew.ToMM
pos = {f.GetReference(): f for f in b.GetFootprints()}
key = lambda r: (re.sub(r"\d", "", r), int(re.sub(r"\D", "", r) or 0))
groups = collections.OrderedDict(); cpl = []; full = []
for p in sorted(D.P, key=lambda p: key(p["ref"])):
    ref = p["ref"]
    if ref[0] == "H": continue
    tht = "THT" in p["note"]; hand = tht or not p["lcsc"]       # not placed by the assembly service: through-hole parts and the jack plugs
    remark = "through-hole, hand-soldered" if tht else p["note"]
    if p["lcsc"] in D.UNVERIFIED_LCSC: remark = (remark + "; " if remark else "") + "LCSC number not confirmed: check that it is this value"
    full.append([ref, p["value"], p["fp"][1], p["lcsc"], remark])
    if hand: continue
    groups.setdefault((p["value"], p["fp"][1], p["lcsc"]), []).append(ref)
    f = pos[ref]; back = f.GetLayer() == pcbnew.B_Cu; assert back == (p["side"] == "B"), ref
    rot = ((180 - f.GetOrientationDegrees() if back else f.GetOrientationDegrees()) + JLC_TURN.get(p["fp"][1], 0)) % 360
    x, y = f.GetPosition().x, f.GetPosition().y
    if p["fp"][1] in JLC_POINT:
        boxes = [pd.GetBoundingBox() for pd in f.Pads()]
        pts = [(pd.GetPosition().x, pd.GetPosition().y) for pd in f.Pads()] if JLC_POINT[p["fp"][1]] == "centres" else \
              [q for bb in boxes for q in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetBottom()))]
        x = (min(q[0] for q in pts) + max(q[0] for q in pts)) / 2; y = (min(q[1] for q in pts) + max(q[1] for q in pts)) / 2
    cpl.append([ref, p["value"], p["fp"][1], "%.3f" % mm(x), "%.3f" % -mm(y), "%g" % (rot - 360 if rot > 180 else rot), "bottom" if back else "top"])
with open(os.path.join(out, "BOM-%s.csv" % name), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["Comment", "Designator", "Footprint", "LCSC"])
    for (val, pkg, l), refs in groups.items(): w.writerow([val, ",".join(refs), pkg, l])
with open(os.path.join(out, "CPL-%s.csv" % name), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["Designator", "Val", "Package", "Mid X", "Mid Y", "Rotation", "Layer"]); w.writerows(cpl)
with open(os.path.join(out, "parts-%s.csv" % name), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["Designator", "Value", "Footprint", "LCSC", "Note"]); w.writerows(full)
print("%d gerber/drill files, %d BOM lines, %d placements (%d on the front, %d on the back)" % (len(files), len(groups), len(cpl), sum(r[-1] == "top" for r in cpl), sum(r[-1] == "bottom" for r in cpl)))
