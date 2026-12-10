#!/usr/bin/env bash
# Prépare l'animation du hero à partir des vidéos de transition (dans l'ordre).
# Usage : tools/hangar-video.sh 01-existant-chantier.mp4 02-chantier-finitions.mp4 03-finitions-salle.mp4
# Produit :
#   assets/video/hangar-hd.mp4 (1920 px, ordinateur) et hangar-sd.mp4 (1080 px, mobile),
#     + leurs copies inversées (-inverse.mp4) pour remonter en douceur ;
#   assets/img/hangar/f_0001.webp … (800 px, 6 i/s) : aperçu pendant le chargement et secours.
# Les vidéos sont enchaînées avec un fondu de 0,4 s (FONDU=…), ou un fondu par raccord
# (FONDUS="0.6 0.4 0.4 0.6"). Le script affiche data-stops et data-duration à reporter
# sur <section data-build> : un arrêt au début, à chaque raccord et à la fin.
set -euo pipefail
FONDU=${FONDU:-0.4}
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
# enchaînement avec fondus
inputs=(); filter=""; prev="n0"; off=0
n=$#; k=0
# chaque plan est mis au même format (1920×1080, 24 i/s) ; un plan en 720p est agrandi
# (lanczos) avec un léger renforcement de netteté
for v in "$@"; do
  inputs+=(-i "$v")
  hh=$(ffprobe -v error -select_streams v:0 -show_entries stream=height -of csv=p=0 "$v")
  sharp=""; if ((hh < 1080)); then sharp=",unsharp=5:5:0.8:3:3:0.3"; fi
  filter+="[$k:v]scale=1920:1080:flags=lanczos$sharp,setsar=1,fps=24,format=yuv420p[n$k];"; k=$((k+1))
done
read -ra fondus <<< "${FONDUS:-}"
stops="0"
for ((k=1; k<n; k++)); do
  d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "${!k}")
  f=${fondus[$((k-1))]:-$FONDU}
  off=$(echo "$off + $d - $f" | bc -l)
  filter+="[$prev][n$k]xfade=transition=fade:duration=$f:offset=$off[x$k];"; prev="x$k"
  # arrêt sur la dernière image nette du plan, juste avant le fondu (pas de double image)
  stops+=",$(printf '%.2f' "$(echo "$off - 0.05" | bc -l)")"
done
filter+="[$prev]format=yuv420p[v]"
ffmpeg -y -loglevel error "${inputs[@]}" -filter_complex "$filter" -map "[v]" -c:v libx264 -crf 12 -preset slow "$tmp/all.mp4"
mkdir -p assets/video assets/img/hangar; rm -f assets/img/hangar/f_*.webp
enc() { ffmpeg -y -loglevel error -i "$tmp/all.mp4" -vf "${3:-}scale=$1:-2:flags=lanczos" -c:v libx264 -preset slower -tune film -crf $( [[ $2 == *-sd* ]] && echo ${CRF_SD:-28} || echo ${CRF:-25} ) \
  -g 8 -keyint_min 8 -sc_threshold 0 -bf 0 -pix_fmt yuv420p -movflags +faststart -an "$2"; }
enc ${HD:-1920} assets/video/hangar-hd.mp4
enc ${SD:-1080} assets/video/hangar-sd.mp4
# copies inversées, lues quand on remonte la page
enc ${HD:-1920} assets/video/hangar-hd-inverse.mp4 reverse,
enc ${SD:-1080} assets/video/hangar-sd-inverse.mp4 reverse,
ffmpeg -loglevel error -i "$tmp/all.mp4" -vf "fps=6,scale=800:-2:flags=lanczos" -c:v libwebp -quality 55 -compression_level 6 assets/img/hangar/f_%04d.webp
total=$(ffprobe -v error -show_entries format=duration -of csv=p=0 assets/video/hangar-hd.mp4)
stops+=",$(printf '%.2f' "$(echo "$total - 0.1" | bc -l)")"
echo "OK. Sur <section data-build> :"
echo "  data-frames=\"$(ls assets/img/hangar/f_*.webp | wc -l)\" data-duration=\"$(printf '%.2f' "$total")\" data-stops=\"$stops\""
