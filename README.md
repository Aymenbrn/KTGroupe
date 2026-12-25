# KT Groupe Agencement — refonte immersive

Site vitrine statique (HTML, CSS, JS), sans étape de build.

- `index.html` : toutes les sections (hero immersif « hangar → salle de sport », réalisations avant/après, approche, méthode, garanties, FAQ, mission, contact)
- `assets/css/style.css` : design (palette du logo : ambre, rouge, bleu acier ; typos Bebas Neue + Inter)
- `assets/js/film.js` : **hero film**, piloté au scroll. 470 images calculées dans Blender, dessinées sur un canvas fixe, en trois jeux : `assets/img/film/hd` (1600 × 900), `sd` (1120 × 630) et `portrait` (720 × 1280, cadré pour le téléphone). `data-densite` dans `index.html` (même valeur que `DENSITE` dans `hangar_film.py`) met plus d'images là où la caméra va vite, comme l'entrée dans le hangar. Entre deux images, chacune suit le mouvement de la caméra (`mouvement.json`), donc rien ne se dédouble. Les fichiers arrivent par passes (1 image sur 16, puis 1 sur 8…) ; seules les images proches de la lecture restent décodées. Les étapes sont dans `index.html` : textes dans `[data-stage]`, début de chaque étape dans `data-step` (part du film, de 0 à 1). La longueur du défilement est la hauteur de `.film` dans `style.css`. Mouvement réduit : la salle finie, sans défilement. Au bout du film, une vidéo de 5 secondes (`assets/video/salle-hd.mp4`, `salle-portrait.mp4`) prend le relais en boucle : les sportifs continuent à s'entraîner.
- `assets/3d/blender/hangar_film.py` : **la scène Blender du film**, entièrement construite en code (hangar, chantier, réseaux, sols, machines, espace bien-être) et habillée des matières Poly Haven de `assets/3d/textures` (CC0). Un seul plan-séquence, de T = 0 à 239. `KEYS` règle la caméra, `front()` l'avancée du chantier, `waves()` les sols et les peintures, `sky()` la lumière. Le script est exclu de la mise en ligne.
- `assets/3d/blender/sportifs.py` : **les dix sportifs** (visage, peau, coiffure, tenue, mouvement en boucle). `LOOKS` règle leur allure, `MOVES` leurs mouvements ; leur place dans la salle est dans `people()` de `hangar_film.py`. Les corps (`assets/3d/sportifs/corps.npz`) viennent des données MakeHuman / MPFB2, licence CC0, et sont préparés par `tools/sportifs-corps.py`. La course, la marche et le squat sont de vrais mouvements captés (clips Mixamo de `assets/3d/models/anim`), préparés par `tools/sportifs-mouvements.py`.
- `assets/3d/blender/tissus.py` : simule les plis des vêtements. À relancer après tout changement de corps, de tenue ou de mouvement ; ses fichiers (`tissu_*.npz`) ne sont pas versionnés, et sans eux les vêtements restent lisses.
- `assets/js/hangar.js`, `world.js`, `zones.js`, le reste de `assets/video` et `assets/img/hangar` : anciens heros, plus appelés par la page.

### Recalculer le film

```
gltf-transform copy assets/3d/models/chantier/chariot.glb glb/chariot.glb      # décompresse le modèle
blender --background --factory-startup --python assets/3d/blender/tissus.py -- assets/3d/sportifs      # plis des vêtements
blender --background --factory-startup --python assets/3d/blender/hangar_film.py -- --gpu --glb glb --out hd --w 1920 --h 1080 --spp 128
blender --background --factory-startup --python assets/3d/blender/hangar_film.py -- --gpu --glb glb --out portrait --w 720 --h 1280 --spp 128
python3 tools/film-stable.py hd hd-stable                                      # calme le grain dans les ombres (idem portrait)
python3 tools/film-images.py hd-stable portrait-stable assets/img/film                       # PNG -> WebP
python3 tools/film-mouvement.py hd-stable portrait-stable assets/img/film/mouvement.json        # mouvement de caméra entre deux images (défilement sans image double)
python3 tools/film-boucle.py boucle-hd stable-hd                               # boucle finale : supprime le scintillement (idem portrait)
tools/film-boucle.sh stable-hd stable-portrait                                 # boucle finale -> MP4
```

`--boucle 150 --flou 2 --bande .40,.82` (portrait : `--bande .45,.69`) calcule à la place les 150 images de la boucle finale (5 s à 30 images par seconde, 2 poses moyennées par image pour le flou de mouvement, seule la bande où sont les sportifs est refaite) ; la première, une fois stabilisée, remplace l'image 470 du film pour un passage invisible. `--list 0,84,239` calcule seulement ces instants ; `--blend scene.blend` enregistre la scène avec toute l'animation, à parcourir dans Blender (images 1 à 240).

- `assets/js/main.js` : animations (GSAP + ScrollTrigger, défilement fluide Lenis), comparateurs avant/après, formulaire en 3 étapes
- `assets/vendor/` : bibliothèques embarquées (GSAP 3.15, Lenis 1.3)

## Aperçu local

```
python3 -m http.server 8000
```

puis ouvrir http://localhost:8000.

## Hébergement

Déployé sur Vercel (projet statique, aucun réglage de build). Chaque push sur `main` redéploie le site.

## À noter

Les photos et logos sont chargés depuis `ktgroupefr.com/lovable-uploads/`. Pour rendre le site autonome, copier ces fichiers dans `assets/img/` et remplacer les URL.
