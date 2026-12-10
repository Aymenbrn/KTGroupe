# KT Groupe Agencement — refonte immersive

Site vitrine statique (HTML, CSS, JS), sans étape de build.

- `index.html` : toutes les sections (hero immersif « hangar → salle de sport », réalisations avant/après, approche, méthode, garanties, FAQ, mission, contact)
- `assets/css/style.css` : design (palette du logo : ambre, rouge, bleu acier ; typos Bebas Neue + Inter)
- `assets/js/hangar.js` : animation du hero, pilotée au scroll, en 8 arrêts : arrivée devant le hangar, hangar vide, curage, structure, finitions, équipement, ouverture, puis visite de la salle en activité. Elle lit une vidéo de 52 s (`assets/video/hangar-hd.mp4` en 1920 px, `hangar-sd.mp4` en 1080 px sur mobile) faite de 7 plans Higgsfield (5 passés en 1080p par Higgsfield, 2 agrandis depuis le 720p par le script). Les plans de chantier sont ralentis 1,5× avec des images intermédiaires calculées (interpolation de mouvement), pour que toutes les scènes aient le même rythme. La vidéo est lue (et non sautée image par image) jusqu'à la position du scroll, toujours à la même vitesse (`SPEED`), avec un démarrage et un freinage progressifs ; une copie inversée (`-inverse.mp4`) est lue quand on remonte. Les arrêts sont donnés par `data-stops` (en secondes) sur la section, et chaque carte de texte par `data-at` (numéro de l'arrêt) ; les temps de pause et la longueur de scroll se règlent avec `HOLD` et `PER_SEC`. Une séquence d'images légère (`assets/img/hangar/f_0001.webp` …) sert d'aperçu et de secours. Pour remplacer l'animation : `FONDUS="0.6 0.4 0.4 0.6" tools/hangar-video.sh plan1.mp4 plan2.mp4 …`, puis reporter les valeurs affichées dans `index.html`.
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
