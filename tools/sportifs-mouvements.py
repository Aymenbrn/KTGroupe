"""Prépare les mouvements captés des sportifs : sportifs-mouvements.py assets/3d/models/anim assets/3d/sportifs/mouvements.npz
Lit les clips Mixamo du projet (GLB) et les garde sans squelette : rotations par rapport au repos et articulations,
dans le repère de sportifs.py (regard vers -Y, gauche +X, sol à z = 0), refermés pour boucler sans saut."""
import json, os, struct, sys
import numpy as np

SRC, OUT = sys.argv[1:3]
CLIPS = {'course': 'courir', 'squat': 'squat', 'marche': 'porter'}
STEP = 1 / 60
ROT = {'bassin': 'Hips', 'dos1': 'Spine', 'dos2': 'Spine1', 'dos3': 'Spine2', 'cou': 'Neck', 'tete': 'Head', **{f'{a}_{q}': S + b for q, S in (('l', 'Left'), ('r', 'Right')) for a, b in (('clav', 'Shoulder'), ('main', 'Hand'), ('pied', 'Foot'), ('orteils', 'ToeBase'))}}
POS = {f'{a}_{q}': S + b for q, S in (('l', 'Left'), ('r', 'Right')) for a, b in (('epaule', 'Arm'), ('coude', 'ForeArm'), ('poignet', 'Hand'), ('hanche', 'UpLeg'), ('genou', 'Leg'), ('cheville', 'Foot'))}
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)              # Y vers le haut -> Z vers le haut


def mat(q):
    x, y, z, w = q; return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)], [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def read(path):
    b = open(path, 'rb').read(); n = struct.unpack('<I', b[12:16])[0]; j = json.loads(b[20:20 + n]); B = b[28 + n:]; N = j['nodes']; par = {c: i for i, q in enumerate(N) for c in q.get('children', [])}
    def acc(i):
        a = j['accessors'][i]; v = j['bufferViews'][a['bufferView']]; t = {5126: np.float32, 5122: np.int16}[a['componentType']]; c = {'SCALAR': 1, 'VEC3': 3, 'VEC4': 4}[a['type']]
        x = np.frombuffer(B, t, a['count'] * c, v.get('byteOffset', 0) + a.get('byteOffset', 0)).reshape(-1, c).astype(float); return x / 32767 if t == np.int16 else x
    an = j['animations'][0]; tr = {(c['target']['node'], c['target']['path']): (acc(an['samplers'][c['sampler']]['input'])[:, 0], acc(an['samplers'][c['sampler']]['output'])) for c in an['channels']}
    def val(i, p, t):
        r = np.array(N[i].get(p, {'rotation': [0, 0, 0, 1], 'translation': [0, 0, 0], 'scale': [1, 1, 1]}[p]), float)
        if t is None or (i, p) not in tr: return r
        k, v = tr[i, p]
        if len(k) == 1: return v[0]
        a = int(np.clip(np.searchsorted(k, t) - 1, 0, len(k) - 2)); u = np.clip((t - k[a]) / (k[a + 1] - k[a]), 0, 1); x, y = v[a], v[a + 1]
        if p == 'rotation' and x @ y < 0: y = -y
        q = x * (1 - u) + y * u; return q / np.linalg.norm(q) if p == 'rotation' else q
    def pose(t):
        M = {}
        def g(i):
            if i not in M: m = np.eye(4); m[:3, :3] = mat(val(i, 'rotation', t)) * val(i, 'scale', t); m[:3, 3] = val(i, 'translation', t); M[i] = g(par[i]) @ m if i in par else m
            return M[i]
        return {N[i]['name'].split(':')[-1]: g(i) for i in range(len(N)) if 'name' in N[i]}
    return max(v[0][-1] for v in tr.values()), pose


def ortho(R): u, _, v = np.linalg.svd(R); return u @ v
out = {}
for nom, f in CLIPS.items():
    T, pose = read(os.path.join(SRC, f + '.glb')); r = pose(None); n = int(round(T / STEP)); P = [pose(T * k / n) for k in range(n + 1)]; un = lambda m: m[:3, :3] / np.linalg.norm(m[:3, :3], axis=0)
    def close(A): return A[:-1] - (A[-1] - A[0]) * (np.arange(n) / n - .5).reshape(-1, *[1] * (A.ndim - 1))        # la fin rejoint le début
    for k, b in ROT.items(): A = np.array([C @ un(p[b]) @ un(r[b]).T @ C.T for p in P]); out[f'{nom}/R/{k}'] = ortho(close(A)).astype(np.float32)
    for k, b in POS.items(): out[f'{nom}/P/{k}'] = close(np.array([C @ p[b][:3, 3] for p in P])).astype(np.float32); out[f'{nom}/0/{k}'] = (C @ r[b][:3, 3]).astype(np.float32)
    if nom != 'squat':                                             # sur place : bassin au-dessus de l'origine
        m = (out[f'{nom}/P/hanche_l'] + out[f'{nom}/P/hanche_r']).mean(0) / 2 * [1, 1, 0]
        for b in POS: out[f'{nom}/P/{b}'] = (out[f'{nom}/P/{b}'] - m).astype(np.float32)
    out[f'{nom}/T'] = np.float32(T); a = out[f'{nom}/P/cheville_l']; print(nom, round(T, 2), 's', n, 'cheville', a.min(0).round(2), a.max(0).round(2))
np.savez_compressed(OUT, **out); print(os.path.getsize(OUT) // 1024, 'Ko')
