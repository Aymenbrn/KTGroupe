#!/usr/bin/env bash
# Prépare l'animation du hero à partir des vidéos de transition (dans l'ordre).
# Usage : tools/hangar-video.sh 01-existant-chantier.mp4 02-chantier-finitions.mp4 03-finitions-salle.mp4
# Produit :
#   assets/video/hangar-hd.mp4 (1600 px, ordinateur) et hangar-sd.mp4 (960 px, mobile),
#     + leurs copies inversées (-inverse.mp4) pour remonter en douceur ;
#   assets/img/hangar/f_0001.webp … (800 px, 6 i/s) : aperçu pendant le chargement et secours.
# Les vidéos sont enchaînées avec un fondu de 0,4 s (FONDU=…), ou un fondu par raccord
# (FONDUS="0.6 0.4 0.4 0.6"). Le script affiche data-stops et data-duration à reporter
# sur <section data-build> : un arrêt au début, à chaque raccord et à la fin.
set -euo pipefail
FONDU=${FONDU:-0.4}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
# enchaînement avec fondus
inputs=(); filter=""; prev="0:v"; off=0
n=$#
for v in "$@"; do inputs+=(-i "$v"); done
read -ra fondus <<< "${FONDUS:-}"
stops="0"
for ((k=1; k<n; k++)); do
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "${!k}")
  f=${fondus[$((k-1))]:-$FONDU}
  off=$(echo "$off + $d - $f" | bc -l)
  filter+="[$prev][$k:v]xfade=transition=fade:duration=$f:offset=$off[x$k];"; prev="x$k"
  stops+=",$(printf '%.2f' "$(echo "$off + $f / 2" | bc -l)")"
done
if ((n > 1)); then filter+="[$prev]format=yuv420p[v]"; else filter="[0:v]format=yuv420p[v]"; fi
ffmpeg -y -loglevel error "${inputs[@]}" -filter_complex "$filter" -map "[v]" -c:v libx264 -crf 12 -preset slow "$tmp/all.mp4"
mkdir -p assets/video assets/img/hangar; rm -f assets/img/hangar/f_*.webp
enc() { ffmpeg -y -loglevel error -i "$tmp/all.mp4" -vf "${3:-}scale=$1:-2:flags=lanczos" -c:v libx264 -preset slower -tune film -crf ${CRF:-27} \
  -g 8 -keyint_min 8 -sc_threshold 0 -bf 0 -pix_fmt yuv420p -movflags +faststart -an "$2"; }
enc 1600 assets/video/hangar-hd.mp4
enc 960 assets/video/hangar-sd.mp4
# copies inversées, lues quand on remonte la page
enc 1600 assets/video/hangar-hd-inverse.mp4 reverse,
enc 960 assets/video/hangar-sd-inverse.mp4 reverse,
ffmpeg -loglevel error -i "$tmp/all.mp4" -vf "fps=6,scale=800:-2:flags=lanczos" -c:v libwebp -quality 55 -compression_level 6 assets/img/hangar/f_%04d.webp
total=$(ffprobe -v error -show_entries format=duration -of csv=p=0 assets/video/hangar-hd.mp4)
stops+=",$(printf '%.2f' "$(echo "$total - 0.1" | bc -l)")"
echo "OK. Sur <section data-build> :"
echo "  data-frames=\"$(ls assets/img/hangar/f_*.webp | wc -l)\" data-duration=\"$(printf '%.2f' "$total")\" data-stops=\"$stops\""
