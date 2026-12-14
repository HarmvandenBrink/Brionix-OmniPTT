# Brionix OmniPTT rev 5: design calculations

What was calculated or simulated for the board, with the numbers. Nothing here has been measured: the board has not been
built. Part numbers refer to the [schematic](brionix-omniptt-schematic.pdf).

The numbers come from three scripts in [`sim/`](sim), so they can be reproduced:

| Script | What it does | Needs |
|---|---|---|
| `python3 calc.py` | eFuse settings, voltage drops, measuring errors, converter, lights, serial timing, second PTT, audio levels | nothing |
| `python3 clamp.py` | The eFuse's output pin when it opens on a short circuit, with the Schottky diode in different places | `ngspice` |
| `python3 filters.py` | RF attenuation of the filters, audio response | `ngspice` |

Data of the parts were taken from their datasheets: the eFuse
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

Redoing the calculations for rev 3 changed the design in six places; they are marked **changed** below and listed in
section 11.

## 1. What the radio draws

| State | Current | Source |
|---|---|---|
| Standby | up to 75 mA | UV-5R manual |
| Receiving | 380 mA | UV-5R manual |
| Transmitting, high power | up to 1.4 A | UV-5R manual |
| Transmitting, high power | 2.0 A | Measured by one reviewer of the battery eliminator |

The manual's figures are at the battery voltage of 7.4 V. The battery eliminator turns 12 V into 7.4 V. The same reviewer
found a linear regulator (LM317, a 1.5 A part) inside, and a linear regulator draws the same current at its input as it
delivers. The design therefore assumes **2 A at 12 V** as the worst case, and the eliminator itself then turns about 9 W
into heat while transmitting. That is more than such an eliminator can handle for long: transmit on low power, or use an
eliminator with a switching converter.

## 2. Supply: USB-C with Power Delivery

The USB-C socket is the only supply. U7 (CH224A) sits on the two CC lines and asks the charger for a fixed voltage.

| Item | On this board | Datasheet |
|---|---|---|
| Voltage asked for | CFG1 and CFG2 to ground, CFG3 open: **12 V** | Level table: 0 0 0 = 9 V, 0 0 1 = 12 V, 0 1 1 = 20 V, 0 1 0 = 28 V, 1 x x = 5 V. CFG2 and CFG3 have pull-up resistors inside, so an open pin reads 1 |
| Supply pin VHV (pin 1) | to the fused USB voltage, with C71 (1 µF, 50 V) | 1 µF to ground; rated 32 V |
| VBUS pin (pin 8) | tied to pin 1 | "must be shorted to VHV" |
| DP, DM, PG | open | Not needed for Power Delivery; the USB data lines stay free for flashing and the log |

| Item | Calculation | Result |
|---|---|---|
| Power needed | 12 V × (2.0 A radio + 0.06 A board) | 25 W while transmitting on high power: a charger whose 12 V output gives 2.1 A or more (in practice 30 W or more, with 12 V on its label). 13 W is enough for 1 A |
| Capacitance on the USB voltage | C41 10 µF + C50 10 µF + C71 1 µF | 21 µF. The USB standard allows a device 10 µF before the voltage has been negotiated (as remembered, not looked up). Boards like this commonly have more, and the charger starts at 5 V and ramps slowly, but it is a deviation |
| Start-up | A charger begins at 5 V; the 3.3 V converter works from 3.8 V | The processor starts on 5 V while U7 negotiates; 12 V follows a fraction of a second later. "Switch the radio on at start-up" waits until the voltage has been between 10.5 and 16 V for 0.2 s, and gives up with a message after 5 s |

What can go wrong, and what then happens:

| Case | Result |
|---|---|
| Charger without a 12 V output (12 V is optional in USB Power Delivery), or a computer port | The voltage stays at 5 V (or whatever the chip settles on; the datasheet does not say). The board runs; the firmware keeps the radio off below 10.5 V and shows the measured voltage; the 12V light blinks |
| Charger too weak for the transmit current | The voltage sags or the charger switches off. Below 9 V for 0.3 s the firmware switches the radio off and says so |
| Bad solder joint on CFG2 (pin 2 of U7) | The chip reads 0 1 1 and asks for 20 V. The eFuse does not pass anything above 16.8 V (section 3), the firmware does not switch on above 16 V. Everything on the USB voltage is rated for it: converter 32 V, eFuse 28 V, CH224A 32 V, capacitors 50 V |
| Bad solder joint on CFG1 (pin 9) | Not defined by the datasheet. If the chip took it for the 28 V setting, a charger and cable of the newest kind (EPR, above 100 W) could deliver 28 V, which is the eFuse's absolute limit. With any other charger nothing happens |

## 3. Radio supply: the eFuse

U9 (TPS259470A) replaces the P-channel switch, the measuring resistor and the current amplifier of rev 2. It switches
the 12 V to the radio, limits the current, ramps the voltage up slowly, blocks an input that is too high, keeps the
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
| Current limit | R53 1.2 kΩ | 3334 ÷ 1200 | **2.78 A** (2.50 to 3.06 A: ±10 % above 1 A). The eFuse holds the current there; if that lasts it gets hot and switches off, and the firmware then keeps it off |
| Fast trip on a short circuit | | 201 % of the limit | 5.6 A, within 0.5 µs |
| Over-voltage lock-out | R50 13 kΩ, R51 1 kΩ **changed** | 1.20 V × 14 rising, 1.09 V × 14 falling | Off above **16.8 V** (16.2 to 17.5 V with 1 % resistors), on again below 15.3 V. The pin sees 0.75 to 1.43 V between 10.5 and 20 V (recommended 0.5 to 1.5 V) |
| Slow start | C80 10 nF | 2000 ÷ C in pF, in V/ms | **0.2 V/ms**: 12 V in 60 ms (35 to 164 ms over the tolerance of the pin's current). 10 nF is the largest value the datasheet allows without a series resistor |
| On and off | IO17, R26 100 kΩ to ground | Thresholds 1.20 V rising, 1.09 V falling | Off while the processor's pin floats during a reset. Low also stops the eFuse from trying again after a fault |
| Fault signal | IO46, pull-up inside the processor | Open drain, 12 Ω when low | Low while it limits the current, on over-temperature (which is how a lasting overload or a short circuit ends), on a current-limit resistor that is open or shorted, and while it blocks reverse current. Not on over- or under-voltage |
| Current monitor | R53, then R47 100 kΩ **changed** and C73 100 nF to IO3 | 182 µA per A (165 to 200) × 1.2 kΩ | **0.218 V per A** (0.198 to 0.240). 0.61 V at the limit, 1.22 V at the fast trip: inside the converter's 1.25 V range |

R53 does two jobs: it sets the limit and it turns the monitor current into a voltage. A filter on that voltage therefore
loads the limit setting. As first drawn (R47 10 kΩ) the limit was 12 % higher for about a millisecond after a fast
change; with 100 kΩ it is 1.2 %. The datasheet also asks for less than 50 pF on the pin, which R47 takes care of by
standing between the pin and C73.

The over-voltage divider was 130 kΩ / 10 kΩ. 13 kΩ / 1 kΩ gives the same threshold from two parts of JLCPCB's basic
list; it draws 0.86 mA at 12 V (10 mW in R50).

### 3.2 Switching on

The eFuse charges the capacitor in the battery eliminator at a constant current, the slew rate times the capacitance.
While it does, the voltage that is not yet at the output lies across the eFuse.

| Capacitor in the eliminator | Charging current | Energy in the eFuse | Mean power for 60 ms |
|---|---|---|---|
| 470 µF | 0.09 A (0.16 A at the fastest slew) | 34 mJ | 0.6 W |
| 1000 µF | 0.20 A (0.35 A) | 72 mJ | 1.2 W |
| 2200 µF | 0.44 A (0.76 A) | 158 mJ | 2.6 W |
| 4700 µF | 0.94 A (1.62 A) | 338 mJ | 5.6 W |

All of these stay below the current limit with the radio's standby current on top. How much of this the 2 × 2 mm package
takes before it reaches its 154 °C shutdown was not checked against the datasheet's graph; up to 2200 µF the power is
small enough not to expect trouble. The firmware does not judge voltage, current or the fault signal in the first 0.4 s
after switching on.

### 3.3 Loss and voltage drop

| Path at 2 A | Resistance | Drop |
|---|---|---|
| USB-C cable, both wires (limit of the USB-C standard as assumed here: 0.75 V at 3 A) | 250 mΩ | 0.50 V |
| USB-C socket, fuse F1 (assumed 20 mΩ) | 40 mΩ | 0.08 V |
| 12 V track on the bottom, 34 mm × 1.5 mm | 11 mΩ | 0.02 V |
| eFuse | 28 mΩ (45 mΩ at most) | 0.06 V (0.09 V) |
| Bead FB10 (assumed 50 mΩ) | 50 mΩ | 0.10 V |
| 12 V track to the terminal, 26 mm × 1.2 mm; ground return; terminal | 24 mΩ | 0.05 V |
| **Charger to radio output** | 0.40 Ω | **0.81 V** |

The eliminator sees 11.2 V from a 12.0 V charger and 10.6 V from one at 11.4 V; a linear eliminator needs its 7.4 V plus
about 2 V. Rev 2 lost 1.2 V on the same path, most of it in a diode that is no longer there.

Heat on the board at 2 A: 0.49 W in fuse, tracks, eFuse and bead together; the eFuse itself 0.11 W (0.18 W at most),
which puts its junction 8 to 13 K above the board. The beads in the 12 V path are rated 2.5 A **changed** (they were
2 A parts); the firmware switches off above 2.4 A.

### 3.4 Short circuit at the output

When the eFuse opens on a short circuit, the current in the bead FB10 and in the cable goes on flowing, and the charge
of the capacitor at the eFuse's output (C81) swings through the bead into the short. Both pull the output pin below
ground. The datasheet allows −0.3 V there (−0.8 V for less than a microsecond) and recommends a Schottky diode at the
output for this reason. `clamp.py` simulates it:

| Schottky diode | Lowest voltage at the pin: short at the terminal | Short behind 1 m of cable | Below −0.8 V for |
|---|---|---|---|
| None | −16.8 V | −17.2 V | 31 to 33 µs |
| 1 A type at the terminal, behind the bead (as first drawn) | −16.8 V | −12.9 V | 9 to 31 µs |
| 1 A type at the output pin | −2.0 V | −1.6 V | 6 to 7 µs |
| **3 A type at the output pin (as built)** | **−1.1 V** | **−0.9 V** | **2 to 3 µs** |
| As built, but with a 10 µF capacitor for C81 | −1.3 V | −1.1 V | 5 to 6 µs |

Three things follow, and all three were **changed**:

- D11 sits at the eFuse's output pin, before the bead. At the terminal it did nothing for the pin.
- D11 is a 3 A type (DSS34 in SOD-123FL) instead of a 1 A one: it carries 10 to 14 A for some microseconds, and its
  forward voltage at that current is what the pin sees.
- C81 stays at 1 µF, the value the datasheet asks for. A larger capacitor looks safer but holds more charge to swing
  through the bead.

What remains: in this simulation the pin still dips to about −1 V for 2 to 3 µs, more than the datasheet allows. A
diode large enough to prevent that (SMB or bigger) does not fit on this board. The diode model is an estimate and the
chip's own behaviour below ground is not in it, so this is the first thing to look at with an oscilloscope: short the
terminal with the radio supply on and watch the output pin.

### 3.5 Fuse F1

F1 (3 A, fast, Littelfuse 466 series) sits in the USB voltage before everything else. The eFuse limits the radio at
2.5 to 3.1 A, so F1 does not blow on a radio fault; a fuse carries its rated current indefinitely. It is there for a
fault on the board itself, in front of or inside the eFuse, with a supply that can deliver more than a USB-C charger
is supposed to.

### 3.6 What the firmware does with it

`firmware/main/guard.c`; every value is checked every 20 ms.

| Condition | Action |
|---|---|
| More than 2.4 A for 0.1 s | Radio off: "radio draws too much current". Below the eFuse's own limit, so the firmware normally acts first and says why |
| Fault signal low for 40 ms | Radio off: "overload or short circuit at the radio output", or "supply voltage dropped" when the supply is below 10.5 V at that moment (the eFuse then blocks reverse current, which also pulls the fault signal low) |
| More than the transmit threshold (default 0.55 A, settable 0.2 to 2.5 A) for longer than the set time (default 5 s, 0 = off) while nobody holds the button | Radio off: "radio transmitted without the button". The manual gives 0.38 A for receiving with the speaker at full volume, and with the K1 plug in the speaker is off, so 0.55 A lies above listening and below transmitting. The manual gives no figure for low-power transmitting: check the current on the page and adjust |
| Button held for 0.7 s and less than the threshold | Warning on the page: "the radio does not seem to transmit" |
| Supply below 10.5 V or above 16 V | Radio is not switched on |
| Supply below 9 V for 0.3 s, or above 16 V for 0.1 s, while on | Radio off |

A fault stays shown until the radio is switched on again; until then the firmware holds the eFuse's enable pin low.

## 4. Measurements

| Quantity | Chain | Error |
|---|---|---|
| Supply voltage | R34 / R35 (100 kΩ / 10 kΩ, factor 11), C63, IO8, converter range to 1.75 V | 12 V gives 1.09 V; the range ends at 19 V. About ±0.5 V at 12 V (2 % for the divider, 20 mV assumed for the processor's converter) |
| Radio current | Monitor of the eFuse (±6 % from 1 A, ±10 % below), R53 1 %, R47 / C73 (10 ms), IO3, converter range to 1.25 V | ±0.10 A at 0.1 A, ±0.15 A at 0.55 A, ±0.20 A at 1.5 A, ±0.26 A at 2.4 A. One step of the converter is 1.4 mA |

The 20 mV for the processor's converter is an assumption on the safe side; Espressif gives no single figure for it. The
zero of the current measurement is taken at start-up, when the radio supply is off, and subtracted (limited to 0.15 A);
that also removes what the pin's leakage current causes in R47.

The errors are small against what the firmware decides with them: listening lies below 0.4 A and transmitting above
1 A; the over-current threshold of 2.4 A can be anything from 2.1 to 2.7 A in reality, and the eFuse's own limit starts
at 2.5 A.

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
| Input current | 3.31 V × 0.17 A ÷ (0.85 × input voltage) | 55 mA at 12 V, 132 mA at 5 V, 33 mA at 20 V |
| Inductor | The data sheet's table gives 6.8 µH for 3.3 V at 500 kHz | L1 is 6.8 µH (rev 3: 4.7 µH for 1.1 MHz) |
| Inductor ripple current | 3.31 × (1 − 3.31/Vin) ÷ (6.8 µH × 500 kHz) | 0.70 A at 12 V, 0.33 A at 5 V, 0.81 A at 20 V: 35 % of the converter's 2 A at 12 V, inside the 30 to 50 % the data sheet asks for |
| Peak inductor current | 0.55 A (with the sockets loaded) + ripple/2 | 0.96 A at most, against 3.4 A saturation and the converter's limit of 2.5 A or more |
| Output ripple | 0.70 ÷ (8 × 500 kHz × about 37 µF effective) | about 5 mV (rev 3: 1.4 mV) |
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
| 12 V output: C45 1 nF at the terminal, bead FB10, C81 1 µF | −90 dB | −72 dB |

The model includes the capacitors' own inductance and the bead's parallel capacitance, but not the board: ground
impedance and coupling around the filter limit a real two-layer board to roughly 40 to 60 dB. Since rev 3 the plugs can sit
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
| 12V (yellow), TX (red) | AlGaInP, about 1.9 V | 1.5 kΩ | 0.9 mA |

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
output). The four signals are pins IO7, IO5, IO4 and IO6 of the module. All four can also be plain inputs or outputs or
analogue inputs (ADC1 channels 6, 4, 3 and 5), so the sockets double as free pins. The firmware of this revision does
not use them: they stay high-impedance.

| Item | Calculation | Result |
|---|---|---|
| Each signal line | 470 Ω in series (R70 to R73), 100 pF to ground at the socket (C90 to C93) | Low-pass at 3.4 MHz, time constant 47 ns |
| Against the radio's own signal on the cable | 100 pF is 11 Ω at 145 MHz and 3.7 Ω at 435 MHz | A 100 Ω source is divided by 10 (20 dB) and 28 (29 dB) at the socket, and the resistor against the pin's 5 pF by a further 2.4 and 6.5. Estimates with ideal parts, not simulated |
| Serial port | Rise time 2.2 × RC = 103 ns | A tenth of a bit at 970 kbit/s: 9,600 and 115,200 bit/s are far below |
| I2C | Low level seen by the device when the board pulls down through 470 Ω | 0.58 V with a 2.2 kΩ pull-up on the device, 0.30 V with 4.7 kΩ; the limit is 0.99 V |
| I2C pull-ups | None on the board | Boards made for these sockets carry their own. A bare chip without pull-ups needs them added; the processor's own (about 45 kΩ) are too weak for 100 kHz with 100 pF on the line |
| Wrong plug, or a short circuit | 3.3 V ÷ 470 Ω | 7 mA at most through a pin: a sensor in the serial socket or a shorted wire does no harm |
| 3.3 V pins | From the module's own capacitors (22 µF and 100 nF, 4 mm away), no separate filter | Allow 0.15 A for both sockets together (section 5). A board with large capacitors, plugged in while running, pulls the rail down for a moment and can reset the processor: plug in with the power off |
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
| Listening | about 0.6 W: processor 0.43 W, converter 0.08 W, the rest small |
| Transmitting at 2 A | about 1.1 W: the above plus 0.49 W in the 12 V path |

In the printed case of 62.7 × 43.0 × 12.2 mm (0.0080 m² of surface, about 10 W per m² and kelvin to the room) that is
8 K at the outside of the case while listening and 14 K while transmitting without a pause; the module inside runs
perhaps 30 K above the room in that last state. The case has no ventilation slots; the open side for the plugs and the
opening around the terminal let a little air through. A rough estimate, not a model.

What hangs on the expansion sockets comes on top: 0.15 A is 0.5 W in that device and about 0.09 W more in the converter.

Two limits follow from it:

- The module version used here (N16R8, with 8 MB of extra memory) is specified by Espressif for 65 °C around it, and
  for 85 °C when the error correction of that memory is switched on, at the cost of 1/16 of it. The firmware switches it
  on (`CONFIG_SPIRAM_ECC_ENABLE`). In a room there is ample margin either way; in a closed car in summer there is not.
- The case should be PETG, ABS or ASA. PLA softens from about 55 °C.

## 10. Not covered by calculation

- The eFuse's footprint: drawn from the package dimensions, not taken from a library. Check it in JLCPCB's preview.
- The 3.3 V converter's behaviour on a load step with the feedback parts chosen here (section 5).
- The expansion sockets: the pads against the real part, and anything connected to them (section 8.5).
- The output pin of the eFuse on a short circuit (section 3.4).
- Which side of the board faces forward when it hangs on a UV-5R by its plugs, and whether anything collides.
- Wi-Fi range with the antenna next to the radio, and the effect of the case.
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
