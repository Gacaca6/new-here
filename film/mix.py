# Narration, typing, and a small marimba tune. All sounds are made here from scratch.
import json
import numpy as np, soundfile as sf
F = json.load(open('film.json')); SR = 48000; N = int(F['end'] * SR); rng = np.random.default_rng(7)
voice, tune, fx = (np.zeros(N + SR * 3, np.float32) for _ in range(3))
def put(track, at, x, gain=1.0): a = int(at * SR); track[a:a + len(x)] += (x * gain).astype(np.float32)[:max(0, len(track) - a)]
for id_, at in F['at'].items():
    x, r = sf.read(f'audio/{id_}.wav', dtype='float32'); put(voice, at, np.interp(np.arange(int(len(x) * SR / r)) * r / SR, np.arange(len(x)), x))
t = np.arange(int(.9 * SR)) / SR
def bar(m): f = 440 * 2 ** ((m - 69) / 12); return (np.sin(2 * np.pi * f * t) * np.exp(-6 * t) + .35 * np.sin(2 * np.pi * 3.93 * f * t) * np.exp(-22 * t)) * np.minimum(1, t / .003)
beat = 60 / 108 / 2; chords = [[60, 64, 67, 72], [57, 60, 64, 69], [53, 57, 60, 65], [55, 59, 62, 67]]; shape = [0, 2, 1, 3, 2, 1, 3, 2]
for k in range(int((F['end'] - 2.2) / beat)):
    c = chords[(k // 8) % 4]
    if (k % 8) in (0, 1, 3, 4, 6) or (k // 32) % 2: put(tune, .5 + k * beat, bar(c[shape[k % 8]] + (12 if k % 8 == 3 else 0)), .8 if k % 4 == 0 else .55)
    if k % 8 == 0: put(tune, .5 + k * beat, bar(c[0] - 12), .9)
put(tune, F['end'] - 1.9, sum(bar(m) for m in (48, 60, 64, 67, 72)), .5)
u = np.arange(int(.03 * SR)) / SR
for e in F['events']:
    for i in range(0, min(e['keys'], 60), 1 if e['v'] < 30 else 3): put(fx, e['t'] + i / e['v'], rng.normal(size=len(u)) * np.exp(-u * 260), rng.uniform(.10, .17))
    w = np.arange(int(.28 * SR)) / SR
    if e['bad']: put(fx, e['t'] + e['keys'] / e['v'] + .12, np.sin(2 * np.pi * (150 - 120 * w) * w) * np.exp(-11 * w), .55)
    else: put(fx, e['t'] + e['keys'] / e['v'] + .12, np.sin(2 * np.pi * 1180 * w) * np.exp(-24 * w), .10)
w = np.arange(int(.8 * SR)) / SR; noise = np.convolve(rng.normal(size=len(w)), np.ones(9) / 9, 'same'); put(fx, F['wipe'], noise * np.sin(np.pi * w / .8) ** 2, .55)
w = np.arange(int(.3 * SR)) / SR; put(fx, F['stamp'] + .15, np.sin(2 * np.pi * 82 * w) * np.exp(-15 * w) + .4 * rng.normal(size=len(w)) * np.exp(-70 * w), .9)
w = np.arange(int(1.0 * SR)) / SR; put(fx, F['name'], np.convolve(rng.normal(size=len(w)), np.ones(5) / 5, 'same') * np.abs(np.sin(2 * np.pi * 4.2 * w)) * .5, .12)
env = np.convolve(np.abs(voice), np.ones(4800) / 4800, 'same'); duck = 1 - .5 * np.clip(env / .03, 0, 1)
mix = voice / np.abs(voice).max() * .85 + tune / np.abs(tune).max() * .15 * duck + fx * .32
mix = mix[:N]; mix[-SR // 2:] *= np.linspace(1, 0, SR // 2); sf.write('mix.wav', np.clip(mix, -1, 1), SR)
def stamp(s): return f'{int(s // 3600):02}:{int(s // 60 % 60):02}:{int(s % 60):02},{int(s * 1000 % 1000):03}'
open('new-here.srt', 'w', encoding='utf8').write('\n'.join(f'{i}\n{stamp(a)} --> {stamp(b)}\n{x}\n' for i, (a, b, x) in enumerate(F['caps'], 1)))
# Tue Dec 29 11:45:02 SAST 2026
