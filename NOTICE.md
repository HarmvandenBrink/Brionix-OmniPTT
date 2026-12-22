# Origin, credits and licences

## Where this design comes from

The Brionix OmniPTT is an original design by Brionix: its own board, its own firmware.

It was inspired by the **AIOC ("All-In-One-Cable") by Simon Küppers (skuep)**, <https://github.com/skuep/AIOC>, and two
things are taken from it:

- from its schematic, the radio interface: the PTT transistor stage, the serial lines that share the PTT contact of the
  radio, the assignment of the K1 (Kenwood two-pin) plug contacts and, since revision 5, the second PTT stage on the
  tip of the 3.5 mm plug for radios with two PTT buttons;
- from its board, since revision 3, the way the two jack plugs sit on the board edge: the size, position and spacing of
  their solder lands (footprint `K1_Plug_Lands_AIOC` in `hardware/omniptt.pretty`, drawn anew from those dimensions) and
  the step in the board's edge next to them.

Credit for that interface, and for showing how well a handheld can be driven through its accessory jacks, goes to Simon
Küppers and the contributors to the AIOC. If you find this useful, have a look at the original project and consider
supporting its author.

The AIOC is published under the MIT licence, `Copyright (c) 2022 Simon Kueppers`. That licence allows use, changes and
redistribution on one condition: the copyright notice and the licence text stay with every copy or substantial part. The
[LICENSE](LICENSE) file of this repository therefore carries both notices, Brionix's and the AIOC's, above the one MIT
text that applies to both. Nothing of the AIOC firmware is used here, and nothing of its board beyond the plug lands and
the edge named above.

## History

The project started in a fork of the AIOC repository, <https://github.com/HarmvandenBrink/AIOC_v2> (branch
`v2-remote`): first as software for a Raspberry Pi to operate a radio remotely through an original AIOC, then as a
board of its own with an ESP32 on it. The first revision of that board and its firmware are still in the fork, in the
folder `k1link`. From the second revision on the design has been developed outside the fork, and revision 4 is the
first one published in this repository, under its present name. The AIOC's own files are not in this repository; the
fork keeps them, with the AIOC's licence and README.

## Licence of this repository

MIT, `Copyright (c) 2026 Brionix`, see [LICENSE](LICENSE). This covers the board design, the scripts that generate
it, the firmware, the tests, the case and the documents.

## Third-party material

None of the following is relicensed here; each keeps its own terms.

| Material | Where it is used | Licence | What that asks |
|---|---|---|---|
| KiCad symbol, footprint and 3D-model libraries | Footprints and symbols inside the KiCad files; `hardware/omniptt.pretty` holds one footprint derived from a library footprint; the 3D models appear in the renders | CC BY-SA 4.0 with the KiCad library exception | The exception lifts the share-alike condition for designs made with the libraries, so the board stays MIT |
| ESP-IDF, including FreeRTOS, lwIP and Mbed TLS | Built into the firmware; not copied into this repository | Apache-2.0 (ESP-IDF; Mbed TLS, which can also be taken under GPL-2.0-or-later), MIT (FreeRTOS), BSD-style (lwIP) | When you hand out a compiled firmware file, add the licence texts and notices of these components |
| `espressif/es8311` (from esp-bsp), `espressif/mdns` (from esp-protocols) | Downloaded by the firmware build | Apache-2.0 | As above |
| Blender (`bpy`) | Used to make the renders in `doc/img`; not part of this repository | GPL-2.0-or-later | Nothing for this repository: the pictures are output, the script in `doc/render` is our own |
| trimesh, Shapely, mapbox_earcut | Used by `doc/render/board_glb.py`, trimesh also by the case script and Shapely by the scripts in `hardware`; not part of this repository | MIT, BSD-3-Clause, ISC | Nothing for this repository |
| Direwolf, PySSTV, QEMU (Espressif's version) | Used by the firmware's tests; not part of this repository | GPL-2.0-or-later (Direwolf), MIT (PySSTV), GPL-2.0 (QEMU) | Nothing for this repository: whoever runs the tests installs them |
| CadQuery | Used to make the case files in `case` and the 3D file for the renders; not part of this repository | Apache-2.0 | Nothing for this repository: the model files are output, the script is our own |
| DejaVu Sans Bold | The small lettering sunk into the case's lid has the shapes of this typeface (the logo is drawn from strokes by `brand/logo.py` and uses no typeface) | DejaVu Fonts licence (free to use, also inside other works) | Nothing: the font file itself is not included |

Only source and design files are kept here. No compiled firmware is included.

## Names

"Baofeng", "Kenwood" and other product names are used only to say what the hardware connects to. "Brionix" and its logo
belong to Brionix; the MIT licence on the design does not include permission to use the name or logo for other products.
