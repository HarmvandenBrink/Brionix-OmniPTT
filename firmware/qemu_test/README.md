# HTTPS test on an emulated chip

Runs the firmware's web server, with HTTPS, on an ESP32-S3 emulated by [Espressif's QEMU](https://github.com/espressif/qemu).
The PC build in [`host_test`](../host_test) covers everything else; it has no HTTPS.

`web.c`, `settings.c`, `tls.c`, `supply.c`, `guard.c`, `leds.c` and `prog.c` are built unchanged for the chip, together with
`main/qemu_main.c`, which stands in for the radio and the codec. QEMU has no Wi-Fi, so the network is its wired one, and
the module's extra memory is left out.

```sh
python $IDF_PATH/tools/idf_tools.py install qemu-xtensa      # once; needs libslirp0 on Debian/Ubuntu
idf.py set-target esp32s3
idf.py build
pip install aiohttp playwright pillow
python3 test_https.py build /usr/bin/google-chrome
```

16 checks, about 80 seconds. Without the path to Chrome the four checks with the browser are left out; with it `certutil` is
needed too (package `libnss3-tools`).

The test connects the way a phone does that has the device's certificate installed: it trusts that one authority and
nothing else. Checked: who does not have it refuses the connection, who has it opens the pages without an exception;
the names and the address in the certificate; pages that arrive complete; four users at once with the full audio stream;
every sample of a transmission arrives; the same with Chrome, warning before and none after, and a whole picture sent
from the page; a new certificate, made by the restart that follows, after which the old one no longer counts; and the
memory left at the lowest point (185 kB of internal memory with four users, 3.2 kB of the main task's stack).

Not covered: the speed of the real chip, Wi-Fi, and what Safari on an iPhone makes of it.
