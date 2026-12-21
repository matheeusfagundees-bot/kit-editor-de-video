#!/bin/bash
# Mac: instala o ffmpeg (vídeo), o uv (Python) e a transcrição. Pode rodar de novo.
set -e
cd "$(dirname "$0")"
command -v brew >/dev/null || { echo "Instale antes o Homebrew: https://brew.sh"; exit 1; }
command -v ffmpeg >/dev/null || brew install ffmpeg
command -v uv >/dev/null || brew install uv
V="$HOME/.kit-editor/venv"
[ -x "$V/bin/python" ] || uv venv --python 3.12 "$V"
uv pip install --python "$V/bin/python" -r ferramentas/requirements.txt
"$V/bin/python" ferramentas/video.py checar
