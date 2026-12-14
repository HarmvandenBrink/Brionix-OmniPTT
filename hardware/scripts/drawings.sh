#!/bin/sh
# Brionix OmniPTT: the four drawings in doc/img, made from the board file.  Run from the hardware directory:  sh scripts/drawings.sh
# Needs KiCad 7 (kicad-cli), cairosvg and Pillow.  The window is given in page coordinates (the board's origin is at 100, 100).
set -e
S=$(dirname "$0"); B=brionix-omniptt.kicad_pcb; O=../doc/img; PY=${PYTHON:-/usr/bin/python3}; T=${TMPDIR:-/tmp}
$PY -W ignore "$S/view.py" $B $O/board-assembly.png 98 98 161 141 "F.Fab,F.SilkS,Edge.Cuts" 25
$PY -W ignore "$S/view.py" $B $O/board-tracks.png 98 98 161 141 "F.Cu,B.Cu,Edge.Cuts" 25
$PY -W ignore "$S/view.py" $B $O/board-top-copper.png 98 98 161 141 "F.Cu,Edge.Cuts" 18
# the bottom, seen from the bottom: mirrored on the A4 page (297 mm wide), with the printed text drawn over the copper
$PY -W ignore "$S/view.py" $B $T/k1-bcu.png 136 98 199 141 "B.Cu,Edge.Cuts" 18 --mirror
$PY -W ignore "$S/view.py" $B $T/k1-bsilk.png 136 98 199 141 "B.SilkS" 18 --mirror
$PY - "$T/k1-bcu.png" "$T/k1-bsilk.png" "$O/board-bottom.png" <<'PYEOF'
import sys
from PIL import Image, ImageChops
cu, silk = Image.open(sys.argv[1]).convert("RGB"), Image.open(sys.argv[2]).convert("L")
mask = silk.point(lambda v: 255 - v)                       # the text is dark on white
cu.paste(Image.new("RGB", cu.size, (255, 255, 255)), (0, 0), mask)
cu.save(sys.argv[3])
PYEOF
