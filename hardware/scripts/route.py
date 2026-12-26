#!/usr/bin/python3
"""Brionix OmniPTT rev 8: route the board.   usage: route.py <unrouted.kicad_pcb> <routed.kicad_pcb>
What carries current or switches fast is laid by hand below, on top of the copper areas of design.py: the way from the USB socket through the fuse, the vias of the
radio supply, both converters and the current limit.  Everything else is the work of the router (router.py, rcore.c), and so are the ground vias next to the pads.
Then come second ground vias at the power parts and vias that stitch the ground areas together.
Coordinates are board millimetres, as in design.py.  finish.py checks the result with KiCad's own design-rule check."""
import sys, os, json, math, pcbnew
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
from router import Router, VIA, DRILL
from shapely.geometry import Point, LineString, Polygon, box
TOP, BOT = pcbnew.F_Cu, pcbnew.B_Cu
b = pcbnew.LoadBoard(sys.argv[1]); OX, OY = D.OX, D.OY
r = Router(b, [(OX + x, OY + y) for x, y in D.OUTLINE], (OX + D.EDGE, OY, OX + D.W, OY + D.H))
N = lambda n: n if n == "GND" else "/" + n
def t(net, pts, w, layer=TOP): r.track(N(net), [(OX + x, OY + y) for x, y in pts], w, layer)
def via(net, x, y): r.via(N(net), OX + x, OY + y)
# ---------------------------------------------------------------- laid by hand
IN2 = pcbnew.In2_Cu
# USB socket: the two pairs of supply pads go up to vias behind the socket, three and two.  Nothing of this net lies under the socket on the front; the areas of design.py
# join the two groups on the inner layer and carry the current on the back to the fuse
t("VBUS_USB", [(15.15, 25.8), (15.15, 24.85)], 0.5); t("VBUS_USB", [(14.6, 24.85), (15.15, 24.85), (15.7, 24.6)], 0.5)
for x, y in ((14.6, 24.85), (15.15, 24.85), (15.7, 24.6)): via("VBUS_USB", x, y)
t("VBUS_USB", [(19.95, 25.8), (19.95, 24.85), (20.5, 24.85)], 0.5)
for x in (19.95, 20.5): via("VBUS_USB", x, 24.85)
# from layer to layer in the areas of the radio supply
for x in (22.75, 23.4):
    for y in (24.75, 25.35): via("VBUS_F", x, y)
for y in (22.45, 23.05): via("VIN_RAD", 26.2, y)
for x, y in ((28.9, 15.12), (29.5, 15.12), (30.1, 15.12), (28.6, 15.9), (28.6, 16.55), (28.6, 17.2)): via("RAD_SW", x, y)
via("RAD_OUT", 24.5, 24.9); t("RAD_OUT", [(24.5, 24.9), (25.3, 24.9)], 0.5)
via("GND", 21.5, 8.25); via("GND", 21.5, 8.95)                                                                # in the ground pad of the codec
for y in (14.2, 15.0, 15.8): via("GND", 45.15, y)                                                                # in the land of the 2.5 mm plug's sleeve: the radio's audio ground
# audio to the radio's microphone input: from the codec's coupling capacitor along the row of capacitors, between the pads of the output bead and through the
# board; on the inner layer it passes the radio converter under that chip's ground pad, between its two rows of cooling vias, and comes up at the divider in the
# row under the terminal.  At line level until there, and not under a coil, a switch node or an input capacitor
t("TXA", [(22.4, 13.6), (22.4, 14.2), (22.7, 14.5), (26.9, 14.5), (27.8, 15.4), (27.8, 17.9)], 0.2, BOT); via("TXA", 27.8, 17.9)
t("TXA", [(27.8, 17.9), (28.2, 18.3), (29.875, 18.3), (30.175, 18.6), (30.175, 24.8), (28.75, 26.225), (28.75, 27.05)], 0.2, IN2); via("TXA", 28.75, 27.05)
t("TXA", [(28.75, 27.05), (28.75, 25.7)], 0.2, BOT)
# current measurement: from its filter capacitor at the module's pin through the board and along the back to the resistor at the eFuse, south of the audio line's via
t("ISENSE", [(27.0, 16.6), (27.0, 18.1)], 0.2); via("ISENSE", 27.0, 18.1); t("ISENSE", [(27.0, 18.1), (27.35, 18.45), (29.7, 18.45)], 0.2, BOT)
# the radio's loudspeaker line: from its land under the last output capacitor through the board, then on the inner layer between the coil and the plug lands down to
# the terminal; the filter beside the land hangs on the via.  Not under the coil and not under the switch node
t("K_SPK", [(46.6, 16.6), (45.2, 16.6), (44.5, 15.9), (42.55, 15.85)], 0.2); via("K_SPK", 42.55, 15.85)
t("K_SPK", [(42.55, 15.85), (43.3, 16.6), (44.2, 17.5), (44.2, 26.3), (43.45, 27.05), (36.1, 27.05), (35.7, 27.7)], 0.2, IN2)
# supply of the 3.3 V converter, last part: from the divider of the USB voltage up the back, through the board beside the codec, 0.8 mm wide on the inner layer
# (under the codec's ground pad) and on the front past the test pad to the bead
t("VBUS_F", [(15.95, 14.05), (17.6, 12.4), (17.6, 11.25), (18.95, 9.9)], 0.5, BOT); via("VBUS_F", 18.95, 9.9)
t("VBUS_F", [(18.95, 9.9), (18.95, 9.55), (23.0, 5.5), (26.65, 5.5), (26.85, 5.3)], 0.8, IN2); via("VBUS_F", 26.85, 5.3)
t("VBUS_F", [(26.85, 5.3), (27.5, 4.65), (29.6, 4.65)], 0.5)
# converter of the radio supply: ground vias right at its ground pin (the second input capacitor has its ground end under them on the back), boot capacitor and internal supply
for x in (26.75, 27.4, 28.05): via("GND", x, 19.05); t("GND", [(x, 19.05), (x, 19.9)], 0.4); t("GND", [(x, 19.05), (x, 19.9)], 0.4, BOT)
t("REG_BOOT", [(32.875, 21.165), (34.525, 21.305)], 0.3); t("REG_VCC", [(32.875, 22.435), (34.525, 22.5)], 0.3)
# current limit of the eFuse: the resistor stands below its pin; a via takes the line to the filter on the back.  A ground via right at the eFuse's ground pin
t("ILM", [(32.125, 16.7), (32.125, 17.1), (32.5, 17.5), (32.5, 18.0)], 0.2); t("ILM", [(32.7, 18.0), (33.2, 17.5), (33.3, 17.5)], 0.2); via("ILM", 33.3, 17.5)
via("GND", 31.675, 17.45); t("GND", [(31.675, 16.8), (31.675, 17.45)], 0.25)
via("GND", 35.05, 18.35); t("GND", [(34.2, 18.35), (35.05, 18.35)], 0.4)
# 3.3 V converter (arrangement of rev 2): input capacitors, switch node and boot capacitor as short as the parts allow, feedback away from the switch node
t("VIN_BUCK", [(37.9, 6.2), (37.9, 4.45)], 0.5); t("VIN_BUCK", [(38.037, 8.75), (38.037, 6.25)], 0.4)
t("GND", [(35.9, 6.2), (35.9, 4.45)], 0.5); t("GND", [(35.763, 7.8), (35.763, 6.2)], 0.4)
t("BUCK_SW", [(35.763, 8.75), (33.85, 8.75)], 0.5); t("BUCK_SW", [(35.425, 12.375), (33.85, 12.375), (33.85, 10.25)], 0.3); t("BUCK_BST", [(35.763, 9.7), (35.763, 10.1), (35.5, 10.6)], 0.3)
t("BUCK_FB", [(38.037, 9.7), (38.04, 10.8)], 0.25); t("BUCK_FB", [(36.8, 10.85), (38.04, 10.8)], 0.25); t("BUCK_FB", [(38.04, 10.8), (38.4, 11.15), (38.7, 11.6), (39.1, 12.3), (39.35, 12.45)], 0.2)
t("+3V3", [(30.15, 7.65), (28.75, 7.65)], 0.6); t("+3V3", [(30.15, 9.85), (28.75, 9.85)], 0.6); via("+3V3", 28.75, 8.75); t("+3V3", [(28.75, 7.65), (28.75, 9.85)], 0.5)
for x in (29.8, 30.5):                                                                                        # from the coil down to the 3.3 V area
    for y, y1 in ((6.35, 7.0), (11.15, 10.5)): via("+3V3", x, y); t("+3V3", [(x, y), (x, y1)], 0.5)
# no tracks on the back where the ribs of the case touch the board, none on either side under the posts at the screws, none on the top layer under the two coils and
# none on the inner layer under either coil (under the left half of the 3.3 V coil lies the 3.3 V area); under the shell of the USB socket the top layer carries ground only
rect = lambda x0, y0, x1, y1: [(OX + x0, OY + y0), (OX + x1, OY + y0), (OX + x1, OY + y1), (OX + x0, OY + y1)]
for z in ((6.3, 0, 45.4, 0.95), (6.3, 0, 7.25, 26.0), (44.5, 5.8, 45.4, 9.5), (23.9, 31.05, 48.5, 32), (46.3, 20.7, 48.9, 23.1)): r.keepouts.append((4, rect(*z), 0, -10))
for x, y in D.HOLES: r.keepouts.append((7, [(OX + x + 2.8 * math.cos(k * math.pi / 8), OY + y + 2.8 * math.sin(k * math.pi / 8)) for k in range(16)], 0, -10))
for z in ((36.2, 18.5, 43.4, 25.1), (29.5, 6.2, 34.5, 11.3)): r.keepouts.append((1, rect(*z), 0, -10))
r.keepouts.append((2, rect(36.15, 18.35, 43.25, 25.05), 0, -10))
r.keepouts.append((2, rect(31.3, 6.2, 34.5, 11.3), 0, -10))
r.keepouts.append((4, rect(29.5, 9.85, 34.5, 11.3), 0, -10))                           # on the back the lower third under the 3.3 V coil stays free as well; the PTT stage stands under the rest
r.keepouts.append((1, rect(13.8, 27.15, 21.3, 32.0)))                               # from the locating pegs forward; the bridge between the two D- pads lies behind them, as on the AIOC

# ---------------------------------------------------------------- the router
WIDTH = {"VIN_BUCK": 0.5, "VBUS_USB": 0.5, "RAD_SW": 0.5, "RAD_OUT": 0.5, "+3V3": 0.3, "+3V3A": 0.3, "GND": 0.3, "VBUS_F": 0.3}
def width(net, ref, pad):
    n = net.lstrip("/"); w = WIDTH.get(n, 0.2)
    if n == "VBUS_F": w = {"FB3": 0.5, "R85": 0.2}.get(ref, 0.3)                 # to the 3.3 V converter; to the divider that measures it
    return 0.2 if ref in ("U5", "U9", "J1") else w                              # fine-pitch pads
r.viapads |= {("J5", "3"), ("U7", "11"), ("U5", "21"), ("U10", "9"), ("U1", "41")}      # vias allowed: the plug's ground land and the pads under the chips
area = [i for i in r.items() if i["ref"] == "area" and i["net"] == "/+3V3"][0]
r.order = 0                                                                      # of the seven orders, this one gave the shortest tracks and the fewest vias (rev 8; rev 7 used order 2)
if r.run(width, {"GND": None, "/+3V3": area}): sys.exit("the router did not finish")

# ---------------------------------------------------------------- more ground vias: where they may stand
items = [i for i in r.items()]; edge = LineString([(OX + x, OY + y) for x, y in D.OUTLINE + D.OUTLINE[:1]]); R = VIA / 2
board = Polygon([(OX + x, OY + y) for x, y in D.OUTLINE]); placed = []
def free(x, y, gap=0.2, net="GND"):
    p = Point(x, y)
    if not board.contains(p) or edge.distance(p) < 0.4 + R: return False
    for i in items:
        b0 = i["sh"].bounds
        if x < b0[0] - 1 or x > b0[2] + 1 or y < b0[1] - 1 or y > b0[3] + 1: continue
        d = i["sh"].distance(p)
        if i["npth"]:
            if d < 0.25 + R: return False
            continue
        if i["net"] != net and d < gap + R: return False
        if i["ref"] not in ("track", "area", "via") and d < R + 0.05: return False
        if i["hole"]:
            h = i["hole"]
            if LineString([h[:2], (h[2] + 1e-6, h[3])]).distance(p) - h[4] < 0.25 + DRILL / 2: return False
    return True
def add(x, y, net="GND"):
    r.via(net, x, y); items.append(dict(net=net, lay=7, sh=Point(x, y).buffer(R), ref="via", pad="", hole=(x, y, x, y, DRILL / 2), npth=False, smd=False, through=True))
    if net == "GND": placed.append((round(x, 3), round(y, 3)))
def clear(line, layers, net, gap=0.16):                                        # may this piece of track lie here?
    return all(i["net"] == net or not (i["lay"] & layers) or i["sh"].distance(line) >= gap for i in items if i["lay"]) and all(LineString([i["hole"][:2], (i["hole"][2] + 1e-6, i["hole"][3])]).distance(line) - i["hole"][4] >= 0.25 for i in items if i["npth"])
# a second via at the capacitors and the diode that carry the ripple current of the two converters, and at the module's supply
SECOND = [(p, "GND") for p in ("C50", "C51", "C53", "C54", "C41", "C81", "C100", "C101", "C102", "C104", "C105", "C106", "C107", "D11", "C55")] + [("U1", "/+3V3"), ("C55", "/+3V3")]
inside = Polygon(area["n"]).buffer(-0.3)
second = []
for ref, net in SECOND:
    for q in [i for i in items if i["ref"] == ref and i["net"] == net and i["smd"] and not (ref == "U1" and i["pad"] == "41")]:
        x, y, hx, hy = q["n"]; best = None
        for k in range(72):
            a = k * math.pi / 36
            for d in (0.32, 0.4, 0.5, 0.65, 0.8):
                px, py = x + max(-hx, min(hx, math.cos(a) * 9)) + math.cos(a) * d, y + max(-hy, min(hy, math.sin(a) * 9)) + math.sin(a) * d
                px, py = round(px / 0.05) * 0.05, round(py / 0.05) * 0.05; p = Point(px, py); s = q["sh"].distance(p)
                if s < R + 0.05 or s > 0.9 or not free(px, py, 0.16, net) or (net != "GND" and not inside.contains(p)): continue
                start = (max(x - hx + 0.15, min(x + hx - 0.15, px)), max(y - hy + 0.15, min(y + hy - 0.15, py)))
                if not clear(LineString([start, (px, py)]).buffer(0.2), q["lay"], net): continue
                m = min([i["sh"].centroid.distance(p) for i in items if i["ref"] == "via" and i["net"] == net] or [3]); c = s - 0.3 * min(m, 1.5)
                if m > 0.6 and (best is None or c < best[0]): best = (c, px, py, start)
        if best:
            _, px, py, start = best; add(px, py, net); second.append(ref); lay = TOP if q["lay"] == 1 else BOT
            r.track(net, [start, (px, py)], 0.4, lay); items.append(dict(net=net, lay=q["lay"], sh=LineString([start, (px, py)]).buffer(0.2), ref="track", pad="", hole=None, npth=False, smd=False, through=False))
text = [box(OX + x - w, OY + y - h, OX + x + w, OY + y + h) for x, y, w, h in [(x, y, *((0.45 * s * f * len(q) + 0.2, 0.5 * s + 0.35) if not a else (0.5 * s + 0.35, 0.45 * s * f * len(q) + 0.2))) for _, q, x, y, s, a, f in D.TEXT]]
add(OX + 20.85, OY + 30.5)                                                       # ground beside the socket's shell tab, between the fuse's output and the edge
# stitching: along the edges and over the board, wherever the ground areas of all layers can be joined
nsec = len(placed)
cand = []; P = [(OX + x, OY + y) for x, y in D.OUTLINE]; inner = board.buffer(-0.7).exterior
cand += [inner.interpolate(s).coords[0] for s in [k * 0.5 for k in range(int(inner.length / 0.5))]]
cand += [(OX + D.EDGE + 0.5 * i, OY + 0.5 * k) for k in range(1, int(2 * D.H)) for i in range(1, int(2 * (D.W - D.EDGE)))]
n = 0
for k, (x, y) in enumerate(cand):
    x, y = round(x / 0.05) * 0.05, round(y / 0.05) * 0.05; far = 2.2
    if any(i["ref"] == "via" and i["net"] == "GND" and i["sh"].centroid.distance(Point(x, y)) < far for i in items) or any(q.contains(Point(x, y)) for q in text) or not free(x, y, 0.25): continue
    add(x, y); n += 1
json.dump(placed[nsec:], open(os.path.splitext(sys.argv[2])[0] + ".stitch.json", "w"))
print("ground vias: second ones at %s; %d for stitching" % (" ".join(second), n))
pcbnew.SaveBoard(sys.argv[2], b)
