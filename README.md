# KT Groupe Agencement — refonte immersive

Site vitrine statique (HTML, CSS, JS), sans étape de build.

- `index.html` : toutes les sections (hero immersif « hangar → salle de sport », réalisations avant/après, approche, méthode, garanties, FAQ, mission, contact)
- `assets/css/style.css` : design (palette du logo : ambre, rouge, bleu acier ; typos Bebas Neue + Inter)
- `assets/js/hangar.js` : animation du hero, pilotée au scroll. Un hangar abandonné dessiné en 3D (canvas) se transforme en 4 étapes : existant, chantier, finitions, ouverture. Les seuils des étapes sont en tête du fichier et dans les attributs `data-from` / `data-to` des textes.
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
