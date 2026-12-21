# Instala o ffmpeg (vídeo), o uv (Python) e a transcrição. Pode rodar de novo sem problema.
function Update-Caminho { $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) { winget install -e --id Gyan.FFmpeg --accept-source-agreements --accept-package-agreements }
if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { winget install -e --id astral-sh.uv --accept-source-agreements --accept-package-agreements }
Update-Caminho
$venv = "$env:LOCALAPPDATA\kit-editor\venv"
if (-not (Test-Path "$venv\Scripts\python.exe")) { uv venv --python 3.12 $venv }
uv pip install --python "$venv\Scripts\python.exe" -r "$PSScriptRoot\ferramentas\requirements.txt"
& "$venv\Scripts\python.exe" "$PSScriptRoot\ferramentas\video.py" checar
exit $LASTEXITCODE
