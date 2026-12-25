"""Stabilise la boucle de la salle finie : film-boucle.py <images calculées> <dossier de sortie>
Caméra fixe : tout ce qui ne bouge pas prend la moyenne de toutes les images, le grain du rendu ne scintille plus."""
import glob, os, sys
from multiprocessing import Pool
import numpy as np
from PIL import Image, ImageChops, ImageFilter

src, out = sys.argv[1:3]
files = sorted(glob.glob(os.path.join(src, '*.png')))
load = lambda f: Image.open(f).convert('RGB')


def one(f):
    im = load(f); g = ImageFilter.GaussianBlur(3)
    a, b = im.filter(g), MEAN.filter(g)                             # écart lissé : le grain s'annule, le mouvement reste
    r, v, c = ImageChops.difference(a, b).split(); d = ImageChops.lighter(ImageChops.lighter(r, v), c)
    m = d.filter(ImageFilter.MaxFilter(7)).point(lambda x: 0 if x < 3 else min(255, (x - 2) * 85)).filter(ImageFilter.GaussianBlur(2))
    Image.composite(im, MEAN, m).save(os.path.join(out, os.path.basename(f)), compress_level=1)


s = None
for f in files:
    a = np.asarray(load(f)); s = a.astype(np.uint16) if s is None else s + a
MEAN = Image.fromarray(((s + len(files) // 2) // len(files)).astype(np.uint8))
if __name__ == '__main__':
    os.makedirs(out, exist_ok=True)
    with Pool(4) as p: p.map(one, files)
