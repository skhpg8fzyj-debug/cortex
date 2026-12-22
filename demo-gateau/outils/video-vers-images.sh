#!/bin/sh
# Remplace le gâteau 3D par une vraie vidéo : sh outils/video-vers-images.sh ma-video.mp4 [nombre d'images]
# Sortie : img/000.webp, 001.webp... (760 x 836). Reporter le nombre d'images dans NB, en haut du script d'index.html,
# puis ajuster FONDS, ENCRES et TEXTES aux nouveaux moments.
set -e
V="$1"; N="${2:-140}"; D=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$V")
cd "$(dirname "$0")/.." && mkdir -p img
case "$V" in /*) ;; *) V="$OLDPWD/$V";; esac
ffmpeg -v error -y -i "$V" -vf "fps=$N/$D,scale=760:836:force_original_aspect_ratio=increase,crop=760:836" -frames:v "$N" -start_number 0 -c:v libwebp -quality 78 img/%03d.webp
