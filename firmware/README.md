# OmniPTT firmware

Firmware 0.7.0 for the Brionix OmniPTT board, revision 6, 7 and 8 (ESP32-S3-WROOM-1-N16R8 with an ES8311 audio codec). It joins
your Wi-Fi network and serves a web page over HTTPS for listening to and talking through the radio, and for receiving and
sending APRS packets and SSTV pictures. It can also lend the radio's serial port to a programming program such as CHIRP.

> Not run on hardware yet. It compiles without warnings with ESP-IDF 5.5.6 (binary 1.1 MB, GCC's static analyzer finds
> nothing in its ten source files). Its web part, certificate, the radio's supply, lights, second PTT and programming mode
> pass the tests in [`host_test`](host_test) on a PC, the data modes were tested there against other programs, and the
> web server with HTTPS ran on an emulated ESP32-S3 ([`qemu_test`](qemu_test)). Audio, codec settings, Wi-Fi, the pins,
> the USB-C controller and the serial port on the chip are untested, and so is an iPhone. Other ESP-IDF versions were not
> tried. The same file runs on boards of revision 5, 6, 7 and 8 and finds out by itself which kind it is on: 6, 7 and 8 have the
> same circuit; on revision 5, which has no converter, the radio gets the charger's 12 V as before. Not for revisions 3 and
> 4: their PTT is on another pin (version 0.4.0, in this repository's history).

## Build and flash

You need [ESP-IDF](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/get-started/) 5.5 (5.1 to 5.4 should
work but were not tried; not 6.x: the codec driver uses the older I2C interface). The build downloads two Espressif
components from the component registry: the ES8311 driver and mDNS.

```sh
cd firmware
idf.py set-target esp32s3
idf.py build
idf.py -p /dev/ttyACM0 flash monitor      # USB-C socket of the board; on Windows a COM port
```

The board appears as a USB serial port. If flashing does not start, hold BOOT while plugging in the cable.
Later versions can be uploaded from the settings page (`build/omniptt.bin`).

## How it works

| File | Task |
|---|---|
| `main/main.c` | Start-up, Wi-Fi, BOOT button, main loop |
| `main/web.c` | HTTPS server, sign-in, settings, firmware upload, WebSocket for audio and control, transmit safeguards |
| `main/audio.c` | ES8311 over I2S (16 kHz mono): receive level, squelch gate, transmit buffer |
| `main/radio.c` | The pins: PTT and second PTT, converter and eFuse of the radio's supply, the USB-C controller, voltage and current measurement, lights, the radio's serial port |
| `main/supply.c` | The radio's supply: asks the charger for a suitable voltage, sets the converter and switches the radio on once the right voltage has been measured |
| `main/guard.c` | Supervision: decides from voltage, current and the eFuse's fault signal when the radio must be switched off |
| `main/leds.c` | What the four lights show |
| `main/prog.c` | Programming mode: the radio's serial port as a TCP port |
| `main/settings.c` | Settings in flash (NVS), password hash, session token |
| `main/tls.c` | Makes the board's own key and certificate, on first start and when asked |
| `main/www/` | The pages, embedded in the firmware |
| `main/www/modem.js` | The data modes: APRS and SSTV, both ways. Runs in the browser, not on the board |
| `main/omniptt.h` | Pin assignment and shared declarations |

**Start-up.** The two PTT outputs and the radio-power output are set low before anything else. Without stored Wi-Fi details or device
password the board starts in setup mode: an open access point `OmniPTT-Setup-xxxx` with a setup page on `http://192.168.4.1`.
Otherwise it joins the network, starts the codec and the HTTPS server on port 443, and announces itself as `omniptt.local`.

**Sign-in.** The password is stored as PBKDF2-HMAC-SHA256 (10 000 rounds, random salt). A correct password gives a session
cookie (`HttpOnly`, `Secure`, `SameSite=Strict`) that the browser keeps for 30 days and that stops working when the
password changes. Five wrong passwords block
sign-in for a minute. Changes to settings are refused when the request comes from another web site.

**WebSocket** (`/ws`). The page first fetches a one-time ticket from `/api/ticket` with its session and sends it as the first
WebSocket message; a ticket is valid for 15 seconds and works once. A connection that has not presented a ticket receives
nothing, and anything else it sends closes it. After that:

| Direction | Message |
|---|---|
| both | Binary frames: audio, 16 kHz mono, signed 16 bit little-endian. The board sends 20 ms frames, the page 40 ms |
| page → board | `{"type":"ptt","on":true}` / `false`, `{"type":"power","on":true}` / `false`, `{"type":"ping"}`. With `"which":2` a `ptt` message keys the second PTT output |
| board → page | `{"type":"status", ...}` twice a second: `ptt`, `ptt_which` (0, 1 or 2: the output that is on), `dual` (the radio is set to two PTT buttons), `power`, `starting` (being switched on), `receiving`, `rx_level`, `vin` (voltage from the charger, V), `adjustable` (false on revision 5), `vset` and `vradio` (voltage set for the radio, and measured), `iradio` (radio current, A), `rssi`, `tx_timeout`, `tx_enabled` (false in programming mode), `prog` (seconds of programming mode left), `error`, `warn`, `fw` |
| board → page | `{"type":"ptt_ack","ok":true}` / `false`, `{"type":"tx_stopped","reason":"..."}`, `{"type":"power_refused","reason":"..."}` |

**Certificate.** A phone does not open the audio connection of a page whose certificate it does not trust, not even after
the warning has been clicked away. So the board makes two certificates: one for an authority of its own, which can be
installed on a phone (`/omniptt-ca.cer`, no sign-in needed), and one for the web server, signed by that authority, for
`omniptt.local`, `omniptt` and the address the board has at that moment. The authority's private key exists in memory
only, for the moment it takes to sign: a phone that trusts the authority then trusts this one certificate and nothing
that anybody could make later. The certificates last 820 days (Apple accepts 825 at most). The board has no clock: it
takes the date from the browser, or the date the firmware was built when it has none. A new one is made when the host
name changes and on *Make a new certificate* in the settings (`POST /api/cert`), and then has to be installed again.
The first start after an update from 0.5.0 makes a new certificate too. An update from 0.4 to 0.6 keeps the settings; the
voltage for the radio then starts at 5.0 V.

**Data modes.** The board passes audio and knows nothing of packets or pictures. The page gives every received audio
frame to `modem.js`, whichever tab is open and also before *Start audio* is pressed. To send, it makes the complete
sound first and then hands it to the board at the speed it is played, a third of a second ahead, over the same
messages as speech, so all the safeguards below apply. It stops when the page goes out of sight or loses its
connection. What the module can do:

| | Receive | Send |
|---|---|---|
| APRS (AX.25, 1200 baud AFSK) | Positions (plain, compressed, Mic-E), objects, messages, confirmations, status; other packets as text | The phone's position, messages with a number, confirmations; via `WIDE1-1,WIDE2-1`, addressed to `APZOPT` |
| SSTV | Martin M1, M2; Scottie S1, S2, DX; Robot 36, 72; PD 50, 90, 120, 160, 180, 240, 290. Follows a mistuned or drifting signal and straightens the picture at the end | Robot 36, PD 90, Scottie S1, Martin M1, PD 120 on the page; the module knows all of the modes on the left |

**Transmit safeguards.** Only one user transmits at a time. The transmitter is released when that user's connection ends,
when no audio has arrived for 2 seconds, after the time limit (setting, 10 to 600 s, default 120 s), and when the radio is
switched off. These limits run in the main loop, separately from the web server task. A watchdog restarts the chip if the
main loop stops, and the outputs are off after any restart.

**Second PTT.** Radios with two PTT buttons (Baofeng UV-82 and relatives) take their second button on the tip of the
3.5 mm plug. The board has a second output for it (IO9, contact PT2), and the page then has two talk buttons, PTT and
PTT 2 (space bar and the 2 key). It is used only with the setting *Radio has two PTT buttons*: on a radio with one PTT
button that contact carries a supply voltage from the radio, and the output then stays off whatever the page sends.
The two outputs are never on together: the one that is on is released first. While one button is held the other is
refused; pressed within the tail of a transmission that has just been released, it takes over. Switching the setting
off ends a transmission on the second PTT. Every safeguard above applies to both. In programming mode neither can be
keyed.

**Voltage for the radio** (`supply.c`; board revision 6, 7 and 8). The setting goes from 5.0 to 12.5 V in steps of 0.1 V, 5.0 V as
delivered. Changing it while the radio is on switches the radio off. Switching the radio on is a sequence that takes
about half a second, or a few seconds when the charger has to change its voltage; the page shows *Switching on…*
meanwhile, and pressing the button again stops it:

1. Wait until the voltage from the charger stands still. Read from the USB-C controller (CH224A, on the I2C bus of J3) which
   voltages the charger offers; this happens once after a start.
2. If the present voltage is at least 1.8 V above the radio's and gives enough power, keep it. Otherwise ask for the
   lowest one that does: 9, 12, 15 or 20 V. The code for 28 V is never sent. A request counts as fulfilled when the board
   measures the new voltage; one that has no effect is repeated once, then the next voltage is tried.
3. Set the converter with a PWM signal on IO18 and correct it by what is measured, 0.4 V at most.
4. When the measured voltage has been within 0.1 V of the set one for two tenths of a second, switch the eFuse on.

If a step fails the radio stays off and the page gives the reason, for example what the charger would have to offer. With
a charger that is only a little too low (9 V for a radio at 8.3 V) the radio is switched on, and the page warns that its
voltage may drop while it transmits. While the radio is off the converter stands still.

With *Switch the radio on at start-up* the same sequence runs after a start, as soon as the charger has raised its voltage. If
the board restarts in the middle of it (a charger that is overloaded, or that cuts its output while it changes the
voltage), the next start leaves the radio off and says so, instead of going round in circles.

**Supervision.** The radio is fed through an eFuse (TPS259470A) that the firmware switches with one pin. The eFuse limits the
current by itself (3.0 to 3.7 A), switches off on a short circuit or a lasting overload and then pulls its fault line
low (left alone it would try again after 110 ms; the firmware switches it off within 40 ms and keeps it off); its monitor
output gives the radio current (0.182 V per A). `guard.c` reads the radio's voltage, its current and the fault line every
20 ms and switches the radio off when

- the voltage is more than 0.6 V above the set one for 0.04 s, or below 85 % of it for 0.3 s;
- the radio draws more than 3.1 A for 0.1 s;
- the eFuse reports a fault for 40 ms (overload, short circuit, or a voltage that fell below what the radio's capacitor
  still holds);
- the radio draws transmit current for longer than the set time while nobody holds the button.

The reason stays on the page until the radio is switched on again; switching on again also releases the eFuse. While the
button is held and the radio draws less than the transmit threshold, the page shows a warning. `supply.c` and `guard.c`
use no hardware of their own, so the PC test runs them unchanged.

On a board of revision 5 the radio is switched on between 10.5 and 16 V from the charger and switched off below 9 V for
0.3 s, above 16 V for 0.1 s, or above 2.4 A.

**Audio.** Received audio goes to every signed-in user, except while the board itself transmits. Transmit audio waits
until 100 ms is queued, to ride out network jitter, and plays out for 250 ms after the button is released. The codec's
input amplifier is set by *Receive gain* (0 to 30 dB) and its output by *Transmit level* (0 to −40 dB): the driver's
default of 30 dB input gain is meant for a microphone capsule and would overload on the radio's speaker signal.

**Firmware update.** An upload is written to the second firmware slot and started. It is kept only when it gets as far
as a working network connection and web server; otherwise the next restart returns to the previous version.

## Lights

| Light | Meaning |
|---|---|
| PWR (green) | The board has 3.3 V. Not driven by the firmware |
| WIFI (green) | Slow blinking: waiting for first-time setup. Fast blinking: joining the network. On: connected. On with a short gap every 2 s: connected and somebody has the operating page open |
| RAD (yellow; 12V on revision 5) | On: radio supply switched on. Slow blinking: being switched on. Fast blinking: switched off because of a fault (the page says which). Off: switched off |
| RX (green) | The radio receives a signal (audio above the threshold) |
| TX (red) | Transmitting |
| RX and TX in turn | Programming mode: the radio's serial port is open |

## Programming the radio with CHIRP

The K1 connector also carries the radio's serial port, the one a programming cable uses. In programming mode the board is
that cable: it opens TCP port 8023, and what arrives there goes to the radio and back.

1. Switch the radio on (operating page), then open *Settings* and press **Open the serial port for 15 minutes**.
2. On the same computer, turn the TCP port into a serial port. Linux and macOS:
   ```sh
   socat pty,link=$HOME/omniptt-tty,raw,echo=0 tcp:omniptt.local:8023,nodelay
   ```
   Windows needs a program that presents a TCP connection as a COM port; none was tried.
3. In CHIRP choose *Download from radio*, pick *Custom...* as the port and enter the path of `omniptt-tty` in full
   (CHIRP's own notes on [radios behind a helper program](https://chirpmyradio.com/projects/chirp/wiki/BLERadios) use
   the same route). Vendor and model as for a cable.
4. Press **Close it now** when done, or let the time run out.

What to know:

- The port is plain TCP without a password of its own. It exists only while programming mode is on, takes one connection
  and only from the computer whose browser switched it on, and closes after the time asked for (10 s to 1 h).
- Transmitting is blocked meanwhile: the radio's data input is its PTT line. Serial data pulls that line low for less
  than a millisecond per byte at 9600 baud. Should a radio take that for the talk button, the supervision above switches
  it off after the set time.
- The speed is a setting (default 9600 baud, which the UV-5R uses). The board cannot follow a program that changes speed.
- CHIRP wakes a UV-5R with seven bytes sent 10 ms apart. A network does not keep such gaps, so the board passes the first
  bytes of a session on one at a time with a pause in between (setting, default 10 ms) until the radio answers; after
  that everything goes through as it arrives. Set the pause to 0 for a radio that does not like it.
- Not tried with a real radio. The PC test runs a download and an upload against a simulated UV-5R.

## Settings

| Setting | Default | Remark |
|---|---|---|
| Longest transmission | 120 s | 10 to 600 s |
| Receive gain | 18 dB | Input clips at about 1.2 V RMS from the radio's speaker output at this setting |
| Transmit level | −12 dB | Adjust while listening on a second receiver |
| Only pass audio above this level | 0 | 0 sends everything; the radio's own squelch normally does this job |
| Radio has two PTT buttons | no | "yes" shows a second talk button and allows the second PTT output (contact PT2, tip of the 3.5 mm plug). Leave at "no" for a radio with one PTT button |
| Radio is powered through this device | yes | "no" switches the radio's supply off, hides the power button and allows transmitting without it |
| Voltage for the radio | 5.0 V | 5.0 to 12.5 V. **Too much destroys a radio.** The page asks before it stores a new value. A decimal comma is understood. Not shown on a board of revision 5, which always gives 12 V |
| Switch the radio on at start-up | no | Waits until the charger has raised its voltage |
| Radio current above which it counts as transmitting | 0.55 A | 0.2 to 2.5 A. Set it between the currents the page shows while listening and while transmitting |
| Switch the radio off when it transmits without the button | 5 s | 0 to 60 s; 0 switches this protection off (needed when the radio's own talk button is used as well) |
| Speed of the radio's serial port | 9600 baud | 1200 to 115200; used in programming mode |
| Pause between the first bytes sent to the radio | 10 ms | 0 to 50 ms, 0 = none; see *Programming the radio with CHIRP* |
| Host name | omniptt | Changing network settings restarts the board |

## Tests

`host_test` builds `web.c`, `settings.c`, `tls.c`, `supply.c`, `guard.c`, `leds.c` and `prog.c` unchanged for the PC (ESP-IDF's "linux"
target) with a simulated radio and codec. `test_web.py` drives it the way the browser does and checks sign-in, settings, the
certificate, the ticket, audio flow in both directions, every transmit safeguard, the second PTT output, the voltage for the
radio with seven kinds of charger, a USB-C controller that misbehaves and a converter with errors, the protection with
simulated measurements, the eFuse fault, the lights and programming mode, including a download and an upload against a
simulated UV-5R (163 checks). `test_page.py` opens the real pages in headless Chrome
with a simulated microphone and operates them, with one talk button and with two (40 checks). `test_data.py` does the
same for APRS and pictures (28 checks), and `test_modem.py` tests `modem.js` against Direwolf and PySSTV (57 checks).

```sh
cd firmware/host_test
idf.py --preview set-target linux         # needs libbsd-dev on Debian/Ubuntu
idf.py build
pip install aiohttp playwright pillow numpy pysstv
python3 test_web.py build/omniptt_host_test.elf
python3 test_page.py build/omniptt_host_test.elf /usr/bin/google-chrome
python3 test_data.py build/omniptt_host_test.elf /usr/bin/google-chrome      # needs Node.js as well
python3 test_modem.py                                                        # needs Node.js and Direwolf
```

The PC build serves plain HTTP on port 8080 and has no Wi-Fi or firmware upload. [`qemu_test`](qemu_test) runs the same
web server on an emulated ESP32-S3 with HTTPS (16 checks). Wi-Fi, firmware upload, `audio.c` and `radio.c` are only
compiled, not run.

## Known limits

- The second PTT was not tried on a radio with two PTT buttons; which of the radio's buttons it stands for is taken
  from a description of the UV-82's connector, not from a measurement.
- Programming mode carries data only. Programs that switch the serial speed or use the control lines of a cable do not work through it.
- The certificate is self-made; browsers show a warning until it is installed. It carries the address the board had when
  it was made: if the router gives out another one, use the name `omniptt.local`, or make a new certificate.
- APRS and SSTV work as long as the page is open and in view; the board itself decodes nothing. No beacons at intervals,
  no digipeating.
- The page takes part in APRS over the radio only, not in the network on the internet (APRS-IS).
- Robot 72 and PD 50 were only tested against the module itself, for lack of another program that makes them.
- The session has no expiry of its own. Changing the password ends all sessions.
- No audio compression.
- The two expansion sockets (I2C on IO7 and IO5, serial port on IO4 and IO6) are not used. The I2C bus runs at 50 kHz for the
  USB-C controller, which hangs on it as well (board revision 6, 7 and 8). Nothing for a GPS receiver or a display is in this
  firmware; APRS takes the position from the phone.
- What the USB-C controller does with real chargers was not tried. Its data sheet leaves open what happens when a voltage
  is asked for that the charger does not have; the firmware therefore goes by the voltage it measures.
- The module's extra memory runs with error correction (`CONFIG_SPIRAM_ECC_ENABLE`), which Espressif's datasheet requires for
  use above 65 °C around the module (up to 85 °C). It costs 1/16 of the 8 MB. Whether the firmware would also manage without
  the extra memory was not tried.
