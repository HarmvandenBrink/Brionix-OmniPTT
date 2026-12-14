#!/usr/bin/python3
"""Brionix OmniPTT: production files for JLCPCB (Gerber + drill zip, BOM, CPL) and a full parts list.
usage: make_production.py <board.kicad_pcb> <output-dir>"""
import sys, os, csv, re, subprocess, zipfile, collections, shutil, tempfile, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
board, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True); name = "brionix-omniptt"
tmp = tempfile.mkdtemp()
subprocess.run(["kicad-cli", "pcb", "export", "gerbers", "-o", tmp + "/", "--layers", "F.Cu,B.Cu,F.Paste,B.Paste,F.SilkS,B.SilkS,F.Mask,B.Mask,Edge.Cuts", "--subtract-soldermask", board], check=True, stdout=subprocess.DEVNULL)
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
    f = pos[ref]; rot = f.GetOrientationDegrees() % 360
    cpl.append([ref, p["value"], p["fp"][1], "%.3f" % mm(f.GetPosition().x), "%.3f" % -mm(f.GetPosition().y), "%g" % (rot - 360 if rot > 180 else rot), "top"])
with open(os.path.join(out, "BOM-%s.csv" % name), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["Comment", "Designator", "Footprint", "LCSC"])
    for (val, pkg, l), refs in groups.items(): w.writerow([val, ",".join(refs), pkg, l])
with open(os.path.join(out, "CPL-%s.csv" % name), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["Designator", "Val", "Package", "Mid X", "Mid Y", "Rotation", "Layer"]); w.writerows(cpl)
with open(os.path.join(out, "parts-%s.csv" % name), "w", newline="") as fh:
    w = csv.writer(fh); w.writerow(["Designator", "Value", "Footprint", "LCSC", "Note"]); w.writerows(full)
print("%d gerber/drill files, %d BOM lines, %d placements" % (len(files), len(groups), len(cpl)))
