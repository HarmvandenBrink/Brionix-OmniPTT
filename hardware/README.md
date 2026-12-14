# Hardware

The board of the Brionix OmniPTT, revision 5: KiCad 7 files, the scripts that generate them and the files for
ordering. What the board does and how to connect it is in the [main README](../README.md); the numbers behind it are in
the [design calculations](../doc/design-calculations.md).

| File or folder | Contents |
|---|---|
| `brionix-omniptt.kicad_pcb`, `.kicad_sch`, `.kicad_pro` | Board, schematic and project. Open them with KiCad 7 or newer |
| `omniptt.kicad_sym`, `omniptt.pretty` | The project's own symbols and three footprints: the lands for the two jack plugs (geometry of the AIOC), the eFuse and the USB-C controller |
| `drc-report.txt` | KiCad's design-rule report for the board as it is here |
| [`production`](production) | For JLCPCB: Gerber and drill files in one zip, the assembly parts list (BOM), the placement file (CPL) and a full parts list with remarks |
| [`scripts`](scripts) | The generator. `design.py` is the single source: every part with its value, footprint, position, nets and order number |
| `logo` | The one-colour logo that goes on the back of the board |

## Rebuilding

```sh
cd hardware
sh scripts/build.sh        # board, schematic, checks, production files
sh scripts/drawings.sh     # the four drawings in doc/img
```

Needs KiCad 7 (`kicad-cli` and its Python module `pcbnew`), gcc, numpy and matplotlib; the drawings also need cairosvg
and Pillow, and a changed logo needs OpenCV. `build.sh` does this, in order:

1. `build_pcb.py` places the parts, the outline, the holes and the printed text.
2. `route.py` lays the tracks: the supply, the radio lines and the expansion lines by hand-written rules, the rest with
   the small grid router in `router.py` and `rcore.c`, then ground vias and stitching.
3. `finish.py` fills the copper areas, removes stitching vias that ended up without copper on one side and runs KiCad's
   design-rule check; `drcsum.py` prints the count per kind of report.
4. `build_sch.py` writes the schematic from the same part list, and `cmp_net.py` compares its netlist with the board:
   every pad against every pin.
5. `make_production.py` plots the Gerber and drill files and writes the BOM and the placement file. JLCPCB places its
   own drawing of every part, and for some parts that drawing points another way at 0 degrees, or is placed by another
   point, than KiCad's footprint: a table at the top of the script holds those rotations and points, as found in
   JLCPCB's placement preview.

The routing comes out the same on every run. KiCad gives new internal ids to parts and tracks each time, stores them in
another order and puts the date in the Gerber files, so the files themselves still change; what is on the board does
not.

Expected at the end:

```
unconnected: 0
compared 326 board pads, 326 schematic pins, 107 parts: 0 differences
14 gerber/drill files, 37 BOM lines, 103 placements
```

The design-rule report lists library and courtyard remarks, two remarks on part outlines printed at the board edge and
four hole-clearance reports inside the USB-C socket's library footprint. It has no copper clearance, short-circuit or
unconnected reports.
