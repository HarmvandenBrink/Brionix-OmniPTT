# Case for the OmniPTT (revision 7 and 8 boards)

A tray and a lid that follow the outline of the board, held together by two screws that also clamp the board.
Both parts print without supports.

![The case, closed](../doc/img/case-closed.jpg)

> **Not printed yet.** The model is checked by calculation against the board (see below). Nobody has printed it, put a
> board in it or held it against a radio. Expect to adjust a clearance or two after the first print.

| | |
|---|---|
| Outside | 54.1 × 36.0 × 12.2 mm; the screw terminal stands 2.1 mm above the lid. 55.8 mm long with the closed side |
| Walls, floor, lid | 1.6 mm |
| Room | 0.4 mm around the board, 3.0 mm under it (the parts on the back are 1.8 mm high at most), 4.8 mm above it |
| Openings | USB-C on the long side, the screw terminal through the lid and the wall next to it, five 1.8 mm holes above the lights, a 2.4 mm hole above the BOOT button (press with a paper clip), one window of 14.3 × 4 mm in the lid above the two expansion sockets |
| Lettering | Sunk 0.4 mm into the lid: the logo, the name of every light and of every terminal, the range of the radio's voltage, I2C and SER next to the sockets |
| Screws | Two M2.5 × 12 mm, countersunk head. They cut their own thread in the tray (holes of 2.1 mm). They sit in opposite corners: upper right and lower left |
| Plastic | 8.2 cm³, about 10 g |

More pictures: [opened](../doc/img/case-open.jpg), [the radio side](../doc/img/case-radio-side.jpg),
[the parts as they are printed](../doc/img/case-print.jpg).

## Which file

| File | For |
|---|---|
| `omniptt-case.3mf` | A board with the two jack plugs soldered to its edge, plugged straight into the radio. The case ends flush with that edge (0.3 mm past the board), open between floor and lid, so the plugs go in as far as they do without a case |
| `omniptt-case-closed-side.3mf` | A board without jack plugs, wired through the screw terminal. That side is a closed wall |

Each 3MF holds the tray and the lid, lying the way they are printed. The same parts are here as STL and STEP files
(`omniptt-case-tray`, `omniptt-case-lid`, and the two `closed-side` parts).

## Printing (Bambu Lab, Bambu Studio)

1. Open the 3MF in Bambu Studio. It reports that the file does not come from Bambu Studio and loads the shapes only:
   that is right. Tray and lid lie flat on the plate, the lid with its outer face down. Do not turn them over.
2. 0.4 mm nozzle, 0.20 mm layers, no supports, no brim. Everything else as the profile has it.
3. Material: **PETG** (or ABS or ASA). With the radio transmitting for a long time without a pause the outside of the
   case gets about 26 degrees warmer than the room at 2 A and 46 at 3 A, and the board inside much warmer
   ([calculation](../doc/design-calculations.md#9-heat)); PLA softens from about 55 °C.
4. The lid's face lies on the plate, so it takes the plate's finish. The lettering is two layers deep. For lettering
   in a second colour, change filament after layer 2: the face is then in the first colour and the letters show the
   second colour behind it.

Roughly 25 minutes of printing and 10 g of filament: an estimate, not a slicer result.

## Putting it together

1. Solder the jack plugs, if you use them, and the screw terminal: the plugs' tip and ring lugs on the front first,
   then the terminal, which stands right next to those lands, then the plugs' sleeve lugs on the back (the main README
   gives the reason at J5).
2. Lower the board into the tray, USB-C socket into its slot. It rests on the two screw posts and on narrow ribs under its
   edges, where no parts stand on the back.
3. Put the lid on: the terminal comes up through its opening, the rim under the lid centres it.
4. Two M2.5 × 12 screws through lid and board. The first time they cut their thread: turn slowly and stop when the
   head is down. A 10 mm screw is too short to hold.

## What was checked

- `omniptt_case.py` builds the case from the same numbers as the board (outline, holes, positions and heights of the
  module, USB-C socket, terminal, the two inductors, expansion sockets, lights and button, every part on the back by its own outline (`board_parts.py`, written from the board file by
  `hardware/scripts/case_parts.py`) and the solder joints that stick out there) and intersects tray and lid with those parts: no overlap anywhere, and tray and lid
  do not overlap each other.
- All four parts are closed solids; both 3MF files contain two objects lying on the plate.
- Looked at in renders with the board inside, from above, from the radio side and opened.

Not checked: a slicer, a print, real jack plugs (their bodies differ per make: the floor is 3.6 mm below the centre
of the plugs, the lid 5.4 mm above it), a real USB-C cable (the pocket around the socket takes a plug body of up to
13 × 7.2 mm), and the fit against the radio. On the radio side the case is 2 mm thicker than the bare board above the
step in the board's edge; whether a UV-5R leaves that room is not known.

Known limits: the ribs pass the parts on the back at about 0.4 mm, so a board that lies crooked in the tray must not be
pressed down. The upper left end of the board, below the module, has no screw: a pad under the lid stands 0.3 to 0.6 mm
above the module's metal cover and keeps it down. The plugs of the expansion sockets go in from above and their
cables leave through the lid. The lights are seen through plain holes, best from straight above; there are no
ventilation slots.

Boards of revision 6 and earlier are larger: this case does not fit them. The cases for those are in this repository's
history, with their revisions.

## Changing it

The numbers are at the top of `omniptt_case.py` (wall, clearances, heights, hole sizes). With CadQuery installed
(`pip install cadquery trimesh`), `python3 omniptt_case.py` writes all files again and repeats the fit check.
