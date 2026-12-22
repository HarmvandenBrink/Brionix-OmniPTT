#!/usr/bin/python3
"""view.py board.kicad_pcb out.png x0 y0 x1 y1 [layers] [px_per_mm] [--mirror] [--dark] : render a window of the board (board coordinates in mm).
--dark: outlines and printed text in colours that can be read on white"""
import sys, subprocess, re, cairosvg, tempfile, os
args = [a for a in sys.argv[1:] if not a.startswith("--")]
board, out = args[0], args[1]; x0, y0, x1, y1 = map(float, args[2:6])
layers = args[6] if len(args) > 6 else "F.Cu,B.Cu,Edge.Cuts"; ppm = float(args[7]) if len(args) > 7 else 30
tmp = tempfile.mkdtemp(); svg = os.path.join(tmp, "r.svg")
cmd = ["kicad-cli", "pcb", "export", "svg", "--layers", layers, "--page-size-mode", "0", "--exclude-drawing-sheet", "-o", svg, board]
if "--mirror" in sys.argv: cmd.insert(4, "--mirror")
subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
s = open(svg).read()
m = re.search(r'viewBox="([^"]+)"', s); vb = [float(v) for v in m.group(1).split()]
mw = re.search(r'width="([0-9.]+)mm"', s); k = vb[2] / float(mw.group(1))        # viewBox units per mm
s = re.sub(r'width="[^"]+"', 'width="%gmm"' % (x1 - x0), s, 1); s = re.sub(r'height="[^"]+"', 'height="%gmm"' % (y1 - y0), s, 1)
s = s.replace(m.group(0), 'viewBox="%g %g %g %g"' % (x0 * k, y0 * k, (x1 - x0) * k, (y1 - y0) * k), 1)
if "--dark" in sys.argv:                       # KiCad's own colours for outlines (grey, slate), printed text (yellow, pink) and the board's edge
    for light, dark in (("AFAFAF", "404040"), ("585D84", "404040"), ("F2EDA1", "B8860B"), ("E8B2A7", "B8860B"), ("D0D2CD", "909090")): s = s.replace("#" + light, "#" + dark)
cairosvg.svg2png(bytestring=s.encode(), write_to=out, scale=ppm * 25.4 / 96, background_color="white")
