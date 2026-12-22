#!/bin/sh
# Brionix OmniPTT: the drawings of the board in doc/img, made from the board file.  Run from the hardware directory:  sh scripts/drawings.sh
# Needs KiCad 7 (kicad-cli), cairosvg and Pillow.  The windows are given in page coordinates (the board's origin is at 100, 100).
set -e
S=$(dirname "$0"); B=brionix-omniptt.kicad_pcb; O=../doc/img; PY=${PYTHON:-/usr/bin/python3}; T=${TMPDIR:-/tmp}
W="98 98 152.4 135.4"                                       # seen from the front
M="144.6 98 199 135.4"                                      # the same window on the mirrored page (297 mm wide): seen from the back
$PY -W ignore "$S/view.py" $B $O/board-assembly.png $W "F.Fab,F.SilkS,Edge.Cuts" 30 --dark
$PY -W ignore "$S/view.py" $B $O/board-assembly-back.png $M "B.Fab,B.SilkS,Edge.Cuts" 30 --mirror --dark
$PY -W ignore "$S/view.py" $B $O/board-top-copper.png $W "F.Cu,Edge.Cuts" 24
$PY -W ignore "$S/view.py" $B $O/board-inner-copper.png $W "In2.Cu,Edge.Cuts" 24
# the bottom, seen from the back, with the printed text drawn over the copper
$PY -W ignore "$S/view.py" $B $T/k1-bcu.png $M "B.Cu,Edge.Cuts" 24 --mirror
$PY -W ignore "$S/view.py" $B $T/k1-bsilk.png $M "B.SilkS" 24 --mirror
$PY - "$T/k1-bcu.png" "$T/k1-bsilk.png" "$O/board-bottom.png" <<'PYEOF'
import sys
from PIL import Image
cu, silk = Image.open(sys.argv[1]).convert("RGB"), Image.open(sys.argv[2]).convert("L")
mask = silk.point(lambda v: min(255, 4 * (255 - v)))       # the text is a light colour on white
cu.paste(Image.new("RGB", cu.size, (255, 255, 255)), (0, 0), mask)
cu.save(sys.argv[3])
PYEOF
