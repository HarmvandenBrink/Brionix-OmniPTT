# What it costs to order the boards

Revision 6, ordered from JLCPCB with the parts placed and soldered (PCBA). Calculated on 22 December 2026 by
[`cost.py`](cost.py) from the assembly parts list in `hardware/production`, with the prices and the stock that JLCPCB's
own parts pages showed that day. Amounts are in US dollars as JLCPCB quotes them, and in euro at the ECB rate of
7 December 2026 (1 euro = 1.0865 dollar).

The calculation is the price list applied to the design. Revision 6 has not been uploaded for a quote. For revision 5 the
same calculation gave $151 to $175 and **JLCPCB's quote of 14 December 2026 was $169.23 for five assembled boards**; it is
set beside that calculation below. A quote can differ through stock, the board options and vouchers.

## The answer

| | 2 of 5 boards assembled | 5 boards assembled | 10 boards assembled |
|---|---|---|---|
| Order total, before shipping and VAT | $131 to $150 | **$170 to $195** | $237 to $270 |
| Per assembled board | $65 to $75 | $34 to $39 | $24 to $27 |
| With 21 % VAT, in euro, before shipping | €146 to €168 | €190 to €217 | €265 to €301 |

The converter for the radio's voltage is what makes it dearer than revision 5: $19 for five boards, about $4 each ($2.00
of parts, six more part types to load, and the soldering).

The lower figure is without, the higher with two charges that JLCPCB may add: fixtures ($16.42) and X-ray inspection of
the parts with pads underneath ($1.64 per board).

The order has to be **"Standard" assembly**. JLCPCB places the ESP32-S3-WROOM-1 module in Standard assembly only (every
version of the module, checked on eight of them), and one such part decides for the whole order. The cheaper "Economic"
assembly, which an earlier version of this document assumed, is not available for this board.

JLCPCB makes boards in fives and assembles either two of them or all five. Five is the sensible order: more than half
the bill is fees per order, so the three extra boards cost about $13 each.

Shipping was not looked up; the cart shows it per carrier. How VAT is charged was not looked up either: for parcels
into the EU up to €150 it is normally added at checkout, and above that the parcel goes through customs, where VAT, the
carrier's handling fee and possibly import duty are added.

## Where the money goes (five assembled boards)

| Item | How it is calculated | Amount |
|---|---|---|
| Five bare boards, 2 layers, 59 × 47 mm, 1.2 mm | Price overview of November 2026 for five small two-layer boards; not from a quote | $4.00 |
| Assembly set-up | Per order, Standard assembly, one side | $25.56 |
| Stencil | Per order | $8.21 |
| Loading the parts | $1.53 for each of the 43 part types, basic or extended | $65.79 |
| Packing | Per order | $0.50 |
| Soldering | $0.0016 per joint, 364 joints per board | $2.91 |
| Parts | $12.64 per board | $63.19 |
| **Total** | | **$170.16** |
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

- **All 43 part types are in stock.** Six are new on revision 6 (converter U10, coil L2, capacitors of 22 µF in 1206,
  three resistor values), and the large beads are another type.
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

- **Solder the module yourself.** Without the module the board can go through Economic assembly: $102 for five boards
  instead of $170, plus five modules bought elsewhere (about $5.50 each at JLCPCB's own price). That saves roughly $40,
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
| Case | about 16 g of filament | See [`case`](../case) |
| Battery eliminator or dummy battery for the radio | €8 to €12 | One with a car plug takes 12 V; one that leads straight to the contacts takes the battery's voltage |
| USB-C charger with Power Delivery, 30 W or more (45 W for 12 V at the radio), and a cable | €15 to €25 | Its label need not list 12 V |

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
   U6, U7, U9, U10, the five lights, D11, Q1, Q2, the USB-C socket and the two expansion sockets J3 and J4 (their four signal
   pads are on the side of the board edge). The placement file carries the rotations and placement points
   that JLCPCB's drawings of these parts need (`hardware/scripts/make_production.py`); with it, all of these lay the
   right way round on their pads in the preview of 14 December 2026. U10 is new since then: JLCPCB's own drawing of it was
   compared with KiCad's (same direction, same centre), but it has not been seen in a preview.
5. Things JLCPCB's engineers may ask about, and the answer:
   - *The module and the USB-C socket stick out over the board edge.* Intended: the antenna end of the module hangs
     free by 6.3 mm and the socket by 1.3 mm. If they need rails on the board edges for their machines, accept them.
   - *U9 (TPS259470A, 2 × 2 mm, 10 pads).* Its footprint was drawn in this project from the dimensions in the datasheet,
     not taken from a library. Look closely at how the part sits on its pads in the preview.
   - *J2 and J5 have no part.* Correct: the screw terminal and the jack plugs are soldered by hand.

## Sources

- Part names, classes, stock and prices: JLCPCB's parts library, each part's own page, read 22 December 2026.
- Quote, shipping prices and placement preview: JLCPCB's order pages for revision 5, 14 December 2026.
- Assembly fees: JLCPCB, "PCB assembly price" help page, copy of 13 December 2026.
- eFuse types A and L: Texas Instruments, TPS25947 datasheet (SLVSFC9).
- Expansion socket: HCTL, drawing of the HC-1.0-xPLT series (LCSC, C2845372); JST, SH connector drawing as used in KiCad's footprint library.
- Bare boards: a price overview by protoship.dev of 4 November 2026.
- Euro rate: ECB reference rate for 7 December 2026 as listed by poundsterlinglive.com.
- Screw terminal: Phoenix Contact's product page for 1725711, and RS (stock number 220-4327) for the price.
