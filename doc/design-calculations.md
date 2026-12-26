# Brionix OmniPTT rev 8: design calculations

What was calculated or simulated for the board, with the numbers. Nothing here has been measured: the board has not been
built. Part numbers refer to the [schematic](brionix-omniptt-schematic.pdf).

The numbers come from four scripts in [`sim/`](sim), so they can be reproduced:

| Script | What it does | Needs |
|---|---|---|
| `python3 calc.py` | Converter and voltage setting, what the charger must give, eFuse, voltage drops, measuring errors, 3.3 V, heat, lights, serial timing, second PTT, audio levels | nothing |
| `/usr/bin/python3 paths.py` | Resistance of the copper that carries the supply currents, from the finished board file | KiCad 7, numpy, scipy, Pillow |
| `python3 clamp.py` | The eFuse's output pin when it opens on a short circuit, with the Schottky diode in different places | `ngspice` |
| `python3 filters.py` | RF attenuation of the filters, audio response | `ngspice` |

Data of the parts were taken from their datasheets: the converter
[LMR33630](https://www.ti.com/lit/ds/symlink/lmr33630.pdf), the eFuse
[TPS25947](https://www.ti.com/lit/pdf/slvsfc9), the USB-C sink
[CH224A](https://atta.szlcsc.com/upload/public/pdf/source/20250227/6D68A1393FFD6E9F0B2393231A5DDBA5.pdf), and for the
green lights the Everlight
[19-217/GHC-YR1S2/3T](https://www.mouser.com/datasheet/2/143/19-217-GHC-YR1S2-3T-1663276.pdf). Where a value is an
assumption, the text says so.

Four parts were exchanged on 14 December 2026 for types that JLCPCB has in stock, without a change to the board: the
eFuse (section 3), the green and yellow lights (section 8.3), and the USB protection diodes (the part of the same name
by UMW, same pins).

Revision 4 changed two things, both calculated here and neither built: the 3.3 V converter is now the adjustable
AP63200 with a feedback divider and a larger inductor (section 5), and four free pins of the module go to two
expansion sockets (section 8.5). Their data come from the data sheet of the AP63200, AP63201, AP63203 and AP63205 by Diodes
Incorporated (DS41326, read from a copy) and from the socket maker's drawing.

Revision 5 added a second PTT output for radios with two PTT buttons (section 8.6, changes in section 13). It is
calculated here and has not been tried on such a radio.

Revision 6 put a converter between the USB-C supply and the radio, so that the radio's voltage can be set from 5.0 to
12.5 V and nearly any USB-C charger will do (section 2; all changes in section 14). It is calculated here and not built.

Revision 7 has the circuit of revision 6, part for part, on a board of 58 % of its area: four layers, parts on both sides
(section 15). What follows for rev 6 therefore holds for rev 7 too. Different are the resistance of the copper (section
3.3) and above all the heat (section 9).

Revision 8 is revision 7 after a review of its layout (section 16): the same circuit again, on the same outline. The
numbers below that come from the board file (section 3.3) are those of revision 8.

Redoing the calculations for rev 3 changed the design in six places; they are marked **changed** below and listed in
section 11.

## 1. What the radio draws

| State | Current | Source |
|---|---|---|
| Standby | up to 75 mA | UV-5R manual |
| Receiving | 380 mA | UV-5R manual |
| Transmitting, high power | up to 1.4 A | UV-5R manual |
| Transmitting, high power | 2.0 A | Measured by one reviewer of the battery eliminator |
| A 10 W handheld, transmitting | about 3 A | Estimate, no source: 10 W with an efficiency of 40 % from 8 V |

The manual's figures are at the battery voltage of 7.4 V. The design assumes **3 A at any voltage from 5 to 12.5 V** as the
worst case.

There are two ways to feed a radio. Its battery contacts get what the battery would give: 7.4 to 8.4 V for a radio with a
two-cell lithium battery. Or a battery eliminator with a car plug, which turns 12 V into 7.4 V. The reviewer above found
a linear regulator (LM317, a 1.5 A part) inside such an eliminator: it draws the same current at 12 V as it delivers and
turns about 9 W into heat while transmitting, more than it can handle for long. Feeding 7.4 to 8.4 V to the contacts
avoids that heat, because the converter on the board makes that voltage with a loss of about 5 %.

## 2. Supply: USB-C with Power Delivery, and the converter **new on rev 6**

The USB-C socket is the only supply. U7 (CH224A) asks the charger for a voltage, U10 (LMR33630A) turns it into the
voltage that is set for the radio, and the eFuse of section 3 switches it.

### 2.1 Asking the charger

| Item | On this board | Datasheet |
|---|---|---|
| Voltage asked for without the firmware | R87 56 kΩ at CFG1: **15 V** | Resistor table: 6.8 kΩ = 9 V, 24 kΩ = 12 V, 56 kΩ = 15 V, 120 kΩ = 20 V, 210 kΩ = 28 V |
| Voltage asked for by the firmware | CFG2 and CFG3 are an I2C port in this mode (address 0x22 or 0x23), joined to the bus of socket J3 | Register 0x0A: 9, 12, 15 or 20 V. The firmware refuses to write the code for 28 V |
| Supply pin VHV (pin 1) | to the fused USB voltage, with C71 (1 µF, 50 V) | 1 µF to ground; rated 32 V |
| VBUS pin (pin 8) | tied to pin 1 | "must be shorted to VHV" |
| DP, DM, PG | open | Not needed for Power Delivery; the USB data lines stay free for flashing and the log |

The firmware (`supply.c`) reads the charger's list of voltages from the chip and takes the lowest one that lies at least
1.8 V above the radio's voltage and gives enough power for 3 A at the radio. If what is there already is good enough, it
asks for nothing. The 1.8 V are what is lost at 3 A in the cable, socket, fuse and bead (0.7 V) and in the converter
(0.7 V), and a reserve.

| Radio | Power from the charger at 3 A | Voltage needed | Chargers that have it |
|---|---|---|---|
| 5.0 V | 17 W | 6.8 V or more | 20 W and up (9 V) |
| 8.3 V | 28 W | 10.1 V or more | 30 W and up (12 or 15 V) |
| 12.0 V | 40 W | 13.8 V or more | 45 W and up (15 V) |
| 12.5 V | 42 W | 14.3 V or more | 45 W and up (15 V) |

A radio that draws less needs less: a UV-5R on 8 V takes about 13 W while it transmits. A weaker charger is not refused as
long as its voltage is high enough; it switches off or sags if the radio takes more than it can give.

Reports by others on this chip's I2C port are mixed: a first request that is ignored, bytes of an old message in the
list, no word on what happens when a voltage is asked for that the charger does not have. The firmware therefore reads
the list twice, repeats a request that has no effect, and goes by nothing but the voltage it measures itself (R85, R86,
C109 at IO2).

### 2.2 The converter

U10 LMR33630A (400 kHz, 3 A, 3.8 to 36 V in), L2 10 µH (saturation 5.5 A), 2 × 10 µF at the input behind bead FB13,
3 × 22 µF at the output.

| Item | Calculation | Result |
|---|---|---|
| Smallest coil | 0.28 × Vout ÷ f (data sheet) | 3.5 µH at 5 V, 5.8 µH at 8.3 V, 8.8 µH at 12.5 V. L2 is 10 µH; at the lower end of its tolerance (8 µH) it is a little below the rule above 11.4 V |
| Ripple current in the coil | Vout × (1 − Vout/Vin) ÷ (L × f) | 0.93 A at 8.3 V from 15 V, 1.21 A at most |
| Peak current at 3 A | 3 A + ripple/2 | 3.5 A, 3.6 A at most. The converter limits at 3.85 to 5.05 A, below the coil's 5.5 A |
| Loss at 8.3 V, 2 A / 3 A from 15 V | On-resistances 95 / 66 mΩ, coil 67 mΩ, switching loss estimated | 0.7 W / 1.5 W in converter and coil: 96 % / 94 % efficiency |
| Current from the charger | | 1.15 A / 1.76 A |
| Input capacitors | 2 × 10 µF / 50 V (about 5 µF left of each at 15 to 20 V), 1 µF at the pins | 1.5 A ripple current for both together, 0.2 V ripple |
| Output capacitors | 3 × 22 µF / 25 V and C41 10 µF; assumed left of them: 67 µF at 5 V, 51 µF at 8.3 V, 36 µF at 12.5 V | See the next row |
| Stability | The converter's own compensation expects a certain product of divider and capacitance. Divider (1/12.7 for fast changes, at every voltage) ÷ capacitance: 1180 at 5 V, 1550 at 8.3 V, 2200 at 12.5 V | The data sheet's own examples span 1390 (12 V) to 3790 (3.3 V): 8.3 and 12.5 V lie inside, 5 V a little on the slow side, which is the safe one. **Estimated, not measured** |
| Sudden step of 2 A | From the data sheet's example, scaled by the divider | About 0.6 V down for some 10 µs |

### 2.3 Setting the voltage

The feedback pin of the converter is held at 1.00 V. R80 (39 kΩ) comes from the output, R81 (10 kΩ) goes to ground, and
R83 + R82 (4.7 kΩ + 330 Ω) come from pin IO18, whose PWM signal (78 kHz, 1024 steps) C108 (10 µF) turns into a steady
voltage:

Vout = 1 V × (1 + 39/10 + 39/5.03) − V(IO18) × 39/5.03 = 12.65 V − 25.7 V × duty cycle

| Item | Result |
|---|---|
| Duty cycle for 5.0 / 8.3 / 12.5 V | 29.8 % / 17.0 % / 0.6 % |
| One step | 25 mV |
| **Pin open** (reset, flashing, no firmware) | **4.90 V** |
| Pin high all the time | 2.03 V at the feedback pin: the converter stands still. This is how the firmware stops it while the radio is off |
| Highest voltage the resistors allow, whatever the firmware does | 12.65 V, **13.1 V** with every part at its worst |
| Error before correction | ±0.24 V (root sum of squares), ±0.45 V with every part at its worst |
| Ripple of the PWM signal | 25 mV peak to peak at most, if the converter followed it completely |
| Time constant of the filter | 2.3 ms |

The firmware sets the calculated duty cycle, measures the output (R34, R35, C63 at IO8), corrects by 0.4 V at most and
closes the eFuse only when the measured voltage has been within 0.1 V of the set one twice in a row. If setting and
measurement differ by more than 0.5 V, one of them is wrong, and the radio is not switched on. What is left is the
error of the measurement: ±0.3 V at 5 V and ±0.4 V at 8.3 V if divider and processor are both at their worst, usually
less than half of that. **Measure the terminal with a multimeter before the first radio is connected.**

From the output capacitors to the radio 66 mΩ are lost: 0.10 V at 1.5 A, 0.20 V at 3 A.

### 2.4 What can go wrong

| Case | Result |
|---|---|
| Computer port, or a charger without Power Delivery | 5 V. The board runs. Switching the radio on fails after about 2 s with a message that names the voltage the charger has to offer; the RAD light blinks |
| Charger with 9 V at most, radio at 8.3 V | Works while listening. The page warns that the voltage may drop while transmitting; below 85 % of the set voltage for 0.3 s the radio is switched off |
| Charger too weak for the transmit current | It sags or cuts its output. The board restarts with the radio off. With "Switch the radio on at start-up" a mark in the flash memory keeps this from going round in circles: after an attempt that ended in a restart the next one waits for the button |
| A charger with several sockets, when a second device is plugged in | Some cut all outputs for a moment to share the power out again: the board restarts. Use a charger of its own |
| Firmware hangs or restarts | On a restart the setting pin floats and the enable pin of the eFuse is pulled low: radio off, converter at 4.9 V. While it hangs, voltage and eFuse stay as they are until the watchdog restarts the board after 5 s |
| Wrong setting by a software fault | 13.1 V at most (section 2.3). For a radio made for 8.4 V that is too much: the check by measurement is there for this case |
| R80 open, or a bad solder joint at the feedback pin | The converter no longer sees its output, which rises to nearly the input voltage. Before switching on the firmware notices and leaves the radio off. If it happens while the radio is on, the eFuse opens by itself above 14.2 V, within microseconds; with 9 or 12 V from the charger the output stays below that, and the firmware opens it within 0.1 s |
| IO18 or C108 shorted to ground | 12.65 V, as with a wrong setting |
| R81, R82 or R83 open | 4.9 V or less: the radio is not switched on |
| R87 open | The chip falls back to its level setting, which with an open CFG1 is 5 V according to the datasheet's table: message as with a computer port, unless the firmware's request works |
| Capacitance on the USB voltage | C50, C71, C100 to C102: 32 µF at 0 V, less at higher voltage. The USB standard allows a device 10 µF before the voltage has been negotiated (as remembered, not looked up). Boards like this commonly have more, but it is a deviation |

## 3. Radio supply: the eFuse

U9 (TPS259470A) replaces the P-channel switch, the measuring resistor and the current amplifier of rev 2. It switches
the converter's output to the radio, limits the current, ramps the voltage up slowly, blocks an input that is too high, keeps the
radio's capacitor from feeding back into a supply that has dropped, reports faults and tells how much current flows.

The board was drawn for the TPS259470L, the type that stays off after a fault. JLCPCB had one piece of it on
14 December 2026 and 1,751 of its twin, the TPS259470A, so the A is fitted. Pins and values are the same: the datasheet
has one table for both. The difference is what happens after the eFuse has switched off on over-temperature. The L stays
off until its enable pin goes low or the supply is taken away. The A waits until it has cooled by 10 °C, then another
110 ms, and switches on again by itself. On this board the firmware sees the fault line within 40 ms, inside those 110 ms,
and takes the enable pin low: the radio stays off until someone switches it on again, exactly as with the L. Only if the
firmware has stopped while the output is on would the eFuse keep trying, each try limited in current and ended by its
own temperature.

### 3.1 Settings

| Function | Parts | Calculation | Result |
|---|---|---|---|
| Current limit | R53 1 kΩ (rev 5: 1.2 kΩ) | 3334 ÷ 1000 | **3.33 A** (3.00 to 3.67 A: ±10 % above 1 A). The eFuse holds the current there; if that lasts it gets hot and switches off, and the firmware then keeps it off |
| Fast trip on a short circuit | | 201 % of the limit | 6.7 A, within 0.5 µs |
| Over-voltage lock-out | R50 13 kΩ, R51 1.2 kΩ (rev 5: 1 kΩ) | 1.20 V × 11.8 rising, 1.09 V × 11.8 falling | Off above **14.2 V** (13.7 to 14.8 V with 1 % resistors), on again below 12.9 V. That lies above the 13.1 V the converter can reach with sound parts. The pin sees 0.42 V at 5 V, a little below the 0.5 V the datasheet recommends for exact thresholds; at 0 V the function is off, so a low voltage does no harm |
| Slow start | C80 10 nF | 2000 ÷ C in pF, in V/ms | **0.2 V/ms**: 8.3 V in 42 ms, 12 V in 60 ms (12 V: 35 to 164 ms over the tolerance of the pin's current). 10 nF is the largest value the datasheet allows without a series resistor |
| On and off | IO17, R26 100 kΩ to ground | Thresholds 1.20 V rising, 1.09 V falling | Off while the processor's pin floats during a reset. Low also stops the eFuse from trying again after a fault |
| Fault signal | IO46, pull-up inside the processor | Open drain, 12 Ω when low | Low while it limits the current, on over-temperature (which is how a lasting overload or a short circuit ends), on a current-limit resistor that is open or shorted, and while it blocks reverse current. Not on over- or under-voltage |
| Current monitor | R53, then R47 100 kΩ **changed** and C73 100 nF to IO3 | 182 µA per A (165 to 200) × 1 kΩ | **0.182 V per A** (0.165 to 0.200). 0.61 V at the limit, 1.22 V at the fast trip: inside the converter's 1.25 V range |

R53 does two jobs: it sets the limit and it turns the monitor current into a voltage. A filter on that voltage therefore
loads the limit setting. As first drawn (R47 10 kΩ) the limit was 12 % higher for about a millisecond after a fast
change; with 100 kΩ it is 1 %. The datasheet also asks for less than 50 pF on the pin, which R47 takes care of by
standing between the pin and C73.

The over-voltage divider draws 0.35 mA at 5 V and 0.88 mA at 12.5 V (10 mW in R50). Both values are on JLCPCB's basic list.

### 3.2 Switching on

The eFuse charges the capacitor in the radio or its battery eliminator at a constant current, the slew rate times the
capacitance. While it does, the voltage that is not yet at the output lies across the eFuse. For 12 V, the worst case:

| Capacitor in the radio or eliminator | Charging current | Energy in the eFuse | Mean power for 60 ms |
|---|---|---|---|
| 470 µF | 0.09 A (0.16 A at the fastest slew) | 34 mJ | 0.6 W |
| 1000 µF | 0.20 A (0.35 A) | 72 mJ | 1.2 W |
| 2200 µF | 0.44 A (0.76 A) | 158 mJ | 2.6 W |
| 4700 µF | 0.94 A (1.62 A) | 338 mJ | 5.6 W |

All of these stay below the current limit with the radio's standby current on top. How much of this the 2 × 2 mm package
takes before it reaches its 154 °C shutdown was not checked against the datasheet's graph; up to 2200 µF the power is
small enough not to expect trouble. The firmware does not judge a low voltage, the current or the fault signal in the first
0.4 s after switching on; a voltage that is too high counts from the first moment.

### 3.3 Loss and voltage drop

| Path behind the converter | Resistance | Drop at 3 A |
|---|---|---|
| Copper area from the output capacitors to the eFuse | 2.1 mΩ | 0.01 V |
| eFuse | 28 mΩ (45 mΩ at most) | 0.08 V (0.14 V) |
| Through the board to the bead on the back | 1.2 mΩ | less than 0.01 V |
| Bead FB10 | 20 mΩ | 0.06 V |
| Copper area to the terminal | 3.3 mΩ | 0.01 V |
| Ground return | 0.7 mΩ | less than 0.01 V |
| Screw terminal, two contacts | 10 mΩ (assumed) | 0.03 V |
| **Output capacitors to the terminal** | 65 mΩ | **0.20 V** (rev 6: 0.22 V) |

The copper was worked out from the finished board file (`paths.py`, at 60 °C). The same script gives 3.4 mΩ from the USB-C
socket to the fuse (1.7 mΩ on rev 7: the current now passes behind the socket and not under it, section 16), 3.8 mΩ from
there to the converter's bead, 1.3 mΩ to the converter, 1.1 mΩ to the coil and 0.4 mΩ to the output capacitors. The current
is most crowded where it leaves the eFuse's two narrow pads and where it passes the USB-C socket's locating peg on the
back: over about a millimetre as dense as in a track 0.4 to 0.6 mm wide.

What is lost ahead of the converter (cable, socket, fuse, bead: 0.32 Ω as an upper limit) does not reach the radio; it only
takes room from the converter (section 2.1).

The eFuse itself loses 0.11 W at 2 A and 0.25 W at 3 A (0.41 W at most), which puts its junction 8 to 30 K above the
board. The three large beads are 4 A types since rev 6 (they were 2.5 A types).

### 3.4 Short circuit at the output

When the eFuse opens on a short circuit, the current in the bead FB10 and in the cable goes on flowing, and the charge
of the capacitor at the eFuse's output (C81) swings through the bead into the short. Both pull the output pin below
ground. The datasheet allows −0.3 V there (−0.8 V for less than a microsecond) and recommends a Schottky diode at the
output for this reason. `clamp.py` simulates it:

| Schottky diode | Lowest voltage at the pin: short at the terminal | Short behind 1 m of cable | Below −0.8 V for |
|---|---|---|---|
| None | −19.2 V | −19.6 V | 34 µs |
| 1 A type at the terminal, behind the bead (as first drawn) | −19.2 V | −14.7 V | 10 to 34 µs |
| 1 A type at the output pin | −2.2 V | −1.7 V | 7 to 9 µs |
| **3 A type at the output pin (as built)** | **−1.2 V** | **−0.9 V** | **3 to 5 µs** |
| As built, but with a 10 µF capacitor for C81 | −1.5 V | −1.1 V | 7 to 9 µs |

The figures are for 12.5 V, the highest setting, and the higher trip current that the eFuse has since rev 6; at 8.3 V everything is smaller.

Three things follow, and all three were **changed**:

- D11 sits at the eFuse's output pin, before the bead. At the terminal it did nothing for the pin.
- D11 is a 3 A type (DSS34 in SOD-123FL) instead of a 1 A one: it carries 11 to 16 A for some microseconds, and its
  forward voltage at that current is what the pin sees.
- C81 stays at 1 µF, the value the datasheet asks for. A larger capacitor looks safer but holds more charge to swing
  through the bead.

What remains: in this simulation the pin still dips to about −1 V for 3 to 5 µs, more than the datasheet allows. A
diode large enough to prevent that (SMB or bigger) does not fit on this board. The diode model is an estimate and the
chip's own behaviour below ground is not in it, so this is the first thing to look at with an oscilloscope: short the
terminal with the radio supply on and watch the output pin.

### 3.5 Fuse F1

F1 (3 A, fast, Littelfuse 466 series) sits in the USB voltage before everything else. The converter draws less current than
it delivers (1.8 A from 15 V for 3 A at 8.3 V; 2.7 A at most, for 3 A at 12.5 V), so F1 does not blow on a radio fault.
It is there for a fault on the board itself, in front of or inside the converter, with a supply that can deliver more
than a USB-C charger is supposed to.

### 3.6 What the firmware does with it

`firmware/main/guard.c`; every value is checked every 20 ms. How the radio is switched on, and with which voltage, is in
`supply.c` (section 2). On a board of revision 5 the same firmware uses that board's limits (12 V, 2.4 A).

| Condition | Action |
|---|---|
| More than 3.1 A for 0.1 s | Radio off: "radio draws too much current" |
| Fault signal low for 40 ms | Radio off: "overload or short circuit at the radio output", or "supply voltage dropped" when the converter's output is more than 8 % below the set voltage at that moment (the eFuse then blocks reverse current, which also pulls the fault signal low) |
| More than the transmit threshold (default 0.55 A, settable 0.2 to 2.5 A) for longer than the set time (default 5 s, 0 = off) while nobody holds the button | Radio off: "radio transmitted without the button". The manual gives 0.38 A for receiving with the speaker at full volume, and with the K1 plug in the speaker is off, so 0.55 A lies above listening and below transmitting. The manual gives no figure for low-power transmitting: check the current on the page and adjust |
| Button held for 0.7 s and less than the threshold | Warning on the page: "Check the radio: it does not seem to transmit" |
| The right voltage cannot be reached (section 2.3) | Radio is not switched on |
| More than 0.6 V above the set voltage for 0.04 s | Radio off |
| Less than 85 % of the set voltage for 0.3 s | Radio off |

A fault stays shown until the radio is switched on again; until then the firmware holds the eFuse's enable pin low.

## 4. Measurements

| Quantity | Chain | Error |
|---|---|---|
| Radio voltage | R34 / R35 (100 kΩ / 10 kΩ, factor 11), C63, IO8, converter range to 1.75 V. R34 stands at the output capacitors, R35 and C63 at the processor: the line between them carries the divided voltage | 8.3 V gives 0.75 V; the range ends at 19 V. ±0.32 V at 5 V, ±0.39 V at 8.3 V, ±0.47 V at 12.5 V if the divider (2 %) and the processor's converter (20 mV assumed) are both at their worst |
| USB voltage | R85 / R86, C109, IO2, converter range to 3.1 V | 20 V gives 1.82 V; the range ends at 34 V. ±0.6 V at 20 V |
| Radio current | Monitor of the eFuse (±6 % from 1 A, ±10 % below), R53 1 %, R47 / C73 (10 ms), IO3, converter range to 1.25 V | ±0.12 A at 0.1 A, ±0.17 A at 0.55 A, ±0.21 A at 1.5 A, ±0.32 A at 3 A. One step of the converter is 1.7 mA |

All three inputs belong to the processor's first converter. The free pins next to the dividers (IO15, IO18) belong to the
second one, which the Wi-Fi driver takes when it starts and does not give back while it runs; that is why the USB voltage
has a track of its own under the module to IO2.

The 20 mV for the processor's converter is an assumption on the safe side; Espressif gives no single figure for it. The
zero of the current measurement is taken at start-up, when the radio supply is off, and subtracted (limited to 0.15 A);
that also removes what the pin's leakage current causes in R47.

The errors are small against what the firmware decides with them: listening lies below 0.4 A and transmitting above
1 A; the over-current threshold of 3.1 A can be anything from 2.8 to 3.4 A in reality, and the eFuse's own limit starts
at 3.0 A.

## 5. 3.3 V supply

U4 (AP63200, adjustable, 2 A, 500 kHz, 3.8 to 32 V in) with L1 (6.8 µH, saturation 3.4 A, 56 mΩ) and 2 × 22 µF at the
output, a third 22 µF at the module. Fed from the fused USB voltage through bead FB3. **New on rev 4**: rev 3 had the
AP63203, the same converter with a fixed 3.3 V output and 1.1 MHz, which JLCPCB did not have in stock.

| Item | Calculation | Result |
|---|---|---|
| Output voltage | 0.8 V × (1 + R60 ÷ R61) = 0.8 × (1 + 4.7 kΩ ÷ 1.5 kΩ) | **3.31 V**; 3.22 to 3.39 V with 1 % resistors and the 1 % reference. The module allows 3.0 to 3.6 V |
| Divider | 4.7 kΩ and 1.5 kΩ: both values were on the parts list already | 0.53 mA through the divider. The data sheet's own example uses a divider a factor 40 higher in resistance; a lower one costs half a milliampere and is less sensitive to noise |
| Phase lead (C82, 1 nF across R60) | Zero at 1 ÷ (2π × 4.7 kΩ × 1 nF), pole at 1 ÷ (2π × 1.14 kΩ × 1 nF) | 34 kHz and 140 kHz. The data sheet recommends such a capacitor (100 pF with its high divider, zero near 9 kHz). 1 nF with this divider gives less lead than that, on purpose: a zero far below the loop's crossover raises the gain there, and the crossover frequency is not in the data sheet. **A choice, not a data-sheet value: look at the 3.3 V rail with a load step on the first board** |
| Load | ESP32-S3 with Wi-Fi active about 0.13 A, peaks to 0.36 A while sending; codec 8 mA; lights 3 mA | 0.17 A average, 0.4 A peak; up to 0.15 A more for what hangs on the expansion sockets |
| Input current | 3.31 V × 0.17 A ÷ (0.85 × input voltage) | 132 mA at 5 V, 73 mA at 9 V, 44 mA at 15 V, 33 mA at 20 V |
| Inductor | The data sheet's table gives 6.8 µH for 3.3 V at 500 kHz | L1 is 6.8 µH (rev 3: 4.7 µH for 1.1 MHz) |
| Inductor ripple current | 3.31 × (1 − 3.31/Vin) ÷ (6.8 µH × 500 kHz) | 0.33 A at 5 V, 0.62 A at 9 V, 0.76 A at 15 V, 0.81 A at 20 V: 31 to 41 % of the converter's 2 A from 9 V on, inside the 30 to 50 % the data sheet asks for |
| Peak inductor current | 0.55 A (with the sockets loaded) + ripple/2 | 0.96 A at most, against 3.4 A saturation and the converter's limit of 2.5 A or more |
| Output ripple | 0.76 ÷ (8 × 500 kHz × about 37 µF effective) | about 5 mV (rev 3: 1.4 mV) |
| Light load | Below about 0.35 A the inductor current reaches zero in every cycle; the AP63200 then skips pulses | Normal for this converter; the ripple has a lower frequency then. According to the data sheet the AP63201 is the version that never skips, should the audio show it |

The converter runs from 5 V as well, so the board can be flashed and set up from a computer port. The radio output then
stays off.

## 6. Filters on the radio lines (simulated)

Every wire to the radio passes a filter at the plug lands and the terminal: 100 pF to ground, a ferrite bead (600 Ω at
100 MHz), and 1 nF to ground (100 pF on the two PTT lines and the serial line, which carry data). The transmitter's own signal
travels back along the cable as a common-mode current; the filters keep it out of the codec and the processor.

| Line | 145 MHz | 435 MHz |
|---|---|---|
| Speaker | −84 dB | −90 dB |
| Microphone | −83 dB | −89 dB |
| PTT, second PTT, serial | −59 dB | −86 dB |
| Bead and one capacitor only, for comparison | −37 dB | −50 dB |
| Radio supply: C45 1 nF at the terminal, bead FB10, C81 1 µF | −90 dB | −72 dB |

The model includes the capacitors' own inductance and the bead's parallel capacitance, but not the board: ground
impedance and coupling around the filter limit a real board to roughly 40 to 60 dB. Rev 7 has an unbroken ground layer 0.2 mm
under the parts, which helps, and the filters stand closer to the codec, which does not. Since rev 3 the plugs can sit
on the board itself, which puts the board a few centimetres from the radio's antenna; only a test with the radio
transmitting will show the margin.

In the audio band the filters do nothing: both audio paths are flat within 0.1 dB from 300 Hz to 10 kHz.

## 7. Audio levels

Unchanged from rev 2.

**Receive.** Radio speaker output → R40/R41 (10 kΩ / 1.5 kΩ) → C69 → codec input (6 kΩ).

| Item | Value |
|---|---|
| Division, with the codec's input resistance | 0.107 (−19.4 dB) |
| Speaker output at full volume (1 W into 8 Ω) | 2.8 V RMS → 0.30 V RMS at the codec |
| Codec full scale at 0 dB gain | 1 V RMS at the pin |
| Speaker voltage that reaches full scale | 9.3 V at 0 dB gain, 2.3 V at 12 dB, **1.2 V at 18 dB (default)**, 0.3 V at 30 dB |
| Lower corner frequency | 22 Hz |

**Transmit.** Codec output → C64 → R42/R43 (10 kΩ / 1.5 kΩ) → C13 → radio microphone input.

| Item | Value |
|---|---|
| Division into an assumed 2.2 kΩ microphone input | 0.082 (−21.7 dB) |
| Codec output at full scale | 1 V RMS between its two output pins; this board uses one pin, so 0.5 to 1 V RMS (to be measured) |
| At the radio at full scale, 0 dB | 40 to 80 mV RMS |
| At the radio with the default −12 dB | 10 to 20 mV RMS at full scale; normal speech sits 10 to 20 dB below that |

A handheld's microphone input expects a few millivolts, so the default is a plausible starting point and the setting
covers 40 dB. The right value has to be found on the air.

## 8. Control lines

### 8.1 PTT, and data to the radio

IO16 → R11 (1.5 kΩ) → Q1 (MMBT3904 **changed**: one transistor from the basic list instead of half a BC847BS) → R13
(22 Ω) → filter → PTT line (the sleeve of the 3.5 mm plug). Base current (3.3 − 0.7) ÷ 1.5 kΩ = 1.7 mA, far more than
the radio's PTT line needs. R27 (100 kΩ) keeps the transistor off while the processor's pin floats during a reset.

On a K1 radio the PTT line is also the radio's serial data input. In programming mode the processor's UART drives IO16
with its output inverted, so the transistor repeats the data on the line: it pulls low, the radio's own pull-up resistor
lets go high. That rise is the slow edge. With 300 pF on the line (two filter capacitors and a metre of cable):

| Pull-up in the radio (not known) | Rise to half | Share of a bit at 9600 Bd | At 38400 Bd |
|---|---|---|---|
| 4.7 kΩ | 1.0 µs | 1 % | 4 % |
| 10 kΩ | 2.1 µs | 2 % | 8 % |
| 47 kΩ | 9.7 µs | 9 % | 37 % |
| 100 kΩ | 20.7 µs | 20 % | 79 % |

A UART tolerates roughly 40 %. 9600 Bd, which the UV-5R uses, works with any plausible pull-up. Faster radios depend on
theirs.

One byte pulls the PTT line low for 0.94 ms at most at 9600 Bd. A radio's PTT input is debounced far longer than that,
and a radio in programming mode ignores it; if a radio should transmit all the same, the supervision of section 3.6
switches it off.

### 8.2 Data from the radio

Ring of the 2.5 mm plug → filter → R9 (4.7 kΩ) → IO10, with the pull-up inside the processor. A low level from the
radio arrives as 0.31 V, below the processor's 0.8 V limit. R9 also limits the current should a radio drive 5 V.

### 8.3 Lights

| Light | Part | Resistor | Current |
|---|---|---|---|
| WIFI, RX (green) | InGaN, 2.7 to 3.7 V at 20 mA, about 2.85 V at 1 mA | 470 Ω **changed** | 1.0 mA (0.5 to 1.5 mA over the spread of the forward voltage) |
| PWR (green) | the same | 1.5 kΩ **changed** | 0.4 mA (0.2 to 0.5 mA): on all the time, kept dimmer |
| RAD (yellow), TX (red) | AlGaInP, about 1.9 V | 1.5 kΩ | 0.9 mA |

The lights fitted are KT-0603G (green; 3.1 V and 430 mcd at 5 mA according to JLCPCB's page), KT-0603Y (yellow) and
KT-0603R (red), one series by one maker. The table was calculated with the Everlight green light, which JLCPCB did not
have in stock; the KT-0603G is the same kind of light, so the currents hold within the spread given.

As first drawn the green lights had 1.5 kΩ and 5.1 kΩ, sized as if they dropped 2 V. A green light of this kind drops
almost the whole 3.3 V; with 5.1 kΩ the PWR light would have had 0.1 mA or less. The forward voltages at these small
currents are estimates (the datasheet gives them at 20 mA).

### 8.4 Others

| Line | Calculation |
|---|---|
| Radio power | IO17 straight to the eFuse (thresholds 1.20 / 1.09 V, 5 V allowed); R26 keeps it off during a reset |
| Fault | IO46 is one of the processor's start-up pins: it must not be high at reset. The eFuse can only pull it low, and nothing pulls it up until the firmware switches the pull-up on |
| Current monitor | IO3 is a start-up pin too, read only when a fuse bit for JTAG pin selection has been set, which is not the case on a new module |
| I2S clocks | Master clock 4.096 MHz, bit clock 512 kHz, 22 Ω in series at the source |

### 8.5 Expansion sockets (new on rev 4)

J3 and J4 are four-pin sockets with 1 mm pitch that take JST SH plugs from above. J3 has the pin order of Qwiic and
STEMMA QT boards (GND, 3.3 V, SDA, SCL), J4 the same order with a serial port (GND, 3.3 V, TXD, RXD; TXD is the board's
output). The four signals are pins IO7, IO5, IO4 and IO6 of the module. The two of J4 can also be plain inputs or outputs or
analogue inputs (ADC1 channels 3 and 5); the firmware does not use them, they stay high-impedance. **Since rev 6 the bus of
J3 also reaches the USB-C controller U7**, which answers at address 0x22 or 0x23 and pulls the two lines up. Other I2C
devices can join, unless they use one of these two addresses (the light sensor BH1750 does: 0x23).

| Item | Calculation | Result |
|---|---|---|
| Each signal line | 470 Ω in series (R70 to R73), 100 pF to ground at the socket (C90 to C93) | Low-pass at 3.4 MHz, time constant 47 ns |
| Against the radio's own signal on the cable | 100 pF is 11 Ω at 145 MHz and 3.7 Ω at 435 MHz | A 100 Ω source is divided by 10 (20 dB) and 28 (29 dB) at the socket, and the resistor against the pin's 5 pF by a further 2.4 and 6.5. Estimates with ideal parts, not simulated |
| Serial port | Rise time 2.2 × RC = 103 ns | A tenth of a bit at 970 kbit/s: 9,600 and 115,200 bit/s are far below |
| I2C | Low level seen by the device when the board pulls down through 470 Ω | 0.58 V with a 2.2 kΩ pull-up on the device, 0.30 V with 4.7 kΩ; the limit is 0.99 V |
| I2C pull-ups | Inside U7, 7 to 15 kΩ (none on rev 5) | With 100 pF at the socket and as much in cable and chips the lines rise in about 2 to 3 µs: enough for the 50 kHz the firmware uses, too slow for 400 kHz. Boards made for these sockets carry stronger ones |
| Wrong plug, or a short circuit | 3.3 V ÷ 470 Ω | 7 mA at most through a pin: a sensor in the serial socket or a shorted wire does no harm |
| 3.3 V pins | From the 3.3 V area in the board that also feeds the module (22 µF and 100 nF), no separate filter | Allow 0.15 A for both sockets together (section 5). A board with large capacitors, plugged in while running, pulls the rail down for a moment and can reset the processor: plug in with the power off |
| Start-up pins | IO4 to IO7 are not among the processor's start-up pins | What hangs on the sockets cannot keep the board from starting |

The sockets are the HC-1.0-4PLT by HCTL, because JST's own BM04B-SRSS-TB was not in stock at JLCPCB. Its drawing puts
pins and tabs where JST's are (the two rows of pads 2.48 mm apart against 2.53 mm), and asks for pads that are 0.16 mm
(pins) and 0.7 mm (tabs) longer than those of the JST drawing, which the board has. Not tried.

### 8.6 Second PTT (new on rev 5)

Some handhelds have two PTT buttons, one for each of their two frequencies (Baofeng UV-82 and its relatives). On their
K1 connector the usual PTT contact, the sleeve of the 3.5 mm plug, keys one frequency, and the tip of the same plug
keys the other. The AIOC provides for this with a second transistor on that tip, and the board now does the same:

IO9 → R10 (1.5 kΩ) → Q2 (MMBT3904) → R12 (470 Ω) → filter (C40, FB9, C35) → tip of the 3.5 mm plug and terminal
contact PT2. R28 (100 kΩ) keeps the transistor off while the pin floats. The firmware never switches both outputs on
together, and it uses this one only when the setting says the radio has two PTT buttons.

That setting matters, because on a radio with one PTT button the same contact is not an input: it carries a supply
voltage from the radio, meant for accessories. How stiff that supply is, is not known. This is why R12 is 470 Ω and not
the 22 Ω of the first stage and of the AIOC:

| On the contact | R12 = 470 Ω (fitted) | R12 = 22 Ω |
|---|---|---|
| A PTT line pulled up to 3.3 V through 10 kΩ | Pulled down to 0.24 V | 0.11 V |
| The same through 4.7 kΩ | 0.39 V | 0.12 V |
| The same through 2.2 kΩ | 0.66 V, a fifth of the supply | 0.13 V |
| The same through 1 kΩ | 1.12 V, a third: may not count as pressed | 0.17 V |
| A supply of 3.3 V, straight | 7 mA; 20 mW in R12 | 52 to 138 mA; up to 418 mW in R12, which is rated for 100 mW |
| A supply of 5 V, straight | 10 mA; 49 mW in R12 | 52 to 173 mA; up to 661 mW in R12 and 277 mW in Q2 (rated 300 mW) |
| A battery voltage of 8.4 V, straight | 17 mA; 143 mW in R12 | Up to 780 mW in Q2 |

With 22 Ω a wrong setting could burn the stage, and it would short the radio's accessory supply. With 470 Ω it draws a
few milliamperes and nothing more happens; only a full battery voltage straight on the contact brings R12 above its
rating, by less than half and for the length of a transmission. The price is the pull-up the stage can handle: 2.2 kΩ or
more. PTT inputs are usually pulled up through 10 kΩ or more, but the input of a real radio with two PTT buttons was
not measured. If such a radio does not respond to the second PTT, R12 is the part to replace by 22 Ω.

Which button of the radio the second PTT stands for was not tried either. A [page on these radios' accessory
connector](https://www.miklor.com/COM/UV_Technical.php) says that an accessory with one button keys the lower of the
UV-82's two frequencies; the second PTT would then be its upper button.

## 9. Heat

| State | Heat on the board |
|---|---|
| Listening (8.3 V, 0.1 to 0.4 A) | about 0.7 W: processor 0.43 W, 3.3 V converter 0.08 W, the radio's converter 0.1 W, the rest small |
| Transmitting at 2 A, 8.3 V from 15 V | about 1.6 W: 0.6 W as above, 0.7 W in converter and coil, 0.3 W in eFuse, beads, fuse and tracks |
| Transmitting at 3 A, 8.3 V from 15 V | about 2.8 W |

Rev 7 makes the same heat as rev 6 on 58 % of the board area and in a case with two thirds of the surface, so it gets
warmer. A rough estimate for a state that lasts an hour or more, in kelvin above the room, with one temperature for the
whole board and one for the closed case (54.1 × 36.0 × 12.2 mm):

| State | Outside of the case | Board inside it | Rev 6: case, board |
|---|---|---|---|
| Listening | 11 K | 17 to 26 K | 8 K, 12 to 17 K |
| Transmitting at 2 A for a third of the time | 16 K | 24 to 37 K | 11 K, 18 to 24 K |
| Transmitting at 2 A without a pause | 26 K | 38 to 60 K | 17 K, 28 to 38 K |
| Transmitting at 3 A without a pause | 46 K | 67 to 105 K | 31 K, 49 to 67 K |

The lower figure for the board counts what the USB cable and the wires or plugs to the radio carry off, the higher one
does not. The converter chip lies another 10 to 20 K above the board at 3 A (0.9 W, into its pad and through holes
to all four layers). The case has no ventilation slots.

- **Speech, APRS and pictures are no problem.** What counts is the mean over about half an hour. One transmission of 120 s,
  the longest the firmware allows as delivered, adds about 7 K at 2 A and 16 K at 3 A to the temperature while listening.
- **Transmitting at 3 A without a pause is too much for this board in its closed case**, and at 2 A it is the limit: the
  module is made for 85 °C around it (see below), 60 K above a room of 25 °C. The firmware does not measure the
  temperature. Whoever wants to transmit for a long time without pauses takes less power, leaves the lid off, or builds
  rev 6.

What hangs on the expansion sockets comes on top: 0.15 A is 0.5 W in that device and about 0.09 W more in the converter.

Two limits follow from it:

- The module version used here (N16R8, with 8 MB of extra memory) is specified by Espressif for 65 °C around it, and
  for 85 °C when the error correction of that memory is switched on, at the cost of 1/16 of it. The firmware switches it
  on (`CONFIG_SPIRAM_ECC_ENABLE`). In a room there is margin while listening and in normal traffic; in a closed car in
  summer there is not.
- The case should be PETG, ABS or ASA. PLA softens from about 55 °C.

## 10. Not covered by calculation

- The converter as a whole: loop stability and load steps with the capacitors as they really are, temperature of
  chip and coil at 3 A, and the exact voltage (section 2).
- **Receive noise from the converter.** It switches 15 to 20 V 400,000 times a second, a few centimetres from the radio.
  Its input loop is short, the ground plane under it is whole, beads stand in its input and in the lead to the radio, and
  it stands still while the radio is off; what the radio hears of it in the 2 m and 70 cm bands can only be found with a
  radio. It would show as a weaker reception while the board feeds the radio, compared with a battery.
- The USB-C controller's I2C port (section 2.1), and chargers other than the simulated ones.
- The eFuse's footprint: drawn from the package dimensions, not taken from a library. Check it in JLCPCB's preview.
- The 3.3 V converter's behaviour on a load step with the feedback parts chosen here (section 5).
- The expansion sockets: the pads against the real part, and anything connected to them (section 8.5).
- The output pin of the eFuse on a short circuit (section 3.4).
- Which side of the board faces forward when it hangs on a UV-5R by its plugs, and whether anything collides.
- Wi-Fi range with the antenna next to the radio, and the effect of the case.
- The temperatures of section 9: an estimate that can be off by a third either way.
- Immunity to the radio's own field (section 6 covers the wires, not the field).
- Noise: hum and digital noise in the audio. The codec has its own filtered supply (FB12, C57, C58).
- Programming through the K1 connector with a real radio (the firmware's part is tested against a simulated UV-5R).
- The second PTT on a radio with two PTT buttons (section 8.6): which pull-up its input has, and which button it is.

## 11. What the recalculation changed on the board

| Part | Was | Is | Why |
|---|---|---|---|
| D11 | 1 A Schottky at the terminal | 3 A Schottky at the eFuse's output pin | Section 3.4 |
| R47 | 10 kΩ | 100 kΩ | Loaded the current-limit resistor (section 3.1) |
| R14, R19, R16 | 1.5 kΩ, 1.5 kΩ, 5.1 kΩ | 470 Ω, 470 Ω, 1.5 kΩ | Green lights drop about 2.9 V, not 2 V (section 8.3) |
| R50, R51 | 130 kΩ, 10 kΩ | 13 kΩ, 1 kΩ | Same threshold from basic parts |
| Q1 | BC847BS, one half used | MMBT3904 | Basic part, and a faster switch for the serial data |
| FB3, FB10 | 2 A beads | 2.5 A beads | Above the firmware's 2.4 A threshold |

The firmware followed where it had to: the message for a fault signal together with a low supply (section 3.6).

## 12. What revision 4 changed on the board

| Part | Was | Is | Why |
|---|---|---|---|
| U4 | AP63203WU-7, fixed 3.3 V, 1.1 MHz | AP63200WU-7, adjustable, 500 kHz | The fixed version was not in stock (section 5) |
| R60, R61, C82 | not there | 4.7 kΩ, 1.5 kΩ, 1 nF | Feedback divider of the adjustable converter |
| L1 | 4.7 µH | 6.8 µH, same size | The value for 500 kHz |
| J3, J4, R70 to R73, C90 to C93 | not there | Two sockets with their filters | Expansion: I2C and a serial port on four free pins (section 8.5) |
| Lower mounting hole | Bottom left corner | Between the USB-C socket and the screw terminal | Its old place holds the sockets |
| CC lines of the USB-C socket | Top layer through the corner | One on each layer past the socket filters | Made room for the filters |

## 13. What revision 5 changed on the board

| Part | Was | Is | Why |
|---|---|---|---|
| Q2, R10, R12, R28, C35, C40, FB9 | not there | Second PTT stage with its filter | Radios with two PTT buttons (section 8.6) |
| Tip of the 3.5 mm plug (land 4 of J5) | open | Second PTT | The contact these radios use for it |
| J2 | 7 contacts: 12V GND GND TXD SPK PTT MIC | 8 contacts: 12V GND GND TXD SPK MIC PT2 PTT | PT2 is the second PTT. PTT moved to the end: that pin stands at the inner edge of the land of the plug's sleeve, which is the PTT line, and its pad overlaps the land |
| Q1, R11, R13, R27 and the PTT line's filter | Top right, among the other filters | Left of the filters; C37 beside the transistor | The five lines leave the filters in the order in which they end at the lands and the terminal, so none has to cross another |
| Module pins | IO9: PTT | IO16: PTT, IO9: second PTT | The track from IO9 ends at the stage that now is the second one; the PTT stage has a track of its own from IO16 |
| 12 V track to the terminal | 0.6 mm above the terminal's pads | 0.9 mm above them | Room for the microphone line to its contact |

The firmware followed with version 0.5.0: the two pins, the setting, a second talk button on the page.

## 14. What revision 6 changed on the board

| Part | Was | Is | Why |
|---|---|---|---|
| Radio supply | The charger's 12 V, switched by the eFuse | A converter in front of the eFuse, 5.0 to 12.5 V, set by the firmware; 4.9 V without it | Radios that want another voltage, and chargers without a 12 V output |
| U10, L2, C100 to C107, FB13 | not there | The converter with its capacitors and input bead | Section 2.2 |
| R80 to R83, C108 | not there | Feedback divider and voltage setting by IO18 | Section 2.3 |
| U7 | CFG1 and CFG2 to ground: 12 V | CFG1 through R87 (56 kΩ): 15 V; CFG2 and CFG3 on the I2C bus of J3 | The firmware can ask for 9, 12, 15 or 20 V (section 2.1) |
| R34, R35, C63 (IO8) | USB voltage | Converter output, ahead of the eFuse | The voltage the radio gets has to be known before it is switched on |
| R85, R86, C109 (IO2) | not there | USB voltage | Tells whether the charger has followed |
| R51 | 1 kΩ: 16.8 V | 1.2 kΩ: 14.2 V | Nothing above 14.2 V reaches the radio, whatever happens to the converter |
| R53 | 1.2 kΩ: 2.8 A, 0.22 V per A | 1 kΩ: 3.3 A, 0.18 V per A | Room for a 10 W handheld |
| FB3, FB10 | 600 Ω, 2.5 A | BLM31KN471SZ1L: 470 Ω, 4 A, 20 mΩ | 3 A in FB10; one type for all three |
| Terminal contact 1, yellow light | "12V" | "V+", "RAD" | The voltage is no longer fixed |
| Via of the second PTT at R10 | In the solder pad | 0.2 mm beside it | Solder could have run into the hole |
| Board | 59 × 39 mm | 59 × 47 mm (52.7 × 47 mm without the antenna) | A strip of 8 mm between the module and the parts below it holds the converter. Everything else kept its arrangement |

The firmware followed with version 0.7.0: the voltage as a setting, `supply.c`, and support for both boards. It finds out
which board it runs on by itself (at IO18, where rev 5 has nothing and rev 6 a capacitor).

## 15. What revision 7 changed on the board

The circuit is that of rev 6: the same 127 parts with the same values, order numbers and connections. A script compared both
boards pad by pad and found no difference. What changed is where everything stands.

| What | Rev 6 | Rev 7 | Why |
|---|---|---|---|
| Board | 52.7 × 47 mm (59 × 47 mm with the antenna) | 44.1 × 32 mm (50.4 × 32 mm) | Smaller |
| Parts | On the front | 40 on the front, 83 on the back; terminal and plugs as before | The module, the sockets, the terminal, the button, the lights and both converters with their coils stay in front, everything small goes behind them |
| Layers | 2 | 4 | With parts on both sides there is no room left for a whole ground layer outside. The first inner layer is ground without a single track; the second is ground with the 3.3 V area, a small one of the USB supply and ten short tracks. All other tracks run on the outer layers |
| Radio supply | 26 mm × 1.2 mm of track to the terminal | Copper areas on both sides, holes in between | The same voltage drop on less room (section 3.3) |
| Codec | Beside the module | Behind the module | Out of the way of the converters, with the ground layer in between |
| J3, J4 | Below each other on the left edge | Side by side between module and USB-C socket, pin 1 on the right | Below the module only 13 mm of board are left |
| Mounting holes | Top right, bottom centre | Top right, bottom left: opposite corners | The board is now held at both ends |
| Names of the terminal's contacts | On the front | On the back, and in the lid of the case | No room between the terminal and the parts above it |
| Terminal to the plug lands on the front | 0.7 mm | 1.0 mm | A little more room for soldering |
| Through-connections | 0.6 mm, 0.3 mm drilled | 0.5 mm, 0.3 mm drilled. None stands in a solder pad, except in the cooling pads and in the ground land of the 2.5 mm plug | Room; solder cannot run away into them |
| Ground pads of the small parts | In the ground area as a whole | Tied to it by spokes, except C51, C57, C81, C102, C104 and R26 | Both ends of a part melt at the same time, and it can be changed with an iron. The six stand where a spoke would be in the way of the current or had no room |

The firmware stays at 0.7.0: it takes rev 7 for rev 6, which is right, because the pins are the same.

## 16. What revision 8 changed on the board

Revision 7 was reviewed before anything was ordered: against the limits JLCPCB publishes for boards and for assembly, and
for its layout around the two converters, along the supply paths and around the parts that are soldered by hand.
Revision 8 answers that list. The circuit did not change: the same 127 parts with the same values, order numbers and
connections (a script compared both boards pad by pad), the same outline, holes and connectors. Four test pads were added.

| What | Rev 7 | Rev 8 | Why |
|---|---|---|---|
| USB supply at the socket | Four through-connections and 2.4 mm of track under the socket's metal shell; two of them carried the current to the fuse | Five through-connections behind the socket (three and two), none under it. The two pairs of supply pads are joined on the inner layer, three connections carry the current to the back, and the back takes it past the socket's locating peg to the fuse | Up to 20 V, ahead of the fuse, lay under the shell with only the solder mask in between |
| ESD diodes U6, fuse F1 | Under the socket's pads | 1.35 mm and 0.9 mm nearer the edge | Room on the back for those connections and for the data lines |
| Coil L2 and capacitor C107 to the TXD land | 0.8 mm and 1.05 mm | 1.5 mm each: the radio's converter moved 0.95 mm to the left, its coil 0.7 mm, the three output capacitors 0.6 mm | They carry the radio's supply voltage, and the land beside them is soldered by hand |
| Coils to their small neighbours | 0.2 to 0.25 mm | L2 to C103 and C104 0.5 mm, L1 to C52 0.4 mm | Room to change a part |
| eFuse to R50, R53 and C80 | 0.8 to 1.0 mm | 1.0 mm | JLCPCB's distance around a package without leads |
| Through-connections in the radio's supply | Two to the fuse, three behind the eFuse | Three (of five) to the fuse, six behind the eFuse | Less current per connection |
| Input capacitors of the radio's converter | C100 on the back, its ground end 4.4 mm from the ground pin; C101's ground end 3.1 mm | C100 under the supply pins with its ground end under the ground pin, and three ground connections at that pin; C101 turned, 1.65 mm | Smaller loops for the input current |
| Ground at the eFuse | Nearest ground connection 1.8 mm from its ground pin | One at the pin | The diode and the capacitor at the output close their loop through it |
| Audio to the radio's microphone | Divider and coupling capacitor beside the 3.3 V converter, the filter at the far end, 5 mm of the line on the inner layer under the coil L2 | Divider, capacitor and filter in one row under the terminal, on the back. The line from the codec is laid by hand and stays at line level until that row; it passes the radio's converter under that chip's ground pad, between its two rows of cooling connections | Not under a coil, a switch node or an input capacitor |
| The radio's loudspeaker line | Its filter at the far end, 4 mm of the line under the coil L2 | The filter beside its land; to the terminal on the inner layer between the coil and the plug lands; behind the filter around the 3.3 V coil | The same |
| Second inner layer under the coils | Three tracks under L2 | No track under either coil; on the back the lower third under L1 is kept free too | The same |
| Supply line of the 3.3 V converter | 0.5 mm wide on the inner layer | 0.8 mm there | Lower resistance. It still passes under the codec's ground pad (see below) |
| PWM filter resistor R82 | At the converter | At the module, beside the voltage measurement | It had to make room for C100 |
| Printed text | 0.8 mm high; names of the lights 0.04 mm from the lights' outlines | 1.0 mm high with strokes of 0.16 mm, outlines 0.15 mm wide. Nothing is printed on a pad, within 0.15 mm of one or at the board edge; the lights have no outline any more; "2.5 mm" and "3.5 mm" became one line "2.5/3.5" between the two pairs of lands | JLCPCB's smallest legible print |
| Names of the terminal's contacts on the back | Above the pins | Below the pins | The microphone row stands above them, 1.5 mm from the pins that are soldered by hand |
| Copper to the board edge | 0.3 mm | 0.4 mm everywhere (the shell tabs of the USB-C socket, as before, 0.33 mm); the plug lands end 0.4 mm before the edge | Enough for a V-scored panel too |
| Light resistor R16 | 0.2 mm from the screw boss of the case | Turned, 1.0 mm | The case |
| Fit check of the case | Against one block for all parts on the back | Against the outline of every part on the back, written from the board file | The block was cut out at the bosses, so it could not see a part there |
| Test pads | None | TP1 ground, TP2 3.3 V, TP3 output of the radio's converter, TP4 USB voltage behind the fuse | Measuring on the first board |
| Tracks | 642 mm, 207 through-connections | 696 mm, 211 | The two audio lines take a longer way round on purpose (together 26 mm more) |

Left as it was, and why:

- **Which way round the parts on the back lie in the placement file.** The rule is taken from two programs others use; only
  JLCPCB's placement preview can show that it is right. Look at every part with a pin 1 or a polarity there before ordering.
- **The 3.3 V converter's supply line under the codec.** A line of its own past the radio's converter was laid twice and
  taken out again: it cut the inner layer in two, and eight other lines needed detours of 8 to 45 mm. The line carries
  0.4 A at most and loses less than 20 mV; under the codec it lies between the ground layer and the codec's own ground pad.
- **The bridge between the two D- pads at the USB-C socket**, 1 mm of track at the pad row behind the shell. Without it
  the data lines need five through-connections instead of two. The AIOC has the same bridge in the same place.
- **The USB-C socket's front slots, 0.5 mm from the board edge.** The socket has to reach through the wall of the case;
  the AIOC has the same socket 0.58 mm from its edge.
- **Fuse F1, 3 A fast**, with up to 2.7 A through it at 12.5 V and 3 A out (section 3.5). Not a question of layout.
- **C101 and D11 have no ground connection of their own right at their ground pads** (1.9 and 1.4 mm to the nearest): the
  copper of the radio output lies behind the one, the eFuse's input in front of the other.
- **Push-to-talk and data lines under the coils.** Their filters stand on the back under L2, the PTT stage under L1, as
  before; these lines switch between 0 and 3.3 V and carry no audio.

The firmware stays at 0.7.0: for it, revision 8 is revision 6.
