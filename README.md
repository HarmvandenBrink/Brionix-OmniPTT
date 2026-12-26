<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="brand/brionix-omniptt-on-dark.svg">
    <img src="brand/brionix-omniptt.svg" alt="Brionix OmniPTT" width="420">
  </picture>
</p>

# Brionix OmniPTT

A stand-alone board that puts a Baofeng UV-5R (or another handheld with the two-pin "K1" Kenwood connector) on your network.
You open a web page on a laptop or phone, listen to the radio and talk through it with a push-to-talk button.
No Raspberry Pi and no PC: an ESP32-S3 on the board does everything over Wi-Fi. The page also receives and sends APRS
packets and SSTV pictures. Radios with another connector need an adapter to K1; [a Radtel RT-950 Pro](#with-a-radtel-rt-950-pro),
for example.

![The board with its two jack plugs (3D render of the design)](doc/img/render-hero.jpg)

The radio interface follows the [AIOC by Simon Küppers](https://github.com/skuep/AIOC), the project this one grew out
of. [NOTICE.md](NOTICE.md) has the origin, the credits and the licences.

## What it does

| | |
|---|---|
| Listen and talk | Web page over HTTPS: live receive audio, hold-to-talk button (mouse, touch or space bar), level meter |
| Data modes | The page decodes what the radio receives and makes the sound of what you send: APRS (positions, messages with confirmation) and SSTV pictures (Martin, Scottie, Robot and PD modes). Nothing to install on the phone |
| Two PTT buttons | A second PTT output for handhelds that have two PTT buttons, one for each frequency (Baofeng UV-82 and relatives), with a second talk button on the page. Off until you switch it on in the settings |
| Audio | ES8311 codec, 16 kHz mono, 16 bit; receive gain and transmit level adjustable in the settings page |
| Radio supply | **5.0 to 12.5 V, set in the settings page** in steps of 0.1 V, up to 3 A (not for transmitting without pauses, see [heat](doc/design-calculations.md#9-heat)). 5.0 V as delivered. A converter on the board makes it; the radio is only connected once the board has measured the right voltage |
| Radio on/off | Through an electronic fuse (TPS259470A): slow start, current limit at 3.3 A, off at once on a short circuit, off above 14.2 V. After a fault it stays off until you switch it on again |
| Radio supply watch | Measures the voltage the radio gets and the current it draws. Switches the radio off when it transmits without the button (stuck transmitter), draws more than 3.1 A, or its voltage leaves the set value (0.6 V above, 15 % below). Warns when the button is held and the radio does not transmit |
| Safeguards | Transmitter drops when the browser disconnects, when no audio arrives for 2 s, and after a time limit (default 120 s). After a reset or crash the PTT and radio-power outputs are off |
| Programming | Lends the radio's serial port to CHIRP over the network, for a limited time, switched on from the settings page |
| Access | Password, sign-in lock after five wrong attempts, up to four users at once (one can transmit at a time) |
| Supply | Nearly any USB-C charger with Power Delivery: the board asks for 9, 12, 15 or 20 V, whichever suits the radio's voltage, and never for more than 20 V. One supply feeds board and radio. 3 A fuse on the board. About 0.7 W for the board itself (calculated) |
| Lights | Wi-Fi, radio supply, receiving, transmitting, power |
| Network | 2.4 GHz Wi-Fi; found as `https://omniptt.local` |
| Updates | Firmware upload from the settings page, with automatic return to the previous version if the new one does not come up |
| Expansion | Two small sockets for later additions: I2C in the pin order of Qwiic and STEMMA QT boards, and a serial port (for a GPS receiver, for example). The firmware does not use them yet |
| Board | 44.1 × 32 mm (50.4 × 32 mm with the module's antenna, which hangs over the edge), four layers, 1.2 mm, 127 parts on both sides and four test pads, two M2.5 holes |
| Case | Printable, 54 × 36 × 12 mm, see [`case`](case) |

**Revision 8, 7 or 6.** This is revision 8, the small one: revision 7 after a review of its layout, with the same circuit,
the same parts and the same outline (what changed and what did not: section 16 of the
[design calculations](doc/design-calculations.md)). Revision 6 has the same circuit on a board of 52.7 × 47 mm with all
parts on the front and two layers: $38 cheaper per order, cooler, and easier to measure and to change, which counts for a
first board. The firmware is the same for all three. Revisions 6 and 7 are in the history of this repository, as commits
`72ae7c2` and `5bb5a4e`.

## How it works

![Block diagram: charger, USB-C controller, converter for the radio, eFuse and 3.3 V converter, ESP32-S3 with codec and filters, radio, browser](doc/img/block-diagram.png)

**The radio side.** A handheld with a K1 connector has two jacks. The 2.5 mm jack carries the speaker audio and the
radio's serial data output, the 3.5 mm jack the microphone input and the PTT contact, which is also the radio's serial
data input. The board connects to those five lines, either with two jack plugs soldered to its edge (it then plugs
straight into the radio) or with a cable on its screw terminal. A transistor pulls the PTT contact to ground to
transmit; the speaker signal is divided down and the microphone signal attenuated so that both fit the codec. Radios
with two PTT buttons take the second one on the tip of the 3.5 mm plug; a second transistor serves that contact, and
it stays off unless the settings say the radio has it. Every line passes a small filter (capacitor, ferrite bead,
capacitor) that keeps the radio's own transmit signal out of the board.

**Audio.** The ES8311 codec samples the radio's speaker signal and plays the microphone signal, both at 16 kHz, 16 bit,
mono. The ESP32-S3 talks to it over I2S and I2C.

**Power.** The only supply is the USB-C socket. A small chip (CH224A) speaks USB Power Delivery with the charger: it asks
for 15 V by itself, and the firmware can read what the charger offers and ask for 9, 12, 15 or 20 V. From there the
voltage goes two ways: through a buck converter to 3.3 V for the electronics, and through a second converter (LMR33630A,
3 A) to the voltage that is set for the radio. The processor sets that voltage with a filtered pulse signal and measures
what comes out. An electronic fuse behind it is the radio's on/off switch and its protection in one: it starts slowly,
limits the current, opens on a short circuit or above 14.2 V and reports the current. From voltage and current the
firmware knows whether the radio is listening or transmitting, and switches it off when something is wrong. While the
processor restarts the fuse is open and the converter falls back to 4.9 V.

**The firmware** (ESP-IDF, C, [`firmware`](firmware)) joins your Wi-Fi network and serves one page over HTTPS. The page
opens a WebSocket: the board sends the receive audio in 20 ms frames, the page sends the microphone audio while the
button is held, and short JSON messages carry push-to-talk, radio power and a status line twice a second. APRS and SSTV
are the page's own work ([`modem.js`](firmware/main/www/modem.js)): to the board they are audio like any other. The limits
that keep the transmitter from sticking (connection lost, no audio, time limit) run in the main loop, apart from the
web server, with a watchdog behind them; after any restart both outputs are off. A first-time setup page on the
board's own Wi-Fi network takes your network name and a device password. A programming mode hands the radio's serial
port to [CHIRP](https://chirpmyradio.com) as a network port for a limited time, so the radio can be programmed without
a cable. [The firmware README](firmware/README.md) describes all of it, including the messages on the WebSocket.

**Expansion.** Four pins of the module go to two four-pin sockets next to the USB-C socket: J3 for I2C boards (the bus the
USB-C controller is on as well) and J4 with a serial port. Each line has a series resistor and a small capacitor against
the radio's signal. They are there for later additions such as a GPS receiver, a display or a sensor; the firmware does
not use the sockets yet.

## The page

| Listening | Transmitting | Sign-in |
|---|---|---|
| <img src="doc/img/page-listening.png" alt="The operating page while listening" width="260"> | <img src="doc/img/page-transmitting.png" alt="The operating page while transmitting" width="260"> | <img src="doc/img/page-sign-in.png" alt="The sign-in page" width="230"> |

| APRS | Receiving a picture | Sending a picture |
|---|---|---|
| <img src="doc/img/page-aprs.png" alt="The APRS tab: position, message and what was heard" width="260"> | <img src="doc/img/page-sstv-receiving.png" alt="The Pictures tab while a picture comes in" width="260"> | <img src="doc/img/page-sstv-send.png" alt="The Pictures tab with a photo ready to send" width="260"> |

The firmware's own pages, taken from its PC test build with a simulated radio ([`firmware/host_test`](firmware/host_test)).
The bar is the receive level; beside the power button stands the voltage that is set for the radio, and the line below
shows the USB-C voltage, the voltage and current of the radio and the firmware version. [The settings
page](doc/img/page-settings.png) has the voltage for the radio, the audio levels, the transmit time limit, the supply
watch, programming mode, the network and the firmware update. Set there to a radio with two PTT buttons, the operating
page has [two talk buttons](doc/img/page-two-ptt.png).

## Pictures

All pictures are 3D renders of the design files.

| | |
|---|---|
| ![Top](doc/img/render-top.jpg) Top | ![Back](doc/img/render-bottom.jpg) Back: codec, USB-C controller, the filters of the radio lines |
| ![Supply side](doc/img/render-supply.jpg) Supply side: USB-C socket, screw terminal, the coils of the two converters | ![Radio side](doc/img/render-radio.jpg) Radio side: jack plugs and screw terminal |
| ![Expansion sockets](doc/img/render-expansion.jpg) The two expansion sockets | ![Case, closed](doc/img/case-closed.jpg) In its case |
| ![Case, opened](doc/img/case-open.jpg) Case opened | ![Case from the radio's side](doc/img/case-radio-side.jpg) Seen from the radio's side |

More: [the case parts as printed](doc/img/case-print.jpg), and the drawings made from the board file: where each part
stands on the [front](doc/img/board-assembly.png) and the [back](doc/img/board-assembly-back.png), and the copper of the
[front](doc/img/board-top-copper.png), the [second inner layer](doc/img/board-inner-copper.png) and the
[back](doc/img/board-bottom.png); the first inner layer is ground all over. How the renders are made:
[`doc/render`](doc/render); the block diagram is drawn by `doc/blockdiagram.py`.

## Documents

- [Schematic (PDF)](doc/brionix-omniptt-schematic.pdf)
- [Design calculations](doc/design-calculations.md): voltages, currents, the eFuse, the converter, filters, simulations
- [What an order costs](doc/ordering-cost.md), and how to place it
- [Firmware](firmware/README.md): build, flash, how it works, programming with CHIRP, tests
- [Case](case/README.md): files for printing
- [Logo](brand): the Brionix logo as SVG and PNG, and the script that draws it

## What you need

1. The assembled board (see [Ordering the board](#ordering-the-board)).
2. If the board is to feed the radio, something that takes the place of its battery. The voltage follows from it:
   - a **dummy battery that leads straight to the radio's battery contacts** gets what the battery would give: 7.4 to 8.4 V
     for a radio with a 7.4 V battery, such as the UV-5R and the RT-950 Pro. This stays coolest;
   - a **battery eliminator with a car plug** gets 12 V. Cheap ones contain a small linear regulator and get very hot at
     high transmit power: transmit on low power with those.

   A radio can also stay on its own battery; then say so in the settings, and the board only does audio and PTT.
3. A connection to the radio's two jacks, one of:
   - **two jack plugs with solder lugs**, 2.5 mm and 3.5 mm, three contacts each, soldered to the lands on the board's
     edge. The board then plugs straight into the radio;
   - **a cable with the K1 plugs** on the screw terminal. The easiest source is the cable of a cheap Baofeng
     speaker-microphone or programming cable: cut it and put the wires in the terminal.
4. A **USB-C charger with Power Delivery** and a USB-C cable. It does not have to list 12 V. How strong it must be depends
   on the radio: 30 W is enough for up to 8.4 V, 45 W for up to 12.5 V, both at the full 3 A, and 20 W for 5 V. Many
   20 W chargers stop at 9 V: at 8.3 V they do for a radio on low power only, and the page says so. When a charger's
   voltages are too low altogether, or on a computer port, the board works but keeps the radio off, and the page says
   what the charger would have to offer. Too little *power* does not show beforehand: such a charger switches itself off
   when the radio transmits. Use a charger of its own: some with several sockets interrupt all of them when another
   device is plugged in.
5. For flashing: a USB-C cable and a computer with ESP-IDF.

## Connections

**J2, screw terminal** (eight contacts, 2.54 mm; the names are printed on the back of the board and stand in the lid of the
case. Seen from the side of the wire openings, pin 1 is on the left)

| Pin | Name | Connect to |
|---|---|---|
| 1 | V+ | Positive of the dummy battery or battery eliminator. This is an output: the voltage from the settings, 5.0 to 12.5 V, switched and protected by the board |
| 2 | GND | Its negative |
| 3 | GND | Ground of the radio cable (2.5 mm sleeve) |
| 4 | TXD | 2.5 mm ring: serial data from the radio, used for programming |
| 5 | SPK | 2.5 mm tip: audio from the radio |
| 6 | MIC | 3.5 mm ring: audio to the radio |
| 7 | PT2 | 3.5 mm tip: the second PTT of a radio with two PTT buttons, pulled to ground to transmit on its other frequency. Leave it empty on any other radio |
| 8 | PTT | 3.5 mm sleeve: pulled to ground to transmit. Also the radio's serial data input |

On a radio with one PTT button the tip of the 3.5 mm plug is not a PTT contact: it carries a supply voltage for
accessories such as a speaker-microphone. The board leaves it alone unless you set *Radio has two PTT buttons* in the
settings. Check a cut cable with a multimeter before connecting it: wire colours differ between cables.

**J5, lands for two jack plugs** on the right edge, upper pair for the 2.5 mm plug, lower pair for the 3.5 mm plug.
Tip and ring lugs go on the front, the sleeve lug on the back; the lines are the same as on the terminal, with the
second PTT on the tip of the 3.5 mm plug. The spacing and the lands are those of the AIOC. With the plugs fitted, only
pins 1 and 2 of the terminal are used.

Pin 8 of the terminal comes through the board at the inner edge of the land for the 3.5 mm plug's sleeve, and its pad
overlaps that land (both are the PTT line). The terminal's body stands 1.0 mm from the lands on the front. That gives
the order of soldering:

1. Cut the sleeve lugs of both plugs so that they will end about 6 mm from the board edge: that keeps them on their
   lands, and the one of the 3.5 mm plug short of pin 8.
2. Solder the tip and ring lugs of both plugs on the front, while the terminal is not yet in the way. Keep the solder on the
   lands: 1.5 mm beside the TXD land is a contact of the coil L2, and that carries the radio's supply voltage.
3. Solder the terminal.
4. Solder the two sleeve lugs on the back last: done earlier, the solder on the 3.5 mm plug's land can close the hole
   of pin 8.
5. Before the first power, check with a multimeter that none of pins 4 to 8 of the terminal has a short circuit to V+
   (pin 1), to ground (pin 2) or to that contact of the coil.

Use a fine tip on the back: the nearest small parts are 1.1 mm from the lands and 1.3 mm from the terminal's pins.

**J1, USB-C**: supply for board and radio from a charger with Power Delivery, and flashing and log output from a computer.
A computer port gives 5 V: enough for the board, and the radio output then stays off. There is no other supply input.

**J3 and J4, expansion sockets**, side by side between the module and the USB-C socket, J3 on the left. Four pins, 1 mm
apart, for JST SH plugs, which go in from above; in the case they are reached through a window in the lid. With the USB-C
socket towards you, pin 1 of each is on the right.

| Pin | J3, I2C | J4, serial |
|---|---|---|
| 1 | GND | GND |
| 2 | 3.3 V | 3.3 V |
| 3 | SDA (module pin IO7) | TXD, the board's output (IO4) |
| 4 | SCL (IO5) | RXD, the board's input (IO6) |

J3 has the pin order of Qwiic and STEMMA QT boards, so their cables fit. Every signal has 470 Ω in series and 100 pF
to ground, and the 3.3 V pins can give about 0.15 A for both sockets together. Plug in with the power off. The board's
own USB-C controller is on the bus of J3 as well, at address 0x22 or 0x23: a device with one of these addresses (the light
sensor BH1750, for example) cannot join. The two signal pins of J4 can also be used as plain inputs, outputs or analogue
inputs. This firmware does not use the sockets yet.

**Button BOOT**: hold while plugging in USB to force flashing mode. Hold for 5 seconds while running to erase all settings.

**Test pads.** Four bare round pads of 1 mm on the front, without a name printed beside them (they are named on the
[assembly drawing](doc/img/board-assembly.png)): TP1 ground and TP2 3.3 V below the I2C socket, TP3 the output of the radio's
converter between the capacitors C41 and C105, TP4 the USB voltage behind the fuse, left of the bead FB3.

**Lights** (along the top edge)

| Light | Meaning |
|---|---|
| WIFI (green) | Slow blinking: waiting for first-time setup. Fast blinking: joining the network. On: connected. On with a short gap every 2 s: connected and somebody has the operating page open |
| RAD (yellow) | On: radio supply switched on. Slow blinking: being switched on. Fast blinking: switched off because of a fault (the page says which). Off: switched off |
| RX (green) | The radio receives a signal |
| TX (red) | Transmitting |
| RX and TX in turn | Programming mode: the radio's serial port is open |
| PWR (green) | The board has 3.3 V |

## Ordering the board

Files for JLCPCB are in [`hardware/production`](hardware/production):

| File | Use |
|---|---|
| `GERBER-brionix-omniptt.zip` | Board: **4 layers**, **1.2 mm**, 1 oz copper outside, any colour |
| `BOM-brionix-omniptt.csv` | Parts for assembly (43 part types) |
| `CPL-brionix-omniptt.csv` | Placement (123 parts: 40 on the front, 83 on the back) |
| `parts-brionix-omniptt.csv` | Complete parts list with remarks |

Five assembled boards come to $208 to $233 (€232 to €259 with VAT) before shipping; two assembled out of five to $168
to $188. It has to be "Standard" assembly on both sides: the cheaper "Economic" assembly does one side only, and not the
ESP32 module. [What an order costs](doc/ordering-cost.md) has the calculation, the stock of every part on
22 December 2026, the settings to choose and the points to check in JLCPCB's preview. The short list:

1. **All 43 part types were in stock on 22 December 2026.** JLCPCB's parts list after the upload shows the stock of
   the moment.
2. **Check every part's direction in the placement preview, on the back above all:** U5, U6, U7, D11, Q1 and Q2. No
   earlier revision had parts on the back, so the rule that works out their rotations has not been seen in a preview yet.
   Compare with the drawing of [the back](doc/img/board-assembly-back.png), where a triangle marks pin 1. For the front the
   placement file carries the same corrections as in revision 5, whose parts all lay the right way round in JLCPCB's
   preview of 14 December 2026; the converter U10 is new since then.
3. **Look at U9 (the eFuse) and at the sockets J3 and J4 on their pads.** The eFuse's footprint was drawn from the
   datasheet's dimensions for this project; the sockets are a second maker's version of the JST part whose pads the
   board has.
4. The screw terminal J2 (eight contacts, Phoenix Contact MPT 0,5/ 8-2,54) and the jack plugs J5 are not in the
   assembly files: solder them yourself, in the order given at J5 above.

The board is generated by scripts (`hardware/scripts`, single source of truth `design.py`); `sh scripts/build.sh` in
`hardware/` rebuilds board, schematic, checks and production files with KiCad 7, `sh scripts/drawings.sh` the
drawings. [The hardware README](hardware/README.md) describes the steps.

## First use

1. Flash the firmware ([firmware/README.md](firmware/README.md)).
2. Connect the charger, **not the radio's supply yet**. Set the radio to the channel you want, volume at about one third,
   VOX off, and set the radio's own time-out timer (menu TOT) as a second line of defence.
3. Power up. The WIFI light blinks slowly and the board opens the Wi-Fi network `OmniPTT-Setup-xxxx`. Join it and open
   `http://192.168.4.1`. Enter your Wi-Fi name and password and choose a password (at least 10 characters) for the device.
4. The board restarts and joins your network. Open `https://omniptt.local` (or the address your router shows). The browser
   warns about the certificate, because the board made its own: accept it once. An iPhone or iPad needs a little more,
   see below.
5. Sign in and open **Settings**. Set *Voltage for the radio*. **Too much voltage destroys a radio**: take the value that
   belongs to your radio or battery eliminator ([What you need](#what-you-need)), not a higher one to be on the safe side.
   Go back, press **Radio power** and measure with a multimeter between V+ and GND on the terminal. The board's own
   measurement can be 0.4 V off; if it is, set the difference. Switch the radio power off and connect the radio. Leave its
   own on/off knob switched on: the board switches its supply.
6. Press **Start audio**, allow the microphone, switch the radio on with the **Radio power** button, and hold the large
   button to talk.
7. Open **Settings** and adjust *Receive gain* until normal speech moves the level meter to about two thirds, then adjust
   *Transmit level* while listening on a second receiver.
8. The line under the power button shows the voltage and the current of the radio. Note the current while
   listening and while transmitting on the power level you use, and set *Radio current above which it counts as
   transmitting* about halfway between the two (default 0.55 A). This value is what the stuck-transmitter protection and
   the "does not seem to transmit" warning work with.

**iPhone and iPad: install the certificate.** Safari opens the page after the warning, but still refuses the audio
connection. So install the board's certificate, once per phone; the links are on the sign-in page and in the settings:

1. Open `https://omniptt.local` in Safari, accept the warning, tap *iPhone or iPad: install the certificate once* and
   download the certificate.
2. In the Settings app tap *Profile Downloaded* and install it.
3. Go to General, About, Certificate Trust Settings and switch on *OmniPTT omniptt* with the month it was made.
4. Open the page again.

On other devices it is optional and takes the warning away. The certificate lasts 820 days, because Apple accepts no more
than 825; the settings page shows the date and makes a new one, which then has to be installed again.

**A radio with two PTT buttons** (a Baofeng UV-82, for example): set *Radio has two PTT buttons* to yes in the
settings. The page then has two talk buttons, PTT and PTT 2 (the space bar and the 2 key). According to a
[description of these radios' connector](https://www.miklor.com/COM/UV_Technical.php) the usual PTT contact keys the
lower of the radio's two frequencies, so PTT 2 should be its upper button. Leave the setting at
no for a UV-5R and any other radio with one PTT button.

If the page says that the charger has to offer more volts, use a stronger one: the voltages are in the small print on the
charger.

If the RAD light blinks fast, the board has switched the radio off; the page says why. Take away the cause and switch
the radio on again.

If the Wi-Fi details were wrong, the WIFI light keeps blinking fast: hold BOOT for 5 seconds and start again.

**Programming the radio with CHIRP** works through the same connection, without a programming cable: see
[the firmware README](firmware/README.md#programming-the-radio-with-chirp).

## APRS and pictures

The page listens to everything the radio receives, whichever tab is open. It has to stay in view: a phone that locks its
screen stops decoding, so the page asks the phone to keep the screen on.

**Setting the radio.** Tune it to the channel (APRS in Europe: 144.800 MHz FM), volume at about one third as for
speech, squelch as low as it goes without letting noise through, and no CTCSS or DCS on that channel. The *Loudness of
the data tones* slider belongs to the page and comes on top of *Transmit level* in the settings: start at 50 %, listen
on a second receiver and turn it down if the tones sound harsher there than speech.

**APRS.** Fill in your call sign. *Send my position* asks the phone where it is and sends that once; nothing is sent by
itself, unless you tick *Confirm messages to me automatically*. A packet waits until the channel is free, 15 seconds at
most. Packets are shown with their distance once the page knows your own position. What you send is public: other
stations pass positions and messages on to the internet.

**Pictures.** Reception starts by itself when a picture's header is heard. Finished pictures appear below; tap one to save
or share it. To send, choose or take a photo, a mode and a text to put on it. A picture must fit in *Longest
transmission* (default 120 s, enough for everything up to Martin M1; PD 120 needs 127 s) and in the radio's own
time-out timer. If it does not fit the first, the page says so before it transmits.

## With a Radtel RT-950 Pro

The board needs no change for this radio, only an adapter from the radio's 13-contact side connector to a K1 socket. The
radio can run on its own battery, or the board feeds it (see below). **This combination has not been tried yet**: it
follows from the documents named below.

| Contact | Signal | Belongs on the adapter's K1 side to |
|---|---|---|
| 7 | Speaker + | tip of the 2.5 mm plug (SPK) |
| 1 | Speaker − | nothing |
| 2 | Microphone | ring of the 3.5 mm plug (MIC) |
| 9 | PTT, to ground to transmit | sleeve of the 3.5 mm plug (PTT) |
| 10 | Ground | sleeve of the 2.5 mm plug (GND) |
| 3 | To ground: the radio changes from its own speaker and microphone to the connector | contact 10 |
| 4, 11 | The radio's serial port | not connected in the adapters looked at |

The numbers are Radtel's. Look at the contact side of the adapter's plug with the hook at the top: 1 to 6 run down the
right column, 7 to 13 down the left one.

**Measure the adapter before you use it.** The radio drives its speaker from two outputs, contacts 1 and 7, which both stand
at 2.5 V. Grounding either one short-circuits the radio's audio amplifier, and an adapter made for another radio with
the same connector (a Baofeng UV-9R, for example) may do just that. With a multimeter, on the adapter alone with a K1 plug
in it:

1. contacts 1 and 7, the two at the top, have **no** connection to the sleeve of the 2.5 mm plug;
2. contact 7 reaches the tip of the 2.5 mm plug, 2 the ring of the 3.5 mm plug, 9 its sleeve;
3. contacts 3 and 10 are connected to the sleeve of the 2.5 mm plug.

**Settings with its own battery:** *Radio is powered through this device* and *Radio has two PTT buttons* both on **no**. Any
USB-C charger will do, because the board itself is content with 5 V. The warning when the radio does not transmit and the
protection against a stuck transmitter need the radio's current, so they do not work here: set the radio's own time-out
timer.

**Fed by the board:** two ways, neither of them tried. Set *Radio is powered through this device* to **yes** for both.

- *8.3 V at the battery contacts.* The radio's battery is a
  [7.4 V lithium battery](https://www.amazon.co.uk/RT-950-PRO-Handheld-Bluetooth-Programming-Standard/dp/B0FP4WHY4Q), which
  gives 8.4 V when full, so 8.3 V is what the radio is used to. This takes a dummy battery that fits: a search on
  22 December 2026 found battery eliminators for other Radtel radios, none for this one. Use a charger of 30 W or more.
  On its highest power, 10 W, the radio draws an estimated 3 A, which is all the board can give: if the board switches it
  off because of too much current, use the 5 W setting.
- *5.0 V into its USB-C charging port.* The radio keeps its battery and the board charges it: cut the large plug off a USB-A
  to USB-C cable, red to V+, black to GND. What the board measures is then the charging current, so set *Switch the radio
  off when it transmits this many seconds without the button* to 0, and rely on the radio's own time-out timer. Whether
  the radio charges while it is switched on, and how much noise that adds to what you hear, is not known.

**Do not use an ordinary K1 speaker-microphone on such an adapter.** Its 8 Ω speaker hangs between the 2.5 V output and
ground and draws about 0.3 A all the time; in [this video](https://www.youtube.com/watch?v=rHyczqCRUWo) the radio's
amplifier passed 90 °C. The board does not have that problem: it loads the output with 11.5 kΩ, 0.2 mA, and a capacitor
keeps the direct voltage out of the codec.

The radio's serial port cannot be used through the board, so no programming this way.

Sources, which agree with each other: [Radtel's drawing of the connector](https://linuxslate.com/forum/viewtopic.php?t=34),
[G7TXU's schematic of Radtel's MIC-950 speaker-microphone](https://gerlachus.com/wp-content/uploads/2026/07/radtel_mic-950_speaker_mic.pdf)
and [the notes of the Ferrite firmware](https://github.com/FerriteFW/docs/blob/main/manual/32-sound.md) on the side connector.

## Security

- Use it inside your own network, or reach it through a VPN. Do not forward a port from the internet to it.
- The page needs HTTPS, because browsers only allow the microphone on secure pages. The board makes its own certificate,
  signed by an authority of its own; installing that authority on a phone or computer takes the warning away. The
  authority's private key exists only for the moment it signs that one certificate and is never stored, so nobody can
  use it to pose as another web site, not even somebody who has the board in hands. A reverse proxy with a real
  certificate in front of the board works as well (it must pass the `Host` header on unchanged).
- First-time setup runs over an open Wi-Fi network without encryption. Do it once, close to the board.
- The Wi-Fi password is stored in the chip's flash without encryption, as is usual on these modules. The device password is
  stored as a salted hash.
- Programming mode opens a plain TCP port (8023) to the radio's serial port. It exists only after a signed-in user has
  switched it on, for the time asked for (15 minutes unless changed), and takes one connection, from the computer that
  switched it on.
- You are responsible for operating within your licence, including for transmissions made remotely.

## What was checked

| Checked | Result |
|---|---|
| Board against KiCad design rules | No unconnected nets, no clearance or short-circuit errors. Remaining reports are inside the USB socket's library footprint and remarks on silkscreen and on courtyards, which overlap because the parts stand closer than KiCad's library foresees (`hardware/drc-report.txt`) |
| Distances between parts | Measured by script against JLCPCB's page on the smallest distances: all kept |
| Board against schematic | 127 parts and four test pads, 377 pads: identical. Also compared with revision 7, pad by pad: the same connections, values and footprints, plus the test pads |
| Board against JLCPCB's published limits, and its layout | Revision 7 was reviewed by script and by eye: holes, rings, distances of holes, copper, solder mask and print, the room around hand-soldered parts, the loops of both converters, the supply paths and what runs under the coils. Revision 8 is the answer to that list, and the same checks were run on it again; what was left as it was is named in section 16 of the design calculations |
| Supply, the radio's converter and its voltage setting, eFuse, 3.3 V converter, measurements, audio levels, lights, expansion lines, heat | Calculated from the datasheets, the resistance of the supply paths from the board file; see the design calculations (`doc/sim/calc.py` and `paths.py` repeat the numbers) |
| RF filters on the radio lines, and the eFuse opening on a short circuit | Simulated (ngspice), see the design calculations |
| Part numbers and stock | All 43 read in JLCPCB's parts library on 22 December 2026: name, value, class and stock. All were in stock |
| Order files at JLCPCB | Those of revision 5 were uploaded on 14 December 2026: all part types were matched to the parts meant, and in the placement preview every part with a pin 1 or a polarity lay the right way round on its pads. Those of revision 8 come from the same script, with four layers and parts on the back for the first time, and have **not** been uploaded: whether the parts on the back lie the right way round is only seen in that preview |
| Firmware | Compiles without warnings with ESP-IDF 5.5.6 for the ESP32-S3 (binary about 1.1 MB); GCC's static analyzer reports nothing |
| Firmware web part, certificate, the radio's voltage and supervision, lights, second PTT and programming mode | 163 checks pass on a PC build with a simulated radio, converter, eFuse and codec and seven kinds of charger, including a CHIRP-style download and upload against a simulated UV-5R (`firmware/host_test`) |
| The pages in a real browser | 40 checks pass in headless Chrome against that PC build, and 28 more for APRS and pictures at the size of a phone |
| APRS and SSTV | 57 checks pass on a PC against other programs: packets to and from Direwolf, pictures compared with the encoder PySSTV, with noise, lost audio, a wrong clock and a mistuned receiver (`firmware/host_test`) |
| HTTPS and the certificate | 16 checks pass on an emulated ESP32-S3 (QEMU): only a device with the certificate installed trusts the board, Chrome included; four users at once; a new certificate (`firmware/qemu_test`) |
| Revision 8 as a real board | **Not built yet**, nor revisions 6 and 7 with the same circuit. Voltages, currents and heat are calculated, not measured. How much noise the new converter adds to what the radio hears is unknown |
| iPhone, RT-950 Pro and its adapter | Not tried. The certificate follows Apple's published requirements; the connection follows the documents named above |
| Case | Tray and lid intersected with the board and its tall parts by script: no overlap |

Not built in: audio compression (plain 16 kHz PCM, about 260 kbit/s per listener), APRS or pictures without an open page,
and anything that uses the expansion sockets (a GPS receiver, a display).

## Repository layout

| Folder | Contents |
|---|---|
| [`hardware`](hardware) | KiCad board and schematic, the scripts that generate them, the design-rule report, production files for JLCPCB |
| [`firmware`](firmware) | ESP-IDF project for the ESP32-S3, and the tests that run on a PC and on an emulated chip |
| [`case`](case) | Printable case: CadQuery script, STEP, STL and 3MF files |
| [`doc`](doc) | Schematic PDF, design calculations with their scripts, cost of an order, renders and drawings |
| [`brand`](brand) | The logo |

## Credits and licence

The radio interface (the two PTT stages with the second PTT on the tip of the 3.5 mm plug, the serial lines on the PTT
contact, the K1 pin assignment, and the lands for the two jack plugs) follows the [AIOC](https://github.com/skuep/AIOC) by Simon Küppers and its contributors. This project
began as work in a fork of the AIOC repository and became a design of its own; [NOTICE.md](NOTICE.md) tells that
history and lists every piece of third-party material.

MIT, see [LICENSE](LICENSE), which carries the AIOC's copyright notice next to this project's own.

## Disclaimer

This is an experimental design, published for research purposes. It is provided as is, without any warranty. The
authors accept no responsibility whatsoever for the working of the hardware, firmware or case, or for any use made of
them, including any damage to equipment and any transmission made with it. You are responsible for operating within your
licence and local regulations.
