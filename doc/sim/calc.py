#!/usr/bin/python3
"""Brionix OmniPTT rev 5: the design calculations as a script, so that every number in ../design-calculations.md can be
reproduced.  No simulator needed.  Sources of the part data are named in the document."""
import math

def line(name, value): print("  %-58s %s" % (name, value))

print("eFuse TPS259470A (U9)")
RILM, G = 1200.0, (165e-6, 182e-6, 200e-6)                       # current-limit resistor, monitor gain min/typ/max (A per A)
ilim = 3334.0 / RILM
line("current limit 3334 / RILM", "%.2f A (%.2f to %.2f A at +-10 %%)" % (ilim, ilim * 0.9, ilim * 1.1))
line("fast trip at 201 % of the limit", "%.1f A" % (2.01 * ilim))
vpa = [g * RILM for g in G]
line("monitor voltage per ampere", "%.3f V/A (%.3f to %.3f)" % (vpa[1], vpa[0], vpa[2]))
line("monitor voltage at the limit / at the fast trip", "%.2f V / %.2f V (converter range 1.25 V)" % (vpa[1] * ilim, vpa[1] * 2.01 * ilim))
R47 = 100e3
line("limit resistor as fast changes see it (R53 || R47)", "%.0f Ohm: limit %.1f %% higher for about %.0f ms" % (RILM * R47 / (RILM + R47), 100 * (1 + RILM / R47) - 100, (R47 + RILM) * 100e-9 * 1e3))
line("  the same with R47 = 10 kOhm (as first drawn)", "%.0f Ohm: limit %.0f %% higher" % (RILM * 10e3 / (RILM + 10e3), 100 * (1 + RILM / 10e3) - 100))
Rt, Rb = 13e3, 1e3
for name, th in (("rising", (1.183, 1.20, 1.223)), ("falling", (1.076, 1.09, 1.116))):
    v = [t * (Rt + Rb) / Rb for t in th]
    line("over-voltage lock-out, %s (13k / 1k)" % name, "%.1f V (%.1f to %.1f V; with 1 %% resistors %.1f to %.1f V)" % (v[1], v[0], v[2], v[0] * 0.98, v[2] * 1.02))
for vin in (5.0, 10.5, 12.0, 12.6, 20.0, 21.0): line("voltage at the OVLO pin at %.1f V in" % vin, "%.2f V (recommended 0.5 to 1.5 V)" % (vin * Rb / (Rt + Rb)))
line("current in the divider at 12 V / 20 V", "%.2f mA / %.2f mA (%.0f mW / %.0f mW in R50)" % (12e3 / (Rt + Rb), 20e3 / (Rt + Rb), 1e3 * (12 / (Rt + Rb)) ** 2 * Rt, 1e3 * (20 / (Rt + Rb)) ** 2 * Rt))
C = 10e3                                                         # pF
sr = 2000.0 / C                                                  # V/ms, typical (datasheet equation 4)
srs = (sr * 0.81 / 2.21, sr, sr * 3.82 / 2.21)                   # from the spread of the pin's charging current
line("output slew rate with 10 nF", "%.2f V/ms (%.2f to %.2f): 12 V in %.0f ms (%.0f to %.0f ms)" % (srs[1], srs[0], srs[2], 12 / srs[1], 12 / srs[2], 12 / srs[0]))
for cout in (470, 1000, 2200, 4700):
    i = [cout * 1e-6 * s * 1e3 for s in srs]; e = 0.5 * cout * 1e-6 * 144
    line("  charging %4d uF in the battery eliminator" % cout, "%.2f A (max %.2f A), %.0f mJ in the eFuse, mean %.1f W for %.0f ms" % (i[1], i[2], e * 1e3, e / (12 / srs[1] * 1e-3), 12 / srs[1]))
for ron, name in ((0.0282, "typ"), (0.045, "max")):
    for i in (1.5, 2.0, 2.4): line("loss at %.1f A, on-resistance %s" % (i, name), "%.0f mW, %.0f mV; junction about %.0f K above the board" % (1e3 * i * i * ron, 1e3 * i * ron, i * i * ron * 74.5))
line("power while limiting into a short circuit", "%.0f W: thermal shutdown within milliseconds" % (12 * ilim))

print("\nSupply voltage drop from the charger to the radio output (resistances in mOhm)")
path = [("USB-C cable, both wires (limit of the USB-C standard: 0.75 V at 3 A)", 250), ("USB-C receptacle, 4 + 4 contacts", 20), ("fuse F1 (3 A, assumed 20 mOhm)", 20),
        ("12 V track on the bottom, 34.4 mm x 1.5 mm", 1e3 * 1.72e-8 * 34.4e-3 / (1.5e-3 * 35e-6)), ("eFuse (28.2 typ, 45 max)", 28.2), ("bead FB10 (assumed 50 mOhm)", 50),
        ("12 V track to the terminal, 26.4 mm x 1.2 mm", 1e3 * 1.72e-8 * 26.4e-3 / (1.2e-3 * 35e-6)), ("ground return on the board", 3), ("screw terminal, two contacts", 10)]
tot = sum(r for _, r in path); board = tot - 250
for n, r in path: line(n, "%5.1f" % r)
for i in (1.0, 1.5, 2.0): line("drop at %.1f A: board / board and cable" % i, "%.2f V / %.2f V -> %.1f V at the radio from 12.0 V, %.1f V from 11.4 V" % (board * i / 1e3, tot * i / 1e3, 12 - tot * i / 1e3, 11.4 - tot * i / 1e3))
line("heat on the board at 2 A (fuse, tracks, eFuse, bead)", "%.2f W" % (4 * (board - 10 - 20) / 1e3))

print("\nMeasurements")
adc = 0.020                                                       # assumed error of the processor's converter after calibration, V
line("supply: divider 100k / 10k", "12 V -> %.3f V at the pin; range ends at %.1f V" % (12 / 11.0, 1.75 * 11))
line("supply: error (2 %% divider, %d mV converter)" % (adc * 1e3), "+-%.2f V at 12 V" % (12 * 0.02 + adc * 11))
for i in (0.1, 0.55, 1.5, 2.4):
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
for vin in (5.0, 12.0, 20.0):
    d = vout / vin; rip = vout * (1 - d) / (L1 * FSW)
    line("at %4.1f V in" % vin, "ripple current %.2f A, peak %.2f A at 0.4 A load, %.2f A with 0.15 A more on the sockets (saturation 3.4 A); input %.0f mA at 0.17 A load, 85 %%" % (rip, 0.4 + rip / 2, 0.55 + rip / 2, 1e3 * vout * 0.17 / (0.85 * vin)))
line("output ripple at 12 V (37 uF effective)", "%.1f mV" % (1e3 * vout * (1 - vout / 12) / (L1 * FSW) / (8 * FSW * 37e-6)))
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
