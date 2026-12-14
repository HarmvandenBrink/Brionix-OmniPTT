#!/usr/bin/python3
"""Brionix OmniPTT rev 5: route the board.   usage: route.py <unrouted.kicad_pcb> <routed.kicad_pcb>
The board is small and most of it is laid by hand below (coordinates in board mm, origin at the top left of the bounding box):
USB-C breakout, module supply, buck converter, the 12 V path through the eFuse, the lanes that carry signals across the board on
the bottom layer, and the radio lines to the plug lands and the screw terminal.  The grid router does the short local connections.
The result is checked afterwards with KiCad's own design-rule check (finish.py)."""
import sys, os, time, json, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
from router import Router
BOT = pcbnew.B_Cu; TOP = pcbnew.F_Cu
b = pcbnew.LoadBoard(sys.argv[1])
OX, OY = D.OX, D.OY
X0, Y0, X1, Y1 = D.BOARD
r = Router(b, (X0 - 1, Y0 - 1, X1 + 1, Y1 + 1), [(OX + x, OY + y) for x, y in D.OUTLINE])
nets = r.nets(); t0 = time.time()
N = lambda n: n if n == "GND" else "/" + n
def t(net, pts, w, layer=TOP): r.track(N(net), [(OX + x, OY + y) for x, y in pts], w, layer)
def via(net, x, y, d=None, drill=None): r.via(N(net), OX + x, OY + y, d, drill)
def box(x0, y0, x1, y1): return (OX + x0, OY + y0, OX + x1, OY + y1)

def usb_section():
    """USB-C (rev 2 arrangement, turned a quarter): supply pads joined and taken to the fuse, D+/D- pairs joined at the connector with
    the ESD array in line, CC lines to the PD sink (one of them under the connector on the bottom layer), supply of the PD sink"""
    u = lambda pts: [D.usb(x, y) for x, y in pts]
    def tu(net, pts, w, layer=TOP): t(net, u(pts), w, layer)
    def vu(net, x, y, d=None, drill=None): via(net, *D.usb(x, y), d, drill)
    tu("VBUS_USB", [(106.0, 111.6), (108.0, 111.6), (108.8, 110.8), (109.3, 110.3)], 0.6)                         # one supply pad -> fuse
    tu("VBUS_USB", [(106.0, 116.4), (108.15, 116.4)], 0.6)                                                        # the other supply pad
    for y in (111.6, 116.4):
        vu("VBUS_USB", 107.35, y); vu("VBUS_USB", 108.15, y)
    tu("VBUS_USB", [(107.55, 111.6), (107.55, 116.4)], 0.8, BOT)                                                  # the two pads joined under the data lines
    tu("VBUS_USB", [(107.35, 111.6), (108.15, 111.6)], 0.6, BOT); tu("VBUS_USB", [(107.35, 116.4), (108.15, 116.4)], 0.6, BOT)
    tu("USB_DN", [(106.0, 113.25), (104.95, 113.25), (104.95, 114.25), (106.0, 114.25)], 0.2)
    tu("USB_DN", [(106.0, 113.25), (108.4, 113.25), (108.6, 113.05), (112.137, 113.05)], 0.2)
    tu("USB_DP", [(106.0, 113.75), (107.0, 113.75), (107.0, 114.75), (106.0, 114.75)], 0.2)
    tu("USB_DP", [(107.0, 114.75), (108.4, 114.75), (108.6, 114.95), (112.137, 114.95)], 0.2)
    tu("GND", [(109.863, 114.0), (108.75, 114.0)], 0.25); vu("GND", 108.75, 114.0)
    # CC lines (board coordinates): under the socket to the left, up past the expansion filters (one on each layer), then side by side below the PD sink's pins
    t("CC1", [(20.65, 33.0), (20.65, 34.5), (20.05, 35.1), (17.0, 35.1), (16.6, 34.7), (16.6, 30.05), (16.3, 29.72), (11.5, 29.72), (11.5, 28.6)], 0.2)
    t("CC2", [(23.65, 33.0), (23.65, 34.5), (24.25, 35.1), (27.3, 35.1)], 0.2); via("CC2", 27.3, 35.1)
    t("CC2", [(27.3, 35.1), (26.6, 35.8), (17.3, 35.8), (16.6, 35.1), (16.6, 29.0), (16.35, 28.75)], 0.2, BOT); via("CC2", 16.35, 28.75)
    t("CC2", [(16.35, 28.75), (16.1, 29.3), (12.5, 29.3), (12.5, 28.6)], 0.2)
    # PD sink: VBUS sense pin and supply pin from the fused rail, configuration pins to ground
    tu("VBUS_F", [(111.3, 105.6), (112.075, 105.6), (112.075, 109.5)], 0.3)                                       # pin 8, under the body, to the fuse
    tu("VBUS_F", [(112.1, 109.9), (113.1, 110.9), (114.8, 110.9)], 1.2)                                           # fuse -> vias of the supply run
    tu("VBUS_F", [(114.8, 110.9), (117.375, 110.9), (117.375, 109.9)], 0.4)                                       # -> capacitor
    tu("VBUS_F", [(117.375, 109.9), (117.4, 107.6), (116.6, 107.6)], 0.3)                                         # -> pin 1 (supply)
    via("GND", 12.2, 24.85); vu("GND", 111.2, 106.6)                                                              # exposed pad; CFG1 (pin 9)
    tu("GND", [(115.7, 106.6), (114.3, 106.6)], 0.25)                                                             # CFG2 (pin 2) to the exposed pad
    for x in (113.2, 114.0, 114.8): vu("VBUS_F", x, 110.9, 0.8, 0.4)
    t("VBUS_F", [(18.8, 24.2), (19.5, 24.12)], 0.4)                                                               # supply voltage divider
    via("GND", 20.12, 20.3); t("GND", [(20.12, 20.3), (20.12, 21.1)], 0.3)
def module_section():
    """ESP32 module: supply and ground into their capacitors, EN network, BOOT button, the four light outputs (top row of the module:
    a short stub under the module's edge, then on the bottom layer to the light's resistor)"""
    t("+3V3", [(8.76, 19.6), (8.76, 22.5), (9.3, 23.5), (9.3, 24.4)], 0.5)                                       # pin 2 -> R32, C56, C55
    t("GND", [(7.49, 19.6), (7.4, 20.6), (7.4, 24.4)], 0.5); via("GND", 7.4, 21.3); via("GND", 7.4, 25.75); t("GND", [(7.4, 24.4), (7.4, 25.75)], 0.4)
    t("EN", [(10.03, 19.6), (10.22, 20.9), (11.17, 20.8)], 0.25)
    t("BOOT", [(24.0, 1.55), (26.3, 1.55), (26.9, 2.2), (27.3, 2.2)], 0.25)
    lanes = [("LED_WIFI", 18.92, 3.05), ("LED_RADIO", 17.65, 3.7), ("LED_RX", 16.38, 4.2), ("LED_TX", 15.11, 4.7)]
    for i, (n, x, ly) in enumerate(lanes):
        xe = D.LED_X0 + i * D.LED_DX - 1.55                                                                     # via next to the resistor's pad
        t(n, [(x, 1.55), (x, 3.05)], 0.25); via(n, x, 3.05)
        t(n, [(x, 3.05)] + ([(x + ly - 3.05 - 0.3, ly)] if ly > 3.05 else []) + [(xe - (ly - 3.05), ly), (xe, 3.05)], 0.25, BOT)
        via(n, xe, 3.05); t(n, [(xe, 3.05), (xe + 0.725, D.LEDR_Y)], 0.3)
    for i, (dref, _, _, rref, *_) in enumerate(D.LEDS):
        x = D.LED_X0 + i * D.LED_DX
        t(dref + "_A", [(x + 0.825, D.LEDR_Y), (x + 0.79, D.LED_Y)], 0.25)                                       # resistor -> anode
        via("GND", x - 1.525, D.LED_Y); t("GND", [(x - 1.525, D.LED_Y), (x - 0.79, D.LED_Y)], 0.3)               # cathode
def codec_section():
    """digital side of the codec (top layer, 0.2 mm tracks at 0.2 mm spacing where they run together): I2S from the module's right-hand
    pins, master clock and I2C over the top of the decoupling capacitor, pull-ups; 3.3 V comes up on the bottom layer"""
    t("I2S_MCLK", [(25.25, 7.125), (27.075, 7.1)], 0.25); t("I2S_BCLK", [(25.25, 8.395), (26.3, 8.395), (26.5, 8.6), (27.075, 8.6)], 0.25)
    t("BCLK_R", [(28.725, 8.6), (30.9, 8.6), (31.15, 8.85), (31.75, 8.85)], 0.2)
    # the three data lines come in 0.4 mm apart; each one steps up to its pin a little later than the one above it
    t("I2S_DIN", [(25.25, 9.665), (29.5, 9.665), (29.915, 9.25), (31.75, 9.25)], 0.2)
    t("I2S_LRCK", [(25.25, 10.935), (26.3, 10.935), (27.17, 10.065), (29.915, 10.065), (30.33, 9.65), (31.75, 9.65)], 0.2)
    t("I2S_DOUT", [(25.25, 12.205), (26.3, 12.205), (28.04, 10.465), (30.33, 10.465), (30.745, 10.05), (31.75, 10.05)], 0.2)
    t("GND", [(31.75, 10.45), (31.35, 10.8), (31.0, 11.15)], 0.2); via("GND", 31.0, 11.15)                         # codec pin 10
    t("MCLK_R", [(28.725, 7.1), (28.725, 5.65), (29.325, 5.05), (33.4, 5.05), (33.8, 5.45), (33.8, 7.95)], 0.2)
    t("I2C_SCL", [(25.25, 5.855), (26.6, 5.855), (27.805, 4.65), (34.5, 4.65), (34.9, 5.05), (34.9, 6.9), (34.2, 7.6), (34.2, 7.95)], 0.2)
    t("I2C_SCL", [(34.9, 5.8), (35.775, 5.8)], 0.2)                                                              # pull-up
    t("I2C_SDA", [(25.25, 4.585), (26.3, 4.585), (26.635, 4.25), (38.8, 4.25), (39.2, 4.65), (39.2, 6.6), (38.8, 7.0), (36.1, 7.0), (35.7, 7.4), (35.7, 9.25), (35.0, 9.25)], 0.2)
    t("I2C_SDA", [(39.2, 5.6), (39.725, 5.6)], 0.2)                                                              # pull-up
    t("+3V3", [(32.18, 6.3), (33.0, 7.12), (33.0, 7.95)], 0.2); t("+3V3", [(33.0, 7.3), (33.4, 7.7), (33.4, 7.95)], 0.2)   # decoupling capacitor -> pins 4 and 3
    # 3.3 V: from the converter's output capacitor up to the codec's bead, then on the bottom layer to the capacitor and the pull-ups, and on to the power light
    t("+3V3", [(30.35, 24.4), (30.35, 22.0), (29.51, 21.16), (29.51, 16.25)], 0.4)
    t("+3V3", [(29.51, 16.25), (28.55, 16.0)], 0.3); via("+3V3", 28.55, 16.0)
    t("+3V3", [(28.55, 16.0), (28.55, 8.6), (29.95, 7.2), (31.6, 7.2), (37.8, 7.2), (38.4, 6.6), (38.4, 5.8)], 0.3, BOT); t("+3V3", [(37.8, 7.2), (40.875, 7.2), (41.375, 6.7)], 0.3, BOT)
    via("+3V3", 31.6, 7.2); t("+3V3", [(31.6, 7.2), (32.18, 6.4)], 0.3)
    via("+3V3", 38.4, 5.8); t("+3V3", [(38.4, 5.8), (37.425, 5.8)], 0.3)
    via("+3V3", 41.375, 6.7); t("+3V3", [(41.375, 6.7), (41.375, 5.6)], 0.3)
    xp = D.LED_X0 + 4 * D.LED_DX - 0.825
    t("+3V3", [(41.375, 5.6), (41.375, 4.6), (xp, 4.6), (xp, D.LEDR_Y)], 0.25)                                    # power light
def lanes_section():
    """six signals cross the board on the bottom layer, side by side between the codec and the converter: the radio's serial data and
    the second PTT (to the stage at the top right), FLT, the current monitor and PWR_EN (eFuse), and PTT (to the stage left of the filters).
    The top layer above them stays free for crossings."""
    t("RADIO_URX", [(25.25, 13.47), (27.75, 13.47)], 0.25); via("RADIO_URX", 27.75, 13.47)
    t("RADIO_URX", [(27.75, 13.47), (27.75, 19.0), (28.25, 19.5), (41.95, 19.5), (42.35, 19.1), (42.35, 6.45), (42.75, 6.05), (52.2, 6.05), (52.6, 6.45), (52.6, 8.4)], 0.25, BOT)
    via("RADIO_URX", 52.6, 8.4); t("RADIO_URX", [(52.6, 8.4), (52.62, 7.2)], 0.25)
    t("PTT2", [(25.25, 14.75), (27.1, 14.75)], 0.25); via("PTT2", 27.1, 14.75)
    t("PTT2", [(27.1, 14.75), (27.1, 19.5), (27.55, 19.95), (42.95, 19.95), (42.95, 9.0), (43.05, 8.6)], 0.25, BOT); via("PTT2", 43.05, 8.6)
    t("PTT2", [(43.05, 8.6), (43.275, 8.6)], 0.25)
    # PTT: from the module's lower row, below the other lanes, to a via under the 3.3 V converter's input capacitor, then up to the base resistor
    t("PTT", [(17.65, 19.6), (17.65, 20.55)], 0.25); via("PTT", 17.65, 20.55)
    t("PTT", [(17.65, 20.55), (17.65, 21.4), (18.05, 21.8), (38.3, 21.8), (38.6, 22.1)], 0.25, BOT); via("PTT", 38.6, 22.1)
    t("PTT", [(38.6, 22.1), (38.6, 21.3), (38.875, 20.95)], 0.25)
    t("EFUSE_FLT", [(25.25, 16.02), (26.45, 16.02)], 0.25); via("EFUSE_FLT", 26.45, 16.02)
    t("EFUSE_FLT", [(26.45, 16.02), (26.45, 20.0), (26.85, 20.4), (48.05, 20.4), (48.05, 27.5), (47.75, 27.8), (47.75, 28.05)], 0.25, BOT); via("EFUSE_FLT", 47.75, 28.05)
    t("EFUSE_FLT", [(46.93, 27.7), (47.28, 28.05), (47.75, 28.05)], 0.2)
    t("ISENSE", [(26.83, 17.4), (25.25, 17.28), (25.25, 18.55)], 0.25); via("ISENSE", 25.25, 18.55)                 # filter capacitor, pin, via
    t("ISENSE", [(25.25, 18.55), (25.25, 20.45), (25.65, 20.85), (43.6, 20.85), (44.0, 21.25), (44.0, 21.85)], 0.25, BOT); via("ISENSE", 44.0, 21.85)
    t("ISENSE", [(44.0, 21.85), (44.0, 22.78)], 0.25)
    t("PWR_EN", [(18.92, 19.6), (18.92, 20.65)], 0.25); via("PWR_EN", 18.92, 20.65)
    t("PWR_EN", [(18.92, 20.65), (18.92, 20.9), (19.32, 21.3), (43.2, 21.3), (43.2, 28.0), (43.8, 28.6), (45.3, 28.6)], 0.25, BOT); via("PWR_EN", 45.3, 28.6)
    t("PWR_EN", [(45.47, 27.7), (45.3, 28.6), (45.3, 30.6), (45.02, 31.0)], 0.2)                                    # pin, via, pull-down resistor
def buck_section():
    """3.3 V buck converter (rev 2 arrangement): input capacitors, switch node and bootstrap as short as the parts allow; feedback routed
    away from the switch node.  Then the feed from the fused rail through a bead, and the supply trunk to the module."""
    q = lambda pts: [D.buck(x, y) for x, y in pts]
    def tb(net, pts, w): t(net, q(pts), w)
    tb("VIN_BUCK", [(170.0, 109.95), (170.0, 108.2)], 0.5); tb("VIN_BUCK", [(170.137, 112.5), (170.137, 110.0)], 0.4)   # C50 - C51 - VIN and EN pins
    tb("GND", [(168.0, 109.95), (168.0, 108.2)], 0.5); tb("GND", [(167.863, 111.55), (167.863, 109.95)], 0.4)
    tb("BUCK_SW", [(167.863, 112.5), (166.15, 112.5)], 0.5)
    tb("BUCK_BST", [(167.863, 113.45), (167.863, 114.2)], 0.3)
    tb("BUCK_SW", [(167.7, 115.875), (166.15, 115.875), (166.15, 114.0)], 0.3)
    t("+3V3", [(31.95, 28.85), (31.95, 31.85), (39.64, 31.85), (39.64, 31.05)], 0.25); t("+3V3", [(38.4, 31.0), (39.64, 31.05)], 0.25)    # output -> feedback divider
    t("BUCK_FB", [(39.637, 28.3), (39.64, 29.4)], 0.25); t("BUCK_FB", [(38.4, 29.45), (39.64, 29.4)], 0.25)                              # pin 1, R60, C82
    t("BUCK_FB", [(39.64, 29.4), (40.0, 29.75), (40.3, 30.2), (40.7, 30.9), (40.95, 31.05)], 0.2)                                        # across to R61
    t("GND", [(41.2, 29.6), (41.55, 30.0), (42.85, 30.0), (43.3, 29.7)], 0.2)                                                            # R61 -> ground pad of C41, between the pads of R50
    tb("+3V3", [(162.45, 111.4), (160.85, 111.4)], 0.6); tb("+3V3", [(162.45, 113.6), (160.85, 113.6)], 0.6)
    t("VIN_BUCK", [(42.2, 21.83), (40.6, 21.83), (39.97, 22.5), (39.97, 23.05)], 0.5)                             # bead -> input capacitor
    t("+3V3", [(30.35, 26.25), (30.35, 24.4), (27.4, 24.4), (26.0, 23.0), (25.2, 23.0)], 0.6); via("+3V3", 25.2, 23.0)
    t("+3V3", [(25.2, 23.0), (10.9, 23.0), (10.4, 23.5), (10.4, 24.4)], 0.6, BOT); via("+3V3", 10.4, 24.4); t("+3V3", [(10.4, 24.4), (9.3, 24.4)], 0.6)
def power_section():
    """12 V: fused USB-C rail on the bottom layer to the eFuse, eFuse output through the bead to the terminal"""
    t("VBUS_F", [(18.8, 24.2), (18.8, 25.8)], 0.8, BOT)
    t("VBUS_F", [(18.8, 25.0), (26.3, 25.0), (26.3, 31.15), (41.9, 31.15)], 1.5, BOT); t("VBUS_F", [(42.0, 31.25), (42.0, 26.1)], 1.4, BOT)
    for y in (26.1, 27.1, 28.1): via("VBUS_F", 42.2, y, 0.8, 0.4)
    t("VBUS_F", [(42.2, 25.0), (42.2, 28.1)], 1.2); t("VBUS_F", [(42.2, 28.1), (42.2, 29.18)], 0.4)               # bead of the converter, vias, divider
    t("VBUS_F", [(42.2, 26.42), (43.8, 26.42)], 1.1)                                                             # -> input capacitor
    t("VBUS_F", [(44.2, 26.85), (45.15, 26.85)], 0.3)                                                            # -> IN
    t("12V_SW", [(47.25, 26.35), (48.3, 26.35)], 0.3)                                                            # OUT -> bead
    # small-signal pins of the eFuse: current-limit resistor and monitor, ground, slew-rate capacitor, over-voltage divider
    t("ILM", [(45.975, 25.6), (45.975, 24.6)], 0.2); t("ILM", [(45.6, 24.42), (44.0, 24.42)], 0.25)
    t("GND", [(46.425, 25.6), (46.4, 25.0), (46.4, 23.5), (46.0, 23.0)], 0.2)
    t("DVDT", [(46.925, 25.6), (46.925, 25.2), (47.2, 24.8)], 0.2)
    t("OVLO", [(45.975, 27.6), (45.975, 28.5), (46.3, 28.95)], 0.2)
    t("OVLO", [(42.2, 30.82), (42.2, 31.3), (42.75, 31.85), (47.4, 31.85), (47.4, 29.28), (46.5, 29.28)], 0.2)
    for x, y in ((45.6, 21.9), (47.2, 21.9), (48.9, 21.95)): via("GND", x, y); t("GND", [(x, 22.6), (x, y)], 0.3)
    t("12V_SW", [(48.9, 24.47), (48.5, 25.7)], 0.5)
    t("12V_SW", [(48.7, 26.6), (48.7, 27.4), (49.25, 27.95)], 0.6)                                               # -> Schottky diode at the output
    t("12V_OUT", [(51.3, 26.6), (51.3, 33.1), (30.68, 33.1)], 1.2); t("12V_OUT", [(34.0, 33.1), (34.0, 35.7)], 1.2)
    t("12V_OUT", [(30.68, 32.0), (30.68, 33.1)], 0.5)
def radio_section():
    """radio lines.  Board side: the PTT stage left of the filters, the level-matching parts and the second PTT stage to their filters.
    Radio side: five lines from the filters to the plug lands (top layer, side by side down the right-hand edge) and to the screw terminal
    (bottom layer for three of them).  The lines leave the filters in the order in which they end, so none crosses another on its layer."""
    y0, y1, y2 = D.CHAIN_Y
    for n, inner, cb, x, refs in D.K1:
        if n != "PTT": t(nets_at(x, y0 + 0.78), [(x, y0 + 0.78), (x, y1 - 0.79)], 0.4)
        t(nets_at(x, y1 + 0.79), [(x, y1 + 0.79), (x, y2 - 0.77)], 0.4)
        vx = x + 0.1 if n == "PTT" else x                                                                          # clear of the lane of the second PTT underneath
        via("GND", vx, 18.8); t("GND", [(x, y2 + 0.78), (vx, 18.8)], 0.3)
    ke = (y1 + 0.79 + y2 - 0.77) / 2                                                                              # where the radio-side stubs are tapped
    X = {k[0]: k[3] for k in D.K1}
    # PTT stage (Q1): base resistor from the via of the PTT lane, pull-down below the transistor, collector resistor and first filter capacitor above it
    qx, qy = D.PA
    t("Q1_C", [(qx, qy - 0.94), (qx, 15.1), (qx - 0.1, 14.675)], 0.25)
    t("Q1_B", [(qx - 0.95, qy + 0.94), (qx - 0.825, 19.4), (40.525, 20.75)], 0.25)
    t("GND", [(qx + 0.95, qy + 0.94), (qx + 0.825, 19.4)], 0.3)                                                    # emitter -> pull-down resistor
    via("GND", qx, 18.0); t("GND", [(qx + 0.95, qy + 1.0), (qx, 18.0)], 0.3)
    via("GND", 41.66, 15.75); t("GND", [(42.2, 14.625), (41.66, 15.75), (qx + 0.95, qy + 0.5)], 0.3)               # first filter capacitor, emitter
    t("RADIO-PTT1", [(qx - 0.1, 13.05), (43.15, 13.05), (43.5, 13.4)], 0.25)
    # the microphone line passes the PTT stage on its left and above it
    t("RADIO-MIC", [(38.18, 17.55), (39.0, 17.55), (39.0, 12.2), (X["MIC"], 12.2)], 0.25)
    via("GND", 38.0, 14.3); t("GND", [(37.2, 14.525), (38.0, 14.3)], 0.3); t("GND", [(38.22, 15.85), (38.0, 14.3)], 0.3)   # C67 and R43: their own vias would stand in its way
    t("RADIO-PTT2", [(49.2, 8.9), (48.2, 9.95), (48.2, 12.75), (X["PTT2"], 12.75)], 0.25)
    t("RADIO-TX", [(50.75, 7.4), (50.3, 7.85), (50.3, 12.75), (X["TX"], 12.75)], 0.25)
    t("RADIO-SPK", [(41.43, 11.25), (42.2, 11.25), (42.2, 6.15), (53.45, 6.15), (53.45, 12.75), (X["SPK"], 12.75)], 0.25)
    # radio side, top layer: PTT outermost (it ends in a via to its land on the back), then microphone, second PTT, data, speaker
    t("K_PTT", [(X["PTT"], ke), (44.35, ke), (44.35, 20.9), (52.4, 20.9), (52.4, 30.25), (52.45, 30.6)], 0.25); via("K_PTT", 52.45, 30.6)
    t("K_PTT", [(52.45, 30.6), (52.6, 32.6)], 0.3, BOT)                                                             # into the land; terminal pin 8 stands on the same land
    t("K_MIC", [(X["MIC"], ke), (46.2, ke), (46.2, 20.45), (52.85, 20.45), (52.85, 27.45), (53.15, 27.75), (53.15, 33.55), (53.3, 33.7), (53.3, 37.75), (54.6, 37.75)], 0.25)
    t("K_MIC", [(53.3, 34.2), (46.7, 34.2), (46.7, 35.7)], 0.25)                                                    # terminal pin 6, above the pads of pins 7 and 8
    t("K_PTT2", [(X["PTT2"], ke), (48.2, ke), (48.2, 20.0), (53.3, 20.0), (53.3, 27.0), (53.7, 27.4), (53.7, 28.3), (53.8, 28.6), (53.8, 33.0), (55.4, 33.0)], 0.25)
    via("K_PTT2", 53.8, 28.6)
    t("K_PTT2", [(53.8, 28.6), (52.0, 28.6), (51.6, 29.0), (51.6, 33.35), (49.24, 33.35), (49.24, 35.7)], 0.25, BOT)   # terminal pin 7
    t("K_TX", [(X["TX"], ke), (50.2, ke), (50.2, 19.55), (53.75, 19.55), (53.75, 26.0), (54.6, 26.0)], 0.25); via("K_TX", 50.2, 19.1)
    t("K_TX", [(50.2, 19.1), (50.4, 19.5), (50.4, 32.45), (41.62, 32.45), (41.62, 35.7)], 0.25, BOT)
    t("K_SPK", [(X["SPK"], ke), (52.2, ke), (52.2, 19.1), (55.6, 19.1), (55.6, 21.0)], 0.25); via("K_SPK", 52.2, 18.4)
    t("K_SPK", [(52.2, 18.4), (52.2, 19.3), (51.0, 20.5), (51.0, 32.9), (44.16, 32.9), (44.16, 35.7)], 0.25, BOT)
def expansion_section():
    """expansion sockets J3 (I2C) and J4 (serial).  The four module pins go to vias just inside the module's outline, then on the bottom layer
    along the left edge, under the PD sink (all four to the left of the via at its pin 9, so that the ground plane still reaches that via) and
    down to the series resistors.  The lines from the sockets run on the top layer: under the socket
    bodies, then one of each pair straight into its parts and the other one between the pads of the first two parts."""
    lanes = {"EXP_TX": [(11.30, 17.55), (10.5, 18.35), (9.7, 19.15), (9.7, 25.3), (10.1, 25.7), (13.55, 25.7), (13.85, 26.0), (13.85, 28.6), (15.15, 29.9), (15.15, 34.0)],
             "EXP_SCL": [(12.57, 17.55), (12.0, 16.8), (10.6, 16.8), (9.2, 18.2), (9.2, 25.75), (9.6, 26.15), (13.1, 26.15), (13.4, 26.45), (13.4, 29.05), (14.5, 30.15), (14.5, 33.1)],
             "EXP_RX": [(13.84, 17.55), (13.84, 16.9), (13.29, 16.35), (10.05, 16.35), (8.7, 17.7), (8.7, 26.2), (9.1, 26.6), (12.65, 26.6), (12.95, 26.9), (12.95, 29.5), (13.8, 30.35), (13.8, 34.0)],
             "EXP_SDA": [(15.11, 17.55), (15.11, 16.45), (14.56, 15.9), (9.5, 15.9), (8.2, 17.2), (8.2, 26.65), (8.6, 27.05), (12.2, 27.05), (12.5, 27.35), (12.5, 29.95), (13.15, 30.6), (13.15, 33.1)]}
    for n, pts in lanes.items():
        t(n, [(pts[0][0], 19.05), pts[0]], 0.25); via(n, *pts[0]); t(n, pts, 0.2, BOT); via(n, *pts[-1])
    t("EXP_SDA", [(13.2, 32.125), (13.15, 33.1)], 0.25); t("EXP_SCL", [(14.45, 32.125), (14.5, 33.1)], 0.25)
    t("EXP_RX", [(13.8, 34.0), (13.4, 34.5), (13.2, 34.95)], 0.25); t("EXP_TX", [(15.15, 34.0), (14.7, 34.5), (14.45, 34.95)], 0.25)
    t("X_SDA", [(7.4, 29.35), (10.4, 29.35), (10.95, 29.9), (11.2, 30.2), (11.95, 30.5), (13.2, 30.475)], 0.2)
    t("X_SCL", [(7.4, 30.35), (10.6, 30.35), (10.9, 30.65), (11.15, 30.9), (11.15, 31.3), (13.8, 31.3), (14.2, 30.9), (14.45, 30.55), (15.7, 30.525)], 0.2)
    t("X_TX", [(7.4, 35.85), (10.9, 35.85), (11.2, 35.775), (13.75, 35.775), (14.15, 36.175), (14.45, 36.55), (15.7, 36.55)], 0.2)
    t("X_RX", [(7.4, 36.85), (10.9, 36.85), (11.5, 36.6), (11.95, 36.55), (13.2, 36.6)], 0.2)
    t("GND", [(11.95, 32.075), (11.95, 35.0)], 0.3); via("GND", 11.95, 33.55)                                      # the two capacitors of each outer column share a via
    t("GND", [(15.7, 32.075), (15.85, 33.4), (15.85, 34.6), (15.7, 35.0)], 0.3); via("GND", 15.85, 33.4)
    t("GND", [(7.4, 25.75), (7.4, 27.35)], 0.4)                                                                     # pin 1 of J3
    t("GND", [(7.4, 33.85), (8.55, 33.25), (9.3, 32.85)], 0.3); via("GND", 8.55, 33.25)                                # pin 1 of J4 and the tabs between the sockets
    t("GND", [(10.5, 26.05), (12.0, 26.05)], 0.3)                                                                    # upper tab of J3 -> ground pad of the PD sink
    t("GND", [(10.5, 38.15), (11.25, 38.15)], 0.3); via("GND", 11.25, 38.15)                                          # lower tab of J4
    # 3.3 V for the sockets: from the module's 22 uF capacitor under the body of J3 to its pin 2, and on the bottom layer on to J4
    t("+3V3", [(9.0, 24.9), (8.6, 25.1), (8.6, 28.35), (7.4, 28.35)], 0.3); t("+3V3", [(8.6, 28.35), (9.35, 28.35)], 0.3); via("+3V3", 9.35, 28.35)
    t("+3V3", [(9.35, 28.35), (9.35, 34.85)], 0.3, BOT); via("+3V3", 9.35, 34.85); t("+3V3", [(9.35, 34.85), (7.4, 34.85)], 0.3)
def nets_at(x, y):
    """net (without the leading slash) of the pad at this point"""
    for sh in r.shapes:
        if sh.kind == 'rect' and sh.a[0] <= OX + x <= sh.a[2] and sh.a[1] <= OY + y <= sh.a[3] and pcbnew.F_Cu in sh.layers: return sh.net.lstrip("/")
    raise KeyError((x, y))
usb_section(); module_section(); codec_section(); lanes_section(); buck_section(); power_section(); radio_section(); expansion_section()
print("hand-placed sections done")

# ---------------------------------------------------------------- grid router
pad = r.pad
r.keepouts.append((TOP, box(6.3, 2.45, 24.35, 18.15)))                # no top-layer tracks and no vias under the radio module
for hx, hy in D.HOLES: r.keepouts.append((None, box(hx - 2.7, hy - 2.7, hx + 2.7, hy + 2.7)))   # room for a screw head or a spacer
CODEC = dict(width=0.2, clr=0.189)                               # 0.4 mm pitch: 0.2 mm tracks at exactly 0.2 mm spacing
def con(net, a, bs, width=0.25, clr=None, via_cost=3.0):
    """connect pad a to the pads bs (or to tracks made earlier under the same key); 'net_xyz' keys keep local groups apart"""
    new = r.connect(N(net.split("_codec")[0]), pad(*a), [pad(*x) for x in bs] + EXTRA.get(net, []), width, clr, via_cost)
    if new is None: r.log.append("FAILED %s %s" % (net, a)); print("FAILED", net, a); return
    EXTRA.setdefault(net, []).extend(new)
EXTRA = {}
# codec: supply pins to their capacitors, reference and signal pins to theirs, ground pins to vias
via("GND", D.CX, D.CY)                                             # ground pad of the codec
con("+3V3A", ("U5", "11"), [("C58", "2")], **CODEC); con("+3V3A", ("C57", "2"), [("C58", "2")], 0.3); con("+3V3A", ("FB12", "2"), [("C57", "2")], 0.3)
for n, a, c in (("DACVREF", "14", "C65"), ("ADCVREF", "15", "C66"), ("VMID", "16", "C67"), ("MIC_N", "17", "C68"), ("MIC_P", "18", "C69"), ("CODEC_OUT", "12", "C64")):
    con(n, ("U5", a), [(c, "2" if c in ("C64", "C65", "C66", "C67") else "1")], **CODEC)
for a in ("5", "20"): r.drop_via("GND", "U5", a, width=0.2, clr=0.189)
for n in ("USB_DN", "USB_DP"): r.route_net(N(n), 0.2)                # module -> ESD array
print("codec, bus, supply: %.0f s, failures %d" % (time.time() - t0, len(r.log)))
# everything else, short nets first
def span(n):
    ps = nets[n]; return (max(p.a[2] for p in ps) - min(p.a[0] for p in ps)) + (max(p.a[3] for p in ps) - min(p.a[1] for p in ps))
HAND = ["VBUS_USB", "VBUS_F", "12V_SW", "12V_OUT", "CC1", "CC2", "ILM", "DVDT", "OVLO", "PWR_EN", "EFUSE_FLT", "PTT", "PTT2", "RADIO_URX", "ISENSE", "EN", "BOOT", "VIN_BUCK", "BUCK_SW", "BUCK_BST",
        "RADIO-MIC", "RADIO-PTT1", "RADIO-PTT2", "RADIO-TX", "RADIO-SPK", "K_MIC", "K_PTT", "K_PTT2", "K_TX", "K_SPK", "Q1_B", "Q1_C", "LED_WIFI", "LED_RADIO", "LED_RX", "LED_TX",
        "EXP_TX", "EXP_SCL", "EXP_RX", "EXP_SDA", "X_SDA", "X_SCL", "X_TX", "X_RX", "BUCK_FB"] + [d[0] + "_A" for d in D.LEDS]
DONE = {N(n) for n in HAND + ["+3V3", "+3V3A", "DACVREF", "ADCVREF", "VMID", "MIC_N", "MIC_P", "CODEC_OUT", "MCLK_R", "BCLK_R", "I2S_DIN", "I2S_LRCK", "I2S_DOUT", "I2C_SCL", "I2C_SDA",
                         "I2S_MCLK", "I2S_BCLK", "USB_DN", "USB_DP", "GND"]}
WIDTH = {N("VIN_BUCK"): 0.5, N("12V_SW"): 0.5, N("12V_OUT"): 1.0, N("VBUS_F"): 0.4, N("VBUS_USB"): 0.6}
for n in sorted([n for n in nets if n not in DONE and len(nets[n]) > 1], key=lambda n: (span(n), n)): r.route_net(n, WIDTH.get(n, 0.25))
print("signals: %.0f s, failures %d" % (time.time() - t0, len(r.log)))
# ground: every remaining single-layer ground pad gets a via to the ground plane
SKIP = {("U5", "5"), ("U5", "10"), ("U5", "20"), ("U5", "21"), ("U1", "1"), ("U1", "40"), ("U1", "41"), ("C56", "1"), ("C55", "1"), ("U6", "2"), ("U4", "4"), ("C51", "2"),
        ("U7", "2"), ("U7", "9"), ("U7", "11"), ("J5", "3"), ("J3", "1"), ("J3", "MP"), ("J4", "1"), ("J4", "MP"), ("C90", "2"), ("C91", "2"), ("C92", "1"), ("C93", "1"), ("R61", "1"), ("U9", "8"), ("R53", "2"), ("C80", "2"), ("C81", "2"), ("C63", "1"),
        ("Q1", "2"), ("R27", "1"), ("C37", "2"), ("C67", "1"), ("R43", "2")} | {(d[0], "1") for d in D.LEDS} | {(k[4][2], "2") for k in D.K1}
for p in nets["GND"]:
    if len(p.layers) == 1 and p.tag not in SKIP: r.drop_via("GND", *p.tag)
st = r.stitch("GND", pitch=2.5)
json.dump(st, open(os.path.splitext(sys.argv[2])[0] + ".stitch.json", "w")); print("stitching vias:", len(st))
print("total: %.0f s" % (time.time() - t0))
for l in r.log: print("  ", l)
pcbnew.SaveBoard(sys.argv[2], b)
