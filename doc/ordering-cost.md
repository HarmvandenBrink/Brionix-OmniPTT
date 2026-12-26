# What it costs to order the boards

Revision 8, ordered from JLCPCB with the parts placed and soldered on both sides (PCBA). It has the parts of revision 7,
for which this was calculated on 22 December 2026 by
[`cost.py`](cost.py) from the assembly parts list in `hardware/production`, with the prices and the stock that JLCPCB's
own parts pages showed that day. Amounts are in US dollars as JLCPCB quotes them, and in euro at the ECB rate of
7 December 2026 (1 euro = 1.0865 dollar).

The calculation is the price list applied to the design. Neither revision 7 nor 8 has been uploaded for a quote. For revision 5 the
same calculation gave $151 to $175 and **JLCPCB's quote of 14 December 2026 was $169.23 for five assembled boards**; it is
set beside that calculation below. A quote can differ through stock, the board options and vouchers.

## The answer

| | 2 of 5 boards assembled | 5 boards assembled | 10 boards assembled |
|---|---|---|---|
| Order total, before shipping and VAT | $168 to $188 | **$208 to $233** | $275 to $308 |
| Per assembled board | $84 to $94 | $42 to $47 | $28 to $31 |
| With 21 % VAT, in euro, before shipping | €188 to €210 | €232 to €259 | €307 to €343 |

That is $38 per order more than revision 6, the same circuit on a larger board with all parts on one side ($170 to $195
for five): $34 for setting up and stencilling a second side, $4 for two more copper layers. The difference is the same for
two, five or ten boards.

The lower figure is without, the higher with two charges that JLCPCB may add: fixtures ($16.42) and X-ray inspection of
the parts with pads underneath ($1.64 per board). Not in either figure, because the price list does not say: nine part
types stand on both sides, and if JLCPCB counts them once per side that is $14 more.

The order has to be **"Standard" assembly**, for two reasons. The cheaper "Economic" assembly puts parts on one side only,
and JLCPCB places the ESP32-S3-WROOM-1 module in Standard assembly only (every version of the module, checked on eight of
them).

JLCPCB makes boards in fives and assembles either two of them or all five. Five is the sensible order: more than half
the bill is fees per order, so the three extra boards cost about $13 to $15 each.

Shipping was not looked up; the cart shows it per carrier. How VAT is charged was not looked up either: for parcels
into the EU up to €150 it is normally added at checkout, and above that the parcel goes through customs, where VAT, the
carrier's handling fee and possibly import duty are added.

## Where the money goes (five assembled boards)

| Item | How it is calculated | Amount |
|---|---|---|
| Five bare boards, 4 layers, 44.1 × 32 mm, 1.2 mm | Assumed: JLCPCB advertises five four-layer boards from $7 | $8.00 |
| Assembly set-up | Per order, Standard assembly, both sides (one side: $25.56) | $51.12 |
| Stencil | Per order, both sides (one side: $8.21) | $16.42 |
| Loading the parts | $1.53 for each of the 43 part types, basic or extended | $65.79 |
| Packing | Per order | $0.50 |
| Soldering | $0.0016 per joint, 364 joints per board | $2.91 |
| Parts | $12.64 per board | $63.19 |
| **Total** | | **$207.93** |
| Fixtures, if used | Two at $8.21 for up to 29 boards | $16.42 |
| X-ray inspection, if done | $1.64 per board up to 10 boards | $8.20 |

Of the $12.64 of parts per board, $5.42 is the ESP32 module, $1.47 the eFuse, $1.16 the 3.3 V converter, $1.02 the three
large beads, $0.61 the radio's converter, $0.55 the codec, $0.44 the USB-C controller and $0.23 the two expansion sockets.

### The quote of 14 December 2026, for revision 5

The files of revision 5 were uploaded to JLCPCB that day: five boards, all five assembled, 1.2 mm, OSP finish.

| Item | Quote | Calculated for revision 5 |
|---|---|---|
| Five bare boards | $4.00 | $4.00 |
| Assembly set-up | $25.75 | $25.56 |
| Stencil | $8.27 | $8.21 |
| Loading the parts | $57.35 | $56.61 |
| Parts | $57.49 | $53.31 |
| Soldering | $3.86 | $2.54 |
| Packing | $0.50 | $0.50 |
| X-ray inspection | $8.25 | $8.20 |
| Confirm parts placement | $0.45 | not in the totals |
| Edge rails removed before delivery | $3.31 | not foreseen |
| **Total, before shipping and import costs** | **$169.23** | $150.73 to $175.35 |

- The parts cost more than calculated because JLCPCB charges a smallest quantity per part type: 820 pieces for the 515
  that five boards carry.
- X-ray inspection is charged, fixtures are not.
- Standard assembly needs a board of at least 70 mm each way. JLCPCB adds edge rails for that (the board became
  70.7 × 71 mm) and, as an option, removes them again before delivery.
- Shipping to the Netherlands was offered at $25.66 to $29.34, with import costs paid on delivery. With duties and taxes
  prepaid the whole order came to $240.30 (FedEx) or $249.02 (DHL).

## Stock at JLCPCB on 22 December 2026

Every part number was opened in JLCPCB's parts library (the stock for assembly, not LCSC's shop) and its name, value,
class and stock were read from the page.

- **All 43 part types are in stock.** They are the same as on revision 6. Six of them came with that revision (converter
  U10, coil L2, capacitors of 22 µF in 1206, three resistor values), and the large beads are another type since then.
- Thin stock: the beads FB3, FB10 and FB13 (2,503 pieces), the eFuse (6,936), the 3.3 V converter (8,487) and its coil
  (9,304). Others that fit in place of the beads, both 4 A in 1206: C527608 (2,531 pieces) and C51905213 (4,804).

Seven parts were not on the shelf and have been replaced by parts that are. The first four did not need a change to
the board; the converter and its inductor came with revision 4, and the sockets are new on revision 4:

| Part | Was | Stock of that | Now | Difference |
|---|---|---|---|---|
| U9, eFuse | TPS259470LRPWR (C3662793) | 1 piece; pre-order at about $11.50 | TPS259470ARPWR (C3662799) | Same pins and values. After a fault this type tries again by itself after 110 ms; the firmware switches it off before that and keeps it off, so the behaviour of the board is the same ([calculations](design-calculations.md#3-radio-supply-the-efuse)) |
| U6, USB protection | USBLC6-2SC6 by ST (C7519) | Pre-order only | USBLC6-2SC6 by UMW (C2687116) | Same pins, another maker |
| D1, D4, D9, green lights | Everlight 19-217 (C72043) | 0 | KT-0603G (C12624) | Same kind of light, same series as the red one |
| D3, yellow light | Everlight 19-213 (C72038) | 0 | KT-0603Y (C2287) | The same |
| U4, 3.3 V converter | AP63203WU-7, fixed 3.3 V (C780769) | 0; pre-order only | AP63200WU-7, adjustable (C2071868) | Two resistors and a capacitor set the output (R60, R61, C82), and it switches at 500 kHz instead of 1.1 MHz ([calculations](design-calculations.md#5-33-v-supply)) |
| L1, its inductor | 4.7 µH (C167963) | In stock | 6.8 µH, same series and size (C167965) | The value the converter's data sheet gives for 500 kHz |
| J3 and J4, expansion sockets | JST BM04B-SRSS-TB (C160390) | 1 piece; pre-order | HCTL HC-1.0-4PLT (C2845372) | Same pin and tab positions, takes the same plugs. Its drawing asks for slightly longer pads than JST's, which the board has: look at the two sockets in the placement preview |

All parts, as JLCPCB's pages showed them:

| Parts | Number | On JLCPCB's page | Class | In stock | Each |
|---|---|---|---|---|---|
| C13 (4.7u/16V) | C19666 | CL10A475KO8NNNC 4.7 uF 16 V | basic | 3,061,264 | $0.0139 |
| C31 and 11 more (100p) | C14858 | CL10C101JB8NNNC 100 pF | basic | 5,070,703 | $0.0049 |
| C36 and 4 more (1n) | C1588 | CL10B102KB8NNNC 1 nF | basic | 5,184,173 | $0.0055 |
| C41 and 3 more (10u/50V) | C13585 | CL31A106KBHNNNE 10 uF 50 V | basic | 3,002,776 | $0.0730 |
| C51 and 8 more (100n) | C14663 | CC0603KRX7R9BB104 100 nF | basic | 36,061,405 | $0.0044 |
| C53 and 2 more (22u/25V) | C45783 | CL21A226MAQNNNE 22 uF 25 V | basic | 4,037,176 | $0.0513 |
| C57 and 1 more (10u/10V) | C19702 | CL10A106KP8NNNC 10 uF 10 V | basic | 8,484,906 | $0.0150 |
| C62 and 10 more (1u/50V) | C15849 | CL10A105KB8NNNC 1 uF 50 V | basic | 12,184,162 | $0.0087 |
| C80 (10n) | C57112 | 0603B103K500NT 10 nF | basic | 4,399,703 | $0.0044 |
| C105 and 2 more (22u/25V) | C12891 | CL31A226KAHNNNE 22 uF 25 V | basic | 2,175,554 | $0.0800 |
| D1 and 2 more (GREEN) | C12624 | KT-0603G green | extended | 336,206 | $0.0118 |
| D2 (RED) | C2286 | KT-0603R red | basic | 9,228,499 | $0.0076 |
| D3 (YELLOW) | C2287 | KT-0603Y yellow | extended | 109,748 | $0.0106 |
| D11 (DSS34) | C2923958 | DSS34 | extended | 89,937 | $0.0486 |
| F1 (3A fast) | C14165 | 0466003.NRHF fuse 3 A | extended | 31,051 | $0.0914 |
| FB3 and 2 more (470R/4A) | C710518 | BLM31KN471SZ1L bead 4 A | extended | 2,503 | $0.3413 |
| FB5 and 5 more (600R@100MHz) | C1002 | GZ1608D601TF bead | basic | 744,458 | $0.0105 |
| J1 (GT-USB-7010ASV) | C2988369 | GT-USB-7010ASV | extended | 130,206 | $0.0829 |
| J3 and 1 more (HC-1.0-4PLT) | C2845372 | HC-1.0-4PLT socket, 4 pins, 1 mm | extended | 10,000 | $0.1158 |
| L1 (6.8uH/2.8A) | C167965 | FNR5040S6R8MT 6.8 uH | extended | 9,304 | $0.0617 |
| L2 (10uH/5.5A) | C132141 | MWSA0603S-100MT 10 uH | extended | 79,039 | $0.0785 |
| Q1 and 1 more (MMBT3904) | C20526 | MMBT3904 | basic | 3,228,908 | $0.0103 |
| R9 and 2 more (4.7K) | C23162 | 0603WAF4701T5E 4.7 k | basic | 22,846,521 | $0.0016 |
| R10 and 7 more (1.5K) | C22843 | 0603WAF1501T5E 1.5 k | basic | 2,485,894 | $0.0015 |
| R12 and 6 more (470R) | C23179 | 0603WAF4700T5E 470 ohm | basic | 4,754,385 | $0.0018 |
| R13 and 2 more (22R) | C23345 | 0603WAF220JT5E 22 ohm | basic | 7,474,032 | $0.0014 |
| R26 and 5 more (100K) | C25803 | 0603WAF1003T5E 100 k | basic | 17,132,226 | $0.0020 |
| R32 and 5 more (10K) | C25804 | 0603WAF1002T5E 10 k | basic | 45,399,935 | $0.0017 |
| R36 and 1 more (5.1K) | C23186 | 0603WAF5101T5E 5.1 k | basic | 12,533,328 | $0.0015 |
| R50 (13K) | C22797 | 0603WAF1302T5E 13 k | basic | 486,255 | $0.0016 |
| R51 (1.2K) | C22765 | 0603WAF1201T5E 1.2 k 1 % | basic | 1,458,278 | $0.0026 |
| R53 (1K) | C21190 | 0603WAF1001T5E 1 k | basic | 31,764,913 | $0.0015 |
| R80 (39K) | C23153 | 0603WAF3902T5E 39 k | basic | 871,240 | $0.0017 |
| R82 (330R) | C23138 | 0603WAF3300T5E 330 ohm | basic | 3,926,069 | $0.0014 |
| R87 (56K) | C23206 | 0603WAF5602T5E 56 k | basic | 648,079 | $0.0016 |
| SW2 (B3U-1000P (BOOT)) | C231329 | B3U-1000P | extended | 76,801 | $0.1612 |
| U1 (ESP32-S3-WROOM-1-N16R8) | C2913202 | ESP32-S3-WROOM-1-N16R8 (Standard assembly only) | extended | 16,686 | $5.4176 |
| U4 (AP63200WU-7) | C2071868 | AP63200WU-7 | extended | 8,487 | $1.1640 |
| U5 (ES8311) | C962342 | ES8311 | extended | 39,291 | $0.5519 |
| U6 (USBLC6-2SC6) | C2687116 | USBLC6-2SC6 (UMW) | extended | 169,644 | $0.0476 |
| U7 (CH224A) | C42459160 | CH224A | extended | 44,985 | $0.4396 |
| U9 (TPS259470ARPWR) | C3662799 | TPS259470ARPWR | extended | 6,936 | $1.4668 |
| U10 (LMR33630ADDA) | C841384 | LMR33630ADDAR | extended | 12,287 | $0.6089 |

## What can make it cheaper or dearer

- **Take revision 6 if the size does not matter.** It is $38 per order cheaper, stays cooler, and every part can be reached
  from the front with a probe or an iron. It is in this repository's history.
- **Fixtures and X-ray** are in the higher figures above. The quote of 14 December 2026 charged X-ray inspection and no fixtures.
- **Vouchers.** JLCPCB's pages advertise vouchers for new customers and monthly vouchers for assembly. Not counted.
- **Stock moves.** The table is one day's picture. JLCPCB's list after uploading the parts file shows the stock of
  that moment.

## Not in this order

These are soldered by hand, or bought elsewhere. Prices are rough estimates and were not looked up, except the terminal's.

| Item | Per device | Remark |
|---|---|---|
| Screw terminal, 8 contacts, 2.54 mm (Phoenix Contact MPT 0,5/ 8-2,54, order number 1725711) | €4 to €8 | Through-hole, soldered by hand. RS sold it at £4.34 each in a pack of five on 14 December 2026 |
| Jack plugs with solder lugs, 2.5 mm and 3.5 mm stereo | €1 to €2 the pair | Only for plugging the board straight into the radio; see the README |
| Two screws M2.5 × 12, countersunk | cents | For the case |
| Cables with JST SH plugs, 4 pins, 1 mm (sold as Qwiic or STEMMA QT cables) | €1 to €2 each | Only if you use the expansion sockets |
| Case | about 10 g of filament | See [`case`](../case) |
| Battery eliminator or dummy battery for the radio | €8 to €12 | One with a car plug takes 12 V; one that leads straight to the contacts takes the battery's voltage |
| USB-C charger with Power Delivery, 30 W or more (45 W for 12 V at the radio), and a cable | €15 to €25 | Its label need not list 12 V |

## How to order

1. On jlcpcb.com upload `GERBER-brionix-omniptt.zip`. Settings: **4 layers**, quantity 5, **thickness 1.2 mm** (the lands
   for the jack plugs follow the AIOC, which is made for that thickness, and so is the case), 1 oz copper outside, the rest
   as offered. If the page asks for the order of the layers: F_Cu, In1_Cu, In2_Cu, B_Cu. The surface finish offered in
   December 2026 was OSP: flat, which suits the codec and the eFuse, but bare copper, so solder the terminal and the plugs
   within a few months. ENIG (gold) was $16.80 more for revision 5 and keeps longer; JLCPCB's own advice is against HASL for
   parts with a very fine pitch.
2. Switch on PCB assembly: **both sides**, **Standard**, 2 or 5 pieces, "confirm parts placement" on ($0.45, not in the
   totals above). With "do not confirm automatically" ticked, nothing is assembled before you have approved JLCPCB's
   placement drawing. Standard assembly needs a board of at least 70 × 70 mm: JLCPCB adds edge rails, and "depanel boards &
   edge rail before delivery" has them removed for you ($3.31 in the quote for revision 5).
3. Upload `BOM-brionix-omniptt.csv` and `CPL-brionix-omniptt.csv`. In the parts list that appears, check that every
   line is matched and in stock.
4. In the placement preview, check the direction of every part with a marked pin 1 or polarity, and compare with the two
   assembly drawings, [front](img/board-assembly.png) and [back](img/board-assembly-back.png).
   - *Front:* the module U1, U4, U9, U10, the five lights, the USB-C socket and the two expansion sockets J3 and J4 (their
     four signal pads are on the side of the module). Their rotations come from the same table as in
     revision 5, where all of them but U10 lay the right way round on their pads in the preview of 14 December 2026.
     JLCPCB's own drawing of U10 was compared with KiCad's: same direction, same centre.
   - *Back:* **U5, U6, U7, D11, Q1 and Q2. Look at these six first**: no earlier revision had parts on the back, so the rule
     that works out their rotations has not been seen in a preview yet. In the drawing of the back a small triangle marks pin 1
     of the first five; the closed end of the bracket around D11, on the right in that drawing, is the side of the stripe on
     the part.
   - If a part lies the wrong way round, turn it in the preview, or change its angle in the CPL file (plain text) and upload
     that again.
5. Things JLCPCB's engineers may ask about, and the answer:
   - *The module and the USB-C socket stick out over the board edge.* Intended: the antenna end of the module hangs
     free by 6.3 mm and the socket by 1.4 mm. If they need rails on the board edges for their machines, accept them.
   - *U9 (TPS259470A, 2 × 2 mm, 10 pads).* Its footprint was drawn in this project from the dimensions in the datasheet,
     not taken from a library. Look closely at how the part sits on its pads in the preview.
   - *Three small parts stand 0.8 to 1.0 mm from U9*, where JLCPCB's page asks for 1.0 mm around parts of this kind (C80,
     R53 and R50). They belong as close as possible to it; if a placement engineer objects, that is the reason.
   - *J2 and J5 have no part.* Correct: the screw terminal and the jack plugs are soldered by hand.

## Sources

- Part names, classes, stock and prices: JLCPCB's parts library, each part's own page, read 22 December 2026.
- Quote, shipping prices and placement preview: JLCPCB's order pages for revision 5, 14 December 2026.
- Assembly fees: JLCPCB, "PCB assembly price" help page, copies of 13 and 22 December 2026. Both kinds of assembly: JLCPCB, "PCB assembly capabilities", 22 December 2026.
- eFuse types A and L: Texas Instruments, TPS25947 datasheet (SLVSFC9).
- Expansion socket: HCTL, drawing of the HC-1.0-xPLT series (LCSC, C2845372); JST, SH connector drawing as used in KiCad's footprint library.
- Bare boards: JLCPCB's prototype page (four layers from $7), 22 December 2026; two layers: the quote for revision 5.
- Distances between parts: JLCPCB, "Minimum spacing for SMD components", 22 December 2026.
- Euro rate: ECB reference rate for 7 December 2026 as listed by poundsterlinglive.com.
- Screw terminal: Phoenix Contact's product page for 1725711, and RS (stock number 220-4327) for the price.
