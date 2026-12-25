#!/bin/sh
# Assemble la boucle de la salle finie : film-boucle.sh <images 16:9> <images portrait>
set -e
enc() { ffmpeg -v error -y -framerate 24 -i "$1/%03d.png" -vf "scale=$2:flags=lanczos:out_color_matrix=bt709:out_range=tv,format=yuv420p" -c:v libx264 -preset slower -crf "$4" -profile:v high -g 48 -colorspace bt709 -color_primaries bt709 -color_trc iec61966-2-1 -color_range tv -movflags +faststart -an "$3"; }
enc "$1" 1600:900 assets/video/salle-hd.mp4 23
enc "$2" 720:1280 assets/video/salle-portrait.mp4 24
