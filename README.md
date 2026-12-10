# KT Groupe Agencement — refonte immersive

Site vitrine statique (HTML, CSS, JS), sans étape de build.

- `index.html` : toutes les sections (hero immersif « hangar → salle de sport », réalisations avant/après, approche, méthode, garanties, FAQ, mission, contact)
- `assets/css/style.css` : design (palette du logo : ambre, rouge, bleu acier ; typos Bebas Neue + Inter)
- `assets/js/hangar.js` : animation du hero, pilotée au scroll, en 4 étapes (existant, chantier, finitions, ouverture). Elle lit au scroll une séquence d'images (`assets/img/hangar/f_0001.webp` …, 207 images) tirée de 3 vidéos de transition générées avec Higgsfield (hangar → chantier → finitions → salle), avec une pause sur chaque étape (tableau `SEQ` dans le fichier). Pour la remplacer : `tools/video-vers-images.sh video1.mp4 video2.mp4 …` puis mettre à jour `data-frames` dans `index.html`. Sans séquence, un plan dessiné en perspective sert de secours.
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
