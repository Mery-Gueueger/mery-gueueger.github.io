"""Scream And Shout im Gugge-Ablauf: Einzählen + Takt 1–4 (im 4. Takt nur Schlag 1–2, auf Schlag 3 der Schrei
«Bring the action!») · 4 Takte Schlagzeug (im 4. Takt Klick auf jeden Schlag) · das ganze Lied ab Takt 1."""
import numpy as np, subprocess, json, sys
from concurrent.futures import ThreadPoolExecutor
SRC, OUT, AID, SHOUT = sys.argv[1], sys.argv[2], sys.argv[4], sys.argv[5]; SR = 44100
off = 0.022 + 8 * 60 / 130; BL = 4 * 60 / 130; B = BL / 4
t = lambda p: off + p * BL
smp = lambda s: int(round(s * SR))
def load(f):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", f, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()
def ramp(y, fin=0.0, fout=0.0):
    if fin: n = smp(fin); y[:n] *= np.linspace(0, 1, n)[:, None]
    if fout: n = smp(fout); y[-n:] *= np.linspace(1, 0, n)[:, None]
    return y
rng = np.random.default_rng(11)
def env(n, dec): return np.exp(-np.arange(n) / (dec * SR))
# gleiches Schlagzeug wie bei Somewhere Only We Know (akustischer Klang), nur ohne Euphonium-Auftakt
def kick(v=1.0):
    n = smp(0.35); tt = np.arange(n) / SR; f = 45 + 75 * np.exp(-tt * 28)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.11) * 0.9 * v
def snare(v=1.0):
    n = smp(0.22); tt = np.arange(n) / SR
    noise = rng.standard_normal(n); noise = np.convolve(noise, [1, -0.85], "same")
    return (noise * env(n, 0.06) * 0.32 + np.sin(2 * np.pi * 190 * tt) * env(n, 0.04) * 0.35) * v
def hat(v=1.0):
    n = smp(0.06); noise = rng.standard_normal(n); noise = noise - np.convolve(noise, np.ones(4) / 4, "same")
    return noise * env(n, 0.015) * 0.16 * v
def tom(f, v=1.0):
    n = smp(0.3); tt = np.arange(n) / SR; ff = f * (1 + 0.3 * np.exp(-tt * 20))
    return np.sin(2 * np.pi * np.cumsum(ff) / SR) * env(n, 0.12) * 0.6 * v
def crash(v=1.0):
    n = smp(1.6); noise = rng.standard_normal(n); noise = noise - np.convolve(noise, np.ones(6) / 6, "same")
    return noise * env(n, 0.45) * 0.22 * v
def ohat(v=1.0):
    n = smp(0.22); noise = rng.standard_normal(n); noise = noise - np.convolve(noise, np.ones(4) / 4, "same")
    return noise * env(n, 0.08) * 0.14 * v
def drums():
    """4 Takte mit Druck: Takt 1 Crash + Groove mit 16tel-Hi-Hat und Geister-Schlägen, Takt 2 Groove mit Tom-Lauf
    am Schluss, Takt 3 Crash + treibende Bassdrum mit offener Hi-Hat, Takt 4 Groove durchgehend (kein Übergang) + Klick."""
    s16 = BL / 16; y = np.zeros(smp(4 * BL) + smp(2.0))
    def put(sig, pos):
        a = smp(pos); y[a:a + len(sig)] += sig[:len(y) - a]
    K = {0: [0, 3, 6, 8, 11, 14], 1: [0, 3, 6, 8, 10], 2: [0, 3, 6, 8, 10, 11, 14], 3: [0, 3, 6, 8, 11, 14]}
    for b in range(4):
        base = b * BL
        if b in (0, 2): put(crash(1.0), base)
        for k in K[b]: put(kick(1.8 if k in (0, 8) else 1.45), base + k * s16)
        for k in (4, 12):
            if not (b == 1 and k == 12): put(snare(1.15), base + k * s16)
        for k in (7, 10, 15):  # Geister-Schläge auf der Snare
            if not (b == 1 and k >= 12): put(snare(0.28), base + k * s16)
        if b == 2:
            for k in (2, 6, 10, 14): put(ohat(1.0), base + k * s16)
            for k in (0, 4, 8, 12): put(hat(0.8), base + k * s16)
        else:
            for k in range(16):
                if b == 1 and k >= 12: break
                put(hat(1.0 if k % 4 == 0 else 0.75 if k % 2 == 0 else 0.45), base + k * s16)
    # Takt 2, letzter Schlag: kurzer Tom-Lauf in 16teln mit Bassdrum darunter
    base = 1 * BL
    for k, f in zip((12, 13, 14, 15), (220, 180, 140, 105)): put(tom(f, 1.1), base + k * s16)
    put(snare(0.9), base + 12 * s16); put(kick(1.3), base + 15 * s16)
    base = 3 * BL  # Takt 4: kein Übergang, nur der Klick auf jedem Schlag
    for k in range(4):
        n = smp(0.05); tt = np.arange(n) / SR
        put(np.sin(2 * np.pi * (1760 if k == 0 else 1320) * tt) * env(n, 0.012) * 0.45, base + k * BL / 4)
    y = np.tanh(y[:smp(4 * BL)] * 1.25) / np.tanh(1.25)
    return np.stack([y, y], 1).astype(np.float32) * 0.92
# Echte Schlagzeug-Aufnahme des Lieds statt Computer-Klang: Takte 33–35 (kräftigster Groove) und nochmals 33
# als 4. Takt (ohne Übergang), dazu im 4. Takt ein Klick auf jeden Schlag.
DR = load(SRC + "ss/scream-and-shout-drums-all.mp3")
def real_drums():
    xf = smp(0.006); bars = []
    for b in (33, 34, 35, 33):
        a = smp(t(b - 1)); seg = DR[a - xf:a + smp(BL) + xf].copy()
        bars.append(seg)
    n = smp(4 * BL); y = np.zeros((n + 2 * xf, 2), np.float32); w = np.linspace(0, 1, 2 * xf)[:, None]
    for i, seg in enumerate(bars):  # mit kurzen Überblendungen aneinanderhängen
        seg = seg.copy(); seg[:2 * xf] *= w; seg[-2 * xf:] *= w[::-1]
        p = smp(i * BL); y[p:p + len(seg)] += seg[:len(y) - p]
    y = y[xf:xf + n]
    base = 3 * BL
    for k in range(4):
        m = smp(0.05); tt = np.arange(m) / SR
        c = np.sin(2 * np.pi * (1760 if k == 0 else 1320) * tt) * env(m, 0.012) * 0.45
        p = smp(base + k * BL / 4); y[p:p + m] += c[:, None]
    return y
D = real_drums()

SH = load(SHOUT)
rms = lambda y: float(np.sqrt(np.mean(y ** 2)) + 1e-9)
def build(item):
    pid, src = item
    x = load(SRC + src)
    gd = {"drums": 1.0, "tutti": 1.0}.get(pid, 0.8)
    cut = t(3) + 2 * B
    A = ramp(x[:smp(cut)].copy(), 0, 0.02)
    gap = np.zeros((smp(2 * B), 2), np.float32)
    ref = rms(x[smp(t(0)):smp(t(4))])  # so laut wie die ersten vier Takte dieser Aufnahme
    sh = SH * (ref / rms(SH)) * (1.2 if pid in ("tutti", "drums") else 1.0)
    rest = ramp(x[smp(t(0)):].copy(), 0.01, 0)
    y = np.concatenate([A, gap, D * gd, rest])
    a = len(A); y[a:a + len(sh)] += sh[:len(y) - a]  # Schrei genau auf Schlag 3 von Takt 4
    y = np.clip(y, -1, 1).astype(np.float32)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-b:a", "96k", OUT + f"{AID}-{pid}.mp3"], input=y.tobytes(), check=True)
    return pid, round(len(y) / SR, 2), round(len(x) / SR, 2)
with ThreadPoolExecutor(8) as ex:
    for r in ex.map(build, json.loads(sys.argv[3]).items()): print(r)
print("Länge Ablauf mind.", round(off + 74 * BL, 2))
