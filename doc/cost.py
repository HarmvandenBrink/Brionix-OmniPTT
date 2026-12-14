#!/usr/bin/env python3
"""Brionix OmniPTT rev 4: what an order of assembled boards at JLCPCB costs.

    python3 doc/cost.py            reads hardware/production/BOM-brionix-omniptt.csv and prints the tables of doc/ordering-cost.md

Part prices, classes and stock: read on JLCPCB's own parts pages (jlcpcb.com/partdetail/<number>) on 14 December 2026, price for one piece.
Fees: JLCPCB's price list for assembly (jlcpcb.com/help/article/pcb-assembly-price, copy of 13 December 2026).
Everything in US dollars, as JLCPCB quotes it."""
import csv, os

HERE = os.path.dirname(os.path.abspath(__file__))
BOM = os.path.join(HERE, "..", "hardware", "production", "BOM-brionix-omniptt.csv")
B, E = "basic", "extended"
# JLCPCB number: (price per piece, class, pieces in stock, name on JLCPCB's page)
PARTS = {
    "C19666": (0.0135, B, 3629050, "CL10A475KO8NNNC 4.7 uF 16 V"), "C14858": (0.0060, B, 5667333, "CL10C101JB8NNNC 100 pF"),
    "C1588": (0.0053, B, 5540732, "CL10B102KB8NNNC 1 nF"), "C13585": (0.0636, B, 3788214, "CL31A106KBHNNNE 10 uF 50 V"),
    "C14663": (0.0051, B, 35864469, "CC0603KRX7R9BB104 100 nF"), "C45783": (0.0731, B, 4072013, "CL21A226MAQNNNE 22 uF 25 V"),
    "C19702": (0.0099, B, 9834752, "CL10A106KP8NNNC 10 uF 10 V"), "C15849": (0.0087, B, 14775771, "CL10A105KB8NNNC 1 uF 50 V"),
    "C57112": (0.0038, B, 4209406, "0603B103K500NT 10 nF"), "C12624": (0.0119, E, 432577, "KT-0603G green"),
    "C2286": (0.0077, B, 9987018, "KT-0603R red"), "C2287": (0.0106, E, 97660, "KT-0603Y yellow"),
    "C2923958": (0.0487, E, 102467, "DSS34"), "C14165": (0.0917, E, 12905, "0466003.NRHF fuse 3 A"),
    "C370102": (0.0598, E, 701, "PZ3216U601-2R5TF bead 2.5 A"), "C1002": (0.0106, B, 928747, "GZ1608D601TF bead"),
    "C2988369": (0.0832, E, 151688, "GT-USB-7010ASV"), "C167965": (0.0620, E, 2792, "FNR5040S6R8MT 6.8 uH"),
    "C20526": (0.0103, B, 3468097, "MMBT3904"), "C23162": (0.0016, B, 18098950, "0603WAF4701T5E 4.7 k"),
    "C22843": (0.0015, B, 2806507, "0603WAF1501T5E 1.5 k"), "C23345": (0.0014, B, 5798432, "0603WAF220JT5E 22 ohm"),
    "C23179": (0.0020, B, 4303205, "0603WAF4700T5E 470 ohm"), "C25803": (0.0020, B, 18007094, "0603WAF1003T5E 100 k"),
    "C25804": (0.0017, B, 44443416, "0603WAF1002T5E 10 k"), "C23186": (0.0015, B, 13857602, "0603WAF5101T5E 5.1 k"),
    "C22797": (0.0016, B, 591559, "0603WAF1302T5E 13 k"), "C21190": (0.0015, B, 34208148, "0603WAF1001T5E 1 k"),
    "C22765": (0.0026, B, 1542135, "0603WAF1201T5E 1.2 k 1 %"), "C231329": (0.1618, E, 39600, "B3U-1000P"),
    "C2913202": (5.4392, E, 31651, "ESP32-S3-WROOM-1-N16R8 (Standard assembly only)"), "C2071868": (1.1683, E, 16069, "AP63200WU-7"), "C2845372": (0.1162, E, 10749, "HC-1.0-4PLT socket, 4 pins, 1 mm"),
    "C962342": (0.5539, E, 92002, "ES8311"), "C2687116": (0.0478, E, 131224, "USBLC6-2SC6 (UMW)"),
    "C42459160": (0.4412, E, 33289, "CH224A"), "C3662799": (1.4297, E, 1751, "TPS259470ARPWR"),
}
PREORDER = {}                        # parts that are not in stock and are bought ahead, with their least number of pieces: none on rev 4
MODULE = "C2913202"
JOINTS, MODULE_JOINTS = 302, 41      # per board: 298 surface-mount pins of the 96 placed parts and the 4 legs of the USB-C socket
BOARDS5 = 4.00                       # five bare two-layer boards of this size (a price overview of 4 November 2026); not from a quote
STANDARD = dict(setup=25.56, stencil=8.21, joint=0.0016, feeder=1.53, packing=0.50)   # feeder: per part type, basic or extended
ECONOMIC = dict(setup=8.18, stencil=1.53, joint=0.0016, feeder=3.07, packing=0.0)     # feeder: per extended part type only
FIXTURES = 2 * 8.21                  # two fixtures for 1 to 29 boards, if JLCPCB uses them
XRAY = 1.64                          # per board for 1 to 10 boards, if JLCPCB inspects the leadless parts by X-ray
EUR = 1 / 1.085                      # ECB reference rate of 7 December 2026: 1 euro = 1.0865 dollar
VAT = 0.21

rows = list(csv.DictReader(open(BOM)))
count = {r["LCSC"]: len(r["Designator"].split(",")) for r in rows}
assert set(count) == set(PARTS), set(count) ^ set(PARTS)

def parts_cost(n, skip=()):
    total = 0.0
    for c, k in count.items():
        if c in skip: continue
        total += max(n * k, PREORDER.get(c, 0)) * PARTS[c][0]
    return total

def standard(n, extras=False):
    fixed = STANDARD["setup"] + STANDARD["stencil"] + len(rows) * STANDARD["feeder"] + STANDARD["packing"]
    t = BOARDS5 + (1.0 if n > 5 else 0) + fixed + n * JOINTS * STANDARD["joint"] + parts_cost(n)
    return t + (FIXTURES + n * XRAY if extras else 0), fixed

def economic_without_module(n):
    ext = sum(1 for c in count if PARTS[c][1] == E and c != MODULE)
    fixed = ECONOMIC["setup"] + ECONOMIC["stencil"] + ext * ECONOMIC["feeder"]
    return BOARDS5 + (1.0 if n > 5 else 0) + fixed + n * (JOINTS - MODULE_JOINTS) * ECONOMIC["joint"] + parts_cost(n, skip=(MODULE,)), fixed, ext

def stock_table():
    print("| Parts | Number | On JLCPCB's page | Class | In stock | Each |\n|---|---|---|---|---|---|")
    for r in rows:
        c = r["LCSC"]; price, cls, stock, name = PARTS[c]
        refs = r["Designator"].split(","); who = refs[0] if len(refs) == 1 else "%s and %d more" % (refs[0], len(refs) - 1)
        print("| %s (%s) | %s | %s | %s | %s | $%.4f |" % (who, r["Comment"], c, name, cls, "{:,}".format(stock) if stock else "**0**", price))

if __name__ == "__main__":
    import sys
    if "--stock" in sys.argv: stock_table(); sys.exit()
    per_board = sum(k * PARTS[c][0] for c, k in count.items())
    print("parts per board: $%.2f; %d part types (%d basic, %d extended)" % (per_board, len(rows), sum(1 for c in count if PARTS[c][1] == B), sum(1 for c in count if PARTS[c][1] == E)))
    low = sorted(((PARTS[c][2], c) for c in count), key=lambda x: x[0])[:6]
    print("least stock: " + ", ".join("%s %s: %d" % (c, PARTS[c][3], s) for s, c in low))
    print("\n| | 2 of 5 boards assembled | 5 boards assembled | 10 boards assembled |\n|---|---|---|---|")
    lo = [standard(n)[0] for n in (2, 5, 10)]; hi = [standard(n, True)[0] for n in (2, 5, 10)]
    print("| Standard assembly | " + " | ".join("$%.0f to $%.0f" % (a, b) for a, b in zip(lo, hi)) + " |")
    print("| Per assembled board | " + " | ".join("$%.0f to $%.0f" % (a / n, b / n) for a, b, n in zip(lo, hi, (2, 5, 10))) + " |")
    print("| With 21 % VAT, in euro, before shipping | " + " | ".join("€%.0f to €%.0f" % (a * (1 + VAT) * EUR, b * (1 + VAT) * EUR) for a, b in zip(lo, hi)) + " |")
    print("fixed per order: $%.2f; fixtures $%.2f; X-ray $%.2f per board" % (standard(5)[1], FIXTURES, XRAY))
    t, fixed = standard(5)
    print("five boards: boards %.2f, set-up %.2f, stencil %.2f, loading %d x %.2f = %.2f, packing %.2f, soldering %.2f, parts %.2f, total %.2f"
          % (BOARDS5, STANDARD["setup"], STANDARD["stencil"], len(rows), STANDARD["feeder"], len(rows) * STANDARD["feeder"], STANDARD["packing"], 5 * JOINTS * STANDARD["joint"], parts_cost(5), t))
    e = [economic_without_module(n) for n in (2, 5, 10)]
    print("| Economic assembly without the module | " + " | ".join("$%.0f" % x[0] for x in e) + " |   (fixed $%.2f, %d extended part types; the module itself is not in this amount)" % (e[1][1], e[1][2]))
