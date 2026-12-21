#!/usr/bin/env python3
"""Test of the data modes in modem.js (APRS and SSTV) against other programs (see README.md in this folder).

    python3 test_modem.py

No firmware and no browser needed.  APRS packets go to and from Direwolf (gen_packets, atest); SSTV pictures are compared with
the encoder PySSTV, which was written by other people from the same specifications.  Needs: Node.js, Direwolf, and
pip install pysstv pillow numpy.  Takes about a minute.  Copyright (c) 2026 Brionix, MIT License."""
import json, os, re, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image, ImageDraw
from pysstv import color

HERE = os.path.dirname(os.path.abspath(__file__))
MODEM = os.path.abspath(os.path.join(HERE, "..", "main", "www", "modem.js"))
RATE = 16000
results = []
rng = np.random.default_rng(1)


def check(name, ok, detail=""):
    results.append((name, bool(ok)))
    print(("PASS  " if ok else "FAIL  ") + name + (("   [" + str(detail) + "]") if detail and not ok else ""), flush=True)


def node(code, *args):
    read = "const M = require(%s), fs = require('fs'), pcm = f => { const b = fs.readFileSync(f); return new Int16Array(b.buffer.slice(b.byteOffset, b.byteOffset + (b.length & ~1))); }; " % json.dumps(MODEM)
    r = subprocess.run(["node", "-e", read + code, *map(str, args)], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr)
    return r.stdout


def save(path, x):
    np.clip(np.round(x), -32767, 32767).astype("<i2").tofile(path)
    return path


# ---------------------------------------------------------------- APRS
def ours(path):                                    # the packets our receiver finds, fed the way the page does: 20 ms at a time
    return json.loads(node("""const x = pcm(process.argv[1]), out = [], r = new M.AfskReceiver(f => { const d = M.ax25.decode(f); out.push(d.src + '>' + d.dest + ':' + d.text); });
        for (let i = 0; i < x.length; i += 320) r.push(x.subarray(i, i + 320)); r.push(new Int16Array(1600)); console.log(JSON.stringify(out));""", path))


def wav(path, x):
    n = len(x) * 2
    h = b"RIFF" + (36 + n).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little") + b"\1\0\1\0" + RATE.to_bytes(4, "little") + (RATE * 2).to_bytes(4, "little") + b"\2\0\x10\0data" + n.to_bytes(4, "little")
    open(path, "wb").write(h + np.clip(np.round(x), -32767, 32767).astype("<i2").tobytes())
    return path


def direwolf(path):                                # how many packets Direwolf finds, and what it prints
    t = subprocess.run(["atest", path], capture_output=True).stdout.decode("latin1")
    m = re.search(r"(\d+) packets decoded", t) or re.search(r"(\d+) from ", t)
    return int(m.group(1)), re.sub(r"\x1b\[[0-9;]*m", "", t)


def aprs(tmp):
    text = ["PA3XYZ-9>APZOPT,WIDE1-1:=5205.00N/00554.00E>on the road", "PD0ABC>APZOPT::PA1TST-7 :Hello from the test{42", "PI1TST-15>APRS:>status, with every letter: The quick brown fox jumps over the lazy dog 0123456789",
            "PD0ABC>UQ2V05,WIDE1-1,WIDE2-2:`x'Sl!<>/\"46}Mic-E", "PA1ABC>APRS:~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~ many ones"]
    open(tmp + "/list.txt", "w").write("\n".join(text) + "\n")
    subprocess.run(["gen_packets", "-r", str(RATE), "-o", tmp + "/clean.wav", tmp + "/list.txt"], capture_output=True, check=True)
    x = np.frombuffer(open(tmp + "/clean.wav", "rb").read()[44:], "<i2").astype(float)
    got = ours(save(tmp + "/clean.raw", x))
    want = [re.sub(r"^([^>]+>[^,:]+)[^:]*:", r"\1:", t) + "\n" for t in text]               # gen_packets leaves the line break of its input in
    check("packets made by Direwolf are read letter for letter", got == want, got)

    subprocess.run(["gen_packets", "-n", "100", "-r", str(RATE), "-o", tmp + "/n.wav"], capture_output=True, check=True)
    x = np.frombuffer(open(tmp + "/n.wav", "rb").read()[44:], "<i2").astype(float)
    a = np.exp(-1 / (RATE * 530e-6))

    def deemphasis(x):
        y = np.empty_like(x)
        s = 0.0
        for i, v in enumerate(x.tolist()):
            s = a * s + (1 - a) * v
            y[i] = s
        return y * 0.9 * np.abs(x).max() / np.abs(y).max()
    for name, y in (("as sent", x), ("through a speaker output (treble cut)", deemphasis(x)), ("with the treble lifted", np.append(x[0], x[1:] - 0.7 * x[:-1])), ("40 times weaker", x / 40)):
        n, d = len(ours(save(tmp + "/n.raw", y))), direwolf(wav(tmp + "/n2.wav", y))[0]
        check("100 packets in rising noise, %s: at least 90 %% of what Direwolf finds (%d, Direwolf %d)" % (name, n, d), n >= 0.9 * d and d > 20)

    frames = [["PA1TST-7", ["WIDE1-1", "WIDE2-1"], "=5159.26N/00554.74E[OmniPTT"], ["PA1TST-7", [], ":PD0ABC   :Good evening 73{101"], ["PA1TST-7", ["WIDE1-1"], "~" * 40], ["PD0ABC", [], ">short"]]
    node("""const out = []; for (const [src, path, info] of JSON.parse(process.argv[1])) out.push(M.afskTransmit([M.ax25.encode({ dest: 'APZOPT', src, path, info })]), new Int16Array(4800));
        fs.writeFileSync(process.argv[2], Buffer.concat(out.map(a => Buffer.from(a.buffer))));""", json.dumps(frames), tmp + "/tx.raw")
    n, t = direwolf(wav(tmp + "/tx.wav", np.fromfile(tmp + "/tx.raw", "<i2").astype(float)))
    lines = [">".join([s, ",".join(["APZOPT", *p])]) + ":" + i for s, p, i in frames]
    check("packets we send are read by Direwolf, letter for letter", n == len(frames) and all(l in t for l in lines), t[-1500:])


# ---------------------------------------------------------------- SSTV
MODES = {"Martin M1": "MartinM1", "Martin M2": "MartinM2", "Scottie S1": "ScottieS1", "Scottie S2": "ScottieS2", "Scottie DX": "ScottieDX", "Robot 36": "Robot36",
         "PD 90": "PD90", "PD 120": "PD120", "PD 160": "PD160", "PD 180": "PD180", "PD 240": "PD240", "PD 290": "PD290"}


def picture(w, h):
    y, x = np.mgrid[0:h, 0:w]
    im = Image.fromarray(np.dstack([x * 255 // w, y * 255 // h, ((x // (w // 8) + y // (h // 8)) % 2) * 200 + 20]).astype(np.uint8))
    d = ImageDraw.Draw(im)
    for i, c in enumerate(["white", "yellow", "cyan", "lime", "magenta", "red", "blue", "black"]):
        d.rectangle([i * w // 8, h * 3 // 5, (i + 1) * w // 8 - 1, h * 4 // 5], fill=c)
    d.ellipse([w // 3, h // 8, w * 2 // 3, h // 2], outline="white", width=max(2, w // 100))
    return im


def tones(mode, im):                               # PySSTV's list of (frequency, milliseconds) as the frequency at every sample
    f, ms = zip(*getattr(color, MODES[mode])(im, RATE, 16).gen_freq_bits())
    at = np.floor(np.cumsum(ms) * RATE / 1000).astype(int)
    return np.repeat(np.array(f, float), np.diff(at, prepend=0))


def sound(f, level=12000):                         # and that as audio, with silence around it
    return np.concatenate([np.zeros(RATE), np.sin(np.cumsum(f) * 2 * np.pi / RATE) * level, np.zeros(RATE)])


def receive(x, tmp):
    save(tmp + "/s.raw", x)
    out = json.loads(node("""const x = pcm(process.argv[1]), out = []; let top; const r = new M.SstvReceiver({ rows: (first, n, p) => { if (n < 3 && p.rows <= 24) top = p.rgba.slice(0, p.rows * p.w * 4); }, done: (p, ok) => {
        out.push({ mode: p.mode.name, ok, w: p.w, h: p.h, rows: p.rows, syncs: p.sync.filter(s => s !== null).length / p.mode.lines, bend: top.reduce((s, v, i) => s + Math.abs(v - p.rgba[i]), 0) / top.length * 4 / 3 });
        fs.writeFileSync(process.argv[2], Buffer.from(p.rgba.buffer)); } }); for (let i = 0; i < x.length; i += 320) r.push(x.subarray(i, i + 320)); console.log(JSON.stringify(out));""", tmp + "/s.raw", tmp + "/s.rgba"))
    im = Image.frombytes("RGBA", (out[-1]["w"], out[-1]["h"]), open(tmp + "/s.rgba", "rb").read()).convert("RGB") if out else None
    return out, im


def match(a, b):                                   # how much two pictures look alike: 1 is identical
    a, b = np.asarray(a.convert("RGB")).astype(float), np.asarray(b.convert("RGB")).astype(float)
    return min(np.corrcoef(a[:, :, i].ravel(), b[:, :, i].ravel())[0, 1] for i in range(3))


def send(mode, im, tmp):
    open(tmp + "/t.rgba", "wb").write(im.convert("RGBA").tobytes())
    node("fs.writeFileSync(process.argv[3], Buffer.from(M.sstvTransmit(process.argv[1], new Uint8ClampedArray(fs.readFileSync(process.argv[2])), { leadMs: 0, tailMs: 0 }).buffer));", mode, tmp + "/t.rgba", tmp + "/t.raw")
    return np.fromfile(tmp + "/t.raw", "<i2").astype(float)


def frequency(x):                                  # at every sample, from the analytic signal, smoothed over 5 samples
    n = 1 << int(np.ceil(np.log2(len(x))))
    s = np.fft.fft(x, n)
    s[1:n // 2] *= 2
    s[n // 2 + 1:] = 0
    z = np.fft.ifft(s)[:len(x)]
    p = np.append(z[1:] * np.conj(z[:-1]), 0)
    return np.angle(np.convolve(p, np.ones(5), "same")) * RATE / 2 / np.pi


def sstv(tmp):
    spec = json.loads(node("console.log(JSON.stringify(Object.fromEntries(Object.entries(M.MODES).map(([n, m]) => [n, [m.w, m.h]]))))"))
    signal = {}
    for mode in MODES:
        c = getattr(color, MODES[mode])            # PySSTV sends Martin M2 with 160 pixels on a line
        im = picture(c.WIDTH, c.HEIGHT)
        f = tones(mode, im)
        signal[mode] = im, f
        out, got = receive(sound(f), tmp)
        if "Scottie" in mode:                      # PySSTV makes these rows 1.5 ms shorter than the specification and puts as much black behind them
            narrow = im.resize((round(c.WIDTH * c.SCAN / (c.SCAN + 1.5)), c.HEIGHT), Image.BILINEAR)
            im = Image.new("RGB", im.size)
            im.paste(narrow)
        q = match(im, got.resize(im.size, Image.BOX)) if got else 0
        check("%s made by PySSTV: recognised, complete, every line on its sync pulse (match %.3f)" % (mode, q), len(out) == 1 and out[0]["mode"] == mode and out[0]["ok"] and out[0]["syncs"] == 1 and q > 0.95, out)
    for mode in ("Martin M1", "Scottie S1", "Scottie S2", "Robot 36", "PD 90", "PD 120", "PD 160", "PD 180"):
        im, want = signal[mode]
        have = frequency(send(mode, im, tmp))
        if "Scottie" in mode:                      # we send the 9 ms pulse in front of the first line that the specification asks for; PySSTV leaves it out
            cut = int(0.910 * RATE)
            have = np.delete(have, np.arange(cut, cut + int(0.009 * RATE)))
        ends = np.flatnonzero((want[:-1] == 1200) & (want[1:] >= 1500)) + 0.5                 # every sync pulse ends with a step to 1500 Hz
        up = np.flatnonzero((have[:-1] < 1350) & (have[1:] >= 1350))
        up = up + (1350 - have[up]) / (have[up + 1] - have[up])
        off = np.array([np.abs(up - e).min() for e in ends]) / 16
        check("%s made by us: as long as PySSTV's (%+.1f ms), all %d sync pulses at the same moment (%.2f ms at most)" % (mode, (len(have) - len(want)) / 16, len(ends), off.max()),
              abs(len(have) - len(want)) < 16 and len(ends) >= im.height / 2 and off.max() < 0.25)
    for mode in spec:                              # Robot 72 and PD 50 are not in PySSTV: these two are only checked against ourselves
        im = picture(*spec[mode])
        out, got = receive(np.concatenate([np.zeros(RATE + rng.integers(RATE)), send(mode, im, tmp), np.zeros(RATE)]), tmp)
        q = match(im, got) if got else 0
        a, b = np.asarray(im).astype(float), np.asarray(got or im).astype(float)
        edge = max(np.abs(a[4:-4, s].mean(axis=(0, 1)) - b[4:-4, s].mean(axis=(0, 1))).max() for s in (slice(0, 4), slice(-4, None)))
        check("%s there and back (match %.3f), no coloured strip at the edges (off by %.0f of 255), the first lines straight while they come in (%.1f)" % (mode, q, edge, out[0]["bend"] if out else 0),
              len(out) == 1 and out[0]["ok"] and q > 0.95 and edge < 30 and out[0]["bend"] < 0.5, (out, edge))

    for mode, least in (("Robot 36", 0.9), ("Martin M1", 0.95), ("PD 120", 0.9)):
        im, f = signal[mode]
        x = sound(f)
        n = len(x)
        hiss = np.fft.irfft(np.where(np.fft.rfftfreq(n, 1 / RATE) < 3000, np.fft.rfft(rng.normal(size=n)), 0), n)
        hiss *= 12000 / np.sqrt(2) / hiss.std() / 10 ** (10 / 20)
        half = n // 2
        for name, y in (("noise 10 dB below the signal", (x + hiss) * 0.5), ("a sender whose clock is 0.08 % off", np.interp(np.arange(0, n - 1, 1.0008), np.arange(n), x)),
                        ("tuned 60 Hz too high", sound(f + 60)), ("20 ms of audio lost halfway", np.delete(x, np.arange(half, half + 320)))):
            out, got = receive(y, tmp)
            q = match(im, got) if got else 0
            check("%s with %s: complete (match %.3f)" % (mode, name, q), len(out) == 1 and out[0]["ok"] and q > least, out)
        out, got = receive(np.concatenate([x[:half], rng.normal(size=RATE * 15) * 3000]), tmp)
        check("%s that breaks off halfway: noticed" % mode, len(out) == 1 and not out[0]["ok"] and 0.4 < out[0]["rows"] / out[0]["h"] < 0.7, out)


# ---------------------------------------------------------------- nothing where there is nothing
def silence(tmp):
    n = RATE * 60
    t = np.arange(n) / RATE
    parts = [rng.normal(size=n) * 4000, np.cumsum(rng.normal(size=n)) % 1 * 8000 - 4000]                     # white noise, rough noise
    for _ in range(4):                                                                                     # something like speech: a voice whose pitch and loudness change
        pitch = 90 + 80 * np.interp(t, np.arange(0, 61, 0.3), rng.random(204)) + 80 * rng.random()
        ph = 2 * np.pi * np.cumsum(pitch) / RATE
        colour = [np.interp(t, np.arange(0, 61, 0.15), rng.random(407) ** 2) for _ in range(20)]
        parts.append(sum(c * np.sin(ph * (k + 1)) for k, c in enumerate(colour)) * np.clip(np.interp(t, np.arange(0, 61, 0.1), rng.random(610)) - 0.3, 0, 1) * 6000 + rng.normal(size=n) * 200)
    steps = np.repeat(rng.choice([941, 1100, 1200, 1300, 1336, 1477, 1500, 1750, 1900, 2200, 2300], 1500), RATE // 25)      # tones that data modes use, in no order
    parts.append(np.sin(np.cumsum(steps) * 2 * np.pi / RATE) * 9000)
    parts.append(np.sin(2 * np.pi * 1900 * t) * 9000 * (np.sin(2 * np.pi * 0.7 * t) > 0) + np.sin(2 * np.pi * 1200 * t) * 9000 * (np.sin(2 * np.pi * 0.7 * t) <= 0))      # and in a rhythm close to a header
    save(tmp + "/z.raw", np.concatenate(parts))
    out = json.loads(node("""const x = pcm(process.argv[1]); let a = 0, s = 0, all = 0; const r = new M.AfskReceiver(() => a++), v = new M.SstvReceiver({ start: () => s++ });
        const t0 = process.cpuUsage().user; for (let i = 0; i < x.length; i += 320) { r.push(x.subarray(i, i + 320)); v.push(x.subarray(i, i + 320)); } console.log(JSON.stringify([a, s, (process.cpuUsage().user - t0) / 1e4 / (x.length / 16000)]));""", tmp + "/z.raw"))
    check("%d minutes of noise, speech-like sound and loose tones: no packet, no picture" % len(parts), out[:2] == [0, 0], out)
    check("both receivers together take %.1f %% of one processor core of this PC" % out[2], out[2] < 25)


if __name__ == "__main__":
    missing = [p for p in ("node", "gen_packets", "atest") if not shutil.which(p)]
    if missing:
        sys.exit("not installed: " + ", ".join(missing))
    with tempfile.TemporaryDirectory() as d:
        aprs(d)
        silence(d)
        sstv(d)
    failed = [n for n, ok in results if not ok]
    print("\n%d checks, %d failed" % (len(results), len(failed)))
    sys.exit(1 if failed else 0)
