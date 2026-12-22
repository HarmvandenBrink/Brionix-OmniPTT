# Hardware

The board of the Brionix OmniPTT, revision 7, with four layers and parts on both sides: KiCad 7 files, the scripts that
generate them and the files for ordering. What the board does and how to connect it is in the
[main README](../README.md); the numbers behind it are in the [design calculations](../doc/design-calculations.md).

| File or folder | Contents |
|---|---|
| `brionix-omniptt.kicad_pcb`, `.kicad_sch`, `.kicad_pro` | Board, schematic and project. Open them with KiCad 7 or newer |
| `omniptt.kicad_sym`, `omniptt.pretty` | The project's own symbols and three footprints: the lands for the two jack plugs (geometry of the AIOC), the eFuse and the USB-C controller |
| `drc-report.txt` | KiCad's design-rule report for the board as it is here |
| [`production`](production) | For JLCPCB: Gerber and drill files in one zip, the assembly parts list (BOM), the placement file (CPL) and a full parts list with remarks |
| [`scripts`](scripts) | The generator. `design.py` is the single source: every part with its value, footprint, nets and order number, the copper areas and the printed text; `placement.py` beside it holds the position, angle and side of every part |

## Rebuilding

```sh
cd hardware
sh scripts/build.sh        # board, schematic, checks, production files
sh scripts/drawings.sh     # the five drawings in doc/img
```

Needs KiCad 7 (`kicad-cli` and its Python module `pcbnew`), gcc, numpy, shapely 2 and matplotlib; the drawings also need
cairosvg and Pillow. It takes about 40 seconds. `build.sh` does this, in order:

1. `build_pcb.py` places the parts, the outline, the holes, the copper areas and the printed text.
2. `precheck.py` measures the distances between the parts on both sides against those JLCPCB asks for, and names every
   pair that is closer: three small parts at the eFuse U9.
3. `route.py` lays the tracks: the supply by hand-written rules, the rest with the grid router in `router.py` and `rcore.c`,
   then ground vias and stitching. The router works on a grid of 0.05 mm on three layers (the first inner layer stays whole).
   It first lets tracks cross each other at a price, raises the price where they keep doing so, and is done when none do.
4. `finish.py` fills the copper areas, removes stitching vias that ended up without copper on one side and runs KiCad's
   design-rule check; `drcsum.py` prints the count per kind of report.
5. `build_sch.py` writes the schematic from the same part list, and `cmp_net.py` compares its netlist with the board:
   every pad against every pin.
6. `make_production.py` plots the Gerber and drill files and writes the BOM and the placement file. JLCPCB places its
   own drawing of every part, and for some parts that drawing points another way at 0 degrees, or is placed by another
   point, than KiCad's footprint: a table at the top of the script holds those rotations and points, as found in
   JLCPCB's placement preview. For a part on the back the angle counts the other way round and from the other side
   (180 degrees minus KiCad's angle, plus the correction); the position stays as seen from the front. That rule was read in
   two programs that others use for ordering at JLCPCB, not tried yet.

The routing comes out the same on every run. KiCad gives new internal ids to parts and tracks each time, stores them in
another order and puts the date in the Gerber files, so the files themselves still change; what is on the board does
not.

Expected at the end:

```
unconnected: 0
compared 373 board pads, 373 schematic pins, 127 parts: 0 differences
16 gerber/drill files, 43 BOM lines, 123 placements (40 on the front, 83 on the back)
```

The design-rule report lists library remarks, courtyards that overlap (KiCad's libraries keep more distance between parts
than JLCPCB asks for), two remarks on part outlines printed at the board edge, two on the kind of a footprint and
four hole-clearance reports inside the USB-C socket's library footprint. It has no copper clearance, short-circuit or
unconnected reports.
