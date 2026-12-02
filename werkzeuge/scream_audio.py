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
def kick(v=1.0):
    n = smp(0.32); tt = np.arange(n) / SR; f = 48 + 90 * np.exp(-tt * 30)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.1) * 0.95 * v
def clap(v=1.0):
    n = smp(0.2); noise = rng.standard_normal(n); noise = np.convolve(noise, [1, -0.8], "same")
    e = env(n, 0.05) * (1 + 0.6 * (np.arange(n) < smp(0.012)))
    return noise * e * 0.34 * v
def hat(v=1.0, dec=0.02):
    n = smp(0.09); noise = rng.standard_normal(n); noise = noise - np.convolve(noise, np.ones(4) / 4, "same")
    return noise * env(n, dec) * 0.17 * v
def tom(f, v=1.0):
    n = smp(0.28); tt = np.arange(n) / SR; ff = f * (1 + 0.3 * np.exp(-tt * 20))
    return np.sin(2 * np.pi * np.cumsum(ff) / SR) * env(n, 0.11) * 0.6 * v
def drums():
    """4 Takte Tanz-Beat: Bassdrum auf jedem Schlag, Klatscher auf 2 und 4, Hi-Hat auf den Und;
    im 4. Takt ein kurzer Wirbel auf den Toms und ein Klick auf jeden Schlag (Einsatz-Hilfe)."""
    s16 = BL / 16; y = np.zeros(smp(4 * BL) + smp(0.5))
    def put(sig, pos):
        a = smp(pos); y[a:a + len(sig)] += sig[:len(y) - a]
    for b in range(4):
        base = b * BL
        for k in (0, 4, 8, 12): put(kick(1.6), base + k * s16)
        for k in (4, 12):
            if not (b == 3 and k == 12): put(clap(), base + k * s16)
        for k in range(2, 16, 4):
            if not (b == 3 and k >= 10): put(hat(1.0, 0.035), base + k * s16)
        for k in range(0, 16, 4):
            if not (b == 3 and k >= 10): put(hat(0.45), base + k * s16)
    base = 3 * BL
    for k, f in zip((10, 11, 12, 13, 14, 15), (230, 200, 170, 140, 115, 95)): put(tom(f), base + k * s16)
    for k in range(4):  # Klick auf jeden Schlag im letzten Schlagzeug-Takt
        n = smp(0.05); tt = np.arange(n) / SR
        put(np.sin(2 * np.pi * (1760 if k == 0 else 1320) * tt) * env(n, 0.012) * 0.5, base + k * BL / 4)
    y = np.tanh(y[:smp(4 * BL)] * 1.1) / np.tanh(1.1)
    return np.stack([y, y], 1).astype(np.float32) * 0.9
D = drums()
SH = load(SHOUT)
rms = lambda y: float(np.sqrt(np.mean(y ** 2)) + 1e-9)
def build(item):
    pid, src = item
    x = load(SRC + src)
    gd = {"drums": 1.0, "tutti": 1.0}.get(pid, 0.7)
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
