#!/usr/bin/python3
"""Brionix OmniPTT: generate the schematic from design.py.   usage: build_sch.py <out.kicad_sch>
The schematic is drawn as function blocks; every pin carries a net label (or a ground symbol), so the netlist is explicit
and can be compared pad by pad with the board (cmp_net.py)."""
import sys, os, textwrap
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sx, design as D
from sx import q, U, find, uq
PROJECT = "brionix-omniptt"; ROOT = "5b1d3c1e-6d0a-4c57-9a61-0b6f4f1e2a01"
FONT = ["effects", ["font", ["size", "1.27", "1.27"]]]
def eff(just=None, hide=False, size=1.27):
    e = ["effects", ["font", ["size", str(size), str(size)]]]
    if just: e.append(["justify"] + just.split())
    if hide: e.append("hide")
    return e
def pin(kind, name, num, x, y, ang): return ["pin", kind, "line", ["at", str(x), str(y), str(ang)], ["length", "2.54"], ["name", q(name), eff()], ["number", q(num), eff()]]
ES8311 = ["symbol", q("omniptt:ES8311"), ["in_bom", "yes"], ["on_board", "yes"],
    ["property", q("Reference"), q("U"), ["at", "-12.7", "19.05", "0"], eff("left")], ["property", q("Value"), q("ES8311"), ["at", "2.54", "19.05", "0"], eff("left")],
    ["property", q("Footprint"), q("Package_DFN_QFN:QFN-20-1EP_3x3mm_P0.4mm_EP1.65x1.65mm"), ["at", "0", "-22.86", "0"], eff(hide=True)],
    ["property", q("Datasheet"), q("http://www.everest-semi.com/pdf/ES8311%20PB.pdf"), ["at", "0", "0", "0"], eff(hide=True)],
    ["symbol", q("ES8311_0_1"), ["rectangle", ["start", "-12.7", "17.78"], ["end", "12.7", "-17.78"], ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
    ["symbol", q("ES8311_1_1")] + [pin(*a) for a in (
        ("input", "CCLK", "1", -15.24, 12.7, 0), ("bidirectional", "CDATA", "19", -15.24, 10.16, 0), ("input", "CE", "20", -15.24, 7.62, 0), ("input", "MCLK", "2", -15.24, 2.54, 0),
        ("bidirectional", "SCLK", "6", -15.24, 0, 0), ("bidirectional", "LRCK", "8", -15.24, -2.54, 0), ("input", "DSDIN", "9", -15.24, -5.08, 0), ("output", "ASDOUT", "7", -15.24, -7.62, 0),
        ("input", "MIC1P", "18", 15.24, 12.7, 180), ("input", "MIC1N", "17", 15.24, 10.16, 180), ("output", "OUTP", "12", 15.24, 5.08, 180), ("output", "OUTN", "13", 15.24, 2.54, 180),
        ("passive", "VMID", "16", 15.24, -2.54, 180), ("passive", "ADCVREF", "15", 15.24, -5.08, 180), ("passive", "DACVREF", "14", 15.24, -7.62, 180),
        ("power_in", "PVDD", "3", -5.08, 20.32, 270), ("power_in", "DVDD", "4", 0, 20.32, 270), ("power_in", "AVDD", "11", 5.08, 20.32, 270),
        ("power_in", "DGND", "5", -5.08, -20.32, 90), ("power_in", "AGND", "10", 0, -20.32, 90), ("power_in", "PAD", "21", 5.08, -20.32, 90))]]
CH224A = ["symbol", q("omniptt:CH224A"), ["in_bom", "yes"], ["on_board", "yes"],
    ["property", q("Reference"), q("U"), ["at", "-10.16", "11.43", "0"], eff("left")], ["property", q("Value"), q("CH224A"), ["at", "2.54", "11.43", "0"], eff("left")],
    ["property", q("Footprint"), q("omniptt:SSOP-10-1EP_3.9x4.9mm_P1mm_EP2.1x3.3mm"), ["at", "0", "-15.24", "0"], eff(hide=True)],
    ["property", q("Datasheet"), q("https://atta.szlcsc.com/upload/public/pdf/source/20250227/6D68A1393FFD6E9F0B2393231A5DDBA5.pdf"), ["at", "0", "0", "0"], eff(hide=True)],
    ["symbol", q("CH224A_0_1"), ["rectangle", ["start", "-10.16", "10.16"], ["end", "10.16", "-10.16"], ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
    ["symbol", q("CH224A_1_1")] + [pin(*a) for a in (
        ("power_in", "VHV", "1", -12.7, 7.62, 0), ("input", "VBUS", "8", -12.7, 5.08, 0), ("bidirectional", "CC1", "7", -12.7, 0, 0), ("bidirectional", "CC2", "6", -12.7, -2.54, 0),
        ("bidirectional", "DP", "4", -12.7, -5.08, 0), ("bidirectional", "DM", "5", -12.7, -7.62, 0),
        ("input", "CFG1", "9", 12.7, 7.62, 180), ("bidirectional", "CFG2/SCL", "2", 12.7, 5.08, 180), ("bidirectional", "CFG3/SDA", "3", 12.7, 2.54, 180),
        ("open_collector", "PG", "10", 12.7, -2.54, 180), ("power_in", "GND", "11", 0, -12.7, 90))]]
TPS25947 = ["symbol", q("omniptt:TPS25947"), ["in_bom", "yes"], ["on_board", "yes"],
    ["property", q("Reference"), q("U"), ["at", "-10.16", "11.43", "0"], eff("left")], ["property", q("Value"), q("TPS25947"), ["at", "2.54", "11.43", "0"], eff("left")],
    ["property", q("Footprint"), q("omniptt:Texas_RPW0010A_VQFN-HR-10_2x2mm"), ["at", "0", "-15.24", "0"], eff(hide=True)],
    ["property", q("Datasheet"), q("https://www.ti.com/lit/gpn/tps25947"), ["at", "0", "0", "0"], eff(hide=True)],
    ["symbol", q("TPS25947_0_1"), ["rectangle", ["start", "-10.16", "10.16"], ["end", "10.16", "-10.16"], ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
    ["symbol", q("TPS25947_1_1")] + [pin(*a) for a in (
        ("power_in", "IN", "5", -12.7, 7.62, 0), ("input", "EN/UVLO", "1", -12.7, 2.54, 0), ("input", "OVLO", "2", -12.7, 0, 0), ("passive", "DVDT", "7", -12.7, -5.08, 0),
        ("passive", "ITIMER", "10", -12.7, -7.62, 0),
        ("power_out", "OUT", "6", 12.7, 7.62, 180), ("open_collector", "FLT", "4", 12.7, 2.54, 180), ("open_collector", "AUXOFF", "3", 12.7, 0, 180), ("passive", "ILM", "9", 12.7, -5.08, 180),
        ("power_in", "GND", "8", 0, -12.7, 90))]]
K1_PLUGS = ["symbol", q("omniptt:K1_Plugs"), ["in_bom", "yes"], ["on_board", "yes"],
    ["property", q("Reference"), q("J"), ["at", "-7.62", "11.43", "0"], eff("left")], ["property", q("Value"), q("K1 plugs"), ["at", "-7.62", "-11.43", "0"], eff("left")],
    ["property", q("Footprint"), q("omniptt:K1_Plug_Lands_AIOC"), ["at", "0", "-15.24", "0"], eff(hide=True)],
    ["property", q("Datasheet"), q("~"), ["at", "0", "0", "0"], eff(hide=True)],
    ["symbol", q("K1_Plugs_0_1"), ["rectangle", ["start", "-7.62", "10.16"], ["end", "27.94", "-10.16"], ["stroke", ["width", "0.254"], ["type", "default"]], ["fill", ["type", "background"]]]],
    ["symbol", q("K1_Plugs_1_1")] + [pin(*a) for a in (
        ("passive", "2.5mm tip (speaker)", "1", -10.16, 7.62, 0), ("passive", "2.5mm ring (data out)", "2", -10.16, 5.08, 0), ("passive", "2.5mm sleeve (ground)", "3", -10.16, 2.54, 0),
        ("passive", "3.5mm tip (second PTT)", "4", -10.16, -2.54, 0), ("passive", "3.5mm ring (microphone)", "5", -10.16, -5.08, 0), ("passive", "3.5mm sleeve (PTT, data in)", "6", -10.16, -7.62, 0))]]
SYMS = {"omniptt:ES8311": ES8311, "omniptt:CH224A": CH224A, "omniptt:TPS25947": TPS25947, "omniptt:K1_Plugs": K1_PLUGS}
def symdef(sid):
    if sid not in SYMS: lib, name = sid.split(":"); SYMS[sid] = sx.lib_symbol(lib, name)
    return SYMS[sid]
SYMBOL_OF = {"J1": "Connector:USB_C_Receptacle_USB2.0_16P"}
GROUPS = [
    ("USB-C: supply through a PD sink (15 V by itself, other voltages over I2C), fuse, supply voltage sense; flashing, console", ["J1", "U6", "F1", "U7", "R87", "C71", "R85", "R86", "C109"]),
    ("Radio supply 1: converter, 5 to 12.5 V; the filtered PWM signal VSET_PWM sets the voltage (12.65 V at 0 %, 5.0 V at 30 %, stopped at 100 %; 4.9 V while the pin floats)",
     ["FB13", "C100", "C101", "C102", "U10", "C103", "C104", "L2", "C105", "C106", "C107", "R80", "R81", "R83", "C108", "R82", "R34", "R35", "C63"]),
    ("Radio supply 2: eFuse (on/off, 3.3 A limit, over-voltage lock-out at 14.2 V, slow start, current monitor), filter, terminal",
     ["U9", "C41", "R50", "R51", "R26", "R53", "R47", "C73", "C80", "C81", "FB10", "C45", "D11", "J2"]),
    ("3.3 V supply: bead, buck converter", ["FB3", "C50", "C51", "U4", "C52", "L1", "R60", "R61", "C82", "C53", "C54"]),
    ("ESP32-S3 module, BOOT button, lights", ["U1", "C55", "C56", "R32", "C62", "SW2"] + [r for d in D.LEDS for r in (d[3], d[0])]),
    ("Audio codec", ["U5", "R38", "R39", "R36", "R37", "C59", "FB12", "C57", "C58", "C64", "C65", "C66", "C67", "C68", "C69"]),
    ("Audio level matching (levels: see doc/design-calculations.md)", ["R40", "R41", "C70", "R42", "R43", "C13"]),
    ("PTT (in programming mode also the data line to the radio), second PTT for radios with two PTT buttons, data from the radio",
     ["R11", "R27", "Q1", "R13", "R10", "R28", "Q2", "R12", "R9"]),
    ("Radio connection: C-L-C filter in every line; lands for two jack plugs (K1) on the board edge; the same lines are on the terminal J2",
     [r for k in D.K1 for r in k[3]] + ["J5"]),
    ("Expansion sockets (JST-SH, 4 pins): I2C in the pin order of Qwiic, and serial; 470 Ohm and 100 pF in every signal line",
     ["J3", "R70", "C90", "R71", "C91", "J4", "R73", "C93", "R72", "C92"]),
    ("Mounting holes and test pads", ["H1", "H2", "TP1", "TP2", "TP3", "TP4"]),
]
parts = {p["ref"]: p for p in D.P}
assert sorted(r for _, g in GROUPS for r in g) == sorted(parts), set(parts) ^ set(r for _, g in GROUPS for r in g)
items = []; pwr = [0]
def grid(v): return round(round(v / 2.54) * 2.54, 2)
def place(ref, x, y):
    """place all units of a part with their labels; returns width used"""
    p = parts[ref]; sid = SYMBOL_OF.get(ref, p["sym"]); sd = symdef(sid); pins = sx.pins(sd)
    units = sorted(set(u for *_, u in pins if u)) or [1]
    w = 0
    for u in units:
        ps = [pp for pp in pins if pp[5] in (0, u)]
        xs = [pp[2] for pp in ps] or [-2.54, 2.54]; ys = [pp[3] for pp in ps] or [-2.54, 2.54]
        two = len(ps) == 2 and ps[0][4] in (90, 270)
        ml = 20.32 if any(pp[4] == 0 for pp in ps) else 5.08; mr = 20.32 if any(pp[4] == 180 for pp in ps) else (max(10.16, 2.54 + 1.3 * len(p["value"])) if two else 45.72 if ref == "J5" else 5.08)
        ox = grid(x + w + ml - min(xs)); oy = grid(y + (20.32 if any(pp[4] == 270 for pp in ps) else 7.62) + max(ys))
        s = ["symbol", ["lib_id", q(sid)], ["at", str(ox), str(oy), "0"], ["unit", str(u)], ["in_bom", "no" if ref[0] == "H" else "yes"], ["on_board", "yes"], ["dnp", "no"], ["uuid", U()]]
        if two: rp, vp, j = (ox + 2.54, oy - 1.27), (ox + 2.54, oy + 1.27), "left"
        else: rp, vp, j = (ox + min(xs) + (2.54 if ml > 6 else 0), oy - max(ys) - (5.08 if not any(pp[4] == 270 for pp in ps) else 22.86)), (ox + min(xs) + (2.54 if ml > 6 else 0), oy - min(ys) + (5.08 if not any(pp[4] == 90 for pp in ps) else 22.86)), "left"
        s += [["property", q("Reference"), q(ref), ["at", "%.2f" % rp[0], "%.2f" % rp[1], "0"], eff(j)], ["property", q("Value"), q(p["value"]), ["at", "%.2f" % vp[0], "%.2f" % vp[1], "0"], eff(j)],
              ["property", q("Footprint"), q("%s:%s" % p["fp"]), ["at", str(ox), str(oy), "0"], eff(hide=True)], ["property", q("Datasheet"), q("~"), ["at", str(ox), str(oy), "0"], eff(hide=True)],
              ["property", q("LCSC"), q(p["lcsc"]), ["at", str(ox), str(oy), "0"], eff(hide=True)]]
        done = set()
        for num, name, px, py, ang, uu in ps:
            s.append(["pin", q(num), ["uuid", U()]])
            ex, ey = round(ox + px, 2), round(oy - py, 2); net = p["nets"].get(num)
            if (ex, ey, net) in done: continue
            done.add((ex, ey, net))
            if net is None: items.append(["no_connect", ["at", str(ex), str(ey)], ["uuid", U()]])
            elif net == "GND":
                pwr[0] += 1; r = "#PWR%03d" % pwr[0]
                rot = {0: 270, 180: 90, 90: 0, 270: 180}[ang]
                items.append(["symbol", ["lib_id", q("power:GND")], ["at", str(ex), str(ey), str(rot)], ["unit", "1"], ["in_bom", "yes"], ["on_board", "yes"], ["dnp", "no"], ["uuid", U()],
                              ["property", q("Reference"), q(r), ["at", str(ex), str(ey), "0"], eff(hide=True)], ["property", q("Value"), q("GND"), ["at", str(ex), str(ey), "0"], eff(hide=True)],
                              ["property", q("Footprint"), q(""), ["at", str(ex), str(ey), "0"], eff(hide=True)], ["property", q("Datasheet"), q(""), ["at", str(ex), str(ey), "0"], eff(hide=True)],
                              ["pin", q("1"), ["uuid", U()]], ["instances", ["project", q(PROJECT), ["path", q("/" + ROOT), ["reference", q(r)], ["unit", "1"]]]]])
            else:
                la, lj = {0: (180, "right bottom"), 180: (0, "left bottom"), 90: (270, "right bottom"), 270: (90, "left bottom")}[ang]
                items.append(["label", q(net), ["at", str(ex), str(ey), str(la)], ["fields_autoplaced"], eff(lj), ["uuid", U()]])
        s.append(["instances", ["project", q(PROJECT), ["path", q("/" + ROOT), ["reference", q(ref)], ["unit", str(u)]]]])
        items.append(s)
        w += ml + (max(xs) - min(xs)) + mr
        place.h = max(getattr(place, "h", 0), (20.32 if any(pp[4] == 270 for pp in ps) else 7.62) + (max(ys) - min(ys)) + (22.86 if any(pp[4] == 90 for pp in ps) else 10.16))
    return w
symdef("power:GND")
X0, Y0, WMAX, GWRAP = 15.24, 20.32, 815.0, 330.0
def layout_group(refs, gx, gy):
    cx, cy, gw, gh, lineh = gx + 2.54, gy + 12.7, 0, 0, 0
    for ref in refs:
        place.h = 0; n0, p0 = len(items), pwr[0]; w = place(ref, cx, cy)
        if cx + w > gx + GWRAP and cx > gx + 2.54:                     # wrap inside the group
            del items[n0:]; pwr[0] = p0; cx = gx + 2.54; cy += lineh + 2.54; lineh = 0; place.h = 0; w = place(ref, cx, cy)
        cx += w + 2.54; lineh = max(lineh, place.h); gw = max(gw, cx - gx); gh = max(gh, cy + lineh - gy)
    return grid(gw + 2.54), grid(gh + 5.08)
sizes = []
for title, refs in GROUPS:
    n0, p0 = len(items), pwr[0]; sizes.append(layout_group(refs, 0, 0)); del items[n0:]; pwr[0] = p0
x, y, rowh, notes_x = X0, Y0, 0, 0
for (title, refs), (gw, gh) in zip(GROUPS, sizes):
    if x + gw > WMAX and x > X0: x, y, rowh = X0, y + rowh + 5.08, 0
    layout_group(refs, x, y)
    items.append(["rectangle", ["start", str(x), str(y)], ["end", str(x + gw), str(y + gh)], ["stroke", ["width", "0.254"], ["type", "dash"]], ["fill", ["type", "none"]], ["uuid", U()]])
    items.append(["text", q(title), ["at", str(x + 2.54), str(y + 4.5), "0"], ["effects", ["font", ["size", "2", "2"], "bold"], ["justify", "left", "bottom"]], ["uuid", U()]])
    rowh = max(rowh, gh); x += gw + 5.08
    if y == Y0: notes_x = x                                            # the notes go into the free space at the right of the first row
print("sheet content: %.0f x %.0f mm" % (max(X0 + sum(w + 5.08 for w, h in sizes[:1]), 0), y + rowh))
notes = ("Brionix OmniPTT rev 8 - stand-alone Wi-Fi remote for a handheld radio with K1 (Kenwood 2-pin) accessory connector.",
         "ESP32 pins: IO11 I2S data out, IO12 I2S word clock, IO13 I2S data in, IO14 I2S bit clock, IO21 I2S master clock, IO47 I2C SCL, IO48 I2C SDA, IO10 radio serial RX, "
         "IO16 PTT (programming mode: serial TX to the radio, inverted, through the PTT transistor), IO9 second PTT (tip of the 3.5 mm plug, terminal contact PT2), "
         "IO18 radio voltage setting (PWM, 78 kHz), IO8 radio voltage ahead of the eFuse (ADC1 channel 7, 1/11), IO3 radio current (ADC1 channel 2, 0.18 V per A), "
         "IO2 USB-C voltage (ADC1 channel 1, 1/11), IO46 eFuse fault (low = fault, internal pull-up), IO17 radio power (high = on), "
         "IO38 WIFI light, IO39 RAD light, IO40 RX light, IO41 TX light, IO0 BOOT button, IO19/IO20 USB.",
         "Expansion: IO7 SDA and IO5 SCL on J3, IO4 TXD (output) and IO6 RXD (input) on J4; IO4 and IO6 can also be plain inputs, outputs or analogue inputs (ADC1 channels 3 and 5).",
         "The PD sink U7 (CH224A, address 0x22 or 0x23) is on the bus of J3 as well: the firmware reads what the charger offers and asks for the voltage it needs, 20 V at most.",
         "Revisions 7 and 8 have the circuit of revision 6: same parts, same values, same pins. The board is smaller, with four layers and parts on both sides; revision 8 adds four test pads.",
         "Supply: USB-C PD, 9 to 20 V. From 5 V everything but the radio supply works. The PWR light hangs on the 3.3 V rail.",
         "Radio interface (PTT stages, second PTT on the tip of the 3.5 mm plug, serial lines on the PTT contact, K1 pin assignment, lands for the jack plugs) after the AIOC by Simon Kueppers, "
         "https://github.com/skuep/AIOC, MIT License, Copyright (c) 2022 Simon Kueppers; see NOTICE.md.",
         "Generated from scripts/design.py; the same file generates the board. Copyright (c) 2026 Brionix, MIT License.")
notes = "\\n".join(l for n in notes for l in textwrap.wrap(n, int((825 - notes_x) / 1.5), break_on_hyphens=False))
items.append(["text", q(notes), ["at", "%.2f" % notes_x, "%.2f" % (Y0 + 2.54), "0"], ["effects", ["font", ["size", "1.8", "1.8"]], ["justify", "left", "top"]], ["uuid", U()]])
doc = ["kicad_sch", ["version", "20230121"], ["generator", "omniptt_build_sch"], ["uuid", ROOT], ["paper", q("A1")],
       ["title_block", ["title", q("Brionix OmniPTT")], ["date", q("2026-12-25")], ["rev", q("8")], ["company", q("Brionix")],
        ["comment", "1", q("Wi-Fi remote for a K1 handheld radio: ESP32-S3, ES8311, USB-C PD supply")],
        ["comment", "2", q("Converter (5 to 12.5 V) and eFuse for the radio's supply")], ["comment", "3", q("MIT License")]],
       ["lib_symbols"] + list(SYMS.values())] + items + [["sheet_instances", ["path", q("/"), ["page", q("1")]]]]
open(sys.argv[1], "w").write(sx.ser(doc) + "\n")
if len(sys.argv) > 2:                                              # project symbol library with the symbols that are not in KiCad's own libraries
    lib = ["kicad_symbol_lib", ["version", "20220914"], ["generator", "omniptt_build_sch"], ["symbol", q("ES8311")] + ES8311[2:], ["symbol", q("CH224A")] + CH224A[2:], ["symbol", q("TPS25947")] + TPS25947[2:], ["symbol", q("K1_Plugs")] + K1_PLUGS[2:]]
    open(sys.argv[2], "w").write(sx.ser(lib) + "\n")
print("symbols:", sum(1 for i in items if i[0] == "symbol" and "power:GND" not in i[1][1]), "labels:", sum(1 for i in items if i[0] == "label"), "ground symbols:", pwr[0], "no-connects:", sum(1 for i in items if i[0] == "no_connect"))
