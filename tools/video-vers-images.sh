#!/usr/bin/env bash
# Convertit une ou plusieurs vidéos (dans l'ordre) en séquence d'images pour le hero.
# Usage : tools/video-vers-images.sh 01-existant-chantier.mp4 02-chantier-finitions.mp4 03-finitions-salle.mp4
# Résultat : assets/img/hangar/f_0001.webp … ; puis renseigner data-frames="N" sur <section data-build>.
set -euo pipefail
out=assets/img/hangar
mkdir -p "$out"; rm -f "$out"/f_*.webp
list=$(mktemp); for v in "$@"; do echo "file '$(realpath "$v")'" >> "$list"; done
ffmpeg -loglevel error -f concat -safe 0 -i "$list" -an -vf "fps=${FPS:-12},scale=${LARGEUR:-1024}:-2" -c:v libwebp -q:v ${QUALITE:-58} "$out/f_%04d.webp"
rm "$list"
echo "$(ls "$out"/f_*.webp | wc -l) images → ajouter data-frames=\"$(ls "$out"/f_*.webp | wc -l)\" data-frames-src=\"assets/img/hangar/f_{n}.webp\" sur la section .build"
