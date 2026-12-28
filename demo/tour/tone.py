"""Invented sound for cava, in a pipe: a beat, a bass line and some highs, SLOW times slower than they'd play."""
import math, os, random, struct, sys, array
path, slow = sys.argv[1], float(sys.argv[2])
os.makedirs(os.path.dirname(path), exist_ok=True)
if not os.path.exists(path): os.mkfifo(path)
random.seed(4); R = 44100
bands = [(55 * 1.32**i, random.random()*6.28, .8 + random.random()*2.2) for i in range(20)]
while True:
    try:
        with open(path, "wb") as f:
            n = 0
            while True:
                b = array.array("h"); t = n / R / slow; beat = math.exp(-((t * 2.1) % 1) * 4)
                amp = [900 * (1.1 - i/26) * ((beat if i < 5 else .35) + .65*max(0, math.sin(t*s*2.2 + p))**2) for i, (_, p, s) in enumerate(bands)]
                for j in range(1024):
                    x = (n + j) / R; v = sum(a * math.sin(6.28318 * h * x) for a, (h, _, _) in zip(amp, bands)); v = int(max(-32000, min(32000, v * 2.4))); b.append(v); b.append(v)
                f.write(b.tobytes()); n += 1024
    except BrokenPipeError: pass
