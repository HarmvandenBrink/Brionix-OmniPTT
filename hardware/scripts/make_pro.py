#!/usr/bin/python3
"""KiCad project file with the design rules of the OmniPTT board.  usage: make_pro.py <template.kicad_pro> <out.kicad_pro> [root-sheet-uuid]"""
import json, sys, os
p = json.load(open(sys.argv[1])); name = os.path.basename(sys.argv[2])
ds = p["board"]["design_settings"]
# Edge: 0.3 mm is what the shell tabs of the USB-C socket need (KiCad's footprint, 0.33 mm); all other copper keeps 0.4 mm: the ground areas are drawn
# that far inside the outline (build_pcb.py), and the router keeps tracks and vias there (router.py).
ds["rules"].update({"min_clearance": 0.15, "min_copper_edge_clearance": 0.3, "min_hole_clearance": 0.25, "min_hole_to_hole": 0.25, "min_track_width": 0.2,
                    "min_via_diameter": 0.5, "min_through_hole_diameter": 0.3, "min_via_annular_width": 0.1})
ds["track_widths"] = [0.0, 0.2, 0.25, 0.3, 0.4, 0.5, 0.6]; ds["via_dimensions"] = [{"diameter": 0.0, "drill": 0.0}, {"diameter": 0.5, "drill": 0.3}]
default = dict(p["net_settings"]["classes"][0]); default.update({"clearance": 0.15, "track_width": 0.2, "via_diameter": 0.5, "via_drill": 0.3})
p["net_settings"]["classes"] = [default]; p["net_settings"]["netclass_patterns"] = []      # one class: the supply tracks are laid by hand at their own widths
p["meta"]["filename"] = name
if len(sys.argv) > 3: p["sheets"] = [[sys.argv[3], ""]]
for k in ("pcbnew", "schematic"):
    if k in p and isinstance(p[k], dict) and "last_paths" in p[k]: p[k]["last_paths"] = {kk: "" for kk in p[k]["last_paths"]}
json.dump(p, open(sys.argv[2], "w"), indent=2)
