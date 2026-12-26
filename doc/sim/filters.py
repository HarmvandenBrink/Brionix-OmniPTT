#!/usr/bin/python3
"""Brionix OmniPTT rev 8 (same circuit as rev 6 and 7): RF attenuation of the filters in the radio lines and in the radio supply, and the audio-band
response of both audio paths.  Runs ngspice (AC analysis)."""
import subprocess, re, math
def ac(netlist, node, freqs):
    res = {}
    for f in freqs:
        cir = netlist + "\n.ac lin 1 %g %g\n.control\nrun\nprint vdb(%s)\nquit\n.endc\n.end\n" % (f, f, node)
        open("f.cir", "w").write(cir)
        out = subprocess.run(["ngspice", "-b", "f.cir"], capture_output=True, text=True).stdout
        m = re.search(r"vdb\(%s\)\s*=\s*([-+0-9.eE]+)" % re.escape(node), out)
        res[f] = float(m.group(1)) if m else float("nan")
    return res
# component models (typical values; ceramic 0603: ESL 0.6 nH, ESR 0.1 ohm)
def cap(name, n1, c): return "C%s %s %sx %s\nL%s %sx %sy 0.6n\nR%s %sy 0 0.1\n" % (name, n1, name, c, name, name, name, name, name)
def bead(name, a, b, rdc=0.35, rp=650, lp="1.5u", cp="0.5p"):   # 600 ohm @ 100 MHz chip bead
    return "R%sd %s %sm %g\nR%sp %sm %s %g\nL%sp %sm %s %s\nC%sp %sm %s %s\n" % (name, a, name, rdc, name, name, b, rp, name, name, b, lp, name, name, b, cp)
RF = [145e6, 435e6]
print("K1 line filter, RF picked up on the cable (source 150 ohm) -> level at the circuit side, relative to no filter")
for label, cb, rload in (("SPK  (100p - bead - 1n, load 5.1k)", "1n", 5100), ("MIC  (100p - bead - 1n, load 1.3k)", "1n", 1300), ("PTT/TXD (100p - bead - 100p, 10k)", "100p", 10000), ("bead + 100p only (no connector cap)", "100p", 10000)):
    base = "V1 s 0 AC 1\nRs s k 150\nRl i 0 %g\n" % rload
    ref = ac("* ref\nV1 s 0 AC 1\nRs s i 150\nRl i 0 %g\n" % rload, "i", RF)
    full = base + (cap("a", "k", "100p") if "no connector" not in label else "") + bead("b", "k", "i") + cap("b", "i", cb)
    r = ac("* filt\n" + full, "i", RF)
    print("  %-38s 145 MHz: %6.1f dB   435 MHz: %6.1f dB" % (label, r[145e6] - ref[145e6], r[435e6] - ref[435e6]))
print("radio supply: C45 1n at the terminal - bead FB10 (0.02 ohm, modelled as 300 ohm peak because of the direct current) - C81 1u at the eFuse")
net = "V1 s 0 AC 1\nRs s k 50\n" + cap("a", "k", "1n") + bead("b", "k", "i", 0.02, 300, "0.7u", "1p") + cap("b", "i", "0.65u") + "Rl i 0 100\n"
ref = ac("* ref\nV1 s 0 AC 1\nRs s i 50\nRl i 0 100\n", "i", RF); r = ac("* f\n" + net, "i", RF)
print("  %-38s 145 MHz: %6.1f dB   435 MHz: %6.1f dB" % ("terminal -> eFuse output", r[145e6] - ref[145e6], r[435e6] - ref[435e6]))
AF = [50, 300, 1000, 3000, 10000, 20000]
# receive: radio speaker output -> K1 filter -> R40 10k / R41 1.5k (C70 1n) -> C69 1u -> codec input (6 k)
rx = "V1 s 0 AC 1\nRs s k 2\n" + cap("a", "k", "100p") + bead("b", "k", "i") + cap("b", "i", "1n") + "R40 i n1 10k\nR41 n1 0 1.5k\nC70 n1 0 1n\nC69 n1 adc 1u\nRin adc 0 6k\n"
r = ac("* rx audio\n" + rx, "adc", AF)
print("RX audio path (radio speaker -> codec input pin), dB:", "  ".join("%g Hz %.2f" % (f, r[f]) for f in AF))
print("  (flat level = %.2f dB: 10k over 1.5k || 6k codec input)" % (20 * math.log10(1.2 / 11.2)))
# transmit: codec output -> C64 1u -> R42 10k / R43 1.5k -> C13 4.7u -> K1 filter -> radio microphone input (2.2 k assumed)
tx = "V1 s 0 AC 1\nRo s o 100\nC64 o n1 1u\nR42 n1 m 10k\nR43 m 0 1.5k\nC13 m i 4.7u\n" + cap("b", "i", "1n") + bead("b", "i", "k") + cap("a", "k", "100p") + "Rmic k 0 2.2k\n"
r = ac("* tx audio\n" + tx, "k", AF)
print("TX audio path (codec output -> radio mic input, 2.2 k assumed), dB:", "  ".join("%g Hz %.2f" % (f, r[f]) for f in AF))
print("  (flat level = %.2f dB)" % (20 * math.log10(1.5 * 2.2 / (1.5 + 2.2) / (10.1 + 1.5 * 2.2 / (1.5 + 2.2)))))
