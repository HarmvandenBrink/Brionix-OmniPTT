#!/usr/bin/python3
"""summary of a KiCad DRC report.  usage: drcsum.py report [types-to-print,...]"""
import re, sys, collections
s = open(sys.argv[1]).read()
c = collections.Counter(re.findall(r"^\[(\w+)\]", s, re.M)); print(dict(c))
m = re.search(r"\*\* Found (\d+) unconnected pads", s); print("unconnected:", m.group(1) if m else "?")
show = sys.argv[2].split(",") if len(sys.argv) > 2 else ["clearance", "shorting_items", "hole_clearance", "copper_edge_clearance", "tracks_crossing", "items_not_allowed", "hole_near_hole", "annular_width", "track_width", "via_dangling"]
n = 0
for blk in re.split(r"\n(?=\[)", s):
    k = re.match(r"\[(\w+)\]", blk)
    if k and k.group(1) in show and n < 40: print(" ", " | ".join(l.strip() for l in blk.strip().split("\n")[:4])[:300]); n += 1
