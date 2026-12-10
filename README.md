# KT Groupe Agencement — refonte immersive

Site vitrine statique (HTML, CSS, JS), sans étape de build.

- `index.html` : toutes les sections (hero immersif « hangar → salle de sport », réalisations avant/après, approche, méthode, garanties, FAQ, mission, contact)
- `assets/css/style.css` : design (palette du logo : ambre, rouge, bleu acier ; typos Bebas Neue + Inter)
- `assets/js/hangar.js` : animation du hero, pilotée au scroll, en 4 étapes (existant, chantier, finitions, ouverture). Elle lit au scroll une vidéo 1080p (`assets/video/hangar-hd.mp4`, 1080 px de large sur mobile : `hangar-sd.mp4`) tirée de 3 vidéos de transition générées avec Higgsfield puis passées en 1080p (hangar → chantier → finitions → salle). La vidéo est lue (et non sautée image par image) jusqu'à la position du scroll, jusqu'à 2,5× pour suivre le scroll, en ralentissant à l'approche ; une copie inversée (`-inverse.mp4`) est lue quand on remonte. Les textes suivent l'image affichée. Courtes respirations sur chaque étape (tableau `SEQ`). Pendant le chargement, une séquence d'images légère (`assets/img/hangar/f_0001.webp` …) sert d'aperçu, avec un fondu entre images ; elle sert aussi de secours. Pour remplacer l'animation : `tools/hangar-video.sh video1.mp4 video2.mp4 …` puis mettre à jour `data-frames` dans `index.html`.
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
