#!/usr/bin/env python3
"""Browser test of the OmniPTT pages against the host build (see README.md in this folder).

    python3 test_page.py build/omniptt_host_test.elf [path-to-chrome [folder-for-screenshots]]

Opens the real pages in headless Chrome with a simulated microphone: signs in, starts audio, switches the radio on,
transmits with the button and with the space bar, changes a setting, opens the radio's serial port for a programming
program and uses the second talk button of a radio with two PTT buttons.  Checks what the page shows and what the simulated radio did.  With a folder as third argument it also saves
pictures of the pages there (the ones in doc/img).  Needs: pip install playwright, and Chrome or Chromium.
Copyright (c) 2026 Brionix, MIT License."""
import asyncio, os, re, sys, time
from playwright.async_api import async_playwright

BASE = "http://localhost:8080"          # localhost counts as a secure page, so the microphone and the Secure cookie work
PASSWORD = "correct horse 1"
events, results, problems = [], [], []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (("   [" + str(detail) + "]") if detail and not ok else ""), flush=True)


async def read_events(proc):
    while True:
        line = await proc.stdout.readline()
        if not line:
            return
        line = line.decode(errors="replace").strip()
        if line.startswith("EVENT"):
            events.append(line)


def last_event(prefix):
    return next((e for e in reversed(events) if e.startswith("EVENT " + prefix)), None)


async def until(cond, timeout=5.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if cond():
            return True
        await asyncio.sleep(0.05)
    return cond()


async def main(binary, chrome, shots=None):
    proc = await asyncio.create_subprocess_exec(binary, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    asyncio.create_task(read_events(proc))
    await until(lambda: last_event("ready"), 8.0)
    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=chrome, headless=True, args=[
                "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--no-sandbox",
                "--disable-background-networking", "--disable-component-update", "--no-first-run"])
            page = await (await browser.new_context(**({"device_scale_factor": 2} if shots else {}))).new_page()

            async def shot(name):                                    # a picture of the page's content, when asked for
                if shots:
                    await page.locator("main, form").first.screenshot(path=os.path.join(shots, name + ".png"))
            page.on("pageerror", lambda e: problems.append("page error: %s" % e))
            page.on("console", lambda m: problems.append("console: " + m.text) if m.type == "error" and "favicon" not in m.text else None)
            asked, answers = [], []                                  # questions of the pages; answered with yes unless the test has put an answer in the list

            def dialog(d):
                asked.append(d.message)
                asyncio.create_task(d.accept() if not answers or answers.pop(0) else d.dismiss())
            page.on("dialog", dialog)
            text = lambda sel: page.text_content(sel)

            await page.goto(BASE + "/")
            check("opening the page without sign-in shows the sign-in page", page.url.endswith("/login"), page.url)
            await shot("page-sign-in")
            await page.fill("#pw", "wrong password")
            await page.press("#pw", "Enter")
            await page.wait_for_url("**/login?failed")
            check("wrong password: message on the sign-in page", "Wrong password" in (await text("#msg")))
            await page.fill("#pw", PASSWORD)
            await page.press("#pw", "Enter")
            await page.wait_for_url(BASE + "/")
            await page.wait_for_function("document.getElementById('conn').textContent === 'connected'", timeout=8000)
            check("right password: operating page connects", True)
            await page.wait_for_function("document.getElementById('info').textContent.includes('V')", timeout=5000)
            info = await text("#info")
            check("status line shows the USB-C voltage and the version", "USB-C 15.1 V" in info and "v0.7.0" in info, info)
            check("the voltage for the radio stands beside its button: 5.0 V as delivered", (await text("#vset")) == "5.0 V", await text("#vset"))
            check("state shows receiving, level meter moves", (await text("#state")) == "receiving" and abs(float(await page.get_attribute("#level", "value") or await page.evaluate("document.getElementById('level').value")) - 0.12) < 0.01)
            check("talk button is off until audio is started", await page.is_disabled("#ptt"))
            check("one talk button for a radio with one PTT", await page.is_hidden("#ptt2") and (await text("#ptt")) == "Hold to talk", await text("#ptt"))

            await page.click("#start")
            await page.wait_for_function("document.getElementById('start').style.display === 'none'")
            await asyncio.sleep(0.8)
            check("audio starts with the microphone", (await text("#msg")) == "", await text("#msg"))
            check("received audio is being played", await page.evaluate("playTime > 0 && ctx.sampleRate === 16000"))
            check("talk button stays off while the radio is off", await page.is_disabled("#ptt") and "switch on" in (await text("#power")))
            proc.stdin.write(b"charger 0\n")                         # a computer's port: 5 V and nothing else
            await proc.stdin.drain()
            await page.wait_for_function("document.getElementById('info').textContent.includes('5.1 V')")
            await page.click("#power")
            await page.wait_for_function("document.getElementById('power').textContent.startsWith('Switching on')")
            await page.wait_for_function("document.getElementById('state').textContent.includes('or more')", timeout=8000)
            check("at a 5 V port the page explains why the radio stays off", "has to offer 9 V or more" in (await text("#state")) and last_event("power") != "EVENT power=1" and "switch on" in (await text("#power")), await text("#state"))
            proc.stdin.write(b"charger 4\n")
            await proc.stdin.drain()
            await page.wait_for_function("document.getElementById('info').textContent.includes('15.1 V')")
            await page.click("#power")
            await page.wait_for_function("document.getElementById('power').textContent.includes('switch off')")
            check("radio power button switches the radio on", last_event("power") == "EVENT power=1" and not await page.is_disabled("#ptt"))
            await page.wait_for_function("document.getElementById('state').textContent === 'receiving'")
            check("the earlier explanation is gone once the radio is on", (await text("#msg")) == "" and (await text("#warn")) == "", (await text("#msg"), await text("#warn")))
            await page.wait_for_function("document.getElementById('info').textContent.includes('radio 5.0 V 0.07 A')")
            check("status line shows voltage and current of the radio", True)
            await shot("page-listening")

            box = await page.locator("#ptt").bounding_box()
            await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            await page.mouse.down()
            ok = await until(lambda: last_event("ptt=") == "EVENT ptt=1")
            await page.wait_for_function("document.getElementById('state').textContent === 'transmitting'", timeout=3000)
            check("holding the button transmits", ok and "tx" in (await page.get_attribute("#ptt", "class")) and "s left" in (await text("#timer")))
            await shot("page-transmitting")
            await asyncio.sleep(1.5)
            await page.mouse.up()
            ok = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"))
            n = int(re.search(r"tx_samples=(\d+)", last_event("ptt=0") or "tx_samples=0").group(1))
            check("releasing stops; about 1.5 s of microphone audio reached the radio (%d samples)" % n, ok and 16000 <= n <= 30000, n)
            await page.wait_for_function("document.getElementById('state').textContent !== 'transmitting'", timeout=3000)

            await page.wait_for_function("!document.getElementById('ptt').disabled", timeout=3000)
            await page.keyboard.down("Space")
            ok = await until(lambda: last_event("ptt=") == "EVENT ptt=1")
            await asyncio.sleep(0.6)
            await page.keyboard.up("Space")
            ok2 = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"))
            check("the space bar transmits too", ok and ok2)

            await page.wait_for_function("!document.getElementById('ptt').disabled", timeout=3000)
            count = len([e for e in events if e.startswith("EVENT ptt=")])
            await page.mouse.down()
            await until(lambda: last_event("ptt=") == "EVENT ptt=1")
            await asyncio.sleep(0.5)
            await page.mouse.up()                                    # release and press again at once, within the tail
            await asyncio.sleep(0.05)
            await page.mouse.down()
            await asyncio.sleep(1.2)
            state = await text("#state")
            switched = len([e for e in events if e.startswith("EVENT ptt=")]) - count
            await page.mouse.up()
            ok = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"))
            n = int(re.search(r"tx_samples=(\d+)", last_event("ptt=0") or "tx_samples=0").group(1))
            check("pressing again right after release continues the same transmission (%d samples)" % n, ok and state == "transmitting" and switched == 1 and n > 22000, (state, switched, n))

            await page.click("#power")                               # asks for confirmation; accepted by the dialog handler
            await page.wait_for_function("document.getElementById('power').textContent.includes('switch on')")
            check("radio power button switches the radio off after confirmation", last_event("power") == "EVENT power=0")

            await page.click("text=Settings")
            await page.wait_for_url("**/settings")
            await page.wait_for_function("document.getElementById('tx_timeout').value !== ''")
            vals = await page.evaluate("['tx_timeout','rx_gain','tx_atten','tx_current','tx_guard','hostname','ssid'].map(k => document.getElementById(k).value)")
            check("settings page shows the stored values", vals == ["120", "18", "12", "0.55", "5", "omniptt", 'test "net"'], vals)
            await shot("page-settings")
            check("settings page shows the voltage for the radio", await page.is_visible("#radio_volts") and (await page.input_value("#radio_volts")) == "5.0", await page.input_value("#radio_volts"))
            answers[:] = [False]
            await page.fill("#radio_volts", "8.3")
            await page.click("button[type=submit]")
            await until(lambda: len(asked) > 0 and "8.3 V" in asked[-1])
            check("a new voltage is asked back; no: it stays as it was", len(asked) > 0 and "destroys" in asked[-1] and (await page.input_value("#radio_volts")) == "5.0" and (await text("#msg")) == "" and await page.evaluate("fetch('/api/settings').then(r => r.json()).then(s => s.radio_volts)") == 5, asked)
            await page.fill("#radio_volts", "8.3")
            await page.click("button[type=submit]")
            await page.wait_for_function("document.getElementById('msg').textContent !== ''")
            check("yes: it is stored", (await text("#msg")) == "Saved." and await page.evaluate("fetch('/api/settings').then(r => r.json()).then(s => s.radio_volts)") == 8.3, await text("#msg"))
            n_asked = len(asked)
            await page.fill("#radio_volts", "13")
            await page.click("button[type=submit]")
            check("13 V cannot be entered", not await page.evaluate("document.getElementById('radio_volts').checkValidity()") and len(asked) == n_asked)
            await page.fill("#radio_volts", "8.3")
            await page.evaluate("document.getElementById('msg').textContent = ''")
            await page.fill("#tx_atten", "20")
            await page.select_option("#rx_gain", "24")
            await page.click("button[type=submit]")
            await page.wait_for_function("document.getElementById('msg').textContent !== ''")
            check("saving settings", (await text("#msg")) == "Saved." and last_event("gains") == "EVENT gains rx_gain=24 tx_atten=20", (await text("#msg"), last_event("gains")))
            await page.reload()
            await page.wait_for_function("document.getElementById('tx_atten').value !== ''")
            check("saved values come back after a reload", (await page.input_value("#tx_atten")) == "20" and (await page.input_value("#rx_gain")) == "24")

            await page.wait_for_function("document.getElementById('pstate').textContent !== '-'")
            check("settings page shows the programming speed and that the serial port is closed",
                  (await page.input_value("#prog_baud")) == "9600" and (await page.input_value("#prog_pace")) == "10" and (await text("#pstate")) == "Closed." and not await page.is_visible("#pstop"), await text("#pstate"))
            await page.click("#pstart")
            await page.wait_for_function("document.getElementById('pstate').textContent.startsWith('Open')")
            state, hint = await text("#pstate"), await text("#pmsg")
            check("opening the radio's serial port from the settings page", "TCP port 8023" in state and "127.0.0.1" in state and "socat" in hint and "tcp:localhost:8023,nodelay" in hint
                  and last_event("serial") == "EVENT serial begin baud=9600" and await page.is_visible("#pstop"), (state, hint, last_event("serial")))
            rd, wr = await asyncio.open_connection("127.0.0.1", 8023)
            wr.write(b"\x50\xbb\xff\x01")
            await wr.drain()
            got = await asyncio.wait_for(rd.readexactly(4), 3.0)
            await page.wait_for_function("document.getElementById('pstate').textContent.includes('a program is connected')", timeout=6000)
            check("a program on this computer reaches the radio through the port, and the page shows it", got == bytes([0xaf, 0x44, 0x00, 0xfe]), got)
            await page.goto(BASE + "/")
            await page.wait_for_function("document.getElementById('prog').textContent.includes('CHIRP')", timeout=8000)
            check("operating page shows programming mode and that transmitting is blocked",
                  (await text("#state")) == "programming mode" and await page.evaluate("st.tx_enabled === false && st.prog > 0") and await page.is_disabled("#ptt"), await text("#state"))
            await page.goto(BASE + "/settings")
            await page.wait_for_function("document.getElementById('pstate').textContent.startsWith('Open')")
            await page.click("#pstop")
            await page.wait_for_function("document.getElementById('pstate').textContent === 'Closed.'")
            tail = await asyncio.wait_for(rd.read(4), 3.0)
            wr.close()
            check("closing it from the settings page", last_event("serial") == "EVENT serial end" and tail == b"" and not await page.is_visible("#pstop"), (last_event("serial"), tail))

            # ---- a radio with two PTT buttons: the setting, then two talk buttons on the operating page
            check("settings page shows that the radio has one PTT button", (await page.input_value("#dual_ptt")) == "0")
            await page.select_option("#dual_ptt", "1")
            await page.evaluate("document.getElementById('msg').textContent = ''")
            await page.click("button[type=submit]")
            await page.wait_for_function("document.getElementById('msg').textContent !== ''")
            await page.goto(BASE + "/")
            await page.wait_for_function("document.getElementById('conn').textContent === 'connected' && !document.getElementById('ptt2').hidden", timeout=8000)
            check("with the setting on, the operating page shows two talk buttons", (await text("#ptt")) == "PTT" and (await text("#ptt2")) == "PTT 2" and "2 key" in (await text("#hint")), (await text("#ptt"), await text("#hint")))
            await page.click("#start")
            await page.wait_for_function("document.getElementById('start').style.display === 'none'")
            await page.click("#power")
            await page.wait_for_function("!document.getElementById('ptt2').disabled", timeout=5000)
            box = await page.locator("#ptt2").bounding_box()
            await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            await page.mouse.down()
            ok = await until(lambda: last_event("ptt=") == "EVENT ptt=2")
            await page.wait_for_function("document.getElementById('state').textContent === 'transmitting (PTT 2)'", timeout=3000)
            check("holding the second button transmits through the second PTT output; the first button is off meanwhile",
                  ok and "tx" in (await page.get_attribute("#ptt2", "class")) and not (await page.get_attribute("#ptt", "class")) and await page.is_disabled("#ptt"))
            await shot("page-two-ptt")
            await asyncio.sleep(0.8)
            await page.mouse.up()
            ok = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"))
            n = int(re.search(r"tx_samples=(\d+)", last_event("ptt=0") or "tx_samples=0").group(1))
            check("releasing it stops; its microphone audio reached the radio (%d samples)" % n, ok and 8000 <= n <= 20000, n)
            await page.wait_for_function("!document.getElementById('ptt').disabled && !document.getElementById('ptt2').disabled", timeout=3000)
            await page.keyboard.down("Digit2")
            ok = await until(lambda: last_event("ptt=") == "EVENT ptt=2")
            await asyncio.sleep(0.5)
            await page.keyboard.up("Digit2")
            ok2 = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"))
            check("the 2 key transmits through the second PTT output", ok and ok2)
            await page.wait_for_function("!document.getElementById('ptt').disabled", timeout=3000)
            await page.keyboard.down("Space")
            ok = await until(lambda: last_event("ptt=") == "EVENT ptt=1")
            await page.wait_for_function("document.getElementById('state').textContent === 'transmitting (PTT)'", timeout=3000)
            await asyncio.sleep(0.4)
            await page.keyboard.up("Space")
            ok2 = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"))
            check("the space bar still transmits through the usual PTT output", ok and ok2)

            # ---- the setting is switched off elsewhere while the second button is held
            await page.wait_for_function("!document.getElementById('ptt2').disabled", timeout=3000)
            box = await page.locator("#ptt2").bounding_box()
            await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            await page.mouse.down()
            ok = await until(lambda: last_event("ptt=") == "EVENT ptt=2")
            await page.evaluate("fetch('/api/settings', { method: 'POST', body: new URLSearchParams({ dual_ptt: 0 }) }).then(r => r.status)")
            ok2 = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"))
            await page.wait_for_function("document.getElementById('msg').textContent.includes('second PTT switched off')", timeout=3000)
            await page.mouse.up()
            try:
                await page.wait_for_function("document.getElementById('ptt2').hidden && !document.getElementById('ptt').disabled", timeout=3000)
                one = (await text("#ptt")) == "Hold to talk"
            except Exception:
                one = False
            box = await page.locator("#ptt").bounding_box()
            await page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
            await page.mouse.down()
            ok3 = await until(lambda: last_event("ptt=") == "EVENT ptt=1", 3.0)
            await page.mouse.up()
            ok4 = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"), 3.0)
            check("the setting switched off while the second button is held: the transmission stops, and after the release the one button left transmits",
                  ok and ok2 and one and ok3 and ok4, (ok, ok2, one, ok3, ok4))
            check("no script errors in the browser", not problems, problems)
            await browser.close()
    finally:
        if proc.returncode is None:
            proc.terminate()
        await proc.wait()
    failed = [n for n, ok in results if not ok]
    print("\n%d checks, %d failed" % (len(results), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "build/omniptt_host_test.elf",
                              sys.argv[2] if len(sys.argv) > 2 else "/usr/bin/google-chrome",
                              sys.argv[3] if len(sys.argv) > 3 else None)))
