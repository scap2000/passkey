#!/usr/bin/env bash
set -euo pipefail
umask 077

boot_partition=$(readlink -f /dev/disk/by-label/RPI-RP2 2>/dev/null || true)
if [[ -z $boot_partition || ! -b $boot_partition ]]; then
  echo 'Conectá la Pico a Ubuntu manteniendo BOOTSEL hasta que aparezca RPI-RP2.' >&2
  exit 1
fi
boot_parent="/dev/$(lsblk -ndo PKNAME "$boot_partition")"
if ! udevadm info -q property -n "$boot_parent" | rg -q '^ID_SERIAL_SHORT=E0C9125B0D9B$'; then
  echo 'La Pico en BOOTSEL no tiene el número de serie esperado. No se leyó la flash.' >&2
  exit 1
fi

picotool_bin=/tmp/passkey-backup/picotool/picotool
if [[ ! -x $picotool_bin ]]; then
  echo 'Falta el picotool v2.3.1 usado antes: /tmp/passkey-backup/picotool/picotool' >&2
  exit 1
fi

backup_dir="$HOME/Pico-Backups"
mkdir -p -m 700 "$backup_dir"
work_dir=$(mktemp -d /tmp/unbroken-passkey-backup.XXXXXXXX)
raw_file="$work_dir/flash.bin"
encrypted_file="$backup_dir/unbroken-passkey-$(date +%Y%m%d-%H%M%S).bin.gpg"
backup_verified=0
cleanup() {
  rm -f "$raw_file"
  rmdir "$work_dir" 2>/dev/null || true
  if [[ $backup_verified != 1 ]]; then
    rm -f "$encrypted_file"
  fi
}
trap cleanup EXIT

echo 'Ahora Ubuntu pedirá tu contraseña de sudo para leer la flash de la Pico.'
sudo "$picotool_bin" save -a -v "$raw_file" -t bin
sudo chown "$(id -u):$(id -g)" "$raw_file"
chmod 600 "$raw_file"
if [[ $(stat -c %s "$raw_file") != 2097152 ]]; then
  echo 'El respaldo no tiene 2 MiB. No se cifrará.' >&2
  exit 1
fi

echo 'GPG pedirá una frase de cifrado. Ingresala solo en el diálogo local.'
gpg --symmetric --cipher-algo AES256 --output "$encrypted_file" "$raw_file"
chmod 600 "$encrypted_file"
if ! gpg --decrypt "$encrypted_file" | cmp -s "$raw_file" -; then
  echo 'La copia cifrada no coincidió con la flash leída.' >&2
  exit 1
fi
backup_verified=1

echo "Respaldo cifrado verificado: $encrypted_file"
sha256sum "$encrypted_file"
