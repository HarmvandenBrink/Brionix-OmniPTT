#!/usr/bin/python3
"""compare the schematic netlist (kicad-cli sch export netlist --format kicadsexpr) with the nets of the board, pad by pad.
usage: cmp_net.py <netlist.net> <board.kicad_pcb>"""
import sys, os, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sx
nl = sx.parse(open(sys.argv[1]).read())
sch = {}
for net in sx.find(sx.find(nl, "nets")[0], "net"):
    name = sx.uq(sx.find(net, "name")[0][1])
    for node in sx.find(net, "node"): sch[(sx.uq(sx.find(node, "ref")[0][1]), sx.uq(sx.find(node, "pin")[0][1]))] = name
comps = {sx.uq(sx.find(c, "ref")[0][1]): c for c in sx.find(sx.find(nl, "components")[0], "comp")}
b = pcbnew.LoadBoard(sys.argv[2]); pcb = {}; fpid = {}
for f in b.GetFootprints():
    fpid[f.GetReference()] = "%s:%s" % (f.GetFPID().GetLibNickname().wx_str(), f.GetFPID().GetLibItemName().wx_str())
    for p in f.Pads():
        if p.GetNumber(): pcb.setdefault((f.GetReference(), p.GetNumber()), set()).add(p.GetNetname())
unc = lambda n: (not n) or n.startswith("unconnected-")
bad = 0
for key in sorted(set(sch) | set(pcb)):
    s = sch.get(key); ps = pcb.get(key)
    if ps is None: print("pin only in schematic:", key, s); bad += 1; continue
    if len(ps) > 1: print("pads of one number on different nets:", key, ps); bad += 1; continue
    p = next(iter(ps))
    if s is None:
        if not unc(p): print("pad only on board:", key, p); bad += 1
    elif not (s == p or (unc(s) and unc(p))): print("NET MISMATCH", key, "schematic:", s, "board:", p); bad += 1
for ref in sorted(set(comps) | set(fpid)):
    if ref not in comps or ref not in fpid: print("part missing on one side:", ref); bad += 1; continue
    f = sx.uq(sx.find(comps[ref], "footprint")[0][1]) if sx.find(comps[ref], "footprint") else ""
    if f != fpid[ref]: print("footprint differs:", ref, f, fpid[ref]); bad += 1
print("compared %d board pads, %d schematic pins, %d parts: %d differences" % (len(pcb), len(sch), len(fpid), bad))
