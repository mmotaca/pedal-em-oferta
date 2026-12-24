"""Trilha curta sintetizada aqui mesmo (sem direitos de terceiros). Uso: musica.py saida.wav segundos [semente]
A semente muda andamento, tom e acordes; sem ela, sai a trilha de sempre."""
import sys, wave
import numpy as np

SR = 44100
dur = float(sys.argv[2])
semente = int(sys.argv[3]) if len(sys.argv) > 3 else 0
bpm = 104 + [0, 8, -10, 14][semente % 4]
tom = [0, 2, -3, 4, -1][semente % 5]
beat = 60 / bpm
n = int(SR * (dur + 1))
t = np.arange(n) / SR
mix = np.zeros(n)


def nota(m):
    return 440 * 2 ** ((m - 69) / 12)


def env(L, a=0.01, r=0.3):
    e = np.ones(L)
    ia, ir = int(a * SR), int(r * SR)
    e[:ia] = np.linspace(0, 1, ia)
    e[-ir:] *= np.linspace(1, 0, ir)
    return e


def add(sig, start):
    i = int(start * SR)
    j = min(n, i + len(sig))
    if i < n:
        mix[i:j] += sig[: j - i]


# C - G - Am - F, um acorde por compasso (4 tempos)
acordes = [[60, 64, 67], [55, 59, 62], [57, 60, 64], [53, 57, 60]]
baixo = [36, 43, 45, 41]
ordem = [[0, 1, 2, 3], [2, 3, 0, 1], [0, 2, 3, 1]][semente % 3]
acordes = [[m + tom for m in acordes[i]] for i in ordem]
baixo = [baixo[i] + tom for i in ordem]
compasso = 4 * beat
k = 0
while k * compasso < dur + 1:
    c = acordes[k % 4]
    L = int(compasso * SR)
    tt = np.arange(L) / SR
    pad = sum(np.sin(2 * np.pi * nota(m) * tt) + 0.3 * np.sin(4 * np.pi * nota(m) * tt) for m in c)
    add(0.05 * pad * env(L, 0.25, 0.4), k * compasso)
    # baixo em colcheias
    for b in range(8):
        Lb = int(beat / 2 * SR)
        tb = np.arange(Lb) / SR
        f = nota(baixo[k % 4])
        s = np.sin(2 * np.pi * f * tb) + 0.4 * np.sin(4 * np.pi * f * tb)
        add(0.13 * s * np.exp(-tb * 7), k * compasso + b * beat / 2)
    # arpejo pluck em semicolcheias
    arp = c + [c[0] + 12]
    for s16 in range(16):
        Lp = int(0.25 * SR)
        tp = np.arange(Lp) / SR
        f = nota(arp[s16 % 4] + 12)
        s = np.sin(2 * np.pi * f * tp) * np.exp(-tp * 18)
        add(0.06 * s, k * compasso + s16 * beat / 4)
    # bateria
    for b in range(4):
        Lk = int(0.25 * SR)
        tk = np.arange(Lk) / SR
        kick = np.sin(2 * np.pi * (50 + 90 * np.exp(-tk * 30)) * tk) * np.exp(-tk * 12)
        add(0.35 * kick, k * compasso + b * beat)
        Lh = int(0.06 * SR)
        hat = np.random.default_rng(k * 10 + b).standard_normal(Lh) * np.exp(-np.arange(Lh) / SR * 70)
        add(0.04 * np.diff(hat, prepend=0), k * compasso + b * beat + beat / 2)
        if b in (1, 3):
            Ls = int(0.15 * SR)
            sn = np.random.default_rng(99 + b + k).standard_normal(Ls) * np.exp(-np.arange(Ls) / SR * 25)
            add(0.07 * sn, k * compasso + b * beat)
    k += 1

mix = mix[: int(SR * dur)]
fade = int(1.2 * SR)
mix[-fade:] *= np.linspace(1, 0, fade)
mix[: int(0.3 * SR)] *= np.linspace(0, 1, int(0.3 * SR))
mix = np.tanh(mix * 1.5)
mix /= np.abs(mix).max() + 1e-9
st = np.stack([mix, mix], 1)
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((st * 0.9 * 32767).astype(np.int16).tobytes())
