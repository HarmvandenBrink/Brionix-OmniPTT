#!/usr/bin/env python3
"""Functional test of the OmniPTT firmware's web module, run against the host build (see README.md in this folder).

    python3 test_web.py build/omniptt_host_test.elf

The host build contains the real web.c, settings.c, tls.c, supply.c, guard.c, leds.c and prog.c with a simulated radio and codec.  This
script signs in, changes settings and drives the WebSocket the way the browser page does, and checks the certificate, the transmit
safeguards, the voltage for the radio (chargers of seven kinds), its supervision, the lights and the programming mode (the radio's serial port as a TCP port).
Needs: pip install aiohttp.  Takes about two and a half minutes.  Copyright (c) 2026 Brionix, MIT License."""
import asyncio, json, os, re, ssl, sys, tempfile, time
import aiohttp

BASE, ORIGIN = "http://127.0.0.1:8080", "http://127.0.0.1:8080"
PASSWORD = "correct horse 1"
events, results, log = [], [], []


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (("   [" + str(detail) + "]") if detail and not ok else ""), flush=True)


async def read_events(proc):
    while True:
        line = await proc.stdout.readline()
        if not line:
            return
        line = line.decode(errors="replace").strip()
        log.append(line)
        if line.startswith("EVENT"):
            events.append((time.monotonic(), line))


def last_event(prefix):
    return next((e for _, e in reversed(events) if e.startswith("EVENT " + prefix)), None)


async def login(s, pw):
    async with s.post(BASE + "/login", data={"password": pw}, allow_redirects=False) as r:
        return r.status, r.headers.get("Location"), r.headers.get("Set-Cookie", "")


class Client:
    """One browser tab: a WebSocket plus what arrived on it."""

    def __init__(self, s, cookie=None, origin=ORIGIN):
        self.s, self.h = s, {}
        if cookie:
            self.h["Cookie"] = cookie
        if origin:
            self.h["Origin"] = origin
        self.status, self.acks, self.stopped, self.refused, self.audio, self.bad_audio, self.closed = {}, [], [], [], 0, 0, False

    async def open(self, ticket=None, auth=True):
        if auth and ticket is None:
            async with self.s.get(BASE + "/api/ticket", headers=self.h) as r:
                ticket = json.loads(await r.text())["ticket"]
        self.ticket = ticket
        self.ws = await self.s.ws_connect(BASE + "/ws", headers=self.h)
        self.task = asyncio.create_task(self.reader())
        if auth:
            await self.send(type="auth", ticket=ticket)
        return self

    async def reader(self):
        async for m in self.ws:
            if m.type == aiohttp.WSMsgType.BINARY:
                self.audio += 1
                self.bad_audio += len(m.data) != 640
            elif m.type == aiohttp.WSMsgType.TEXT:
                j = json.loads(m.data)
                if j["type"] == "status":
                    self.status = j
                elif j["type"] == "ptt_ack":
                    self.acks.append(j["ok"])
                elif j["type"] == "tx_stopped":
                    self.stopped.append((time.monotonic(), j["reason"]))
                elif j["type"] == "power_refused":
                    self.refused.append(j["reason"])
        self.closed = True

    async def send(self, **msg):
        await self.ws.send_str(json.dumps(msg, separators=(",", ":")))

    async def wait(self, cond, timeout=3.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if cond():
                return True
            await asyncio.sleep(0.02)
        return cond()

    async def talk(self, seconds, chunk=1280):
        n, t0 = 0, time.monotonic()
        while time.monotonic() - t0 < seconds and not self.stopped and not self.closed:
            await self.ws.send_bytes(bytes(chunk))
            n += 1
            await asyncio.sleep(0.04)
        return n

    async def close(self):
        await self.ws.close()
        self.task.cancel()


async def dropped(s, cookie=None, ticket=None, first=None, auth=True):
    """True when the server sends nothing on this connection and closes it."""
    c = await Client(s, cookie).open(ticket=ticket, auth=auth)
    if first:
        await c.ws.send_str(first)
    await c.wait(lambda: c.closed, 2.0)
    ok = c.closed and not c.status and c.audio == 0 and not c.acks
    await c.close()
    return ok


def handshake(ca, chain, name):
    """A TLS connection in memory to a server with the device's certificate, by a client that trusts nothing but the device's
    authority, as a phone does after it was installed.  The certificate as the client sees it, or the reason it is refused."""
    server, client = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER), ssl.create_default_context(cadata=ca)
    server.load_cert_chain(chain)
    client.verify_flags |= ssl.VERIFY_X509_STRICT
    up, down = ssl.MemoryBIO(), ssl.MemoryBIO()
    ends = [client.wrap_bio(down, up, server_hostname=name), server.wrap_bio(up, down, server_side=True)]
    for _ in range(6):
        for e in ends:
            try:
                e.do_handshake()
            except ssl.SSLWantReadError:
                pass
            except ssl.SSLCertVerificationError as x:
                return x.verify_message
    return ends[0].getpeercert()


async def main(binary):
    restarts = False
    for attempt in range(8):                    # the port can still be busy for a moment after a previous run
        proc = await asyncio.create_subprocess_exec(binary, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        asyncio.create_task(read_events(proc))
        for _ in range(100):
            if last_event("ready") or proc.returncode is not None:
                break
            await asyncio.sleep(0.05)
        if last_event("ready"):
            break
        if proc.returncode is None:
            proc.terminate()
        await proc.wait()
        await asyncio.sleep(1.0)
    else:
        print("the host build did not start")
        return 2
    try:
        async with aiohttp.ClientSession(cookie_jar=aiohttp.DummyCookieJar()) as s:
            # ---- pages and sign-in
            async with s.get(BASE + "/", allow_redirects=False) as r:
                check("page without sign-in redirects to /login", r.status == 303 and r.headers.get("Location") == "/login")
            async with s.get(BASE + "/settings", allow_redirects=False) as r:
                check("settings page without sign-in redirects to /login", r.status == 303)
            async with s.get(BASE + "/api/settings") as r:
                check("settings data without sign-in is refused", r.status == 403)
            st, loc, ck = await login(s, "wrong password")
            check("wrong password: no session cookie", st == 303 and loc == "/login?failed" and "omniptt_session" not in ck)
            st, loc, ck = await login(s, PASSWORD)
            m = re.match(r"omniptt_session=([0-9a-f]{64});", ck)
            check("right password: session cookie", st == 303 and loc == "/" and m, ck)
            check("cookie is HttpOnly, Secure, SameSite=Strict", all(a in ck for a in ("HttpOnly", "Secure", "SameSite=Strict")), ck)
            cookie = "omniptt_session=" + m.group(1)
            async with s.get(BASE + "/", headers={"Cookie": cookie}) as r:
                check("page with sign-in", r.status == 200 and "Hold to talk" in await r.text())
            padded = "other=" + "x" * 1200 + "; " + cookie
            async with s.get(BASE + "/api/settings", headers={"Cookie": padded}) as r:
                j = json.loads(await r.text())
                check("settings data, also with a long cookie header; network name with a quote is valid JSON",
                      r.status == 200 and j["ssid"] == 'test "net"' and j["tx_timeout"] == 120 and j["rx_gain"] == 18 and j["tx_atten"] == 12, j)
            forged = "omniptt_session=" + "0" * 64
            async with s.get(BASE + "/", headers={"Cookie": forged}, allow_redirects=False) as r:
                check("made-up session cookie is refused", r.status == 303)

            # ---- settings
            form = {"tx_timeout": "10", "rx_gain": "7", "tx_atten": "20", "squelch": "0", "power_control": "1", "power_at_boot": "0",
                    "tx_guard": "2", "tx_current": "0.6", "prog_baud": "19200", "prog_pace": "12", "hostname": "omniptt", "ssid": 'test "net"', "wifi_pass": "", "password": ""}
            async with s.post(BASE + "/api/settings", data=form, headers={"Cookie": cookie, "Origin": "http://evil.example"}) as r:
                check("settings change from another site is refused", r.status == 403)
            async with s.post(BASE + "/api/settings", data=form) as r:
                check("settings change without sign-in is refused", r.status == 403)
            async with s.post(BASE + "/api/settings", data=form, headers={"Cookie": cookie, "Origin": ORIGIN}) as r:
                check("settings change", r.status == 200 and (await r.text()) == "Saved.")
            async with s.post(BASE + "/api/settings", data={"tx_timeout": "5", "rx_gain": "99", "tx_atten": "41", "tx_guard": "61", "tx_current": "0.1", "prog_baud": "12345", "prog_pace": "51"}, headers={"Cookie": cookie, "Origin": ORIGIN}) as r:
                await r.text()
            async with s.get(BASE + "/api/settings", headers={"Cookie": cookie}) as r:
                j = json.loads(await r.text())
                check("values stored, gain rounded to a 3 dB step, out-of-range values ignored", j["tx_timeout"] == 10 and j["rx_gain"] == 6 and j["tx_atten"] == 20 and j["tx_guard"] == 2 and j["tx_current"] == 0.6 and j["prog_baud"] == 19200 and j["prog_pace"] == 12, j)
            check("gain change reaches the codec", last_event("gains") == "EVENT gains rx_gain=6 tx_atten=20", last_event("gains"))

            # ---- the certificate, and the script of the data modes
            folder = tempfile.mkdtemp()

            async def certificate(name):                # the authority as a phone fetches it, and the server's certificate and key as the board uses them
                n = len(log)
                proc.stdin.write(("cert %s/%s\n" % (folder, name)).encode())
                await proc.stdin.drain()
                for _ in range(100):
                    if "EVENT file cert" in log[n:]:
                        break
                    await asyncio.sleep(0.01)
                async with s.get(BASE + "/omniptt-ca.cer") as r:
                    return await r.read(), os.path.join(folder, name), r.status, r.headers.get("Content-Type")

            ca, chain, st, kind = await certificate("first")
            check("the authority's certificate can be fetched without sign-in, as a type that a phone offers to install", st == 200 and kind == "application/x-x509-ca-cert" and ca[:1] == b"\x30", (st, kind))
            good = handshake(ca, chain, "omniptt.local")
            check("with it installed, https://omniptt.local is trusted", isinstance(good, dict), good)
            check("so is the name without .local", isinstance(handshake(ca, chain, "omniptt"), dict), handshake(ca, chain, "omniptt"))
            check("any other name is not", "mismatch" in str(handshake(ca, chain, "example.com")), handshake(ca, chain, "example.com"))
            first, last = (ssl.cert_time_to_seconds(good[k]) for k in ("notBefore", "notAfter"))
            check("valid now, and for no longer than the 825 days Apple allows", first < time.time() < last and (last - first) / 86400 <= 825, (good["notBefore"], good["notAfter"]))
            check("the settings show its names and its last day", j["cert_names"] == "omniptt.local, omniptt" and j["cert_until"] == time.strftime("%Y-%m-%d", time.gmtime(last)), (j["cert_names"], j["cert_until"]))
            async with s.post(BASE + "/api/cert", data={"now": "1900000000"}) as r:
                check("a new certificate without sign-in is refused", r.status == 403)
            async with s.post(BASE + "/api/cert", data={"now": "1900000000"}, headers={"Cookie": cookie, "Origin": "http://evil.example"}) as r:
                check("and from another site", r.status == 403)
            again, chain2, _, _ = await certificate("second")
            check("the certificate stays the same until a new one is asked for", again == ca and open(chain).read() == open(chain2).read())
            async with s.get(BASE + "/modem.js") as r:
                check("the script of the data modes without sign-in is refused", r.status == 403)
            async with s.get(BASE + "/modem.js", headers={"Cookie": cookie}) as r:
                check("with sign-in it arrives complete", r.status == 200 and (await r.read()) == open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "main", "www", "modem.js"), "rb").read() and "javascript" in r.headers.get("Content-Type", ""))

            # ---- WebSocket access
            async with s.get(BASE + "/api/ticket") as r:
                check("no WebSocket ticket without sign-in", r.status == 403)
            async with s.get(BASE + "/api/ticket", headers={"Cookie": forged}) as r:
                check("no WebSocket ticket with a made-up cookie", r.status == 403)
            check("WebSocket that starts with a command instead of a ticket is dropped", await dropped(s, cookie, auth=False, first='{"type":"ptt","on":true}') and not last_event("ptt="))
            check("WebSocket with a made-up ticket is dropped", await dropped(s, cookie, ticket="0" * 32))
            check("WebSocket with a too short ticket is dropped", await dropped(s, cookie, ticket="abc"))
            quiet = await Client(s, cookie).open(auth=False)
            await asyncio.sleep(1.0)
            check("WebSocket that has not presented a ticket receives nothing", not quiet.status and quiet.audio == 0 and not quiet.closed)
            await quiet.close()
            a = await Client(s, cookie).open()
            await asyncio.sleep(1.2)
            check("receive audio streams at about 50 frames of 640 bytes per second", 45 <= a.audio <= 70 and a.bad_audio == 0, (a.audio, a.bad_audio))
            stt = a.status
            check("status message", stt.get("ptt") is False and stt.get("power") is False and stt.get("power_control") is True and stt.get("tx_timeout") == 10
                  and abs(stt.get("vin", 0) - 15.1) < 0.15 and stt.get("iradio") == 0 and stt.get("warn") is None and stt.get("error") is None and abs(stt.get("rx_level", 0) - 0.12) < 0.001
                  and stt.get("prog") == 0 and stt.get("tx_enabled") is True and stt.get("fw") == "0.7.0", stt)
            check("settings of firmware 0.6 are taken over, with 5.0 V for the radio", all(last_event("update%d" % k) == "EVENT update%d ssid=old net timeout=77 dual=1 volts=5.0" % k for k in (1, 2)), last_event("update"))

            # ---- transmitting
            await a.send(type="ptt", on=True)
            await a.wait(lambda: a.acks)
            check("no transmitting while the radio is switched off", a.acks == [False] and not last_event("ptt="), a.acks)
            await a.send(type="power", on=True)
            check("radio power on", await a.wait(lambda: a.status.get("power") is True) and last_event("power") == "EVENT power=1")
            a.acks.clear()
            await a.ws.send_str('{ "type" : "ptt", "on" : true }')          # white space must not matter
            await a.wait(lambda: a.acks)
            check("push-to-talk accepted", a.acks == [True] and await a.wait(lambda: a.status.get("ptt") is True) and last_event("ptt=") == "EVENT ptt=1")
            before = a.audio
            sent = await a.talk(1.0)
            check("no receive audio while transmitting", a.audio - before <= 3, a.audio - before)
            await a.send(type="ptt", on=False)
            check("release ends the transmission after the short tail", await a.wait(lambda: a.status.get("ptt") is False, 1.0))
            check("all transmit audio reached the codec", last_event("ptt=0") == "EVENT ptt=0 tx_samples=%d" % (sent * 640), (last_event("ptt=0"), sent))

            check("a ticket works only once", await dropped(s, cookie, ticket=a.ticket))
            async with s.get(BASE + "/api/ticket", headers={"Cookie": cookie}) as r:
                old_ticket, old_ticket_time = json.loads(await r.text())["ticket"], time.monotonic()
            b = await Client(s, cookie).open()
            await b.wait(lambda: b.status)
            a.acks.clear()
            await a.send(type="ptt", on=True)
            await a.wait(lambda: a.acks)
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            check("a second user cannot take over a transmission", a.acks == [True] and b.acks == [False], (a.acks, b.acks))
            task = asyncio.create_task(a.talk(0.8))
            for _ in range(10):
                await b.ws.send_bytes(bytes(1280))                              # audio from the wrong user
            await b.send(type="ptt", on=False)                                 # and a release from the wrong user
            sent = await task
            check("the transmission continues, the other user's release is ignored", b.status.get("ptt") is True and not a.stopped)
            a.ws._response.connection.transport.abort()                         # the browser vanishes without saying goodbye
            t0 = time.monotonic()
            ok = await b.wait(lambda: b.status.get("ptt") is False, 3.0)
            check("lost connection stops the transmitter (%.1f s)" % (time.monotonic() - t0), ok)
            check("audio from the other user was not transmitted", last_event("ptt=0") == "EVENT ptt=0 tx_samples=%d" % (sent * 640), (last_event("ptt=0"), sent))

            # ---- second PTT output, for a radio with two PTT buttons; it stays off unless the setting says the radio has them
            n_ev = lambda p: len([1 for _, e in events if e.startswith("EVENT " + p)])
            dual = lambda v: s.post(BASE + "/api/settings", data={"dual_ptt": v}, headers={"Cookie": cookie, "Origin": ORIGIN})
            check("status shows a radio with one PTT by default", b.status.get("dual") is False and b.status.get("ptt_which") == 0, b.status)
            b.acks.clear(); n0 = n_ev("ptt=")
            await b.send(type="ptt", on=True, which=2)
            await b.wait(lambda: b.acks)
            check("second PTT is refused while the setting is off", b.acks == [False] and n_ev("ptt=") == n0 and b.status.get("ptt") is False, b.acks)
            await b.send(type="ptt", on=False)
            async with dual("1") as r:
                await r.text()
            async with s.get(BASE + "/api/settings", headers={"Cookie": cookie}) as r:
                j = json.loads(await r.text())
            check("the setting for a radio with two PTT buttons is stored and shown in the status", j.get("dual_ptt") == 1 and await b.wait(lambda: b.status.get("dual") is True), (j, b.status))
            b.acks.clear()
            await b.send(type="ptt", on=True, which=2)
            await b.wait(lambda: b.acks)
            check("second PTT keys the second output and not the first", b.acks == [True] and await b.wait(lambda: b.status.get("ptt") is True and b.status.get("ptt_which") == 2)
                  and last_event("ptt=") == "EVENT ptt=2" and last_event("led tx") == "EVENT led tx=1", (b.acks, b.status, last_event("ptt=")))
            b.acks.clear(); n0 = n_ev("ptt=")
            await b.send(type="ptt", on=True, which=1)                          # the other button while this one is still held
            await b.wait(lambda: b.acks)
            sent = await b.talk(0.6)
            check("the other PTT is refused while one is held, and the transmission goes on", b.acks == [False] and n_ev("ptt=") == n0 and b.status.get("ptt_which") == 2 and not b.stopped, (b.acks, b.status))
            await b.send(type="ptt", on=False)
            check("release ends it; its audio reached the codec", await b.wait(lambda: b.status.get("ptt") is False and b.status.get("ptt_which") == 0, 1.0)
                  and last_event("ptt=0") == "EVENT ptt=0 tx_samples=%d" % (sent * 640), (last_event("ptt=0"), sent))
            b.acks.clear()
            await b.send(type="ptt", on=True, which=1)
            await b.wait(lambda: b.acks)
            await b.talk(0.3)
            await b.send(type="ptt", on=False)
            await b.send(type="ptt", on=True, which=2)                          # released, and the other button pressed within the tail
            await b.wait(lambda: len(b.acks) == 2)
            await b.wait(lambda: b.status.get("ptt_which") == 2)
            seq = [e.split()[1] for _, e in events if e.startswith("EVENT ptt=")][-3:]
            check("changing to the other PTT right after release: the first output is released before the second is keyed",
                  b.acks == [True, True] and seq == ["ptt=1", "ptt=0", "ptt=2"] and b.status.get("ptt_which") == 2, (b.acks, seq, b.status))
            await b.send(type="ptt", on=False)
            await b.wait(lambda: b.status.get("ptt") is False, 1.0)
            b.acks.clear(); n0 = n_ev("ptt=")
            await b.send(type="ptt", on=True, which=3)
            await b.wait(lambda: b.acks)
            check("a PTT number other than 1 or 2 is refused", b.acks == [False] and n_ev("ptt=") == n0, b.acks)
            await b.send(type="ptt", on=False)
            b.acks.clear(); b.stopped.clear()
            await b.send(type="ptt", on=True, which=2)
            await b.wait(lambda: b.acks)
            async with dual("0") as r:
                await r.text()
            check("switching the setting off ends a transmission on the second PTT", await b.wait(lambda: b.stopped) and "second PTT" in b.stopped[-1][1]
                  and await b.wait(lambda: b.status.get("ptt") is False and b.status.get("dual") is False) and last_event("ptt=").startswith("EVENT ptt=0"), (b.stopped, b.status))
            await b.send(type="ptt", on=False)
            b.acks.clear(); b.stopped.clear()
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            check("the usual PTT works as before, without a number in the message", b.acks == [True] and await b.wait(lambda: last_event("ptt=") == "EVENT ptt=1" and b.status.get("ptt_which") == 1), (b.acks, last_event("ptt=")))
            await b.send(type="ptt", on=False)
            await b.wait(lambda: b.status.get("ptt") is False, 1.0)
            b.acks.clear(); b.stopped.clear()

            # ---- safeguards
            b.acks.clear()
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            t0 = time.monotonic()
            await b.wait(lambda: b.stopped, 4.0)
            dt = time.monotonic() - t0
            check("transmitter drops after 2 s without audio (%.1f s)" % dt, b.stopped and b.stopped[-1][1] == "no audio received" and 1.7 < dt < 2.8 and last_event("ptt=").startswith("EVENT ptt=0"), b.stopped)
            b.stopped.clear(); b.acks.clear()
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            t0 = time.monotonic()
            await b.talk(13.0)
            dt = time.monotonic() - t0
            check("time limit ends a long transmission (%.1f s, limit 10 s)" % dt, b.stopped and b.stopped[-1][1] == "time limit reached" and 9.7 < dt < 10.8 and b.acks == [True], (b.stopped, b.acks))
            await b.wait(lambda: b.status.get("ptt") is False)
            b.stopped.clear(); b.acks.clear()
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            await b.send(type="power", on=False)
            await b.wait(lambda: b.stopped)
            check("switching the radio off ends the transmission", b.stopped and b.stopped[-1][1] == "radio switched off" and await b.wait(lambda: b.status.get("power") is False and b.status.get("ptt") is False), b.stopped)

            # ---- supply voltage and radio current; the measurements come from the simulated radio
            async def sim(key, val):
                proc.stdin.write(("%s %s\n" % (key, val)).encode())
                await proc.stdin.drain()
                await b.wait(lambda: last_event("sim " + key) == "EVENT sim %s=%.2f" % (key, val))
            async def power_on():
                await b.send(type="power", on=True)
                return await b.wait(lambda: b.status.get("power") is True and b.status.get("error") is None)
            err = lambda: b.status.get("error") or ""
            async def setting(**kw):
                async with s.post(BASE + "/api/settings", data=kw, headers={"Cookie": cookie, "Origin": ORIGIN}) as r:
                    return await r.text()
            async def stored(key):
                async with s.get(BASE + "/api/settings", headers={"Cookie": cookie}) as r:
                    return json.loads(await r.text())[key]
            async def off():
                await b.send(type="power", on=False)
                await b.wait(lambda: b.status.get("power") is False and not b.status.get("starting"))
            def since(n, prefix):
                return [e for _, e in events[n:] if e.startswith("EVENT " + prefix)]
            def closed(n):                              # real voltages at the moment the eFuse closed
                e = since(n, "closed")
                return tuple(float(x) for x in re.findall(r"=([\d.]+)", e[-1])) if e else None
            async def switch_on(timeout=12.0):          # until it is on, or until the reason for a refusal is shown
                n, t = len(events), time.monotonic()
                await b.send(type="power", on=True)
                await b.wait(lambda: b.status.get("starting") or b.status.get("power"), 2.0)
                await b.wait(lambda: not b.status.get("starting") and (b.status.get("power") or err()), timeout)
                return n, time.monotonic() - t

            # ---- board revision 6: the voltage for the radio is a setting
            await off()
            check("the board can set the voltage; 5.0 V as delivered", b.status.get("adjustable") is True and b.status.get("vset") == 5.0 and await stored("radio_volts") == 5.0, b.status)
            n, dt = await switch_on()
            check("5.0 V: on after %.1f s, the charger's 15 V is enough, nothing is asked for" % dt, b.status.get("power") and closed(n) and abs(closed(n)[1] - 5.0) < 0.12 and not since(n, "asked") and dt < 1.5, (closed(n), dt, err()))
            check("status: USB-C voltage, voltage set, voltage at the radio", abs(b.status["vin"] - 15.1) < 0.15 and b.status["vset"] == 5.0 and await b.wait(lambda: abs(b.status["vradio"] - 5.0) < 0.11), b.status)
            answer = await setting(radio_volts="8.3")
            check("changing the voltage while the radio is on switches it off", "switched off" in answer and await b.wait(lambda: b.status.get("power") is False) and last_event("power") == "EVENT power=0", answer)
            n, dt = await switch_on()
            check("8.3 V: on after %.1f s with 8.3 V at the radio" % dt, b.status.get("power") and closed(n) and abs(closed(n)[1] - 8.3) < 0.12 and dt < 1.5 and await b.wait(lambda: b.status["vset"] == 8.3 and abs(b.status["vradio"] - 8.3) < 0.11), (closed(n), b.status))
            await off()
            check("radio off: the converter stands still", since(n, "duty")[-1] == "EVENT duty=1024", since(n, "duty"))
            for bad in ("4.9", "12.6", "20", "-5", "0", "", "abc", "9x", "1e9", "nan", "9.0.0"):
                await setting(radio_volts=bad)
            check("voltages outside 5.0 to 12.5 V and nonsense are refused", await stored("radio_volts") == 8.3, await stored("radio_volts"))
            await setting(radio_volts="12.5"); await setting(radio_volts="8.34")
            check("12.5 V is accepted, steps are 0.1 V", await stored("radio_volts") == 8.3)
            await setting(radio_volts="9.1"); await setting(radio_volts="8,3")
            check("a decimal comma is understood", await stored("radio_volts") == 8.3, await stored("radio_volts"))
            for n_chg, name, volts, usb in ((3, "45 W charger without 12 V", "12.5", 15), (2, "30 W charger", "8.3", 15), (5, "18 W charger with 12 V", "8.3", 12), (6, "charger with 28 V but without 12 and 15 V", "8.3", 20),
                                            (1, "20 W charger", "5.0", 9), (1, "20 W charger", "7.2", 9)):
                await sim("charger", n_chg); await setting(radio_volts=volts)
                n, dt = await switch_on()
                c = closed(n)
                check("%s, %s V: takes %d V from the charger (%.1f s)" % (name, volts, usb, dt), c and abs(c[0] - usb) < 0.1 and abs(c[1] - float(volts)) < 0.12 and not b.status.get("warn"), (c, since(n, "asked"), err(), b.status.get("warn")))
                await off()
            check("28 V was never asked for", not [e for _, e in events if e.startswith("EVENT asked") and "val=5" in e])
            await sim("charger", 1); await setting(radio_volts="8.3")
            n, dt = await switch_on()
            check("a charger with 9 V at most: 8.3 V with a warning", closed(n) and abs(closed(n)[1] - 8.3) < 0.12 and await b.wait(lambda: "only 9 V" in (b.status.get("warn") or "")), (closed(n), b.status.get("warn"), err()))
            await off(); await setting(radio_volts="12.0")
            n, dt = await switch_on()
            check("... and 12.0 V is refused, with what the charger has to offer", not b.status.get("power") and "15 V or more" in err() and not since(n, "power=1"), err())
            await sim("charger", 0); await setting(radio_volts="5.0")
            n, dt = await switch_on()
            check("a computer's port: refused, says that 9 V is needed (%.1f s)" % dt, not b.status.get("power") and "5.1 V" in err() and "9 V or more" in err() and not since(n, "power=1") and dt < 5, (err(), dt))
            await sim("charger", 5); await setting(radio_volts="8.3"); await sim("pd", 1)
            n, dt = await switch_on()
            check("a USB-C controller that ignores the first request is asked again (%.1f s)" % dt, closed(n) and abs(closed(n)[0] - 12) < 0.1 and abs(closed(n)[1] - 8.3) < 0.12, (closed(n), since(n, "asked"), err()))
            await off(); await sim("pd", 2); await sim("charger", 5)
            n, dt = await switch_on()
            check("a garbled list of voltages: found by trying (%.1f s)" % dt, closed(n) and abs(closed(n)[0] - 12) < 0.1 and abs(closed(n)[1] - 8.3) < 0.12, (closed(n), since(n, "asked"), err()))
            await off(); await sim("pd", 3); await sim("charger", 4)
            n, dt = await switch_on()
            check("a controller that does not answer: the 15 V it asks for by itself are used", closed(n) and abs(closed(n)[0] - 15) < 0.1 and abs(closed(n)[1] - 8.3) < 0.12 and not since(n, "asked"), (closed(n), err()))
            await off(); await sim("pd", 0); await sim("charger", 4)
            for off_by in (0.3, -0.3):
                await sim("conv", off_by)
                n, dt = await switch_on()
                check("a converter that is %+.1f V off is corrected before the radio gets it" % off_by, closed(n) and abs(closed(n)[1] - 8.3) < 0.12, (closed(n), err()))
                await off()
            for off_by in (1.0, -1.0):
                await sim("conv", off_by)
                n, dt = await switch_on()
                check("a converter that is %+.1f V off: the radio is not switched on" % off_by, not since(n, "power=1") and "instead of 8.3 V" in err(), (closed(n), err()))
            await sim("conv", 0); await sim("adc", 0.9)
            n, dt = await switch_on()
            check("a measurement that is 10 % off: not switched on either", not since(n, "power=1") and "instead of" in err(), err())
            await sim("adc", 1)
            n, dt = await switch_on()
            t0 = time.monotonic()
            await sim("conv", 1.0)
            ok = await b.wait(lambda: b.status.get("power") is False, 3.0)
            dt = time.monotonic() - t0
            check("the voltage rises by 1 V while the radio is on: off (%.2f s)" % dt, ok and "too high" in err() and dt < 0.5, (dt, err()))
            await sim("conv", 0); await setting(radio_volts="12.0")
            await switch_on(); await off(); await setting(radio_volts="5.0")
            n, dt = await switch_on()
            check("from 12 V down to 5 V: waits until the capacitors are down (%.1f s)" % dt, closed(n) and abs(closed(n)[1] - 5.0) < 0.12, (closed(n), err()))
            await off(); await setting(radio_volts="8.3")
            await switch_on()
            await sim("sag", 1)
            ok = await b.wait(lambda: b.status.get("power") is False, 3.0)
            check("the charger drops to 5 V: radio off", ok and "too low" in err(), err())
            await sim("charger", 4)
            await b.send(type="power", on=True)
            await b.wait(lambda: b.status.get("starting"), 2.0)
            n = len(events)
            await b.send(type="power", on=False)
            await asyncio.sleep(1.0)
            check("switched off again while it was being switched on: stays off", not since(n, "power=1") and b.status.get("power") is False and not b.status.get("starting") and not err(), (since(n, "power"), err()))
            await switch_on()
            await sim("idle", 2.9)
            await asyncio.sleep(0.8)
            ok = b.status.get("power") is True
            await sim("idle", 3.2)
            check("2.9 A are allowed on this board, 3.2 A are not", ok and await b.wait(lambda: b.status.get("power") is False, 2.0) and "too much current" in err(), (ok, err()))
            await sim("idle", 0.07)
            n = len(events)
            await sim("boot", 1)
            ok = await b.wait(lambda: b.status.get("power") is True, 6.0)
            check("switch-on at start-up", ok and abs(closed(n)[1] - 8.3) < 0.12, (closed(n), err()))
            await off()
            n = len(events)
            await sim("boot", 1)                        # the mark of the attempt before is still there: as after a restart in the middle of it
            await asyncio.sleep(1.5)
            check("start-up after an attempt that broke off: stays off and says so", not since(n, "power=1") and "by hand" in err(), err())
            await sim("boot", 1)
            ok = await b.wait(lambda: b.status.get("power") is True, 6.0)
            await asyncio.sleep(15.5)
            await off()
            n = len(events)
            await sim("boot", 1)
            check("15 s after a start that went well the next one works as usual", ok and await b.wait(lambda: b.status.get("power") is True, 6.0), err())
            await setting(power_control="0")
            check("power control switched off in the settings: supply off", await b.wait(lambda: b.status.get("power") is False) and last_event("power") == "EVENT power=0")
            await setting(power_control="1")

            # ---- board revision 5: the charger's 12 V, only checked
            await sim("rev", 5)
            await sim("v", 5.1)
            check("board revision 5: no voltage to set", await b.wait(lambda: b.status.get("adjustable") is False and b.status.get("vset") == 12.0) and await stored("adjustable") == 0, b.status)
            check("supply too low for the radio is shown while it is off", await b.wait(lambda: "5.1 V" in err()), err())
            await b.send(type="power", on=True)
            check("radio is not switched on at 5 V (USB-C charger without a 12 V output)",
                  await b.wait(lambda: b.refused) and "5.1 V" in b.refused[-1] and b.status.get("power") is False and last_event("power") == "EVENT power=0", b.refused)
            await sim("v", 16.6)
            b.refused.clear()
            await b.send(type="power", on=True)
            check("radio is not switched on above 16 V", await b.wait(lambda: b.refused) and "too high" in b.refused[-1] and last_event("power") == "EVENT power=0", b.refused)
            await sim("v", 12.1)
            check("radio power on at 12 V, message gone", await power_on() and last_event("power") == "EVENT power=1", b.status)
            check("radio current while listening", await b.wait(lambda: abs(b.status.get("iradio", 0) - 0.07) < 0.011), b.status.get("iradio"))
            b.acks.clear(); b.stopped.clear()
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            await b.talk(1.5)
            check("radio current while transmitting, no warning", abs(b.status.get("iradio", 0) - 1.5) < 0.05 and b.status.get("warn") is None, (b.status.get("iradio"), b.status.get("warn")))
            await b.send(type="ptt", on=False)
            await b.wait(lambda: b.status.get("ptt") is False)
            await asyncio.sleep(3.0)
            check("a normal transmission does not trip the stuck-transmitter protection", b.status.get("power") is True and not err(), b.status)
            await sim("tx", 0.07)                       # the radio does not key up, for instance because it is switched off at its own knob
            b.acks.clear()
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            await b.talk(1.5)
            check("warning when the radio draws no transmit current", "does not seem to transmit" in (b.status.get("warn") or ""), b.status.get("warn"))
            await b.send(type="ptt", on=False)
            check("warning gone after the transmission", await b.wait(lambda: b.status.get("ptt") is False and b.status.get("warn") is None))
            await sim("tx", 1.5)
            t0 = time.monotonic()
            await sim("stuck", 1)                       # the radio transmits although nobody holds the button
            ok = await b.wait(lambda: b.status.get("power") is False, 6.0)
            dt = time.monotonic() - t0
            check("stuck transmitter: radio switched off (%.1f s, set to 2 s)" % dt, ok and 1.9 <= dt < 3.7 and "without the button" in err() and last_event("power") == "EVENT power=0", (dt, err()))
            await sim("stuck", 0)
            check("switching the radio on again clears the fault", await power_on(), b.status)
            t0 = time.monotonic()
            await sim("idle", 3.0)
            ok = await b.wait(lambda: b.status.get("power") is False, 3.0)
            dt = time.monotonic() - t0
            check("over-current: radio switched off (%.1f s)" % dt, ok and dt < 1.2 and "too much current" in err(), (dt, err()))
            await sim("idle", 0.07)
            await power_on()
            b.acks.clear(); b.stopped.clear()
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            await b.talk(0.6)
            await sim("v", 8.0)                         # the supply collapses under the transmit current
            await b.talk(1.5)
            check("supply collapse while transmitting: transmitter and radio off",
                  bool(b.stopped) and "too low" in b.stopped[-1][1] and await b.wait(lambda: b.status.get("power") is False and b.status.get("ptt") is False)
                  and last_event("ptt=").startswith("EVENT ptt=0") and last_event("power") == "EVENT power=0", (b.stopped, b.status))
            await sim("v", 12.1)
            async with s.post(BASE + "/api/settings", data={"tx_guard": "0"}, headers={"Cookie": cookie, "Origin": ORIGIN}) as r:
                await r.text()
            await power_on()
            await sim("stuck", 1)
            await asyncio.sleep(3.5)
            check("with the protection set to 0 the radio stays on", b.status.get("power") is True and not err(), b.status)
            await sim("stuck", 0)
            await b.send(type="power", on=False)
            await b.wait(lambda: b.status.get("power") is False)
            await sim("v", 5.1)                         # start-up with "switch the radio on at start-up": a USB-C charger starts at 5 V
            await sim("boot", 1)                        # (the mark of the start before this one has not been 15 s long: the first one is refused)
            await asyncio.sleep(0.1)
            await sim("boot", 1)
            await asyncio.sleep(1.0)
            waited = b.status.get("power") is False
            t0 = time.monotonic()
            await sim("v", 12.1)
            ok = await b.wait(lambda: b.status.get("power") is True)
            dt = time.monotonic() - t0
            check("switch-on at start-up waits until the supply is at 12 V (on %.1f s after that)" % dt, waited and ok and dt < 1.0 and not err(), (waited, dt, err()))
            await b.send(type="power", on=False)
            await b.wait(lambda: b.status.get("power") is False)
            await sim("v", 5.1)
            await sim("boot", 1)
            await asyncio.sleep(0.1)
            t0 = time.monotonic()
            await sim("boot", 1)
            ok = await b.wait(lambda: "not switched on" in err(), 8.0)
            dt = time.monotonic() - t0
            check("switch-on at start-up gives up when no 12 V arrives (%.1f s)" % dt, ok and 4.8 < dt < 6.0 and b.status.get("power") is False and last_event("power") == "EVENT power=0", (dt, err()))
            await sim("v", 12.1)
            b.stopped.clear(); b.acks.clear()

            # ---- eFuse fault and the lights
            led_events = lambda name: len([1 for _, e in events if e.startswith("EVENT led " + name)])
            n0 = led_events("radio")
            await asyncio.sleep(0.7)
            check("RAD light blinks while the start-up fault is shown; RX light on (the radio receives)", led_events("radio") - n0 >= 5 and last_event("led rx") == "EVENT led rx=1", (led_events("radio") - n0, last_event("led rx")))
            await power_on()
            check("RAD light on with the radio supply", await b.wait(lambda: last_event("led radio") == "EVENT led radio=1"), last_event("led radio"))
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            check("TX light on and RX light off while transmitting", await b.wait(lambda: last_event("led tx") == "EVENT led tx=1" and last_event("led rx") == "EVENT led rx=0"), (last_event("led tx"), last_event("led rx")))
            await b.send(type="ptt", on=False)
            check("TX light off and RX light on again afterwards", await b.wait(lambda: last_event("led tx") == "EVENT led tx=0" and last_event("led rx") == "EVENT led rx=1"))
            await asyncio.sleep(0.5)
            t0 = time.monotonic()
            await sim("flt", 1)                         # the eFuse has switched off by itself: short circuit or long overload
            ok = await b.wait(lambda: b.status.get("power") is False, 2.0)
            dt = time.monotonic() - t0
            check("eFuse reports a fault: radio switched off (%.1f s)" % dt, ok and dt < 1.0 and "overload or short circuit" in err() and last_event("power") == "EVENT power=0", (dt, err()))
            n0 = led_events("radio")
            await asyncio.sleep(1.2)
            check("RAD light blinks while the fault is shown", led_events("radio") - n0 >= 8, led_events("radio") - n0)
            await sim("flt", 0)
            ok = await power_on()
            await asyncio.sleep(0.3)
            n0 = led_events("radio")
            await asyncio.sleep(0.6)
            check("switching on again clears the fault, RAD light steady", ok and led_events("radio") == n0 and last_event("led radio") == "EVENT led radio=1", (ok, led_events("radio") - n0))

            await asyncio.sleep(0.5)
            await sim("v", 10.0)                        # the supply sags (not yet low enough to switch off) and the eFuse blocks reverse current
            await sim("flt", 1)
            ok = await b.wait(lambda: b.status.get("power") is False, 2.0)
            check("eFuse fault together with a low supply is reported as a supply problem", ok and "supply voltage dropped" in err(), err())
            await sim("flt", 0)
            await sim("v", 12.1)
            ok = await power_on()
            check("radio can be switched on again once the supply is back", ok and b.status.get("error") is None, b.status.get("error"))

            # ---- programming mode: the radio's serial port as a TCP port (the simulated radio answers every byte, inverted)
            hdr = {"Cookie": cookie, "Origin": ORIGIN}
            async def prog(on=None, **extra):
                if on is None:
                    async with s.get(BASE + "/api/prog", headers=hdr) as r:
                        return json.loads(await r.text())
                async with s.post(BASE + "/api/prog", data=dict(on="1" if on else "0", **extra), headers=hdr) as r:
                    return json.loads(await r.text())
            async def tcp_closed(local=None):
                """'refused' when nothing listens on the port; True when the device accepts the connection and closes it without sending anything"""
                try:
                    rd, wr = await asyncio.open_connection("127.0.0.1", 8023, local_addr=(local, 0) if local else None)
                except OSError:
                    return "refused"
                try:
                    wr.write(b"\x50\xbb\xff")
                    await wr.drain()
                    data = await asyncio.wait_for(rd.read(16), 2.0)
                except ConnectionError:
                    data = b""
                except asyncio.TimeoutError:
                    data = None
                wr.close()
                return data == b""
            async def released():
                await b.send(type="ptt", on=False)
                await b.wait(lambda: (last_event("ptt=") or "").startswith("EVENT ptt=0"))
                await b.wait(lambda: b.status.get("ptt") is False)
            async with s.get(BASE + "/api/prog") as r:
                check("programming state without sign-in is refused", r.status == 403)
            async with s.post(BASE + "/api/prog", data={"on": "1"}) as r:
                check("opening the serial port without sign-in is refused", r.status == 403 and not last_event("serial"))
            async with s.post(BASE + "/api/prog", data={"on": "1"}, headers={"Cookie": cookie, "Origin": "http://evil.example"}) as r:
                check("opening the serial port from another site is refused", r.status == 403 and not last_event("serial"))
            check("the TCP port is closed while programming mode is off", await tcp_closed() == "refused")
            b.acks.clear()
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            j = await prog(True)
            check("programming mode does not start while the transmitter is on", j["active"] is False and "transmitter" in (j["error"] or "") and not last_event("serial"), j)
            await released()
            j = await prog(True)
            check("programming mode opens for 15 minutes by default, for the computer that asked", j["active"] is True and j["port"] == 8023 and 895 <= j["seconds"] <= 900 and j["client"] == "127.0.0.1"
                  and j["baud"] == 19200 and j["error"] is None and last_event("serial") == "EVENT serial begin baud=19200", (j, last_event("serial")))
            j = await prog(True, seconds="12")
            check("asking again from the same computer sets a new time", j["active"] is True and 10 <= j["seconds"] <= 12 and len([1 for _, e in events if e.startswith("EVENT serial begin")]) == 1, j)
            t_prog = time.monotonic()
            check("status shows programming mode and that transmitting is blocked", await b.wait(lambda: b.status.get("prog", 0) > 0 and b.status.get("tx_enabled") is False), b.status)
            b.acks.clear()
            n_ptt = len([1 for _, e in events if e.startswith("EVENT ptt=1")])
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            check("no transmitting in programming mode", b.acks == [False] and len([1 for _, e in events if e.startswith("EVENT ptt=1")]) == n_ptt, b.acks)
            check("a connection from another address is closed without an answer", await tcp_closed("127.0.0.2") is True)
            rd, wr = await asyncio.open_connection("127.0.0.1", 8023)
            payload = bytes(range(256)) * 3 + b"\x50\xbb\xff\x01\x25\x98\x4d"
            wr.write(payload)
            await wr.drain()
            try:
                got = await asyncio.wait_for(rd.readexactly(len(payload)), 4.0)
            except (asyncio.TimeoutError, asyncio.IncompleteReadError) as e:
                got = repr(e).encode()
            check("data reaches the radio and its answer comes back, complete and in order (%d bytes)" % len(payload), got == bytes((~x) & 255 for x in payload), got[:40])
            t0 = time.monotonic()
            wr.write(b"\x06")
            await wr.drain()
            one = await asyncio.wait_for(rd.readexactly(1), 2.0)
            dt = time.monotonic() - t0
            check("a single byte makes the round trip quickly (%.0f ms)" % (dt * 1000), one == b"\xf9" and dt < 0.2, (one, dt))
            j = await prog()
            check("the page can see that a program is connected", j["connected"] is True and j["active"] is True, j)
            check("a second connection is closed, the first one keeps working", await tcp_closed() is True)
            wr.write(b"\xa5")
            await wr.drain()
            check("the first connection still works", await asyncio.wait_for(rd.readexactly(1), 2.0) == b"\x5a")
            n0 = led_events("rx")
            await asyncio.sleep(1.0)
            check("RX and TX lights alternate in programming mode", led_events("rx") - n0 >= 3 and led_events("tx") >= 3, led_events("rx") - n0)
            ok = await b.wait(lambda: b.status.get("prog") == 0 and b.status.get("tx_enabled") is True, 16.0)
            dt = time.monotonic() - t_prog
            check("programming mode ends by itself after the time asked for (%.1f s, set to 12 s)" % dt, ok and 11.0 < dt < 13.5 and last_event("serial") == "EVENT serial end", (dt, last_event("serial")))
            try:
                tail = await asyncio.wait_for(rd.read(8), 2.0)
            except (asyncio.TimeoutError, ConnectionError):
                tail = None
            wr.close()
            check("the program's connection is closed with it, and the port is shut", tail == b"" and await tcp_closed() == "refused", tail)
            b.acks.clear()
            await b.send(type="ptt", on=True)
            await b.wait(lambda: b.acks)
            check("transmitting works again afterwards", b.acks == [True] and await b.wait(lambda: last_event("ptt=") == "EVENT ptt=1"), b.acks)
            await released()
            # ---- a programming session the way CHIRP runs it with a UV-5R.  The simulated radio takes the seven "magic" bytes
            #      only when they come at least 5 ms apart; over a network they tend to arrive in one piece.
            MAGIC, IDENT = bytes([0x50, 0xBB, 0xFF, 0x01, 0x25, 0x98, 0x4D]), bytes([0xAA, 0x36, 0x74, 0x04, 0x00, 0x05, 0x20, 0xDD])
            async def rx(n, t=2.0):
                try:
                    return await asyncio.wait_for(rd.readexactly(n), t)
                except (asyncio.TimeoutError, asyncio.IncompleteReadError):
                    return None
            async def block(addr, n=0x40):
                wr.write(b"S" + addr.to_bytes(2, "big") + bytes([n]))
                hdr, data = await rx(4), await rx(n)
                wr.write(b"\x06")
                return data if hdr == b"X" + addr.to_bytes(2, "big") + bytes([n]) and await rx(1) == b"\x06" else None
            async def pace(ms):
                async with s.post(BASE + "/api/settings", data={"prog_pace": str(ms)}, headers=hdr) as r:
                    return r.status == 200
            await sim("uv5r", 1)
            j = await prog(True, seconds="120")
            rd, wr = await asyncio.open_connection("127.0.0.1", 8023)
            t0 = time.monotonic()
            wr.write(MAGIC)                                 # in one piece
            await wr.drain()
            ack = await rx(1)
            dt = time.monotonic() - t0
            check("magic bytes that arrive in one piece are passed on with pauses, and the radio answers (%.0f ms)" % (dt * 1000),
                  j["active"] and ack == b"\x06" and 0.07 < dt < 0.5 and last_event("uv5r") == "EVENT uv5r magic accepted", (ack, dt, last_event("uv5r")))
            wr.write(b"\x02")
            ident = await rx(8)
            wr.write(b"\x06")
            ack = await rx(1)
            check("the radio names its version", ident == IDENT and ack == b"\x06", (ident, ack))
            t0, image = time.monotonic(), b""
            for addr in range(0, 0x1800, 0x40):
                data = await block(addr)
                if data is None:
                    break
                image += data
            dt = time.monotonic() - t0
            check("download: 6144 bytes in 96 blocks, without pauses from here on (%.1f s)" % dt, image == bytes((i * 7 + 3) & 255 for i in range(0x1800)) and dt < 5.0, (len(image), dt))
            new, ok = bytes((i * 13 + 5) & 255 for i in range(0x100)), True
            t0 = time.monotonic()
            for addr in range(0, 0x100, 0x10):
                wr.write(b"X" + addr.to_bytes(2, "big") + b"\x10" + new[addr:addr + 0x10])
                ok = ok and await rx(1) == b"\x06"
            back = b"".join([await block(a) or b"" for a in range(0, 0x100, 0x40)])
            dt = time.monotonic() - t0
            check("upload: 16 blocks written and read back (%.1f s)" % dt, ok and back == new and dt < 3.0, (ok, len(back), dt))
            ok = await pace(0)
            await asyncio.sleep(3.3)                        # the simulated radio leaves programming mode after 3 s of silence
            wr.write(MAGIC)
            await wr.drain()
            ack = await rx(1, 0.5)
            check("with the pause set to 0 bytes go out as they arrive: this radio then ignores the magic", ok and ack is None and "magic ignored" in (last_event("uv5r") or ""), (ack, last_event("uv5r")))
            for attempt in range(3):                        # a program that leaves the gaps itself, as CHIRP does (20 ms here)
                await asyncio.sleep(0.8)
                for byte in MAGIC:
                    wr.write(bytes([byte]))
                    await wr.drain()
                    await asyncio.sleep(0.02)
                ack = await rx(1, 0.5)
                if ack:
                    break
            check("gaps the program leaves itself reach the radio (attempt %d)" % (attempt + 1), ack == b"\x06" and last_event("uv5r") == "EVENT uv5r magic accepted", (ack, last_event("uv5r")))
            wr.close()
            await pace(12)
            await sim("uv5r", 0)
            check("when the program disconnects the page sees it; the port stays open for the next one", await b.wait(lambda: b.status.get("prog", 0) > 0) and (await prog())["connected"] is False)

            j = await prog(True)
            rd, wr = await asyncio.open_connection("127.0.0.1", 8023)
            j2 = await prog(False)
            try:
                tail = await asyncio.wait_for(rd.read(8), 2.0)
            except (asyncio.TimeoutError, ConnectionError):
                tail = None
            wr.close()
            check("closing it from the page ends programming mode at once", j["active"] is True and j2["active"] is False and tail == b"" and last_event("serial") == "EVENT serial end"
                  and await b.wait(lambda: b.status.get("prog") == 0), (j, j2, tail))
            await b.send(type="power", on=False)
            await b.wait(lambda: b.status.get("power") is False)
            b.stopped.clear(); b.acks.clear()

            await asyncio.sleep(max(0, 15.5 - (time.monotonic() - old_ticket_time)))
            check("a ticket expires after 15 s", await dropped(s, cookie, ticket=old_ticket))

            # ---- robustness
            await b.ws.send_str("this is not json")
            await b.ws.send_str('{"type":"something else"}')
            await b.ws.send_bytes(bytes(3))
            await asyncio.sleep(0.3)
            check("unknown messages are ignored", not b.closed and last_event("ptt=").startswith("EVENT ptt=0"))
            others = [await Client(s, cookie).open() for _ in range(3)]
            await asyncio.sleep(0.3)
            before = [c.audio for c in others + [b]]
            await asyncio.sleep(1.0)
            rates = [c.audio - n for c, n in zip(others + [b], before)]
            check("four users at once, each with the full audio stream", all(c.status for c in others + [b]) and all(42 <= r <= 58 for r in rates), rates)
            check("a fifth user is dropped", await dropped(s, cookie))
            for c in others:
                await c.close()
            big = await Client(s, cookie).open()
            await big.ws.send_bytes(bytes(20000))
            check("oversized message closes that connection only", await big.wait(lambda: big.closed, 3.0) and not b.closed)
            await big.close()

            # ---- password change and sign-in lock
            async with s.post(BASE + "/api/settings", data={"password": "short"}, headers={"Cookie": cookie, "Origin": ORIGIN}) as r:
                check("a too short new password is not accepted", "not changed" in await r.text())
            async with s.post(BASE + "/api/settings", data={"password": "a new long password"}, headers={"Cookie": cookie, "Origin": ORIGIN}) as r:
                check("password change", "sign in again" in await r.text())
            async with s.get(BASE + "/", headers={"Cookie": cookie}, allow_redirects=False) as r:
                check("old session ends with the password change", r.status == 303)
            async with s.get(BASE + "/api/ticket", headers={"Cookie": cookie}) as r:
                check("no WebSocket ticket with the old session", r.status == 403)
            st, loc, ck = await login(s, PASSWORD)
            check("old password no longer works", "omniptt_session" not in ck)
            st, loc, ck = await login(s, "a new long password")
            check("new password works", st == 303 and loc == "/" and "omniptt_session=" in ck)
            cookie = ck.split(";")[0]
            for _ in range(5):
                await login(s, "guess")
            st, loc, ck = await login(s, "a new long password")
            check("sign-in is blocked after five wrong passwords", loc == "/login?failed" and "omniptt_session" not in ck)
            await b.close()

            # ---- a new certificate: made at the restart that follows 1.5 s later; until then its making can be watched
            later = int(time.time()) + 700 * 86400                                  # the date comes from the browser: this one is almost two years on
            restarts = True
            async with s.post(BASE + "/api/cert", data={"now": str(later)}, headers={"Cookie": cookie, "Origin": ORIGIN}) as r:
                check("a new certificate can be asked for", r.status == 200 and "Restarting" in await r.text(), r.status)
            ca2, chain2, _, _ = await certificate("third")
            text = handshake(ca2, chain2, "omniptt.local")                           # refused by a client whose clock is right: not valid yet
            check("it follows the date the browser gave", ca2 != ca and "not yet valid" in str(text), text)
            check("the old authority does not vouch for it", "mismatch" not in str(handshake(ca, chain2, "omniptt.local")) and not isinstance(handshake(ca, chain2, "omniptt.local"), dict), handshake(ca, chain2, "omniptt.local"))
            for _ in range(60):
                if proc.returncode is not None:
                    break
                await asyncio.sleep(0.05)
            check("and the device restarts", proc.returncode is not None or any("restart" in l.lower() for l in log[-5:]), log[-5:])
    finally:
        if proc.returncode is not None and not restarts:                 # the program under test must still be running here
            print("the host build stopped by itself (exit code %s); its last output:" % proc.returncode)
            print("\n".join("    " + l for l in log[-25:]))
            results.append(("host build kept running", False))
        elif proc.returncode is None:
            proc.terminate()
        await proc.wait()
    failed = [n for n, ok in results if not ok]
    print("\n%d checks, %d failed" % (len(results), len(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "build/omniptt_host_test.elf")))
