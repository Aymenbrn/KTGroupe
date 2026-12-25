"""Calme les ombres du film : film-stable.py <images calculées> <dossier de sortie>
Le grain du rendu change à chaque image et fait vibrer les zones sombres. Chaque image reçoit la moyenne de ses voisines,
recalées sur elle ; ce qui bouge ou apparaît dans la scène est laissé tel quel, et la finesse des textures est conservée."""
import os, sys
from multiprocessing import Pool
import cv2
import numpy as np

cv2.setNumThreads(1)
SRC, OUT = sys.argv[1:3]; R = 3
FILES = sorted(f for f in os.listdir(SRC) if f.endswith('.png'))
soft = lambda a, s: cv2.GaussianBlur(a, (0, 0), s)


def small(a): return cv2.cvtColor(cv2.resize(a, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)


def part(rng):
    mem = {}; dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST)
    def get(i):
        if i not in mem: a = cv2.imread(os.path.join(SRC, FILES[i])); mem[i] = (a, small(a), soft(cv2.resize(a, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), 2))
        return mem[i]
    for k in rng:
        for i in [i for i in mem if i < k - R]: del mem[i]
        A, a, l = get(k); h, w = a.shape; y, x = np.mgrid[0:h, 0:w].astype(np.float32); S = np.zeros((h, w, 3), np.float32); W = np.ones((h, w, 1), np.float32); base = cv2.resize(A, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
        for i in range(max(0, k - R), min(len(FILES), k + R + 1)):
            if i == k: continue
            B, b, m = get(i); f = dis.calc(a, b, None); mx, my = x + f[..., 0], y + f[..., 1]
            d = np.abs(cv2.remap(m, mx, my, cv2.INTER_LINEAR).astype(np.float32) - l).max(2)
            q = np.exp(-(d / 2.5) ** 2) * ((mx > 0) & (mx < w - 1) & (my > 0) & (my < h - 1)); q = soft(q.astype(np.float32), 1.5)[..., None]
            S += q * (cv2.remap(cv2.resize(B, (w, h), interpolation=cv2.INTER_AREA), mx, my, cv2.INTER_CUBIC).astype(np.float32) - base); W += q
        fix = cv2.resize(soft(S / W, .8), (A.shape[1], A.shape[0]), interpolation=cv2.INTER_LINEAR)      # seulement les taches, pas le détail fin
        cv2.imwrite(os.path.join(OUT, FILES[k]), np.clip(A + fix + .5, 0, 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1])


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True); n = len(FILES); s = 15
    with Pool() as p: p.map(part, [range(i, min(n, i + s)) for i in range(0, n, s)], 1)
    print(n, 'images')
