# Sur Windows AVEC Internet : télécharge les wheels Linux pour une VM Ubuntu 22.04 SANS Internet.
#   powershell -File tools\prepare_offline_wheels.ps1   puis copier le dossier wheels\ sur la VM
$root = Split-Path -Parent $PSScriptRoot
py -3 -m pip download -r "$root\backend\requirements.txt" -d "$root\wheels" `
  --platform manylinux2014_x86_64 --platform manylinux_2_17_x86_64 --python-version 310 --only-binary=:all:
