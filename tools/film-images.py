"""Convertit les rendus Blender en images web : film-images.py <rendus 16:9> <rendus portrait> <dossier assets/img/film>"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

wide, tall, out = sys.argv[1:4]
SETS = {'hd': (wide, (1600, 900), 74), 'sd': (wide, (1120, 630), 70), 'portrait': (tall, (720, 1280), 72)}


def convert(job):
    src, dst, size, q = job
    im = Image.open(src).convert('RGB')
    if im.size != size:
        im = im.resize(size, Image.LANCZOS)
    im.save(dst, quality=q, method=6)


for name, (src, size, q) in SETS.items():
    os.makedirs(os.path.join(out, name), exist_ok=True)
    files = sorted(f for f in os.listdir(src) if f[:3].isdigit())
    with ThreadPoolExecutor() as ex:
        list(ex.map(convert, [(os.path.join(src, f), os.path.join(out, name, f[:3] + '.webp'), size, q) for f in files]))
    total = sum(os.path.getsize(os.path.join(out, name, f)) for f in os.listdir(os.path.join(out, name)))
    print(name, len(files), 'images', round(total / 1e6, 1), 'Mo')

Image.open(os.path.join(wide, sorted(os.listdir(wide))[-1])).convert('RGB').resize((1200, 675), Image.LANCZOS).crop((0, 22, 1200, 652)).save(os.path.join(out, 'partage.jpg'), quality=86)
