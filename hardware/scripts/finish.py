#!/usr/bin/python3
"""fill the copper areas, drop stitching vias that found no ground copper on the outer layers or not on the ground plane, run KiCad's design-rule check.
usage: finish.py <routed.kicad_pcb> <out.kicad_pcb> <report>"""
import pcbnew, sys, os, json
mm = pcbnew.ToMM
b = pcbnew.LoadBoard(sys.argv[1])
def fill(): pcbnew.ZONE_FILLER(b).Fill(b.Zones())
fill()
sj = os.path.splitext(sys.argv[1])[0] + ".stitch.json"
st = set(tuple(p) for p in json.load(open(sj))) if os.path.exists(sj) else set()
gz = [z for z in b.Zones() if z.GetNetname() == "GND" and not z.GetIsRuleArea()]
removed = 0
for v in list(b.GetTracks()):
    if v.GetClass() != "PCB_VIA": continue
    pos = v.GetPosition(); key = (round(mm(pos.x), 3), round(mm(pos.y), 3))
    if key not in st: continue
    hit = {l: any(z.IsOnLayer(l) and z.HitTestFilledArea(l, pos, 0) for z in gz) for l in (pcbnew.F_Cu, pcbnew.In1_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)}
    if not (hit[pcbnew.In1_Cu] and (hit[pcbnew.F_Cu] or hit[pcbnew.B_Cu]) and sum(hit.values()) >= 3): b.Delete(v); removed += 1
if removed: fill()
print("stitching vias: %d kept, %d removed (no copper to join)" % (len(st) - removed, removed))
pcbnew.SaveBoard(sys.argv[2], b)
b = pcbnew.LoadBoard(sys.argv[2])
pcbnew.WriteDRCReport(b, sys.argv[3], pcbnew.EDA_UNITS_MILLIMETRES, True)
