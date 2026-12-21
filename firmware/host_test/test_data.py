#!/usr/bin/env python3
"""Browser test of the data modes (APRS and SSTV) against the host build (see README.md in this folder).

    python3 test_data.py build/omniptt_host_test.elf [path-to-chrome [folder-for-screenshots]]

Opens the operating page in headless Chrome at the size of a phone.  The simulated radio "receives" packets and pictures from
sound files; what the page sends is recorded and decoded again.  Needs: pip install playwright pillow numpy, Chrome or
Chromium, and Node.js (for making and decoding the sound files with the same modem.js; how well that file works together with
other programs is what test_modem.py is for).  Takes about 80 seconds.  Copyright (c) 2026 Brionix, MIT License."""
import asyncio, json, os, re, subprocess, sys, tempfile, time
import numpy as np
from PIL import Image, ImageDraw
from playwright.async_api import async_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
MODEM = os.path.join(HERE, "..", "main", "www", "modem.js")
BASE, PASSWORD = "http://localhost:8080", "correct horse 1"
events, results, problems = [], [], []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (("   [" + str(detail) + "]") if detail and not ok else ""), flush=True)


def node(code, *args):
    r = subprocess.run(["node", "-e", "const M = require(%s), fs = require('fs'); " % json.dumps(os.path.abspath(MODEM)) + code, *args], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr)
    return r.stdout


def packets(path, frames):          # [(source, information)] -> a sound file with one transmission per packet
    node("""const list = JSON.parse(process.argv[1]), out = [];
        for (const [src, info] of list) out.push(M.afskTransmit([M.ax25.encode({ dest: 'APZOPT', src, path: ['WIDE1-1'], info })]), new Int16Array(4800));
        fs.writeFileSync(process.argv[2], Buffer.concat(out.map(a => Buffer.from(a.buffer))));""", json.dumps(frames), path)


def recorded_packets(path):
    return json.loads(node("""const b = fs.readFileSync(process.argv[1]), pcm = new Int16Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.length)), out = [];
        const r = new M.AfskReceiver(f => { const d = M.ax25.decode(f); out.push([d.src, d.dest, d.path.map(p => p.call), d.text]); });
        r.push(pcm); r.push(new Int16Array(1600)); console.log(JSON.stringify(out));""", path))


def picture(w, h):
    y, x = np.mgrid[0:h, 0:w]
    a = np.dstack([x * 255 // w, y * 255 // h, ((x // (w // 8) + y // (h // 8)) % 2) * 200 + 20]).astype(np.uint8)
    im = Image.fromarray(a)
    ImageDraw.Draw(im).ellipse([w // 3, h // 5, w * 2 // 3, h * 3 // 5], outline=(255, 255, 255), width=4)
    return im


def match(a, b):                    # how much two pictures look alike: 1 is identical
    a, b = np.asarray(a.convert("RGB")).astype(float), np.asarray(b.convert("RGB")).astype(float)
    return min(np.corrcoef(a[:, :, i].ravel(), b[:, :, i].ravel())[0, 1] for i in range(3))


async def read_events(proc):
    while (line := await proc.stdout.readline()):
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
    tmp = tempfile.mkdtemp()
    proc = await asyncio.create_subprocess_exec(binary, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    asyncio.create_task(read_events(proc))
    await until(lambda: last_event("ready"), 8.0)

    async def sim(line):
        proc.stdin.write((line + "\n").encode())
        await proc.stdin.drain()

    async def play(path, speed=1):
        n = len([e for e in events if e == "EVENT file played"])
        await sim("play %s %d" % (path, speed))
        await until(lambda: len([e for e in events if e == "EVENT file played"]) > n, 200)
        await asyncio.sleep(0.4)

    def queue():
        m = re.search(r"lost=(\d+) gaps=(\d+)", last_event("queue") or "")
        return m and (int(m.group(1)), int(m.group(2)))

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(executable_path=chrome, headless=True, args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", "--no-sandbox", "--disable-background-networking", "--no-first-run"])
            context = await browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=2, geolocation={"latitude": 51.98765, "longitude": 5.91234}, permissions=["geolocation"], accept_downloads=True)
            page = await context.new_page()
            page.on("pageerror", lambda e: problems.append("page error: %s" % e))
            page.on("console", lambda m: problems.append("console: " + m.text) if m.type == "error" and "favicon" not in m.text else None)
            text = lambda sel: page.text_content(sel)

            async def shot(name):
                if shots:
                    await page.locator("main").screenshot(path=os.path.join(shots, name + ".png"))

            await page.goto(BASE + "/")
            await page.fill("#pw", PASSWORD)
            await page.press("#pw", "Enter")
            await page.wait_for_function("document.getElementById('conn').textContent === 'connected'", timeout=8000)
            await page.evaluate("fetch('/api/settings', { method: 'POST', body: new URLSearchParams({ power_control: 0 }) })")      # a radio with its own battery
            await sim("busy 0")
            await page.wait_for_function("document.getElementById('state').textContent === 'idle' && document.getElementById('powerrow').style.display === 'none'", timeout=5000)
            check("a radio with its own battery: no power button", True)

            # ---- receiving packets, without audio started
            packets(tmp + "/in.raw", [["PA3XYZ-9", "=5205.00N/00554.00E>on the road"], ["PD0ABC", ":PA1TST-7 :Hello from the test{42"], ["PD0ABC", "><img src=x onerror=alert(1)>"], ["PI1TST", ":PD0ABC   :not for us{7"]])
            await page.click("[data-tab=aprs]")
            await page.fill("#call", "pa1tst-7")
            await page.press("#call", "Tab")
            await play(tmp + "/in.raw", 4)
            rows = await page.evaluate("Array.from(document.querySelectorAll('.pkt')).map(e => [e.querySelector('b').textContent, e.textContent, e.classList.contains('me'), (e.querySelector('a') || {}).href])")
            check("four packets are listed, the newest first", [r[0] for r in rows] == ["PI1TST", "PD0ABC", "PD0ABC", "PA3XYZ-9"], rows)
            check("a position with a link to the map", len(rows) == 4 and "on the road" in rows[3][1] and "mlat=52.08333&mlon=5.90000" in (rows[3][3] or ""), rows and rows[-1])
            check("text from the air stays text", len(rows) == 4 and "<img src=x" in rows[1][1] and await page.evaluate("document.querySelectorAll('#heard img').length") == 0)
            check("nothing is confirmed unless that is switched on", last_event("ptt=") is None)

            # ---- sending packets
            await page.fill("#call", "nocall")
            await page.click("#sendpos")
            check("without a proper call sign nothing is sent", "call sign" in (await text("#msg")) and last_event("ptt=") is None, await text("#msg"))
            await page.fill("#call", "pa1tst-7")
            await page.fill("#comment", "OmniPTT")
            await sim("rec " + tmp + "/pos.raw")
            await page.click("#sendpos")
            ok = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"), 12)
            await sim("rec -")
            await asyncio.sleep(0.2)
            got = recorded_packets(tmp + "/pos.raw")
            check("the phone's position goes out as a packet", ok and got == [["PA1TST-7", "APZOPT", ["WIDE1-1", "WIDE2-1"], "=5159.26N/00554.74E[OmniPTT"]], got)
            check("no audio was lost and none came too late", queue() == (0, 0), last_event("queue"))
            await page.wait_for_function("document.getElementById('msg').textContent.startsWith('Sent')", timeout=4000)
            await page.fill("#to", "pd0abc")
            await page.fill("#text", "Good evening 73")
            await page.press("#text", "Space")
            check("the space bar types a space instead of transmitting", (await page.input_value("#text")) == "Good evening 73 " and (last_event("ptt=") or "").startswith("EVENT ptt=0"))
            n = len(events)
            await sim("busy 1")
            await page.wait_for_function("st.receiving")
            await sim("rec " + tmp + "/msg.raw")
            await page.click("#sendmsg")
            await asyncio.sleep(1.5)
            check("a packet waits while the channel is in use", not [e for e in events[n:] if e == "EVENT ptt=1"] and "Waiting" in (await text("#msg")), await text("#msg"))
            await sim("busy 0")
            ok = await until(lambda: [e for e in events[n:] if e.startswith("EVENT ptt=0")], 12)
            await sim("rec -")
            await asyncio.sleep(0.2)
            got = recorded_packets(tmp + "/msg.raw")
            m = re.fullmatch(r":PD0ABC   :Good evening 73\{(\d+)", got[0][3]) if got else None
            check("then the message goes out, with a number", ok and m, got)
            check("it is shown as not confirmed", "not confirmed" in (await text(".pkt")), await text(".pkt"))
            packets(tmp + "/ack.raw", [["PD0ABC", ":PA1TST-7 :ack%s" % (m.group(1) if m else "0")]])
            await play(tmp + "/ack.raw", 4)
            check("the confirmation marks it as delivered", await page.evaluate("Array.from(document.querySelectorAll('.pkt')).some(e => e.textContent.includes('Good evening') && e.textContent.includes('delivered'))"))
            await shot("page-aprs")
            await page.check("#autoack")
            await sim("rec " + tmp + "/auto.raw")
            n = len(events)
            packets(tmp + "/q.raw", [["PD0ABC", ":PA1TST-7 :Are you there?{43"], ["PD0ABC", ":PA1TST-7 :Are you there?{43\r"]])
            await play(tmp + "/q.raw", 4)
            ok = await until(lambda: [e for e in events[n:] if e.startswith("EVENT ptt=0")], 12)
            await asyncio.sleep(3)
            await sim("rec -")
            await asyncio.sleep(0.2)
            got = recorded_packets(tmp + "/auto.raw")
            check("with automatic confirmation on, a message heard twice is confirmed once", ok and [g[3] for g in got] == [":PD0ABC   :ack43"], got)
            await page.uncheck("#autoack")

            # ---- receiving a picture
            pic = picture(320, 240)
            pic.save(tmp + "/pic.png")
            open(tmp + "/pic.rgba", "wb").write(pic.convert("RGBA").tobytes())
            node("const b = fs.readFileSync(process.argv[1]); fs.writeFileSync(process.argv[2], Buffer.from(M.sstvTransmit('Robot 36', new Uint8ClampedArray(b)).buffer));", tmp + "/pic.rgba", tmp + "/pic.raw")
            await page.click("[data-tab=sstv]")
            task = asyncio.create_task(play(tmp + "/pic.raw", 6))
            await page.wait_for_function("/Receiving Robot 36: [3-6]\\d %/.test(document.getElementById('rxinfo').textContent)", timeout=20000)
            check("a picture is drawn while it comes in", True)
            await shot("page-sstv-receiving")
            await task
            await page.wait_for_function("document.querySelector('#gallery img') && document.querySelector('#gallery img').complete", timeout=8000)
            async with page.expect_download() as dl:
                await page.evaluate("navigator.canShare = undefined")
                await page.click("#gallery a")
            f = await (await dl.value).path()
            got = Image.open(f)
            check("the finished picture can be saved (match %.3f)" % match(pic, got), got.size == (320, 240) and match(pic, got) > 0.94)

            # ---- sending a picture
            check("nothing to send before a photo is chosen", await page.is_disabled("#sendpic"))
            photo = picture(800, 600)
            photo.save(tmp + "/photo.jpg", quality=95)
            await page.set_input_files("#photo", tmp + "/photo.jpg")
            await page.select_option("#mode", "PD 120")
            await page.fill("#caption", "PA1TST")
            await page.wait_for_function("!document.getElementById('sendpic').disabled")
            await shot("page-sstv-send")
            await page.click("#sendpic")
            check("a picture longer than the time limit is refused beforehand", "longest transmission" in (await text("#msg")) and not (last_event("ptt=") == "EVENT ptt=1"), await text("#msg"))
            await page.select_option("#mode", "Robot 36")
            shown = await page.evaluate("Array.from(document.getElementById('txpic').getContext('2d').getImageData(0, 0, 320, 240).data)")
            shown = Image.frombytes("RGBA", (320, 240), bytes(shown))
            await sim("rec " + tmp + "/out.raw")
            await page.click("#sendpic")
            await page.wait_for_function("document.getElementById('state').textContent === 'transmitting picture'", timeout=4000)
            await asyncio.sleep(3)
            await page.evaluate("window.dispatchEvent(new Event('blur'))")
            await page.click("[data-tab=voice]")
            check("while it is sent the talk button is off and the progress stays in view", await page.is_disabled("#ptt") and await page.is_visible("#stop") and "left" in (await text("#sendtext")),
                  (await page.is_disabled("#ptt"), await page.is_visible("#stop"), await text("#sendtext"), await text("#msg"), events[-6:]))
            await shot("page-sending")
            ok = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"), 60)
            await sim("rec -")
            await asyncio.sleep(0.2)
            node("""const b = fs.readFileSync(process.argv[1]), pcm = new Int16Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.length));
                const r = new M.SstvReceiver({ done: p => fs.writeFileSync(process.argv[2], Buffer.from(p.rgba.buffer)) }); r.push(pcm); r.push(new Int16Array(16000));""", tmp + "/out.raw", tmp + "/out.rgba")
            back = Image.frombytes("RGBA", (320, 240), open(tmp + "/out.rgba", "rb").read())
            check("a photo goes out as a picture (match %.3f), without a gap" % match(shown, back), ok and match(shown, back) > 0.94 and queue() == (0, 0), (queue(), last_event("ptt=")))
            n = int(re.search(r"tx_samples=(\d+)", last_event("ptt=0")).group(1)) / 16000
            check("the transmitter is on for the length of the picture (%.1f s)" % n, 37.0 < n < 38.0, n)
            await page.wait_for_function("document.getElementById('state').textContent === 'idle'", timeout=4000)

            # ---- stopping
            await page.click("[data-tab=sstv]")
            await page.wait_for_function("!document.getElementById('sendpic').disabled", timeout=4000)
            await page.click("#sendpic")
            await until(lambda: last_event("ptt=") == "EVENT ptt=1")
            await asyncio.sleep(1)
            await page.click("#stop")
            ok = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"), 1.5)
            check("Stop ends a transmission at once", ok and await page.is_hidden("#sending"), last_event("ptt="))
            await asyncio.sleep(1)
            await page.click("#sendpic")
            await until(lambda: last_event("ptt=") == "EVENT ptt=1")
            await asyncio.sleep(0.5)
            await page.evaluate("window.dispatchEvent(new Event('blur'))")
            await asyncio.sleep(1)
            check("another window in front does not end it", last_event("ptt=") == "EVENT ptt=1", last_event("ptt="))
            await page.evaluate("Object.defineProperty(document, 'hidden', { value: true, configurable: true }); document.dispatchEvent(new Event('visibilitychange'))")
            check("a page that goes out of sight does", await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"), 1.5) and await page.is_hidden("#sending"), last_event("ptt="))
            await page.evaluate("delete document.hidden; document.dispatchEvent(new Event('visibilitychange'))")
            await asyncio.sleep(1)
            await page.click("#sendpic")
            await until(lambda: last_event("ptt=") == "EVENT ptt=1")
            await asyncio.sleep(1)
            await page.evaluate("ws.close()")
            check("a lost connection ends it too", await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"), 1.5) and await page.is_hidden("#sending"))
            await page.wait_for_function("document.getElementById('conn').textContent === 'connected'", timeout=8000)

            # ---- voice still works after all this, and data does not mix with the microphone
            await page.click("[data-tab=voice]")
            await page.click("#start")
            await page.wait_for_function("!document.getElementById('ptt').disabled", timeout=6000)
            await page.keyboard.down("Space")
            ok = await until(lambda: last_event("ptt=") == "EVENT ptt=1")
            await asyncio.sleep(0.6)
            await page.keyboard.up("Space")
            check("the voice tab transmits as before", ok and await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0")))
            await page.click("[data-tab=aprs]")
            await asyncio.sleep(1)
            await sim("rec " + tmp + "/pos2.raw")
            await page.click("#sendpos")
            await until(lambda: last_event("ptt=") == "EVENT ptt=1")
            ok = await until(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"), 12)
            await sim("rec -")
            await asyncio.sleep(0.2)
            got = recorded_packets(tmp + "/pos2.raw")
            check("with the microphone open a packet still goes out clean", ok and len(got) == 1 and queue() == (0, 0), (got, queue()))
            check("no script errors in the browser", not problems, problems)
            await browser.close()
    finally:
        if proc.returncode is not None:
            results.append(("host build kept running", False))
        else:
            proc.terminate()
        await proc.wait()
    failed = [n for n, ok in results if not ok]
    print("\n%d checks, %d failed" % (len(results), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    a = sys.argv
    sys.exit(asyncio.run(main(a[1] if len(a) > 1 else "build/omniptt_host_test.elf", a[2] if len(a) > 2 else "/usr/bin/google-chrome", a[3] if len(a) > 3 else None)))
