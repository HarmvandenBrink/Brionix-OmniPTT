# Host test

Runs the firmware's web module on a PC, without hardware.

`web.c`, `settings.c`, `guard.c`, `leds.c` and `prog.c` are built unchanged for ESP-IDF's "linux" target, together with
`main/host_main.c`, which stands in for the radio and the codec: it delivers 50 frames of "received audio" per second,
counts the transmit audio it is given, and prints a line for every change of the two PTT outputs, power and the lights. Its supply
voltage, radio current and eFuse fault signal are simulated and can be changed by lines on its standard input (`v 5.1`,
`idle 0.07`, `tx 1.5`, `stuck 1`, `flt 1`, `boot 1`). On its serial port the simulated radio answers every byte with the
same byte inverted; after `uv5r 1` it behaves like a Baofeng UV-5R being programmed, one that takes the seven wake-up
bytes only when they come at least 5 ms apart. `test_web.py` starts this program and behaves like the browser page: it
signs in, changes settings, opens WebSockets and talks. It checks what arrives and what the simulated radio did.

```sh
idf.py --preview set-target linux         # needs libbsd-dev on Debian/Ubuntu
idf.py build
pip install aiohttp
python3 test_web.py build/omniptt_host_test.elf
```

`test_web.py`: 110 checks, about 80 seconds. Covered: redirects and refusals without sign-in, the session cookie, settings (including
refusal of requests from another site and of out-of-range values), the one-time WebSocket ticket (missing, made-up, used
twice, expired), audio in both directions, one talker at a time, and every way a transmission ends: release, lost
connection, 2 s without audio, the time limit, radio switched off. The second PTT output: refused while the setting
for a radio with two PTT buttons is off, keyed alone when it is on, the other button refused while one is held, the
change from one to the other right after a release (the first output goes off before the second comes on), a wrong
number, and the setting switched off during such a transmission. Supply and radio current: no switch-on at 5 V or above
16 V, the current shown while listening and transmitting, the warning when the radio does not transmit, a stuck
transmitter, over-current, a supply that collapses during a transmission, the protection set to 0, and switch-on at
start-up with a charger that reaches 12 V late or never. The eFuse reporting a fault, and what the 12V, RX and TX lights
show. Programming mode: refused without sign-in, from another site and while transmitting; the TCP port opens for the
computer that asked and nobody else, takes one connection, blocks transmitting, passes data both ways complete and in
order, and closes by itself after the time asked for or from the page; a session the way CHIRP runs it with a UV-5R
(wake-up bytes that arrive in one piece are spaced out, 96 blocks read, 16 written and read back), and the same wake-up
with the pause set to 0. Also four users at once, a fifth being refused, malformed and oversized messages, password
change and the sign-in lock.

`test_page.py` opens the real pages in headless Chrome with a simulated microphone (35 checks, about 20 seconds):

```sh
pip install playwright
python3 test_page.py build/omniptt_host_test.elf /usr/bin/google-chrome
```

With a folder as third argument it also saves pictures of the pages there; the ones in `doc/img` were made that way.

It signs in, starts audio, tries to switch the radio on at 5 V and reads the explanation, switches the radio on and off
at 12 V, transmits with the button and the space bar, presses again right after a release, changes settings, opens the
radio's serial port from the settings page, reaches the simulated radio through it, reads the notice on the operating
page, closes the port again, sets the radio to two PTT buttons and transmits with the second talk button, the 2 key
and the space bar, has that setting switched off while the second button is held, and checks that the browser reports no
script errors.

Not covered, because the PC build has none of it: Wi-Fi, HTTPS and the certificate, firmware upload, the codec (`audio.c`)
and the pins, converters and serial port of the chip (`radio.c`). The PC build listens on plain HTTP, port 8080, and its
programming port is 8023 as on the board.
