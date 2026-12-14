#!/bin/sh
# Brionix OmniPTT: regenerate board, schematic, checks and production files from scripts/design.py.
# Needs KiCad 7 (kicad-cli and its Python module), gcc, numpy, matplotlib. Run from the hardware directory:  sh scripts/build.sh
set -e
S=$(dirname "$0"); N=brionix-omniptt; W=${TMPDIR:-/tmp}/omniptt-build; PY=${PYTHON:-/usr/bin/python3}
mkdir -p "$W"
[ -f "$S/librcore.so" ] || gcc -O3 -shared -fPIC -o "$S/librcore.so" "$S/rcore.c"
[ -d omniptt.pretty ] || $PY "$S/make_fp.py" omniptt.pretty
[ -f "$S/logo.json" ] || python3 "$S/make_logo.py" logo/brionix-logo.png "$S/logo.json"      # needs opencv
$PY "$S/build_pcb.py" "$W/unrouted.kicad_pcb"
$PY "$S/precheck.py" "$W/unrouted.kicad_pcb" | grep -v "COURTYARD" || true
cp "$N.kicad_pro" "$W/unrouted.kicad_pro"; cp "$N.kicad_pro" "$W/routed.kicad_pro"
$PY "$S/route.py" "$W/unrouted.kicad_pcb" "$W/routed.kicad_pcb"
$PY "$S/finish.py" "$W/routed.kicad_pcb" "$N.kicad_pcb" drc-report.txt
$PY "$S/drcsum.py" drc-report.txt
$PY "$S/build_sch.py" "$N.kicad_sch" omniptt.kicad_sym
kicad-cli sch export netlist --format kicadsexpr -o "$W/$N.net" "$N.kicad_sch" > /dev/null
$PY "$S/cmp_net.py" "$W/$N.net" "$N.kicad_pcb"
$PY "$S/make_production.py" "$N.kicad_pcb" production
