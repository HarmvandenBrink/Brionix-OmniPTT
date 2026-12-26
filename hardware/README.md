# Hardware

The board of the Brionix OmniPTT, revision 8, with four layers and parts on both sides: KiCad 7 files, the scripts that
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
cairosvg and Pillow. It takes about a minute. `build.sh` does this, in order:

1. `build_pcb.py` places the parts, the outline, the holes, the copper areas and the printed text.
2. `precheck.py` measures the distances between the parts on both sides against those JLCPCB asks for, and names every
   pair that is closer: none.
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
7. `case_parts.py` writes the outline of every part on the back to `case/board_parts.py`: the script of the case checks
   the tray against those boxes.

The routing comes out the same on every run. KiCad gives new internal ids to parts and tracks each time, stores them in
another order and puts the date in the Gerber files, so the files themselves still change; what is on the board does
not.

Expected at the end:

```
unconnected: 0
compared 377 board pads, 377 schematic pins, 131 parts: 0 differences
16 gerber/drill files, 43 BOM lines, 123 placements (40 on the front, 83 on the back)
83 parts on the back written to ../case/board_parts.py
```

(131: the 127 parts and the four test pads.)

The design-rule report lists library remarks, courtyards that overlap (KiCad's libraries keep more distance between parts
than JLCPCB asks for), two on the kind of a footprint and
four hole-clearance reports inside the USB-C socket's library footprint. It has no copper clearance, short-circuit or
unconnected reports.

## What the board keeps to

Revision 8 came out of a review of revision 7 against what JLCPCB publishes for its boards and its assembly (read on
25 December 2026). These are the numbers of the board as it is here, measured by script on the finished file:

| | JLCPCB asks | This board |
|---|---|---|
| Through-connections | 0.3 mm hole, 0.45 mm pad or more | 211 of 0.3 mm in 0.5 mm, covered by solder mask |
| Hole wall to hole wall | 0.2 mm between through-connections, 0.45 mm between part holes | 0.25 mm (same net) and 0.36 mm; part holes 0.69 mm |
| Hole of a part to a track | 0.28 mm | 0.33 mm |
| Hole without copper to copper | 0.2 mm | 0.25 mm; 0.19 mm at the two locating pegs of the USB-C socket, inside its own footprint |
| Copper to the board edge | 0.2 mm, 0.4 mm on a V-scored panel | 0.4 mm; the four shell tabs of the USB-C socket 0.33 mm |
| Printed text | 1 mm high, lines of 0.15 mm | 1.0 and 1.1 mm high, strokes 0.16 mm; outlines 0.15 mm; nothing printed on a pad, within 0.15 mm of one, or at the edge |
| Solder mask between pads | 0.1 mm | 0.2 mm (0.197 mm between the USB-C socket's pads) |
| Parts to each other | Per kind of part, 0.18 to 1.0 mm | All kept (`precheck.py`) |

Under the metal shell of the USB-C socket the front carries ground only. Behind the shell, at the pad row, lies the 1 mm
bridge between the two D- pads, where the AIOC has it too. No track runs on the second inner layer under either coil, and
none of the audio lines passes under a coil or under a switch node on any layer.

The board is smaller than the 70 × 70 mm that JLCPCB's standard assembly asks for and has no marks for the placement
machines of its own: JLCPCB adds rails with those marks. The module and the USB-C socket stick out over two edges on
purpose ([ordering](../doc/ordering-cost.md)).
