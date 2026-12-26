#!/usr/bin/python3
"""Brionix OmniPTT rev 8 (same circuit as rev 6 and 7): what the eFuse's output pin sees when it opens on a short circuit, and where the Schottky diode
D11 has to sit.  Runs ngspice (transient analysis).

The eFuse is modelled as a 28 mOhm switch that opens 0.5 us after the current passes 6.7 A (its fast trip).  In front of it: the converter
at its highest setting, 12.5 V, with what is left of its output capacitors at that voltage.  Behind it:
C81 at the output pin, the bead FB10, the terminal with C45, and either a short circuit right at the terminal or one at
the end of a metre of cable.  The pin is allowed to go to -0.3 V (-0.8 V for less than a microsecond).

What it shows: without a diode, or with the diode at the terminal behind the bead, the charge of C81 swings through the
bead and takes the pin 12 to 17 V below ground.  A diode at the pin stops that; how far the pin still dips depends on the diode's
forward voltage at 10 to 20 A and on the size of C81 (a larger capacitor makes the dip deeper and longer)."""
import subprocess, re
TPL = """* eFuse opening on a short circuit
Vin in 0 12.5
Rsrc in a 0.10
Lsrc a b 10u
C41 b c41 36u
Rc41 c41 0 0.003
Vs b s 0
* the switch: 28 mOhm; 0.5 us after the trip its resistance rises to 100 kOhm within 0.1 us
Bsw s out I = V(s,out) / (0.0282 + 1e5 * (V(lat) < 1 ? 0 : (V(lat) > 1.2 ? 1 : (V(lat) - 1) * 5)))
Btrip 0 lat I = V(arm) * (((I(Vs) > 6.7) || (V(lat) > 0.05)) && (V(lat) < 5) ? 1 : 0)
Clat lat 0 0.5u
Rlat lat 0 1G
Varm arm 0 PWL(0 0 5u 0 5.01u 1)
* output capacitor C81: 1 uF / 50 V in 0603 keeps about 0.65 uF at 12.5 V; a 10 uF / 25 V part about 2.5 uF
C81 out c81 {c81}
Rc81 c81 c81b 0.005
Lc81 c81b 0 0.6n
* bead FB10
Rfbd out fb1 0.02
Lfb fb1 term {lbead}
Rfbp fb1 term 470
C45 term 0 1n
{diode}
{load}
.model D1A D (IS=1e-5 RS=0.12 N=1.1 CJO=110p TT=1n BV=40)
.model D3A D (IS=3e-5 RS=0.05 N=1.1 CJO=250p TT=1n BV=40)
.tran 1n 80u 0 1n
.control
run
meas tran vmin MIN V(out)
meas tran tneg INTEG v(neg) from=0 to=80u
meas tran tneg8 INTEG v(neg8) from=0 to=80u
meas tran imax MAX I(Vs)
meas tran idmax MAX v(idp)
quit
.endc
Bneg neg 0 V = (V(out) < -0.3 ? 1 : 0)
Bneg8 neg8 0 V = (V(out) < -0.8 ? 1 : 0)
Bidp idp 0 V = {idexpr}
.end
"""
SHORT = "Vsh sh 0 PWL(0 0 10u 0 10.1u 1)\n.model SWS SW (VT=0.5 VH=0 RON=0.01 ROFF=10MEG)"
LOADS = {"short circuit at the terminal": "Ssh term 0 sh 0 SWS\n" + SHORT,
         "short circuit behind 1 m of cable": "Rcab term cb1 0.05\nLcab cb1 far 1u\nSsh far 0 sh 0 SWS\n" + SHORT}
DIODES = {"none": ("", "0"),
          "1 A type at the terminal (as first drawn)": ("Vd 0 da 0\nD11 da term D1A", "I(Vd)"),
          "1 A type at the output pin": ("Vd 0 da 0\nD11 da out D1A", "I(Vd)"),
          "3 A type at the output pin (as built)": ("Vd 0 da 0\nD11 da out D3A", "I(Vd)")}
print("%-34s %-42s %-8s %-9s %-16s %s" % ("case", "Schottky diode", "C81", "lowest V", "time below", "peak current"))
print("%-34s %-42s %-8s %-9s %-16s %s" % ("", "", "at 12.5 V", "at OUT", "-0.3 V / -0.8 V", "eFuse / diode"))
for lname, load in LOADS.items():
    for dname, (dio, idexpr) in DIODES.items():
        for c81 in (("0.65u", "2.5u") if "built" in dname else ("0.65u",)):
            open("c.cir", "w").write(TPL.format(c81=c81, lbead="1u", diode=dio, load=load, idexpr=idexpr))
            out = subprocess.run(["ngspice", "-b", "c.cir"], capture_output=True, text=True).stdout
            g = lambda k: float(re.search(r"^%s\s*=\s*([-+0-9.eE]+)" % k, out, re.M).group(1))
            print("%-34s %-42s %-8s %6.1f V  %5.1f / %4.1f us  %5.1f A / %4.1f A" % (lname, dname, c81 + "F", g("vmin"), g("tneg") * 1e6, g("tneg8") * 1e6, g("imax"), g("idmax")))
