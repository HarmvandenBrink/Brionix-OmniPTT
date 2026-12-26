# Host test

Runs the firmware's web module on a PC, without hardware.

`web.c`, `settings.c`, `tls.c`, `supply.c`, `guard.c`, `leds.c` and `prog.c` are built unchanged for ESP-IDF's "linux" target, together with
`main/host_main.c`, which stands in for the radio and the codec: it delivers 50 frames of "received audio" per second,
counts the transmit audio it is given, and prints a line for every change of the two PTT outputs, power and the lights. The
radio's supply is simulated as on board revision 6, 7 and 8: a charger that follows a request after 0.1 s, the USB-C controller
with its registers, and the converter as its feedback resistors, filter and capacitors make it behave. Lines on standard
input change what it does: `charger 0` to `charger 6` (from a computer port to 140 W with 28 V; the list is in
`host_main.c`), `pd 1` (the controller ignores the first request), `pd 2` (its list is garbled), `pd 3` (it does not
answer), `conv 0.3` (the converter gives 0.3 V too much), `adc 0.9` (the board measures 10 % too little), `sag 1` (the
charger falls to 5 V), and for the radio `idle 0.07`, `tx 1.5`, `stuck 1`, `flt 1`, `boot 1`. After `rev 5` it is a board of
revision 5, whose supply voltage is what `v 5.1` says. On its serial port the simulated radio answers every byte with the
same byte inverted; after `uv5r 1` it behaves like a Baofeng UV-5R being programmed, one that takes the seven wake-up
bytes only when they come at least 5 ms apart. For the data modes it plays a sound file as received audio (`play file 4`: four
times as fast as real time), records what is transmitted (`rec file`, `rec -` to stop), can be told that the channel is
quiet (`busy 0`), and keeps a transmit queue like the board's, which tells whether audio was lost or came too late.
`cert file` writes the server's certificate and key. `test_web.py` starts this program and behaves like the browser page: it
signs in, changes settings, opens WebSockets and talks. It checks what arrives and what the simulated radio did.

```sh
idf.py --preview set-target linux         # needs libbsd-dev on Debian/Ubuntu
idf.py build
pip install aiohttp
python3 test_web.py build/omniptt_host_test.elf
```

`test_web.py`: 163 checks, about two and a half minutes. Covered: redirects and refusals without sign-in, the session cookie, settings (including
refusal of requests from another site and of out-of-range values), the certificate (a client that trusts only the
device's authority accepts the device's names and no other; how long it is valid; a new one with the date the browser
gives), the one-time WebSocket ticket (missing, made-up, used
twice, expired), audio in both directions, one talker at a time, and every way a transmission ends: release, lost
connection, 2 s without audio, the time limit, radio switched off. The second PTT output: refused while the setting
for a radio with two PTT buttons is off, keyed alone when it is on, the other button refused while one is held, the
change from one to the other right after a release (the first output goes off before the second comes on), a wrong
number, and the setting switched off during such a transmission. The voltage for the radio: 5.0 V as delivered, values outside
5.0 to 12.5 V and nonsense refused, a decimal comma; for seven kinds of charger which voltage is asked for and that the
radio is connected with the right one, never 28 V, the warning and the refusals with their reasons; a controller that
ignores a request, garbles its list or is silent; a converter 0.3 V off (corrected) and 1 V off (refused), a wrong
measurement, a voltage that rises while the radio is on (off within 0.1 s), from 12 V down to 5 V, a charger that
collapses, switched off in the middle of switching on, a start that broke off, and settings of firmware 0.6 taken over.
Supply and radio current on a board of revision 5: no switch-on at 5 V or above
16 V, the current shown while listening and transmitting, the warning when the radio does not transmit, a stuck
transmitter, over-current, a supply that collapses during a transmission, the protection set to 0, and switch-on at
start-up with a charger that reaches 12 V late or never. The eFuse reporting a fault, and what the RAD, RX and TX lights
show. Programming mode: refused without sign-in, from another site and while transmitting; the TCP port opens for the
computer that asked and nobody else, takes one connection, blocks transmitting, passes data both ways complete and in
order, and closes by itself after the time asked for or from the page; a session the way CHIRP runs it with a UV-5R
(wake-up bytes that arrive in one piece are spaced out, 96 blocks read, 16 written and read back), and the same wake-up
with the pause set to 0. Also four users at once, a fifth being refused, malformed and oversized messages, password
change and the sign-in lock.

`test_page.py` opens the real pages in headless Chrome with a simulated microphone (40 checks, about 25 seconds):

```sh
pip install playwright
python3 test_page.py build/omniptt_host_test.elf /usr/bin/google-chrome
```

With a folder as third argument it also saves pictures of the pages there; the ones in `doc/img` were made that way.

It signs in, starts audio, tries to switch the radio on at a computer port and reads the explanation, switches the radio on
and off with a charger, transmits with the button and the space bar, presses again right after a release, changes the
voltage for the radio (with the question that is asked back, answered with no and with yes) and other settings, opens the
radio's serial port from the settings page, reaches the simulated radio through it, reads the notice on the operating
page, closes the port again, sets the radio to two PTT buttons and transmits with the second talk button, the 2 key
and the space bar, has that setting switched off while the second button is held, and checks that the browser reports no
script errors.

`test_data.py` does the same for APRS and pictures, at the size of a phone (28 checks, about 90 seconds; also needs
Node.js and `pip install pillow numpy`):

```sh
python3 test_data.py build/omniptt_host_test.elf /usr/bin/google-chrome
```

The simulated radio receives packets and a picture from sound files, and what the page sends is recorded and decoded
again. Checked: the list of packets, text from the air that tries to be HTML, position and message, waiting for a free
channel, confirmations (off by default, and only one for a message heard twice), a picture drawn while it comes in and
saved, a photo sent without a gap or a lost sample, a picture that would exceed the time limit, and what ends a
transmission: Stop, a page out of sight, a lost connection.

`test_modem.py` needs neither the firmware nor a browser. It tests `modem.js` against programs by other people (57 checks,
about a minute; needs Node.js, [Direwolf](https://github.com/wb2osz/direwolf) and `pip install pysstv pillow numpy`):

```sh
python3 test_modem.py
```

| Part | Result on 21 December 2026 |
|---|---|
| 100 packets in rising noise, made by Direwolf | 47 read; Direwolf's own receiver reads 42. Through a speaker output with less treble 43 (Direwolf 45), with more treble 43 (40), 40 times weaker 47 (42) |
| Packets we send | All read by Direwolf, letter for letter |
| Pictures made by [PySSTV](https://github.com/dnet/pySSTV) in 12 modes | All recognised and complete, every line on its sync pulse |
| Pictures we make in 8 modes | As long as PySSTV's, every sync pulse within 0.1 ms |
| Robot 36, Martin M1 and PD 120 with noise 10 dB below the signal, a clock 0.08 % off, 60 Hz mistuned, 20 ms of audio lost, broken off halfway | All as they should be |
| 8 minutes of noise, speech-like sound and loose tones | No packet and no picture |

Not covered, because the PC build has none of it: Wi-Fi, HTTPS (see [`qemu_test`](../qemu_test) for that), firmware upload,
the codec (`audio.c`) and the pins, converters and serial port of the chip (`radio.c`). The PC build listens on plain
HTTP, port 8080, and its programming port is 8023 as on the board.
