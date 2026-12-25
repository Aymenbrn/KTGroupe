"""Mesure le mouvement de caméra entre deux images du film : film-mouvement.py <images 16:9> <images portrait> assets/img/film/mouvement.json
Pour chaque intervalle : agrandissement et décalage (en largeur d'image, depuis le centre) qui amènent l'image k sur k + 1.
film.js s'en sert pour faire glisser les images l'une vers l'autre au lieu de les superposer."""
import json, os, sys
from multiprocessing import Pool
import cv2
import numpy as np

cv2.setNumThreads(1)


def step(job):
    folder, k = job; A, B = (cv2.imread(os.path.join(folder, f'{i:03d}.png')) for i in (k, k + 1)); h, w = A.shape[:2]; W, H = w // 2, h // 2
    a, b = (cv2.cvtColor(cv2.resize(i, (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY) for i in (A, B))
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST); go, back = dis.calc(a, b, None), dis.calc(b, a, None)
    y, x = (q.ravel() for q in np.mgrid[8:H - 8:6, 8:W - 8:6]); d = go[y, x]
    x1, y1 = np.clip((x + d[:, 0]).round().astype(int), 0, W - 1), np.clip((y + d[:, 1]).round().astype(int), 0, H - 1)
    ok = (np.hypot(*(d + back[y1, x1]).T) < 1.5) & (cv2.magnitude(cv2.Sobel(a, cv2.CV_32F, 1, 0), cv2.Sobel(a, cv2.CV_32F, 0, 1))[y, x] > 12)      # aller-retour cohérent, sur un contour
    if ok.sum() < 200: return [1., 0., 0.]
    P = np.stack([x + .5 - W / 2, y + .5 - H / 2], 1)[ok]; Q = P + d[ok]; e = np.ones(len(P))
    for _ in range(25):                                            # moindres écarts absolus : ce qui bouge dans la scène ne compte pas
        g = 1 / np.maximum(e, .3); g /= g.sum(); p, q = g @ P, g @ Q; s = (g * ((P - p) * (Q - q)).sum(1)).sum() / (g * ((P - p) ** 2).sum(1)).sum(); t = q - s * p; e = np.linalg.norm(Q - s * P - t, axis=1)
    return [round(float(s), 5), round(float(t[0] / W), 5), round(float(t[1] / W), 5)]


if __name__ == '__main__':
    hd, portrait, out = sys.argv[1:4]
    with Pool() as pool: data = {k: pool.map(step, [(f, i) for i in range(1, len([n for n in os.listdir(f) if n.endswith('.png')]))], 4) for k, f in (('paysage', hd), ('portrait', portrait))}
    json.dump(data, open(out, 'w'), separators=(',', ':')); print({k: len(v) for k, v in data.items()}, os.path.getsize(out) // 1024, 'Ko')
