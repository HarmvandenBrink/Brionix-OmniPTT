# Brionix logo

<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brionix-logo-on-dark.svg">
    <img src="brionix-logo.svg" alt="Brionix" width="360">
  </picture>
</p>

The B is a mast with a standing wave on it: one full wavelength, with nodes at the top, in the middle and at the
bottom. The thin mirrored loops are the other half of the wave's envelope. Mark and letters are drawn from strokes by
[`logo.py`](logo.py); no typeface is involved. `python3 logo.py <folder>` writes all SVG files again.

| File | What it is |
|---|---|
| `brionix-logo.svg`, `-on-dark`, `-mono` | The mark with the name next to it: for light and dark backgrounds, and in one colour |
| `brionix-omniptt.svg`, `-on-dark`, `-mono` | The same with the product name under it |
| `brionix-mark.svg`, `-on-dark`, `-mono` | The mark alone |
| `brionix-icon.svg`, `brionix-icon-small.svg` | The mark on a rounded square, for a page or app icon; the small one without the thin loops |
| `brionix-logo.png`, `brionix-omniptt.png`, `brionix-icon.png` | Rendered copies |
| `alternatives/` | Three other directions: the mark as the first letter of the name, wave fronts in the O, and the letter B in Morse under the name |

| Colour | Value | Use |
|---|---|---|
| Ink | `#0B1F3A` | Letters and mark on light backgrounds |
| Signal | `#00B3A4` | The thin half of the wave, and the product name |
| Amber | `#FFB020` | Accent; not used in the logo itself |
| Paper | `#F5F7FA` | Light background |

Where it is used: on the back of the board (`hardware/logo`, a one-colour copy that `hardware/scripts/make_logo.py`
turns into silkscreen shapes), sunk into the lid of the case (`case/logo-lid.json`), and as the mark and page icon of
the firmware's pages.

"Brionix" and this logo belong to Brionix. The MIT licence on the design does not include permission to use the name
or the logo for other products; see [NOTICE.md](../NOTICE.md).
