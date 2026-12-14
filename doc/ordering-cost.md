# What it costs to order the boards

Revision 5, ordered from JLCPCB with the parts placed and soldered (PCBA). Calculated on 14 December 2026 by
[`cost.py`](cost.py) from the assembly parts list in `hardware/production`, with the prices and the stock that JLCPCB's
own parts pages showed that day. Amounts are in US dollars as JLCPCB quotes them, and in euro at the ECB rate of
7 December 2026 (1 euro = 1.0865 dollar).

The calculation is the price list applied to the design. **JLCPCB's own quote of 14 December 2026 was $169.23 for five
assembled boards**, inside the range calculated here; it is set beside the calculation below. A quote can differ through
stock, the board options and vouchers.

## The answer

| | 2 of 5 boards assembled | 5 boards assembled | 10 boards assembled |
|---|---|---|---|
| Order total, before shipping and VAT | $117 to $137 | **$151 to $175** | $208 to $240 |
| Per assembled board | $59 to $68 | $30 to $35 | $21 to $24 |
| With 21 % VAT, in euro, before shipping | €131 to €153 | €168 to €196 | €231 to €268 |

The lower figure is without, the higher with two charges that JLCPCB may add: fixtures ($16.42) and X-ray inspection of
the parts with pads underneath ($1.64 per board).

The order has to be **"Standard" assembly**. JLCPCB places the ESP32-S3-WROOM-1 module in Standard assembly only (every
version of the module, checked on eight of them), and one such part decides for the whole order. The cheaper "Economic"
assembly, which an earlier version of this document assumed, is not available for this board.

JLCPCB makes boards in fives and assembles either two of them or all five. Five is the sensible order: more than half
the bill is fees per order, so the three extra boards cost about $11 each.

Shipping was not looked up; the cart shows it per carrier. How VAT is charged was not looked up either: for parcels
into the EU up to €150 it is normally added at checkout, and above that the parcel goes through customs, where VAT, the
carrier's handling fee and possibly import duty are added.

## Where the money goes (five assembled boards)

| Item | How it is calculated | Amount |
|---|---|---|
| Five bare boards, 2 layers, 59 × 39 mm, 1.2 mm | Price overview of November 2026 for five small two-layer boards; not from a quote | $4.00 |
| Assembly set-up | Per order, Standard assembly, one side | $25.56 |
| Stencil | Per order | $8.21 |
| Loading the parts | $1.53 for each of the 37 part types, basic or extended | $56.61 |
| Packing | Per order | $0.50 |
| Soldering | $0.0016 per joint, 317 joints per board | $2.54 |
| Parts | $10.66 per board | $53.31 |
| **Total** | | **$150.73** |
| Fixtures, if used | Two at $8.21 for up to 29 boards | $16.42 |
| X-ray inspection, if done | $1.64 per board up to 10 boards | $8.20 |

Of the $10.66 of parts per board, $5.44 is the ESP32 module, $1.43 the eFuse, $1.17 the 3.3 V converter, $0.55 the
codec, $0.44 the USB-C controller and $0.23 the two expansion sockets.

### The quote of 14 December 2026

The files of revision 5 were uploaded to JLCPCB that day: five boards, all five assembled, 1.2 mm, OSP finish.

| Item | Quote | Calculated above |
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
- Standard assembly needs a board of at least 70 mm each way. JLCPCB adds edge rails for that (the board becomes
  70.7 × 71 mm) and, as an option, removes them again before delivery.
- Shipping to the Netherlands was offered at $25.66 to $29.34, with import costs paid on delivery. With duties and taxes
  prepaid the whole order came to $240.30 (FedEx) or $249.02 (DHL).

## Stock at JLCPCB on 14 December 2026

Every part number was opened in JLCPCB's parts library (the stock for assembly, not LCSC's shop) and its name, value,
class and stock were read from the page.

- **All 37 part types are in stock.** Revision 3 had one that was not, the 3.3 V converter; revision 4 uses its
  adjustable version, which is on the shelf (see the table of replaced parts below).
- The 34 part numbers carried over from revision 3 were read earlier that day; the three new ones (converter, inductor,
  socket) and the five resistor and capacitor values of which revision 4 uses more were read again in the afternoon.
- Revision 5 added seven parts for the second PTT, all of types the board already carried: the transistor, three
  resistor values, the 100 pF capacitor and the small bead. They are basic parts, each with more than 900,000 pieces
  in stock that day; they were not read again.
- **R53 is right**: C22765 is the UNI-ROYAL 0603WAF1201T5E, 1.2 kΩ, ±1 %, 0603, a basic part, 1,542,135 in stock.
- Thin stock: the 2.5 A beads FB3 and FB10 (701 pieces), the eFuse (1,751) and the inductor L1 (2,792).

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
| C13 (4.7u/16V) | C19666 | CL10A475KO8NNNC 4.7 uF 16 V | basic | 3,629,050 | $0.0135 |
| C31 and 11 more (100p) | C14858 | CL10C101JB8NNNC 100 pF | basic | 5,667,333 | $0.0060 |
| C36 and 4 more (1n) | C1588 | CL10B102KB8NNNC 1 nF | basic | 5,540,732 | $0.0053 |
| C41 and 1 more (10u/50V) | C13585 | CL31A106KBHNNNE 10 uF 50 V | basic | 3,788,214 | $0.0636 |
| C51 and 6 more (100n) | C14663 | CC0603KRX7R9BB104 100 nF | basic | 35,864,469 | $0.0051 |
| C53 and 2 more (22u/25V) | C45783 | CL21A226MAQNNNE 22 uF 25 V | basic | 4,072,013 | $0.0731 |
| C57 (10u/10V) | C19702 | CL10A106KP8NNNC 10 uF 10 V | basic | 9,834,752 | $0.0099 |
| C62 and 8 more (1u/50V) | C15849 | CL10A105KB8NNNC 1 uF 50 V | basic | 14,775,771 | $0.0087 |
| C80 (10n) | C57112 | 0603B103K500NT 10 nF | basic | 4,209,406 | $0.0038 |
| D1 and 2 more (GREEN) | C12624 | KT-0603G green | extended | 432,577 | $0.0119 |
| D2 (RED) | C2286 | KT-0603R red | basic | 9,987,018 | $0.0077 |
| D3 (YELLOW) | C2287 | KT-0603Y yellow | extended | 97,660 | $0.0106 |
| D11 (DSS34) | C2923958 | DSS34 | extended | 102,467 | $0.0487 |
| F1 (3A fast) | C14165 | 0466003.NRHF fuse 3 A | extended | 12,905 | $0.0917 |
| FB3 and 1 more (600R@100MHz/2.5A) | C370102 | PZ3216U601-2R5TF bead 2.5 A | extended | 701 | $0.0598 |
| FB5 and 5 more (600R@100MHz) | C1002 | GZ1608D601TF bead | basic | 928,747 | $0.0106 |
| J1 (GT-USB-7010ASV) | C2988369 | GT-USB-7010ASV | extended | 151,688 | $0.0832 |
| J3 and 1 more (HC-1.0-4PLT) | C2845372 | HC-1.0-4PLT socket, 4 pins, 1 mm | extended | 10,749 | $0.1162 |
| L1 (6.8uH/2.8A) | C167965 | FNR5040S6R8MT 6.8 uH | extended | 2,792 | $0.0620 |
| Q1 and 1 more (MMBT3904) | C20526 | MMBT3904 | basic | 3,468,097 | $0.0103 |
| R9 and 1 more (4.7K) | C23162 | 0603WAF4701T5E 4.7 k | basic | 18,098,950 | $0.0016 |
| R10 and 7 more (1.5K) | C22843 | 0603WAF1501T5E 1.5 k | basic | 2,806,507 | $0.0015 |
| R12 and 6 more (470R) | C23179 | 0603WAF4700T5E 470 ohm | basic | 4,303,205 | $0.0020 |
| R13 and 2 more (22R) | C23345 | 0603WAF220JT5E 22 ohm | basic | 5,798,432 | $0.0014 |
| R26 and 4 more (100K) | C25803 | 0603WAF1003T5E 100 k | basic | 18,007,094 | $0.0020 |
| R32 and 3 more (10K) | C25804 | 0603WAF1002T5E 10 k | basic | 44,443,416 | $0.0017 |
| R36 and 1 more (5.1K) | C23186 | 0603WAF5101T5E 5.1 k | basic | 13,857,602 | $0.0015 |
| R50 (13K) | C22797 | 0603WAF1302T5E 13 k | basic | 591,559 | $0.0016 |
| R51 (1K) | C21190 | 0603WAF1001T5E 1 k | basic | 34,208,148 | $0.0015 |
| R53 (1.2K) | C22765 | 0603WAF1201T5E 1.2 k 1 % | basic | 1,542,135 | $0.0026 |
| SW2 (B3U-1000P (BOOT)) | C231329 | B3U-1000P | extended | 39,600 | $0.1618 |
| U1 (ESP32-S3-WROOM-1-N16R8) | C2913202 | ESP32-S3-WROOM-1-N16R8 (Standard assembly only) | extended | 31,651 | $5.4392 |
| U4 (AP63200WU-7) | C2071868 | AP63200WU-7 | extended | 16,069 | $1.1683 |
| U5 (ES8311) | C962342 | ES8311 | extended | 92,002 | $0.5539 |
| U6 (USBLC6-2SC6) | C2687116 | USBLC6-2SC6 (UMW) | extended | 131,224 | $0.0478 |
| U7 (CH224A) | C42459160 | CH224A | extended | 33,289 | $0.4412 |
| U9 (TPS259470ARPWR) | C3662799 | TPS259470ARPWR | extended | 1,751 | $1.4297 |

## What can make it cheaper or dearer

- **Solder the module yourself.** Without the module the board can go through Economic assembly: $85 for five boards
  instead of $151, plus five modules bought elsewhere (about $5.50 each at JLCPCB's own price). That saves roughly $40,
  and costs soldering 41 pads per board by hand, among them a ground pad under the module that an iron does not reach
  from above.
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
| Case | about 14 g of filament | See [`case`](../case) |
| Battery eliminator for the UV-5R | €8 to €12 | The 12 V dummy battery |
| USB-C charger with a 12 V output, 30 W or more, and a cable | €15 to €25 | 12 V must be on the charger's label |

## How to order

1. On jlcpcb.com upload `GERBER-brionix-omniptt.zip`. Settings: 2 layers, quantity 5, **thickness 1.2 mm** (the lands
   for the jack plugs follow the AIOC, which is made for that thickness, and so is the case), the rest as offered. The
   surface finish offered in December 2026 was OSP: flat, which suits the codec and the eFuse, but bare copper, so
   solder the terminal and the plugs within a few months. ENIG (gold) was $16.80 more and keeps longer; JLCPCB's own
   advice is against HASL for parts with a very fine pitch.
2. Switch on PCB assembly: top side, **Standard**, 2 or 5 pieces, "confirm parts placement" on ($0.45, not in the
   totals above). With "do not confirm automatically" ticked, nothing is assembled before you have approved JLCPCB's
   placement drawing. JLCPCB adds edge rails; "depanel boards & edge rail before delivery" has them removed for you.
3. Upload `BOM-brionix-omniptt.csv` and `CPL-brionix-omniptt.csv`. In the parts list that appears, check that every
   line is matched and in stock.
4. In the placement preview, check the direction of every part with a marked pin 1 or polarity: the module U1, U4, U5,
   U6, U7, U9, the five lights, D11, Q1, Q2, the USB-C socket and the two expansion sockets J3 and J4 (their four signal
   pads are on the side of the board edge). The placement file carries the rotations and placement points
   that JLCPCB's drawings of these parts need (`hardware/scripts/make_production.py`); with it, all of these lay the
   right way round on their pads in the preview of 14 December 2026.
5. Things JLCPCB's engineers may ask about, and the answer:
   - *The module and the USB-C socket stick out over the board edge.* Intended: the antenna end of the module hangs
     free by 6.3 mm and the socket by 1.3 mm. If they need rails on the board edges for their machines, accept them.
   - *U9 (TPS259470A, 2 × 2 mm, 10 pads).* Its footprint was drawn in this project from the dimensions in the datasheet,
     not taken from a library. Look closely at how the part sits on its pads in the preview.
   - *J2 and J5 have no part.* Correct: the screw terminal and the jack plugs are soldered by hand.

## Sources

- Part names, classes, stock and prices: JLCPCB's parts library, each part's own page, read 14 December 2026.
- Quote, shipping prices and placement preview: JLCPCB's order pages for this board, 14 December 2026.
- Assembly fees: JLCPCB, "PCB assembly price" help page, copy of 13 December 2026.
- eFuse types A and L: Texas Instruments, TPS25947 datasheet (SLVSFC9).
- Expansion socket: HCTL, drawing of the HC-1.0-xPLT series (LCSC, C2845372); JST, SH connector drawing as used in KiCad's footprint library.
- Bare boards: a price overview by protoship.dev of 4 November 2026.
- Euro rate: ECB reference rate for 7 December 2026 as listed by poundsterlinglive.com.
- Screw terminal: Phoenix Contact's product page for 1725711, and RS (stock number 220-4327) for the price.
