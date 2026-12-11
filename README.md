# KT Groupe Agencement — refonte immersive

Site vitrine statique (HTML, CSS, JS), sans étape de build.

- `index.html` : toutes les sections (hero immersif « hangar → salle de sport », réalisations avant/après, approche, méthode, garanties, FAQ, mission, contact)
- `assets/css/style.css` : design (palette du logo : ambre, rouge, bleu acier ; typos Bebas Neue + Inter)
- `assets/js/world.js` : **hero 3D** (Three.js, `assets/vendor/three`), qui suit le storyboard `docs/storyboard-homepage.html`. Scène construite en code, habillée de vraies matières photographiées (textures et éclairages HDR Poly Haven, licence CC0, dans `assets/3d/textures` et `assets/3d/hdr`) et peuplée de 15 adhérents animés (personnages et mouvements Mixamo, convertis en GLB dans `assets/3d/models` et `assets/3d/models/anim` ; la liste `CAST` dans le fichier dit qui fait quoi et où). Pendant les travaux, le chantier se remplit de vrais objets Poly Haven (`assets/3d/models/chantier`, géométrie compressée meshopt : clôture, barrières, groupe électrogène, poste à souder, projecteurs, échelles, sacs de ciment…), d'engins modélisés dans Blender (échafaudages, nacelle ciseaux, chariot élévateur, bennes, brouette ; le script `assets/3d/blender/engins.py` les régénère : `blender --background --python assets/3d/blender/engins.py -- <dossier>`, puis `gltf-transform meshopt`) et d'ouvriers casqués animés (Pete, Mixamo) ; les listes `SITE` et `CAST` donnent pour chacun sa place et sa phase (apparition, départ, trajet). Les FBX d'origine, lourds, restent hors du dépôt dans `assets/3d/mixamo`. Rendu réaliste : ombres douces du soleil, occlusion ambiante, ciel physique et reflets, reliefs des tôles et du béton, poutres en I, rayons de soleil par les trous du toit. Sur une machine lente, l’occlusion puis le halo et les ombres douces se coupent tout seuls. Les textes sont dans une colonne à droite, sans cadre, et la caméra décale le sujet vers la gauche. Déroulé : arrivée devant le hangar, ruine annotée, diagnostic laser, curage, structure (vieux panneaux qui partent, neufs qui descendent), réseaux en rayons X, lumière allumée (arches LED, sols par zone), équipement, vue maquette, puis visite des 7 univers avec leur panneau. La position dans l'histoire est `u` (0 → 16,8) ; les plages de chaque plan, les images clés de caméra (`K`) et les apparitions sont réglées dans le fichier, les textes et étiquettes dans `index.html` (`data-from`/`data-to`, `data-spot3="x,y,z"`). La 3D s'active si WebGL 2, écran de plus de 900 px et pas de mouvement réduit ; sinon le hero vidéo et la section Univers ci-dessous restent affichés. `?3d` force la 3D, `?no3d` la désactive.
- `assets/js/hangar.js` : animation du hero, pilotée au scroll, en 8 arrêts : arrivée devant le hangar, hangar vide, curage, structure, finitions, équipement, ouverture, puis visite de la salle en activité. Elle lit une vidéo de 52 s (`assets/video/hangar-hd.mp4` en 1920 px, `hangar-sd.mp4` en 1080 px sur mobile) faite de 7 plans Higgsfield (5 passés en 1080p par Higgsfield, 2 agrandis depuis le 720p par le script). Les plans de chantier sont ralentis 1,5× avec des images intermédiaires calculées (interpolation de mouvement), pour que toutes les scènes aient le même rythme. La vidéo est lue (et non sautée image par image) jusqu'à la position du scroll, à vitesse de croisière (`SPEED`, 2×), qui accélère jusqu'à `MAX_SPEED` (4×) quand le scroll prend de l'avance, avec un démarrage et un freinage progressifs ; une copie inversée (`-inverse.mp4`) est lue quand on remonte. Les arrêts sont donnés par `data-stops` (en secondes) sur la section, et chaque carte de texte par `data-at` (numéro de l'arrêt) ; les temps de pause et la longueur de scroll se règlent avec `HOLD` et `PER_SEC`. Une séquence d'images légère (`assets/img/hangar/f_0001.webp` …) sert d'aperçu et de secours. Pour remplacer l'animation : `FONDUS="0.6 0.4 0.4 0.6" tools/hangar-video.sh plan1.mp4 plan2.mp4 …`, puis reporter les valeurs affichées dans `index.html`.
- Annotations du hero : chaque `[data-spot]` (dans `.build__spots`) porte `data-at` (numéro de l'arrêt) et sa position `--x`/`--y` en % de l'écran ; `spot--l` place l'étiquette à gauche du point, `data-low` la masque sur mobile (sous la carte de texte).
- `assets/js/zones.js` : section « Univers » (`#univers`), juste après le hero. La page s'allume en entrant (fondu du noir), puis un plan de la salle en perspective (CSS 3D) se centre sur chacune des 7 zones (force, cardio, fonctionnel, cycling, combat, yoga, récupération) pendant que le panneau décrit disciplines et aménagements (sol, structure, ambiance). Zones : `[data-zone]` avec `--x --y --w --h` en % du plan ; textes : `[data-zinfo]` du même numéro.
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
