#!/usr/bin/env python3
"""HTTPS test of the OmniPTT firmware's web server on an emulated ESP32-S3 (see README.md in this folder).

    python3 test_https.py build [path-to-chrome]

Starts the program in QEMU and connects to it the way a phone does that has the device's certificate installed: trusting nothing
else.  Needs: Espressif's QEMU, pip install aiohttp; for the part with a real browser also pip install playwright pillow, Chrome
and certutil (package libnss3-tools).  Takes about 90 seconds.  Copyright (c) 2026 Brionix, MIT License."""
import asyncio, glob, json, os, re, shutil, socket, ssl, subprocess, sys, tempfile, time
import aiohttp
from aiohttp.abc import AbstractResolver

HERE = os.path.dirname(os.path.abspath(__file__))
WWW = os.path.join(HERE, "..", "main", "www")
PORT = 8443
BASE = "https://omniptt.local:%d" % PORT
results, log = [], []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (("   [" + str(detail) + "]") if detail and not ok else ""), flush=True)


def flash_image(build, path):                      # the parts of the program at their places in 4 MB of flash
    flash = bytearray(b"\xff" * (4 << 20))
    for at, name in re.findall(r"^(0x[0-9a-f]+) (\S+)$", open(os.path.join(build, "flash_args")).read(), re.M):
        part = open(os.path.join(build, name), "rb").read()
        flash[int(at, 16):int(at, 16) + len(part)] = part
    open(path, "wb").write(flash)


def qemu():
    found = shutil.which("qemu-system-xtensa") or next(iter(sorted(glob.glob(os.path.expanduser("~/.espressif/tools/qemu-xtensa/*/qemu/bin/qemu-system-xtensa")), reverse=True)), None)
    return found or sys.exit("Espressif's QEMU was not found: python $IDF_PATH/tools/idf_tools.py install qemu-xtensa")


class ToThisPc(AbstractResolver):                  # omniptt.local is the emulated board
    async def resolve(self, host, port=0, family=socket.AF_INET):
        return [dict(hostname=host, host="127.0.0.1", port=port, family=socket.AF_INET, proto=0, flags=0)]

    async def close(self):
        pass


def session(context=True):
    return aiohttp.ClientSession(connector=aiohttp.TCPConnector(resolver=ToThisPc(), ssl=context, force_close=True), cookie_jar=aiohttp.DummyCookieJar())


async def authority():                             # the certificate for phones, fetched the way it is the first time: after clicking the warning away
    blind = ssl.create_default_context()
    blind.check_hostname, blind.verify_mode = False, ssl.CERT_NONE
    for _ in range(60):
        try:
            async with session(blind) as s:
                async with s.get(BASE + "/omniptt-ca.cer", timeout=aiohttp.ClientTimeout(total=5)) as r:
                    return await r.read()
        except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
            await asyncio.sleep(0.5)
    raise RuntimeError("the emulated board does not answer")


def trusting(ca):
    c = ssl.create_default_context(cadata=ca)
    c.verify_flags |= ssl.VERIFY_X509_STRICT
    return c


async def opens(ca=None):                          # does the sign-in page open for somebody who trusts this authority?
    try:
        async with session(trusting(ca) if ca else True) as s:
            async with s.get(BASE + "/login") as r:
                return r.status == 200
    except aiohttp.ClientConnectorCertificateError:
        return False


def last(prefix):
    return next((l for l in reversed(log) if l.startswith("EVENT " + prefix)), "")


async def server(ca):
    async with session(trusting(ca)) as s:
        async with s.post(BASE + "/login", data={"password": "correct horse 1"}, allow_redirects=False) as r:
            me = {"Cookie": r.headers["Set-Cookie"].split(";")[0], "Origin": BASE}
        for url, name in (("/", "index.html"), ("/modem.js", "modem.js"), ("/settings", "settings.html")):
            async with s.get(BASE + url, headers=me) as r:
                check("%s arrives complete" % url, (await r.read()) == open(os.path.join(WWW, name), "rb").read())
        async with s.get(BASE + "/api/settings", headers=me) as r:
            j = await r.json()
            check("the certificate carries both names and the address", re.fullmatch(r"omniptt\.local, omniptt, \d+\.\d+\.\d+\.\d+", j["cert_names"]), j["cert_names"])
        audio, status, sockets = [0] * 4, [{}, {}, {}, {}], []

        async def reader(i, w):
            async for m in w:
                if m.type == aiohttp.WSMsgType.BINARY:
                    audio[i] += len(m.data)
                elif m.type == aiohttp.WSMsgType.TEXT and json.loads(m.data)["type"] == "status":
                    status[i] = json.loads(m.data)
        for i in range(4):
            async with s.get(BASE + "/api/ticket", headers=me) as r:
                ticket = (await r.json())["ticket"]
            sockets.append(await s.ws_connect(BASE.replace("https", "wss") + "/ws", headers=me))
            await sockets[i].send_str(json.dumps({"type": "auth", "ticket": ticket}))
            asyncio.create_task(reader(i, sockets[i]))
        await asyncio.sleep(1)
        before, t = list(audio), time.time()
        await asyncio.sleep(5)
        rate = [round((a - b) / (time.time() - t)) for a, b in zip(audio, before)]
        check("four users at once, each with the full audio stream", all(30000 < r < 34000 for r in rate), rate)
        await sockets[0].send_str('{"type":"ptt","on":true}')
        t, sent = time.time(), 0
        while time.time() - t < 3:
            await sockets[0].send_bytes(bytes(1280))
            sent += 640
            await asyncio.sleep(max(0, t + sent / 16000 - time.time()))
        await sockets[0].send_str('{"type":"ptt","on":false}')
        await asyncio.sleep(1.2)
        check("everything said arrives at the radio", last("ptt=") == "EVENT ptt=0 tx_samples=%d" % sent, (last("ptt="), sent))
        for w in sockets:
            await w.close()
        return me


async def browser(chrome, ca, folder):             # the real page in the real browser, over the real server
    from PIL import Image
    from playwright.async_api import async_playwright
    open(folder + "/ca.cer", "wb").write(ca)
    Image.effect_noise((640, 480), 80).convert("RGB").save(folder + "/photo.jpg")
    async with async_playwright() as p:
        for installed in (False, True):
            home = tempfile.mkdtemp(dir=folder)
            os.makedirs(home + "/.pki/nssdb")
            subprocess.run(["certutil", "-N", "-d", "sql:" + home + "/.pki/nssdb", "--empty-password"], check=True)
            if installed:
                subprocess.run(["certutil", "-A", "-d", "sql:" + home + "/.pki/nssdb", "-n", "omniptt", "-t", "C,,", "-i", folder + "/ca.cer"], check=True)
            b = await p.chromium.launch(executable_path=chrome, headless=True, env={**os.environ, "HOME": home}, args=["--host-resolver-rules=MAP omniptt.local 127.0.0.1", "--no-proxy-server", "--no-sandbox", "--disable-background-networking"])
            page = await b.new_page()
            if not installed:
                try:
                    await page.goto(BASE + "/login", timeout=15000)
                    check("Chrome warns as long as the certificate is not installed", False)
                except Exception as e:
                    check("Chrome warns as long as the certificate is not installed", "ERR_CERT_AUTHORITY_INVALID" in str(e), e)
                await b.close()
                continue
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            await page.goto(BASE + "/login", timeout=20000)
            check("with it installed the page opens without a warning", await page.evaluate("isSecureContext"))
            await page.fill("#pw", "correct horse 1")
            await page.press("#pw", "Enter")
            await page.wait_for_function("document.getElementById('conn').textContent === 'connected'", timeout=15000)
            check("and so does its audio connection", await page.evaluate("ws.url.startsWith('wss://') && ws.readyState === 1"))
            await page.click("[data-tab=sstv]")
            await page.set_input_files("#photo", folder + "/photo.jpg")
            await page.select_option("#mode", "Robot 36")
            await page.wait_for_function("!document.getElementById('sendpic').disabled")
            await page.click("#sendpic")
            await page.wait_for_function("document.getElementById('msg').textContent.startsWith('Sent')", timeout=70000)
            await asyncio.sleep(1)
            check("a picture goes out over it, every sample", last("ptt=") == "EVENT ptt=0 tx_samples=597920" and not errors, (last("ptt="), errors))      # 37.37 s
            await b.close()


async def main(build, chrome=None):
    folder = tempfile.mkdtemp()
    flash_image(build, folder + "/flash.bin")
    program = qemu()
    proc = await asyncio.create_subprocess_exec(program, "-L", os.path.join(os.path.dirname(program), "..", "share", "qemu"), "-nographic", "-machine", "esp32s3", "-m", "8M", "-drive", "file=%s/flash.bin,if=mtd,format=raw" % folder,
                                                "-global", "driver=timer.esp32s3.timg,property=wdt_disable,value=true", "-nic", "user,model=open_eth,hostfwd=tcp:127.0.0.1:%d-:443" % PORT,
                                                stdin=asyncio.subprocess.DEVNULL, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)

    async def reader():
        while (line := await proc.stdout.readline()):
            log.append(line.decode(errors="replace").strip())
    asyncio.create_task(reader())
    try:
        ca = await authority()
        check("without the device's certificate the connection is refused", not await opens())
        check("with it the sign-in page opens, no exceptions made", await opens(ca))
        me = await server(ca)
        if chrome:
            await browser(chrome, ca, folder)
        starts = sum(l.startswith("EVENT ready") for l in log)
        async with session(trusting(ca)) as s:
            async with s.post(BASE + "/api/cert", data={"now": str(int(time.time()))}, headers=me) as r:
                check("a new certificate can be asked for", r.status == 200, r.status)
        for _ in range(120):
            if sum(l.startswith("EVENT ready") for l in log) > starts:
                break
            await asyncio.sleep(0.25)
        new = await authority()
        check("after the restart that follows, only the new one is good", new != ca and await opens(new) and not await opens(ca))
        room = int(re.search(r"stack_left=(\d+)", last("ready")).group(1)), min(int(m.group(1)) for l in log if (m := re.search(r"lowest=(\d+)", l)))
        check("memory to spare: %d bytes of the main task's stack, %d bytes of internal memory at the lowest point" % room, room[0] > 1500 and room[1] > 60000)
        check("no crash", not any(re.search(r"Guru Meditation|abort\(\)|assert failed|stack overflow", l) for l in log))
    finally:
        if proc.returncode is None:
            proc.kill()
        await proc.wait()
    failed = [n for n, ok in results if not ok]
    if failed:
        print("\n".join("    " + l for l in log[-25:]))
    print("\n%d checks, %d failed" % (len(results), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(*sys.argv[1:3])) if len(sys.argv) > 1 else __doc__)
