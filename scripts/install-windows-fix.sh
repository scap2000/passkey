#!/usr/bin/env bash
set -euo pipefail

repo_dir=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo_dir"
boot_partition=$(readlink -f /dev/disk/by-label/RPI-RP2 2>/dev/null || true)
if [[ -z $boot_partition || ! -b $boot_partition ]]; then
  echo 'La Pico debe estar conectada en BOOTSEL (unidad RPI-RP2).' >&2
  exit 1
fi
boot_parent="/dev/$(lsblk -ndo PKNAME "$boot_partition")"
if ! udevadm info -q property -n "$boot_parent" | rg -q '^ID_SERIAL_SHORT=E0C9125B0D9B$'; then
  echo 'Número de serie BOOTSEL inesperado. No se flasheó nada.' >&2
  exit 1
fi

expected_hash=bbb2967e16581c65df589c11cf59cb3ff221c26a4b1e38e284228353be9032b6
uf2=firmware/pico_fido_pico_w_session_v8.0.uf2
if [[ $(sha256sum "$uf2" | cut -d ' ' -f 1) != "$expected_hash" ]]; then
  echo 'El UF2 no coincide con la revisión compilada. No se flasheó nada.' >&2
  exit 1
fi

shopt -s nullglob
backups=("$HOME"/Pico-Backups/unbroken-passkey-*.bin.gpg)
if ((${#backups[@]} == 0)); then
  echo 'Falta el respaldo cifrado actual. No se flasheó nada.' >&2
  exit 1
fi

if ! git diff --cached --quiet; then
  echo 'Hay cambios preparados en Git que este instalador no debe incluir. No se flasheó nada.' >&2
  exit 1
fi
git add README.md "$uf2" firmware/pico-w-session-sdk.patch \
  scripts/backup-current-pico.sh scripts/install-windows-fix.sh
if ! git diff --cached --quiet; then
  git commit -m 'Fix USB descriptor version for HID-only Pico W'
fi

mountpoint=$(findmnt -S "$boot_partition" -n -o TARGET || true)
if [[ -z $mountpoint ]]; then
  udisksctl mount -b "$boot_partition"
  mountpoint=$(findmnt -S "$boot_partition" -n -o TARGET)
fi
if [[ $(basename "$mountpoint") != RPI-RP2 ]]; then
  echo 'Punto de montaje inesperado. No se flasheó nada.' >&2
  exit 1
fi
cp "$uf2" "$mountpoint/"
sync
echo 'UF2 copiado. Esperá que la Pico se reinicie y comprobá Windows.'
