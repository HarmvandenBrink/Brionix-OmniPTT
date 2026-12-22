#!/usr/bin/python3
"""Brionix OmniPTT rev 6: route the board.   usage: route.py <unrouted.kicad_pcb> <routed.kicad_pcb>
The board is small and most of it is laid by hand below (coordinates in board mm, origin at the top left of the bounding box):
USB-C breakout, module supply, both converters, the radio supply through the eFuse, the lanes that carry signals across the board on
the bottom layer, and the radio lines to the plug lands and the screw terminal.  The grid router does the short local connections.
Rev 6 put a strip of 8 mm between the module and everything below it.  Groups that only moved down keep their rev 5 numbers inside dn().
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
def dn(pts): return [(x, y + D.DY) for x, y in pts]                    # rev 5 coordinates of what stands below the strip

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
    t("CC1", dn([(20.65, 33.0), (20.65, 34.5), (20.05, 35.1), (17.0, 35.1), (16.6, 34.7), (16.6, 30.05), (16.3, 29.72), (12.3, 29.72), (12.3, 26.2)]), 0.2)
    t("CC2", dn([(23.65, 33.0), (23.65, 34.5), (24.25, 35.1), (27.3, 35.1)]), 0.2); via("CC2", 27.3, 43.1)
    t("CC2", dn([(27.3, 35.1), (26.6, 35.8), (17.3, 35.8), (16.6, 35.1), (16.6, 29.0), (16.35, 28.75)]), 0.2, BOT); via("CC2", 16.35, 36.75)
    t("CC2", dn([(16.35, 28.75), (16.1, 29.3), (13.7, 29.3), (13.3, 28.9), (13.3, 26.2)]), 0.2)
    # PD sink: supply pin and VBUS sense pin from the fused rail, resistor at CFG1, ground through the exposed pad
    tu("VBUS_F", [(112.1, 109.9), (113.1, 110.9), (114.8, 110.9)], 1.2)                                           # fuse -> vias of the supply run
    tu("VBUS_F", [(114.8, 110.9), (117.375, 110.9), (117.375, 109.9)], 0.4)                                       # -> capacitor
    t("VBUS_F", [(17.8, 29.6), (17.8, 28.4)], 0.4); t("VBUS_F", [(17.8, 28.4), (16.3, 28.4)], 0.3)                # -> divider of the USB voltage, pin 1 (supply)
    t("VBUS_F", [(18.8, 32.32), (14.3, 32.32), (14.3, 33.3)], 0.25)                                               # -> pin 8 (sense), between the exposed pad and the pins
    t("PD_CFG", [(15.3, 33.8), (15.3, 34.7), (14.6, 35.4)], 0.2)
    t("GND", [(16.1, 35.6), (16.4, 34.9)], 0.3); via("GND", 16.4, 34.9)
    via("GND", 13.0, 30.5); via("GND", 13.0, 31.3)                                                                # exposed pad
    for x in (113.2, 114.0, 114.8): vu("VBUS_F", x, 110.9, 0.8, 0.4)
    # D+ and D- from the module to the ESD array, side by side
    t("USB_DN", [(22.73, 19.6), (22.73, 20.6), (22.35, 20.98), (22.35, 33.0), (21.0, 34.35), (21.0, 35.0)], 0.2)
    t("USB_DP", [(24.0, 19.6), (24.0, 20.6), (22.85, 21.75), (22.85, 35.0)], 0.2)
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
    # 3.3 V: a branch of the module's supply trunk goes up to the codec's bead, then on the bottom layer to the capacitor and the pull-ups, and on to the power light
    t("+3V3", [(23.7, 22.2), (28.9, 22.2), (29.51, 21.59), (29.51, 16.25)], 0.4)
    t("+3V3", [(29.51, 16.25), (28.55, 16.0)], 0.3); via("+3V3", 28.55, 16.0)
    t("+3V3", [(28.55, 16.0), (28.55, 8.6), (29.95, 7.2), (31.6, 7.2), (37.8, 7.2), (38.4, 6.6), (38.4, 5.8)], 0.3, BOT); t("+3V3", [(37.8, 7.2), (40.875, 7.2), (41.375, 6.7)], 0.3, BOT)
    via("+3V3", 31.6, 7.2); t("+3V3", [(31.6, 7.2), (32.18, 6.4)], 0.3)
    via("+3V3", 38.4, 5.8); t("+3V3", [(38.4, 5.8), (37.425, 5.8)], 0.3)
    via("+3V3", 41.375, 6.7); t("+3V3", [(41.375, 6.7), (41.375, 5.6)], 0.3)
    xp = D.LED_X0 + 4 * D.LED_DX - 0.825
    t("+3V3", [(41.375, 5.6), (41.375, 4.6), (xp, 4.6), (xp, D.LEDR_Y)], 0.25)                                    # power light
def lanes_section():
    """signals that cross the board on the bottom layer, side by side between the codec and the converter: the radio's serial data and
    the second PTT (to the stage at the top right), FLT, PWR_EN, the current monitor and the measured radio voltage (they go round the converter's
    output capacitors on the right, so that the ground plane under the converter stays whole), and PTT (to the stage left of the filters).
    The top layer above them stays free for crossings."""
    t("RADIO_URX", [(25.25, 13.47), (27.75, 13.47)], 0.25); via("RADIO_URX", 27.75, 13.47)
    t("RADIO_URX", [(27.75, 13.47), (27.75, 19.0), (28.25, 19.5), (41.95, 19.5), (42.35, 19.1), (42.35, 6.45), (42.75, 6.05), (52.2, 6.05), (52.6, 6.45), (52.6, 8.4)], 0.25, BOT)
    via("RADIO_URX", 52.6, 8.4); t("RADIO_URX", [(52.6, 8.4), (52.62, 7.2)], 0.25)
    t("PTT2", [(25.25, 14.75), (27.1, 14.75)], 0.25); via("PTT2", 27.1, 14.75)
    t("PTT2", [(27.1, 14.75), (27.1, 19.5), (27.55, 19.95), (42.95, 19.95), (42.95, 9.775), (43.275, 9.45)], 0.25, BOT); via("PTT2", 43.275, 9.45)       # beside the pad, not in it: solder would run into the hole
    t("PTT2", [(43.275, 9.45), (43.275, 8.6)], 0.25)
    t("EFUSE_FLT", [(25.25, 16.02), (26.45, 16.02)], 0.25); via("EFUSE_FLT", 26.45, 16.02)
    t("EFUSE_FLT", [(26.45, 16.02), (26.45, 20.0), (26.85, 20.4), (49.55, 20.4), (49.95, 20.8), (49.95, 35.65), (49.55, 36.05), (47.75, 36.05)], 0.25, BOT); via("EFUSE_FLT", 47.75, 36.05)
    t("EFUSE_FLT", [(46.93, 35.7), (47.28, 36.05), (47.75, 36.05)], 0.2)
    t("PWR_EN", [(18.92, 19.6), (18.92, 20.65)], 0.25); via("PWR_EN", 18.92, 20.65)
    t("PWR_EN", [(18.92, 20.65), (19.12, 20.85), (49.1, 20.85), (49.5, 21.25), (49.5, 35.0), (49.1, 35.4), (46.1, 35.4), (45.3, 36.2), (45.3, 36.6)], 0.25, BOT); via("PWR_EN", 45.3, 36.6)
    t("PWR_EN", [(45.47, 35.7), (45.3, 36.6), (45.3, 38.6), (45.02, 39.0)], 0.2)                                    # pin, via, pull-down resistor
    t("ISENSE", [(26.83, 17.4), (25.25, 17.28), (25.25, 21.475)], 0.25); via("ISENSE", 25.25, 21.475)               # filter capacitor, pin; over the lane of PWR_EN
    t("ISENSE", [(25.25, 21.475), (48.65, 21.475), (49.05, 21.875), (49.05, 29.0), (48.8, 29.25), (44.6, 29.25), (44.0, 29.85)], 0.25, BOT); via("ISENSE", 44.0, 29.85)
    t("ISENSE", [(44.0, 29.85), (44.0, 30.8)], 0.25)
    # PTT: from the module's lower row, below the other lanes, to a via beside the converter's coil, then up to the base resistor
    t("PTT", [(17.65, 19.6), (17.65, 20.55)], 0.25); via("PTT", 17.65, 20.55)
    t("PTT", [(17.65, 20.55), (17.65, 21.7), (18.05, 22.1), (38.6, 22.1)], 0.25, BOT); via("PTT", 38.6, 22.1)
    t("PTT", [(38.6, 22.1), (38.6, 21.3), (38.875, 20.95)], 0.25)
    # radio voltage, already divided: from the resistor at the output capacitors to the lower resistor, the filter capacitor and the pin at the module
    t("VSENSE", [(47.525, 28.75), (48.35, 28.5)], 0.2); via("VSENSE", 48.35, 28.5)
    t("VSENSE", [(48.35, 28.5), (48.35, 22.325), (47.95, 21.925), (39.9, 21.925), (39.075, 22.75), (18.3, 22.75)], 0.25, BOT)
    # USB voltage, already divided: on the bottom layer under the module, right of its ground pad, to the pin on the upper edge
    via("VUSB", 16.38, 20.6); t("VUSB", [(16.38, 20.6), (16.38, 21.5)], 0.25)
    t("VUSB", [(16.38, 20.6), (16.38, 16.6), (17.9, 15.08), (17.9, 5.6), (17.5, 5.2), (11.2, 5.2), (10.03, 4.03), (10.03, 3.05)], 0.2, BOT)
    via("VUSB", 10.03, 3.05); t("VUSB", [(10.03, 3.05), (10.03, 1.55)], 0.25)
    via("VSENSE", 21.46, 22.75); t("VSENSE", [(21.46, 22.75), (21.46, 19.6)], 0.25)
    via("VSENSE", 18.3, 22.75); t("VSENSE", [(18.3, 22.75), (18.3, 23.45)], 0.25); t("VSENSE", [(17.65, 23.48), (18.92, 23.5)], 0.25)
def buck_section():
    """3.3 V buck converter (rev 2 arrangement): input capacitors, switch node and bootstrap as short as the parts allow; feedback routed
    away from the switch node.  Then its feed from the bead, and the supply trunk to the module."""
    q = lambda pts: [D.buck(x, y) for x, y in pts]
    def tb(net, pts, w): t(net, q(pts), w)
    tb("VIN_BUCK", [(170.0, 109.95), (170.0, 108.2)], 0.5); tb("VIN_BUCK", [(170.137, 112.5), (170.137, 110.0)], 0.4)   # C50 - C51 - VIN and EN pins
    tb("GND", [(168.0, 109.95), (168.0, 108.2)], 0.5); tb("GND", [(167.863, 111.55), (167.863, 109.95)], 0.4)
    tb("BUCK_SW", [(167.863, 112.5), (166.15, 112.5)], 0.5)
    tb("BUCK_BST", [(167.863, 113.45), (167.863, 114.2)], 0.3)
    tb("BUCK_SW", [(167.7, 115.875), (166.15, 115.875), (166.15, 114.0)], 0.3)
    t("+3V3", dn([(31.95, 28.85), (31.95, 31.85), (39.64, 31.85), (39.64, 31.05)]), 0.25); t("+3V3", dn([(38.4, 31.0), (39.64, 31.05)]), 0.25)    # output -> feedback divider
    t("BUCK_FB", dn([(39.637, 28.3), (39.64, 29.4)]), 0.25); t("BUCK_FB", dn([(38.4, 29.45), (39.64, 29.4)]), 0.25)                              # pin 1, R60, C82
    t("BUCK_FB", dn([(39.64, 29.4), (40.0, 29.75), (40.3, 30.2), (40.7, 30.9), (40.95, 31.05)]), 0.2)                                        # across to R61
    t("GND", dn([(41.2, 29.6), (41.55, 30.0), (42.85, 30.0), (43.3, 29.7)]), 0.2)                                                            # R61 -> ground pad of C41, between the pads of R50
    tb("+3V3", [(162.45, 111.4), (160.85, 111.4)], 0.6); tb("+3V3", [(162.45, 113.6), (160.85, 113.6)], 0.6)
    # feed: from the bead beside the USB socket on the bottom layer, below the converter, to its input capacitors
    t("VIN_BUCK", [(25.3, 36.2), (26.8, 36.2)], 0.6); via("VIN_BUCK", 26.8, 35.9); via("VIN_BUCK", 26.8, 36.5)
    t("VIN_BUCK", [(26.8, 35.9), (26.8, 38.75), (27.2, 39.15), (40.3, 39.15), (40.7, 38.75), (40.7, 32.45)], 0.5, BOT)
    via("VIN_BUCK", 40.7, 32.45); via("VIN_BUCK", 40.7, 33.1); t("VIN_BUCK", [(40.7, 33.1), (40.7, 32.45), (40.25, 31.7)], 0.5); t("VIN_BUCK", [(40.7, 32.8), (39.5, 32.8)], 0.5)
    # supply trunk of the module: round the two beads, up between them and the data lines, then on the bottom layer to the module's capacitors
    t("+3V3", [(30.35, 34.25), (30.35, 37.15), (29.75, 37.75), (24.3, 37.75), (23.7, 37.15), (23.7, 22.2)], 0.6); via("+3V3", 23.7, 23.6, 0.8, 0.4)
    t("+3V3", [(23.7, 23.6), (10.9, 23.6), (10.4, 24.1), (10.4, 24.4)], 0.6, BOT); via("+3V3", 10.4, 24.4); t("+3V3", [(10.4, 24.4), (9.3, 24.4)], 0.6)
def converter_section():
    """converter of the radio supply (top layer).  Input capacitors right at the pins 1 and 2, switch node only from pin 8 to the coil, output capacitors
    with their ground at the upper end: the ripple current returns on the top layer above the coil, straight to pin 1 and the exposed pad."""
    x, y = D.RX, D.RY
    # fused USB rail: under the data lines to the two beads
    t("VBUS_F", [(18.8, 32.2), (18.8, 33.8)], 0.8, BOT); t("VBUS_F", [(18.8, 33.0), (25.45, 33.0)], 1.5, BOT); t("VBUS_F", [(24.7, 32.45), (25.9, 32.45)], 1.4, BOT)
    for vx in (24.6, 25.2, 25.8, 26.4): via("VBUS_F", vx, 32.0)
    t("VBUS_F", [(25.3, 31.0), (25.3, 33.0)], 1.8)
    # input: bead, capacitors, pins 2 (VIN) and 3 (EN)
    t("VIN_RAD", [(25.3, 26.3), (25.3, 27.8)], 1.7); t("VIN_RAD", [(25.5, 26.0), (26.9, 25.7), (28.4, 25.7)], 0.6); t("VIN_RAD", [(25.6, 26.95), (28.4, 26.6)], 0.6)
    t("VIN_RAD", [(28.4, 25.4), (28.4, 26.6)], 0.6); t("VIN_RAD", [(25.7, 27.8), (26.7, 28.6), (27.15, 29.1)], 0.9)
    t("GND", [(25.275, 23.3), (25.275, 24.35)], 0.8); via("GND", 24.975, 24.35); via("GND", 25.575, 24.35)
    t("GND", [(25.4, 23.45), (26.9, 23.95), (28.4, 24.1), (30.0, 24.1)], 0.5)
    for vx in (27.8, 28.6, 29.4): via("GND", vx, 23.4)
    t("GND", [(30.13, 29.4), (29.0, 29.4)], 0.6); via("GND", 29.0, 29.4); t("GND", [(30.13, 29.2), (30.13, 28.2)], 0.8); t("GND", [(31.45, 29.5), (30.3, 29.3)], 0.4)
    # switch node, boot capacitor, internal supply
    t("REG_SW", [(33.8, 24.1), (35.3, 24.05), (36.9, 24.5)], 0.6); t("REG_BOOT", [(33.8, 25.37), (35.3, 25.45)], 0.3); t("REG_VCC", [(33.8, 26.64), (35.3, 26.7)], 0.3)
    t("GND", [(35.3, 28.25), (36.35, 28.3)], 0.4); via("GND", 36.35, 28.3)
    # feedback divider and voltage setting below the converter; the output is sensed at the copper area behind the coil
    t("REG_FB", [(33.8, 27.9), (33.8, 29.2), (34.05, 29.48)], 0.25); t("REG_FB", [(32.75, 29.48), (35.35, 29.48)], 0.25)
    t("VRAD", [(41.6, 29.85), (36.24, 29.85), (36.14, 29.95), (36.14, 30.8), (35.85, 31.1), (35.35, 31.13)], 0.2)
    t("GND", [(34.05, 31.2), (34.05, 32.3)], 0.3); via("GND", 34.05, 32.3)
    t("VSET", [(20.19, 22.43), (20.19, 31.3)], 0.2); via("VSET", 20.19, 31.3); t("VSET", [(20.19, 31.3), (27.2, 31.3)], 0.25, BOT); via("VSET", 27.2, 31.3)
    t("VSET", [(27.2, 31.3), (27.4, 31.1), (32.75, 31.1)], 0.2)
    # output: coil, capacitors, down to the eFuse
    t("VRAD", [(43.2, 27.1), (49.75, 27.1)], 1.1); t("VRAD", [(43.2, 26.0), (43.2, 27.6), (42.3, 28.6), (42.3, 34.0)], 1.8); t("VRAD", [(45.875, 27.3), (45.875, 28.75)], 0.5)
    t("GND", [(45.65, 24.1), (45.65, 25.15)], 0.8); t("GND", [(47.4, 24.1), (47.4, 25.15)], 0.8)
    for vx in (45.35, 45.95, 47.1, 47.7): via("GND", vx, 25.15)
    t("GND", [(30.0, 22.95), (49.75, 22.95), (49.75, 24.0)], 0.5)                                                                             # the return path
    for vx in (40.5, 42.0, 43.5, 45.65, 47.7): via("GND", vx, 22.95)
def power_section():
    """radio supply: from the converter's output through the eFuse and the bead to the terminal"""
    t("VRAD", [(42.4, 34.4), (43.8, 34.4)], 1.1); t("VRAD", dn([(42.2, 26.5), (42.2, 29.18)]), 0.4)                 # -> capacitor at the eFuse, over-voltage divider
    t("VRAD", dn([(44.2, 26.85), (45.15, 26.85)]), 0.3)                                                           # -> IN
    t("RAD_SW", dn([(47.25, 26.35), (48.3, 26.35)]), 0.3)                                                         # OUT -> bead
    # small-signal pins of the eFuse: current-limit resistor and monitor, ground, slew-rate capacitor, over-voltage divider
    t("ILM", dn([(45.975, 25.6), (45.975, 24.6)]), 0.2); t("ILM", dn([(45.6, 24.42), (44.0, 24.42)]), 0.25)
    t("GND", dn([(46.425, 25.6), (46.4, 25.0), (46.4, 23.5), (46.0, 23.0)]), 0.2)
    t("DVDT", dn([(46.925, 25.6), (46.925, 25.2), (47.2, 24.8)]), 0.2)
    t("OVLO", dn([(45.975, 27.6), (45.975, 28.5), (46.3, 28.95)]), 0.2)
    t("OVLO", dn([(42.2, 30.82), (42.2, 31.3), (42.75, 31.85), (47.4, 31.85), (47.4, 29.28), (46.5, 29.28)]), 0.2)
    for px, vx, vy in ((45.6, 45.6, 29.9), (47.2, 47.2, 29.9), (48.9, 48.6, 29.95)): via("GND", vx, vy); t("GND", [(px, 30.7), (vx, vy)], 0.3)
    t("RAD_SW", dn([(48.9, 24.47), (48.5, 25.7)]), 0.5)
    t("RAD_SW", dn([(48.7, 26.6), (48.7, 27.4), (49.25, 27.95)]), 0.6)                                             # -> Schottky diode at the output
    t("RAD_OUT", dn([(51.3, 26.6), (51.3, 33.1), (30.68, 33.1)]), 1.2); t("RAD_OUT", dn([(34.0, 33.1), (34.0, 35.7)]), 1.2)
    t("RAD_OUT", dn([(30.68, 32.0), (30.68, 33.1)]), 0.5)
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
    # radio side, top layer: PTT outermost (it ends in a via to its land on the back), then microphone, second PTT, data, speaker.  Beside the converter
    # the board is only 54 mm wide and the five lines run close to its edge; further down they return to their places at the lands.
    t("K_PTT", [(X["PTT"], ke), (44.35, ke), (44.35, 20.9), (51.35, 20.9), (51.75, 21.3), (51.75, 27.6), (52.4, 28.25), (52.4, 38.25), (52.45, 38.6)], 0.25); via("K_PTT", 52.45, 38.6)
    t("K_PTT", dn([(52.45, 30.6), (52.6, 32.6)]), 0.3, BOT)                                                         # into the land; terminal pin 8 stands on the same land
    t("K_MIC", [(X["MIC"], ke), (46.2, ke), (46.2, 20.45), (51.8, 20.45), (52.2, 20.85), (52.2, 27.15), (52.85, 27.8)] + dn([(52.85, 27.45), (53.15, 27.75), (53.15, 33.55), (53.3, 33.7), (53.3, 37.75), (54.6, 37.75)]), 0.25)
    t("K_MIC", dn([(53.3, 34.2), (46.7, 34.2), (46.7, 35.7)]), 0.25)                                                # terminal pin 6, above the pads of pins 7 and 8
    t("K_PTT2", [(X["PTT2"], ke), (48.2, ke), (48.2, 20.0), (52.25, 20.0), (52.65, 20.4), (52.65, 26.7), (53.3, 27.35)] + dn([(53.3, 27.0), (53.7, 27.4), (53.7, 28.3), (53.8, 28.6), (53.8, 33.0), (55.4, 33.0)]), 0.25)
    via("K_PTT2", 53.8, 36.6)
    t("K_PTT2", dn([(53.8, 28.6), (52.0, 28.6), (51.6, 29.0), (51.6, 33.35), (49.24, 33.35), (49.24, 35.7)]), 0.25, BOT)   # terminal pin 7
    t("K_TX", [(X["TX"], ke), (50.2, ke), (50.2, 19.55), (52.7, 19.55), (53.1, 19.95), (53.1, 26.25), (53.75, 26.9)] + dn([(53.75, 26.0), (54.6, 26.0)]), 0.25); via("K_TX", 50.2, 19.1)
    t("K_TX", [(50.2, 19.1), (50.4, 19.5)] + dn([(50.4, 32.45), (41.62, 32.45), (41.62, 35.7)]), 0.25, BOT)
    t("K_SPK", [(X["SPK"], ke), (52.2, ke), (52.2, 19.1), (53.15, 19.1), (53.55, 19.5), (53.55, 25.8), (55.6, 27.85)] + dn([(55.6, 21.0)]), 0.25); via("K_SPK", 52.2, 18.4)
    t("K_SPK", [(52.2, 18.4), (52.2, 19.3), (51.0, 20.5)] + dn([(51.0, 32.9), (44.16, 32.9), (44.16, 35.7)]), 0.25, BOT)
def expansion_section():
    """expansion sockets J3 (I2C) and J4 (serial).  The four module pins go to vias just inside the module's outline, then on the bottom layer
    along the left edge, below the 3.3 V trunk to the right, under the PD sink (all four to the right of the vias in its exposed pad) and
    down to the series resistors.  The two bus lines of J3 also reach the PD sink, through vias above its pins 2 and 3.
    The lines from the sockets run on the top layer: under the socket bodies, then one of each pair straight into its parts and the other one between
    the pads of the first two parts."""
    lanes = {"EXP_TX": [(11.30, 17.55), (10.5, 18.35), (9.7, 19.15), (9.7, 24.8), (10.1, 25.2), (15.5, 25.2), (15.9, 25.6), (15.9, 27.6), (15.7, 27.8), (15.7, 36.9), (15.15, 37.45), (15.15, 42.0)],
             "EXP_SCL": [(12.57, 17.55), (12.0, 16.8), (10.6, 16.8), (9.2, 18.2), (9.2, 25.25), (9.6, 25.65), (14.9, 25.65), (15.3, 26.05), (15.3, 27.3), (15.25, 27.4), (15.25, 36.6), (14.5, 37.35), (14.5, 41.1)],
             "EXP_RX": [(13.84, 17.55), (13.84, 16.9), (13.29, 16.35), (10.05, 16.35), (8.7, 17.7), (8.7, 25.7), (9.1, 26.1), (14.3, 26.1), (14.7, 26.5), (14.7, 36.2), (13.8, 37.1), (13.8, 42.0)],
             "EXP_SDA": [(15.11, 17.55), (15.11, 16.45), (14.56, 15.9), (9.5, 15.9), (8.2, 17.2), (8.2, 26.15), (8.6, 26.55), (13.7, 26.55), (13.95, 26.8), (13.95, 36.0), (13.15, 36.8), (13.15, 41.1)]}
    for n, pts in lanes.items():
        t(n, [(pts[0][0], 19.05), pts[0]], 0.25); via(n, *pts[0]); t(n, pts, 0.2, BOT); via(n, *pts[-1])
    via("EXP_SCL", 15.3, 26.7); t("EXP_SCL", [(15.3, 26.7), (15.3, 28.0)], 0.2); via("EXP_SDA", 13.95, 26.8); t("EXP_SDA", [(13.95, 26.8), (14.3, 27.3), (14.3, 28.0)], 0.2)
    t("EXP_SDA", dn([(13.2, 32.125), (13.15, 33.1)]), 0.25); t("EXP_SCL", dn([(14.45, 32.125), (14.5, 33.1)]), 0.25)
    t("EXP_RX", dn([(13.8, 34.0), (13.4, 34.5), (13.2, 34.95)]), 0.25); t("EXP_TX", dn([(15.15, 34.0), (14.7, 34.5), (14.45, 34.95)]), 0.25)
    t("X_SDA", dn([(7.4, 29.35), (10.4, 29.35), (10.95, 29.9), (11.2, 30.2), (11.95, 30.5), (13.2, 30.475)]), 0.2)
    t("X_SCL", dn([(7.4, 30.35), (10.6, 30.35), (10.9, 30.65), (11.15, 30.9), (11.15, 31.3), (13.8, 31.3), (14.2, 30.9), (14.45, 30.55), (15.7, 30.525)]), 0.2)
    t("X_TX", dn([(7.4, 35.85), (10.9, 35.85), (11.2, 35.775), (13.75, 35.775), (14.15, 36.175), (14.45, 36.55), (15.7, 36.55)]), 0.2)
    t("X_RX", dn([(7.4, 36.85), (10.9, 36.85), (11.5, 36.6), (11.95, 36.55), (13.2, 36.6)]), 0.2)
    t("GND", dn([(11.95, 32.075), (11.95, 35.0)]), 0.3); via("GND", 11.95, 41.55)                                      # the two capacitors of each outer column share a via
    t("GND", dn([(15.7, 32.075), (15.85, 33.4), (15.85, 34.6), (15.7, 35.0)]), 0.3); via("GND", 15.85, 41.4)
    t("GND", [(7.4, 35.35), (7.4, 34.3)], 0.4); via("GND", 7.4, 34.3)                                                  # pin 1 of J3
    t("GND", dn([(7.4, 33.85), (8.55, 33.25), (9.3, 32.85)]), 0.3); via("GND", 8.55, 41.25)                              # pin 1 of J4 and the tabs between the sockets
    t("GND", [(10.5, 34.0), (10.5, 32.9)], 0.3); via("GND", 10.5, 32.9)                                                # upper tab of J3
    t("GND", dn([(10.5, 38.15), (11.25, 38.15)]), 0.3); via("GND", 11.25, 46.15)                                         # lower tab of J4
    # 3.3 V for the sockets: from the module's 22 uF capacitor down to J3 pin 2 (the last part under the socket's body), and on the bottom layer on to J4
    t("+3V3", [(9.0, 24.9), (8.6, 25.3), (8.6, 36.35), (7.4, 36.35)], 0.3); t("+3V3", [(8.6, 36.35), (9.35, 36.35)], 0.3); via("+3V3", 9.35, 36.35)
    t("+3V3", [(9.35, 36.35), (9.35, 42.85)], 0.3, BOT); via("+3V3", 9.35, 42.85); t("+3V3", [(9.35, 42.85), (7.4, 42.85)], 0.3)
def nets_at(x, y):
    """net (without the leading slash) of the pad at this point"""
    for sh in r.shapes:
        if sh.kind == 'rect' and sh.a[0] <= OX + x <= sh.a[2] and sh.a[1] <= OY + y <= sh.a[3] and pcbnew.F_Cu in sh.layers: return sh.net.lstrip("/")
    raise KeyError((x, y))
usb_section(); module_section(); codec_section(); lanes_section(); buck_section(); converter_section(); power_section(); radio_section(); expansion_section()
print("hand-placed sections done")

# ---------------------------------------------------------------- grid router
pad = r.pad
r.keepouts.append((TOP, box(6.3, 2.45, 24.35, 18.15)))                # no top-layer tracks and no vias under the radio module
for z in ((24.2, 24.9, 29.4, 30.5), (33.0, 23.5, 38.4, 27.7), (41.2, 24.1, 50.7, 29.2), (41.2, 29.0, 43.3, 35.1), (47.7, 31.9, 49.6, 35.5)):
    r.keepouts.append((TOP, box(*z)))                                 # copper areas of the converter and the eFuse (build_pcb.py): nothing else goes through them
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
print("codec, bus, supply: %.0f s, failures %d" % (time.time() - t0, len(r.log)))
# everything else, short nets first
def span(n):
    ps = nets[n]; return (max(p.a[2] for p in ps) - min(p.a[0] for p in ps)) + (max(p.a[3] for p in ps) - min(p.a[1] for p in ps))
HAND = ["VBUS_USB", "VBUS_F", "VIN_RAD", "VRAD", "RAD_SW", "RAD_OUT", "REG_SW", "REG_BOOT", "REG_VCC", "REG_FB", "VSET", "VSENSE", "PD_CFG", "CC1", "CC2", "ILM", "DVDT", "OVLO", "PWR_EN", "EFUSE_FLT", "PTT", "PTT2", "RADIO_URX", "ISENSE", "EN", "BOOT", "VIN_BUCK", "BUCK_SW", "BUCK_BST",
        "RADIO-MIC", "RADIO-PTT1", "RADIO-PTT2", "RADIO-TX", "RADIO-SPK", "K_MIC", "K_PTT", "K_PTT2", "K_TX", "K_SPK", "Q1_B", "Q1_C", "LED_WIFI", "LED_RADIO", "LED_RX", "LED_TX",
        "EXP_TX", "EXP_SCL", "EXP_RX", "EXP_SDA", "X_SDA", "X_SCL", "X_TX", "X_RX", "BUCK_FB"] + [d[0] + "_A" for d in D.LEDS]
DONE = {N(n) for n in HAND + ["+3V3", "+3V3A", "DACVREF", "ADCVREF", "VMID", "MIC_N", "MIC_P", "CODEC_OUT", "MCLK_R", "BCLK_R", "I2S_DIN", "I2S_LRCK", "I2S_DOUT", "I2C_SCL", "I2C_SDA",
                         "I2S_MCLK", "I2S_BCLK", "USB_DN", "USB_DP", "GND"]}
WIDTH = {}
for n in sorted([n for n in nets if n not in DONE and len(nets[n]) > 1], key=lambda n: (span(n), n)): r.route_net(n, WIDTH.get(n, 0.25))
print("signals: %.0f s, failures %d" % (time.time() - t0, len(r.log)))
# ground: every remaining single-layer ground pad gets a via to the ground plane
SKIP = {("U5", "5"), ("U5", "10"), ("U5", "20"), ("U5", "21"), ("U1", "1"), ("U1", "40"), ("U1", "41"), ("C56", "1"), ("C55", "1"), ("U6", "2"), ("U4", "4"), ("C51", "2"),
        ("U7", "11"), ("R87", "2"), ("U10", "1"), ("U10", "9"), ("C100", "2"), ("C101", "2"), ("C102", "2"), ("C104", "2"), ("C105", "2"), ("C106", "2"), ("C107", "2"), ("C108", "2"), ("R81", "2"),
        ("J5", "3"), ("J3", "1"), ("J3", "MP"), ("J4", "1"), ("J4", "MP"), ("C90", "2"), ("C91", "2"), ("C92", "1"), ("C93", "1"), ("R61", "1"), ("U9", "8"), ("R53", "2"), ("C80", "2"), ("C81", "2"),
        ("Q1", "2"), ("R27", "1"), ("C37", "2"), ("C67", "1"), ("R43", "2")} | {(d[0], "1") for d in D.LEDS} | {(k[4][2], "2") for k in D.K1}
for p in nets["GND"]:
    if len(p.layers) == 1 and p.tag not in SKIP: r.drop_via("GND", *p.tag)
st = r.stitch("GND", pitch=2.5) + r.stitch("GND", pitch=1.3, margin=0.3, pad_margin=0.35, area=(OX + 9.5, OY + 21.0, OX + 51.4, OY + 38.6))      # closer around the converters
json.dump(st, open(os.path.splitext(sys.argv[2])[0] + ".stitch.json", "w")); print("stitching vias:", len(st))
print("total: %.0f s" % (time.time() - t0))
for l in r.log: print("  ", l)
pcbnew.SaveBoard(sys.argv[2], b)
