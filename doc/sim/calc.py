#!/usr/bin/python3
"""Brionix OmniPTT rev 8: the design calculations as a script, so that every number in ../design-calculations.md can be
reproduced.  No simulator needed.  Sources of the part data are named in the document."""
import math

def line(name, value): print("  %-58s %s" % (name, value))

print("Converter of the radio supply LMR33630A (U10: 400 kHz, 3 A), voltage set by a filtered PWM signal")
VREF, DREF, V33 = 1.0, 0.015, 3.31                                 # reference and its tolerance; 3.3 V rail
R80, R81, R82, R83, C108 = 39e3, 10e3, 330.0, 4.7e3, 10e-6 * 0.75  # C108: what is left of 10 uF / 10 V at 1 to 3 V
RSET = R82 + R83
def vout(vdac, rt=R80, rb=R81, rd=RSET, ref=VREF): return ref * (1 + rt / rb + rt / rd) - vdac * rt / rd
def duty(v): return (vout(0) - v) / (V33 * R80 / RSET)
line("output voltage at a duty cycle of 0 % / with the pin open", "%.2f V / %.2f V" % (vout(0), VREF * (1 + R80 / R81)))
par = 1 / (1 / R80 + 1 / R81)
line("feedback pin with the setting high all the time", "%.2f V: above the 1 V reference, the converter stands still" % (V33 * par / (RSET + par)))
for v in (5.0, 8.3, 12.5): line("  %.1f V" % v, "duty cycle %.1f %%, %d of 1024" % (100 * duty(v), round(1024 * duty(v))))
line("one step of 1/1024", "%.0f mV" % (1e3 * V33 / 1024 * R80 / RSET))
def corners(v):
    d = duty(v); lo, hi, sq = 1e9, 0, 0
    for m in range(32):
        x = vout(d * V33 * (1 + (1 if m & 1 else -1) * 0.025), R80 * (1 + (1 if m & 2 else -1) * 0.01), R81 * (1 + (1 if m & 4 else -1) * 0.01), RSET * (1 + (1 if m & 8 else -1) * 0.01), VREF * (1 + (1 if m & 16 else -1) * DREF))
        lo, hi = min(lo, x), max(hi, x)
    for k in range(5):
        e = [0.0] * 5; e[k] = (0.025, 0.01, 0.01, 0.01, DREF)[k]
        sq += (vout(d * V33 * (1 + e[0]), R80 * (1 + e[1]), R81 * (1 + e[2]), RSET * (1 + e[3]), VREF * (1 + e[4])) - v) ** 2
    return lo, hi, math.sqrt(sq)
for v in (5.0, 8.3, 12.5): line("  set to %.1f V, before the correction by measurement" % v, "%.2f to %.2f V with every part at its worst, +-%.2f V as root sum of squares" % corners(v))
line("highest voltage the resistors allow (duty cycle 0)", "%.2f to %.2f V" % corners(vout(0))[:2])
rp, fpwm = 1 / (1 / R82 + 1 / R83), 78125.0
line("filter of the setting", "time constant %.1f ms, corner %.0f Hz" % (1e3 * rp * C108, 1 / (2 * math.pi * rp * C108)))
for v in (5.0, 8.3, 12.5):
    a = 2 * V33 / math.pi * math.sin(math.pi * duty(v)) / (2 * math.pi * fpwm * rp * C108)
    line("  ripple of the PWM at %.1f V" % v, "%.1f mV on the filter; %.0f mV peak to peak at the output if the converter followed it completely" % (1e3 * a, 2e3 * a * R80 / R83))
L2, FS, RHS, RLS, DCR = 10e-6, 400e3, 0.095, 0.066, 0.067
line("smallest coil allowed (data sheet: 0.28 x Vout / f)", "%.1f uH at 5 V, %.1f uH at 8.3 V, %.1f uH at 12.5 V; L2 is 10 uH +-20 %%" % tuple(0.28 * v / FS * 1e6 for v in (5, 8.3, 12.5)))
for vin, vo, io in ((9, 5.0, 2), (15, 5.0, 2), (15, 8.3, 0.4), (15, 8.3, 2), (15, 8.3, 3), (20, 8.3, 3), (15, 12.0, 2), (20, 12.0, 3)):
    d = vo / vin; di = vo * (1 - d) / (L2 * FS); i2 = io ** 2 + di ** 2 / 12
    chip = i2 * (RHS * d + RLS * (1 - d)) + 0.5 * vin * io * 12e-9 * FS + 0.5 * 180e-12 * vin ** 2 * FS + 0.03; coil = i2 * DCR; pin = vo * io + chip + coil
    line("  %2.0f V to %4.1f V at %.1f A" % (vin, vo, io), "ripple %.2f A, peak %.2f A (limit 3.85 to 5.05 A, coil 5.5 A); chip %.2f W, coil %.2f W, %.0f %%; input %.2f A" % (di, io + di / 2, chip, coil, 100 * vo * io / pin, pin / vin))
line("input capacitors: ripple current at 8.3 V, 3 A from 15 V", "%.1f A for two 10 uF; voltage ripple %.2f V with about 5 uF left of each" % (3 * math.sqrt(8.3 / 15 * (1 - 8.3 / 15)), 3 * 8.3 / 15 * (1 - 8.3 / 15) / (FS * 10e-6)))
print("  output capacitors: what is left of 3 x 22 uF / 25 V and 10 uF / 50 V, and the gain of the loop against the data sheet's own examples")
acdiv = (1 / (1 / R81 + 1 / RSET)) / (R80 + 1 / (1 / R81 + 1 / RSET))
for vo, c in ((5.0, 67e-6), (8.3, 51e-6), (12.5, 36e-6)):
    line("    at %.1f V about %.0f uF (assumed)" % (vo, c * 1e6), "divider 1/%.1f; divider / capacitance = %.0f; data sheet: 3790 (3.3 V, 80 uF), 2780 (5 V, 72 uF), 1390 (12 V, 60 uF)" % (1 / acdiv, acdiv / c))
line("  sag on a sudden step of 2 A", "about %.1f V for some 10 us (data sheet's example: 0.25 V at 5 V with a divider of 1/5)" % (0.25 * (1 / 5) / acdiv))
line("falling from 12.5 V to 5 V with the radio off", "%.1f s: 70 uF, emptied by R50 + R51 and R34 + R35 only" % (70e-6 * (1 / (1 / 14.2e3 + 1 / 110e3)) * math.log(12.5 / 5)))

print("\nCharger (firmware, supply.c): lowest voltage that is at least 1.8 V above the radio's and gives enough power")
rin, rconv = 0.315, RHS + DCR + 0.005
line("lost ahead of the converter at 3 A out, 8.3 V from 12 V", "%.2f V in cable (limit of the standard: 250 mOhm), socket, fuse, bead" % (rin * 3 * 8.3 / 0.94 / 11.3))
line("lost in the converter at 3 A and 98 % duty cycle", "%.2f V" % (3 * rconv + 0.02 * 10))
for v in (5.0, 8.3, 12.0, 12.5): line("  radio at %.1f V, 3 A" % v, "%.0f W from the charger, at %.1f V or more" % (v * 3 / 0.92 + 1, v + 1.8))

print("\neFuse TPS259470A (U9)")
RILM, G = 1000.0, (165e-6, 182e-6, 200e-6)                       # current-limit resistor, monitor gain min/typ/max (A per A)
ilim = 3334.0 / RILM
line("current limit 3334 / RILM", "%.2f A (%.2f to %.2f A at +-10 %%)" % (ilim, ilim * 0.9, ilim * 1.1))
line("fast trip at 201 % of the limit", "%.1f A" % (2.01 * ilim))
vpa = [g * RILM for g in G]
line("monitor voltage per ampere", "%.3f V/A (%.3f to %.3f)" % (vpa[1], vpa[0], vpa[2]))
line("monitor voltage at the limit / at the fast trip", "%.2f V / %.2f V (converter range 1.25 V)" % (vpa[1] * ilim, vpa[1] * 2.01 * ilim))
R47 = 100e3
line("limit resistor as fast changes see it (R53 || R47)", "%.0f Ohm: limit %.1f %% higher for about %.0f ms" % (RILM * R47 / (RILM + R47), 100 * (1 + RILM / R47) - 100, (R47 + RILM) * 100e-9 * 1e3))
Rt, Rb = 13e3, 1.2e3
for name, th in (("rising", (1.183, 1.20, 1.223)), ("falling", (1.076, 1.09, 1.116))):
    v = [t * (Rt + Rb) / Rb for t in th]
    line("over-voltage lock-out, %s (13k / 1.2k)" % name, "%.1f V (%.1f to %.1f V; with 1 %% resistors %.1f to %.1f V)" % (v[1], v[0], v[2], v[0] * 0.98, v[2] * 1.02))
for vin in (5.0, 8.3, 12.5, 13.1, 20.0): line("voltage at the OVLO pin at %.1f V in" % vin, "%.2f V" % (vin * Rb / (Rt + Rb)))
line("current in the divider at 5 V / 12.5 V", "%.2f mA / %.2f mA (%.0f mW in R50)" % (5e3 / (Rt + Rb), 12.5e3 / (Rt + Rb), 1e3 * (12.5 / (Rt + Rb)) ** 2 * Rt))
C = 10e3                                                         # pF
sr = 2000.0 / C                                                  # V/ms, typical (datasheet equation 4)
srs = (sr * 0.81 / 2.21, sr, sr * 3.82 / 2.21)                   # from the spread of the pin's charging current
for vo in (5.0, 8.3, 12.0): line("output slew rate with 10 nF", "%.2f V/ms (%.2f to %.2f): %.1f V in %.0f ms (%.0f to %.0f ms)" % (srs[1], srs[0], srs[2], vo, vo / srs[1], vo / srs[2], vo / srs[0]))
for cout in (470, 1000, 2200, 4700):
    i = [cout * 1e-6 * s * 1e3 for s in srs]; e = 0.5 * cout * 1e-6 * 144
    line("  charging %4d uF to 12 V" % cout, "%.2f A (max %.2f A), %.0f mJ in the eFuse, mean %.1f W for %.0f ms" % (i[1], i[2], e * 1e3, e / (12 / srs[1] * 1e-3), 12 / srs[1]))
for ron, name in ((0.0282, "typ"), (0.045, "max")):
    for i in (1.5, 2.0, 3.0): line("loss at %.1f A, on-resistance %s" % (i, name), "%.0f mW, %.0f mV; junction about %.0f K above the board" % (1e3 * i * i * ron, 1e3 * i * ron, i * i * ron * 74.5))
line("power while limiting into a short circuit at 12.5 V", "%.0f W: thermal shutdown within milliseconds" % (12.5 * ilim))

print("\nVoltage lost between the output capacitors, where it is measured, and the radio (resistances in mOhm)")
path = [("copper to the eFuse", 2.1), ("eFuse (28.2 typ, 45 max)", 28.2), ("copper to the bead, through the board", 1.2), ("bead FB10", 20), ("copper to the terminal", 3.3),
        ("ground return on the board", 0.6), ("screw terminal, two contacts", 10)]              # the copper: worked out from the board file by paths.py, at 60 degrees
tot = sum(r for _, r in path)
for n, r in path: line(n, "%5.1f" % r)
for i in (0.4, 1.5, 3.0): line("at %.1f A" % i, "%.2f V" % (tot * i / 1e3))
line("heat on the board at 2 A / 3 A, 8.3 V from 15 V", "%.1f W / %.1f W in converter, coil, eFuse, beads, fuse and tracks, and 0.6 W for the rest of the board" % tuple(
    (lambda io: (lambda i2: i2 * (RHS * .553 + RLS * .447 + DCR) + 0.5 * 15 * io * 12e-9 * FS + 0.04 + (io ** 2) * (tot - 10) / 1e3 + (io * 8.3 / 15 / 0.94) ** 2 * 0.045)(io ** 2 + 0.93 ** 2 / 12))(io) for io in (2.0, 3.0)))

print("\nHeat in the closed case, when a state lasts for an hour or more (a rough estimate with one temperature for the board and one for the case)")
def heat(name, case, board, gap_below, gap_above, watts):
    """case: outside in mm; board: area of one side in cm2; gaps in mm between board or parts and the plastic"""
    a, b, c = case; surf = 2 * (a * b + b * c + a * c) * 1e-6; g_room = 10 * surf                             # 10 W per m2 and K: natural convection and radiation
    g_in = board * 1e-4 * ((0.028 / gap_below * 1e3 + 7) + (0.028 / gap_above * 1e3 + 7))                       # through the air in the gaps, and radiation
    line(name, "surface %.4f m2; case to room %.0f mW/K, board to case %.0f mW/K" % (surf, g_room * 1e3, g_in * 1e3))
    for what, w in watts: line("  " + what + ", %.1f W" % w, "case %.0f K above the room, board another %.0f K; %.0f K if cable and terminal carry off 15 mW/K" % (w / g_room, w / g_in, w / (1 / (1 / g_room + 1 / g_in) + 0.015)))
STATES = (("listening", 0.7), ("a third of the time transmitting at 2 A", 1.0), ("transmitting at 2 A without a pause", 1.6), ("transmitting at 3 A without a pause", 2.8))
heat("rev 7 and 8: 54.1 x 36.0 x 12.2 mm", (54.1, 36.0, 12.2), 13.6, 2.4, 3.0, STATES)
heat("rev 6: 62.7 x 51.0 x 12.2 mm, for comparison", (62.7, 51.0, 12.2), 23.5, 3.0, 3.0, STATES)
CAP = 13.0                                                         # J/K: board, module, coils and terminal, about 15 g
line("one transmission of 120 s at 2 A / 3 A", "the board gets %.0f K / %.0f K warmer than while listening" % tuple((w - 0.7) / 0.045 * (1 - math.exp(-120 * 0.045 / CAP)) for w in (1.6, 2.8)))

print("\nMeasurements")
adc = 0.020                                                       # assumed error of the processor's converter after calibration, V
line("radio and USB voltage: dividers 100k / 10k", "8.3 V -> %.3f V, 20 V -> %.3f V at the pin; ranges end at %.1f V and %.0f V" % (8.3 / 11.0, 20 / 11.0, 1.75 * 11, 3.1 * 11))
for v in (5.0, 8.3, 12.5): line("  error at %.1f V (2 %% divider, %d mV converter)" % (v, adc * 1e3), "+-%.2f V if both are at their worst" % (v * 0.02 + adc * 11))
for i in (0.1, 0.55, 1.5, 3.0):
    gain = 0.10 if i < 1 else 0.06
    line("radio current: error at %.2f A" % i, "+-%.2f A (monitor +-%d %%, resistor 1 %%, converter %d mV)" % (i * (gain + 0.01) + adc / vpa[1], gain * 100, adc * 1e3))
line("radio current: step of the converter", "%.1f mA" % (1.25 / 4095 / vpa[1] * 1e3))
line("radio current: filter R47 x C73", "%.0f ms" % (R47 * 100e-9 * 1e3))

print("\n3.3 V converter AP63200 (adjustable, 500 kHz; L1 6.8 uH; R60 4.7 k, R61 1.5 k, C82 1 nF)")
VREF, R60, R61, C82, L1, FSW = 0.8, 4.7e3, 1.5e3, 1e-9, 6.8e-6, 500e3; pi, log10 = math.pi, math.log10
vout = VREF * (1 + R60 / R61)
lo, hi = VREF * 0.99 * (1 + R60 * 0.99 / (R61 * 1.01)), VREF * 1.01 * (1 + R60 * 1.01 / (R61 * 0.99))
line("output voltage", "%.2f V, between %.2f and %.2f V with 1 %% resistors and 1 %% reference; divider current %.2f mA" % (vout, lo, hi, 1e3 * vout / (R60 + R61)))
line("phase lead of C82", "zero at %.0f kHz, pole at %.0f kHz" % (1e-3 / (2 * pi * R60 * C82), 1e-3 / (2 * pi * C82 * R60 * R61 / (R60 + R61))))
for vin in (5.0, 9.0, 15.0, 20.0):
    d = vout / vin; rip = vout * (1 - d) / (L1 * FSW)
    line("at %4.1f V in" % vin, "ripple current %.2f A, peak %.2f A at 0.4 A load, %.2f A with 0.15 A more on the sockets (saturation 3.4 A); input %.0f mA at 0.17 A load, 85 %%" % (rip, 0.4 + rip / 2, 0.55 + rip / 2, 1e3 * vout * 0.17 / (0.85 * vin)))
line("output ripple at 15 V (37 uF effective)", "%.1f mV" % (1e3 * vout * (1 - vout / 15) / (L1 * FSW) / (8 * FSW * 37e-6)))
print("\nExpansion sockets (470 Ohm in series, 100 pF to ground at the socket)")
RS, CS = 470.0, 100e-12
line("corner frequency of the RC", "%.1f MHz; time constant %.0f ns" % (1e-6 / (2 * pi * RS * CS), RS * CS * 1e9))
for f in (145e6, 435e6):
    xc = 1 / (2 * pi * f * CS)
    line("at %.0f MHz" % (f / 1e6), "100 pF is %.1f Ohm: a 100 Ohm source is divided by %.0f (%.0f dB), and the resistor against 5 pF pin capacitance by a further %.1f" % (xc, (100 + xc) / xc, 20 * log10((100 + xc) / xc), abs(complex(RS, -1 / (2 * pi * f * 5e-12))) / (1 / (2 * pi * f * 5e-12))))
line("I2C low level through the resistor", "%.2f V with 2.2 k pull-up on the device, %.2f V with 4.7 k (limit 0.99 V)" % (3.3 * RS / (RS + 2200), 3.3 * RS / (RS + 4700)))
line("output shorted to ground or to 3.3 V", "%.0f mA through the resistor" % (3.3 / RS * 1e3))
line("serial data: rise time is 10 % of a bit at", "%.0f kbit/s (rise time 2.2 RC = %.0f ns)" % (0.1 / (2.2 * RS * CS) / 1e3, 2.2 * RS * CS * 1e9))

print("\nLights (3.3 V supply)")
for name, vf, r in (("green InGaN, WIFI and RX, 470 Ohm", (2.6, 2.85, 3.05), 470), ("green InGaN, PWR, 1.5 kOhm", (2.55, 2.75, 2.95), 1500), ("red and yellow, 1.5 kOhm", (1.8, 1.9, 2.1), 1500)):
    i = [(3.3 - v) / r * 1e3 for v in vf]
    line(name, "%.2f mA (%.2f to %.2f mA for a forward voltage of %.2f to %.2f V at this current)" % (i[1], i[2], i[0], vf[0], vf[2]))

print("\nPTT stage and serial data to the radio (Q1 MMBT3904, R11 1.5k, R27 100k, R13 22 Ohm)")
line("base current", "%.2f mA" % ((3.3 - 0.7) / 1.5))
cl = 100e-12 + 100e-12 + 100e-12                                  # two filter capacitors and about 1 m of cable
for rpu in (4.7e3, 10e3, 47e3, 100e3):
    tau = rpu * cl; t50 = 0.69 * tau
    line("radio's pull-up %5.1f kOhm: line rises in" % (rpu / 1e3), "%.1f us to half; share of a bit: %.0f %% at 9600 Bd, %.0f %% at 38400 Bd" % (t50 * 1e6, 100 * t50 * 9600, 100 * t50 * 38400))
line("longest low time of one byte (start bit and eight zeros)", "%.2f ms at 9600 Bd" % (9 / 9600 * 1e3))

print("\nSecond PTT stage (Q2 MMBT3904, R10 1.5k, R28 100k, R12 470 Ohm, bead 0.5 Ohm): the tip of the 3.5 mm plug")
ib = (3.3 - 0.7) / 1.5e3
def second_ptt(r12):
    """keying a line that the radio pulls up, and what happens at a radio whose tip carries a supply voltage instead"""
    rc = r12 + 0.5
    for vp, rp in ((3.3, 47e3), (3.3, 10e3), (3.3, 4.7e3), (3.3, 2.2e3), (3.3, 1e3), (5.0, 1e3)):
        i = (vp - 0.1) / (rp + rc); v = 0.1 + i * rc
        line("    line pulled up to %.1f V through %4.1f kOhm" % (vp, rp / 1e3), "%.2f mA, %.2f V left (%2.0f %% of the supply)" % (i * 1e3, v, 100 * v / vp))
    # The transistor's gain at 50 to 200 mA is 30 (lowest in the data sheet at 100 mA) to about 100: it lets through gain x base current at most.
    for vs, rs in ((3.3, 100), (3.3, 0), (5.0, 0), (8.4, 0)):
        worst_r = worst_q = 0; span = []
        for gain in (30, 60, 100):
            i = min((vs - 0.2) / (rs + rc), gain * ib); vce = max(vs - i * (rs + rc), 0.2)
            worst_r = max(worst_r, i * i * r12); worst_q = max(worst_q, vce * i); span.append(i * 1e3)
        line("    supply of %.1f V through %3d Ohm on the contact" % (vs, rs), "%s mA; R12 %3.0f mW (rated 100), Q2 %3.0f mW (rated 300)%s"
             % ("%.0f" % span[0] if span[0] == span[-1] else "%.0f to %.0f" % (min(span), max(span)), worst_r * 1e3, worst_q * 1e3, "" if worst_r <= 0.1 and worst_q <= 0.3 else "   <- overload"))
line("base current", "%.2f mA" % (ib * 1e3))
print("  with R12 = 470 Ohm (fitted):"); second_ptt(470)
print("  with R12 = 22 Ohm (as in the first stage and on the AIOC), for comparison:"); second_ptt(22)

print("\nAudio (as on rev 2)")
div = (1.5e3 * 6e3 / 7.5e3) / (10e3 + 1.5e3 * 6e3 / 7.5e3)
line("receive: division R40 / R41 with the codec's 6 kOhm", "%.3f (%.1f dB)" % (div, 20 * math.log10(div)))
for g in (0, 12, 18, 30): line("  speaker voltage that reaches full scale at %2d dB gain" % g, "%.1f V RMS" % (1.0 / div / 10 ** (g / 20)))
tx = (1.5e3 * 2.2e3 / 3.7e3) / (10e3 + 1.5e3 * 2.2e3 / 3.7e3)
line("transmit: division R42 / R43 into 2.2 kOhm", "%.3f (%.1f dB)" % (tx, 20 * math.log10(tx)))
