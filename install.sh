#!/usr/bin/env bash
# Installs EMILY on a Linux server or NAS with Docker and creates the command "emily-up".
#
#   sudo bash install.sh                  installs to /opt/emily
#   sudo bash install.sh --ziel /pfad     installs to another folder
#
# Can be run again at any time: an existing .env and all data (Docker volumes) stay as they are.
set -euo pipefail

BEFEHL=/usr/local/bin/emily-up

fehler() { echo "FEHLER: $*" >&2; exit 1; }

# question with a default; without a terminal the default is used
frage() {
  local antwort=""
  if [ -t 0 ]; then read -r -p "$1 [$2]: " antwort || true; fi
  echo "${antwort:-$2}"
}

belegt() { [ -n "$(ss -ltnH "sport = :$1")" ]; }

# first free port of the list
freier_port() {
  local p
  for p in "$@"; do belegt "$p" || { echo "$p"; return; }; done
  fehler "Keiner dieser Ports ist frei: $*"
}

port_fragen() {
  local p
  p=$(frage "$1" "$2")
  if ! [[ "$p" =~ ^[1-9][0-9]{0,4}$ ]] || [ "$p" -gt 65535 ]; then fehler "Kein gültiger Port: $p"; fi
  ! belegt "$p" || fehler "Port $p ist schon belegt."
  echo "$p"
}

setzen() { sed -i "s|^$1=.*|$1=$2|" "$3"; }

# sets a setting, also one that is missing or only commented out in the file
eintragen() {
  if grep -q "^$1=" "$3"; then setzen "$1" "$2" "$3"; else printf '%s=%s\n' "$1" "$2" >> "$3"; fi
}

# NVIDIA Jetson: speech recognition also on the graphics unit (docker-compose.jetson.yml).
# Also for an existing .env, but only once: a COMPOSE_FILE line means it was decided already.
jetson() {
  local env=$ZIEL/.env gid
  [ -e /etc/nv_tegra_release ] || return 0
  grep -q '^COMPOSE_FILE=' "$env" && return 0
  echo "== NVIDIA Jetson erkannt"
  if ! docker info --format '{{json .Runtimes}}' 2>/dev/null | grep -q nvidia; then
    echo "Die NVIDIA-Laufzeit für Docker fehlt, die Spracherkennung bleibt auf dem Prozessor."
    echo "Einrichten (README, Abschnitt „NVIDIA Jetson“), danach install.sh noch einmal starten:"
    echo "  sudo apt install -y nvidia-container-toolkit && sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker"
    return 0
  fi
  [ "$(frage "  Spracherkennung auch auf der Grafikeinheit? (j/n)" "j")" = "j" ] || {
    eintragen COMPOSE_FILE docker-compose.yml "$env"   # decided: processor only
    return 0
  }
  gid=$(stat -c %g /dev/nvmap 2>/dev/null || echo 44)
  eintragen COMPOSE_FILE docker-compose.yml:docker-compose.jetson.yml "$env"
  eintragen STT_MODELS_CUDA small,large-v3-turbo "$env"
  eintragen STT_MODEL small@cuda "$env"
  eintragen STT_GPU_GID "$gid" "$env"
  echo "Eingetragen. Der erste Bau dauert auf dem Jetson etwa eine Stunde (CTranslate2 mit CUDA)."
}

env_anlegen() {
  local ip namen https http app kerne neu
  ip=$(ip -4 route get 1.1.1.1 2>/dev/null | sed -n 's/.* src \([0-9.]*\).*/\1/p' | head -n 1)
  echo "Einstellungen (Enter übernimmt den Vorschlag):"
  ip=$(frage "  IP-Adresse dieses Servers im Heimnetz" "${ip:-127.0.0.1}")
  [[ "$ip" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] || fehler "Keine gültige IPv4-Adresse: $ip"
  namen=$(frage "  Weitere Namen, durch Leerzeichen getrennt (- = keine)" "-")
  [ "$namen" != "-" ] || namen=""
  [[ "$namen" =~ ^[A-Za-z0-9.\ -]*$ ]] || fehler "Ungültiger Name: $namen"
  https=$(freier_port 443 8543 8643 8743)
  https=$(port_fragen "  Port für HTTPS" "$https")
  http=$(freier_port 80 8081 8082 8083)
  http=$(port_fragen "  Port für HTTP (leitet auf HTTPS um)" "$http")
  app=$(freier_port 8080 8089 8090 8093)
  kerne=$(nproc)
  [ "$kerne" -le 4 ] || kerne=4

  # written to a temporary file first, so an abort never leaves a half-finished .env
  neu=$(mktemp "$ZIEL/.env.neu.XXXXXX")   # mode 600
  tr -d '\r' < "$ZIEL/.env.example" > "$neu"
  setzen EMILY_HOST_IP "$ip" "$neu"
  setzen EMILY_HOST_NAMES "$namen" "$neu"
  setzen HTTPS_PORT "$https" "$neu"
  setzen HTTP_PORT "$http" "$neu"
  setzen APP_PORT "$app" "$neu"
  setzen STT_THREADS "$kerne" "$neu"
  mv "$neu" "$ZIEL/.env"
}

main() {
  local quelle url
  quelle=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
  [ "$(id -u)" -eq 0 ] || exec sudo bash "$quelle/install.sh" "$@"

  ZIEL=/opt/emily
  while [ $# -gt 0 ]; do
    case "$1" in
      --ziel) [ $# -ge 2 ] || fehler "--ziel braucht einen Ordner."; ZIEL=$2; shift 2 ;;
      -h | --help) echo "Aufruf: sudo bash install.sh [--ziel /opt/emily]"; exit 0 ;;
      *) fehler "Unbekannte Option: $1" ;;
    esac
  done
  [[ "$ZIEL" =~ ^/[A-Za-z0-9._/-]+$ ]] || fehler "Bitte einen vollständigen Pfad ohne Leer- und Sonderzeichen angeben: $ZIEL"
  ZIEL=${ZIEL%/}

  echo "== Voraussetzungen prüfen"
  command -v git >/dev/null || fehler "git fehlt. Installieren mit: sudo apt install git"
  command -v ss >/dev/null || fehler "ss fehlt. Installieren mit: sudo apt install iproute2"
  command -v docker >/dev/null || fehler "Docker fehlt (openmediavault: Plugin openmediavault-compose)."
  docker compose version >/dev/null 2>&1 || fehler "Docker Compose fehlt (Plugin docker-compose-plugin)."
  docker info >/dev/null 2>&1 || fehler "Docker läuft nicht."

  echo "== Projektordner $ZIEL"
  if [ -d "$ZIEL/.git" ]; then
    echo "Schon vorhanden, bleibt."
  elif [ -e "$ZIEL" ] && [ -n "$(ls -A "$ZIEL")" ]; then
    fehler "$ZIEL ist nicht leer und kein Git-Repository. Bitte umbenennen oder --ziel benutzen."
  else
    # same source as this copy; a downloaded ZIP has no .git folder
    url=$(git -c safe.directory="$quelle" -C "$quelle" config --get remote.origin.url 2>/dev/null || true)
    git clone --branch main "${url:-https://github.com/thore81/emily.git}" "$ZIEL"
  fi
  [ -f "$ZIEL/linux/emily-up.sh" ] ||
    fehler "Der Stand in $ZIEL ist zu alt. Bitte: cd $ZIEL && sudo git switch main && sudo git pull"

  echo "== Einstellungen"
  if [ -f "$ZIEL/.env" ]; then
    echo "$ZIEL/.env ist vorhanden, bleibt."
  elif [ -f "$quelle/.env" ]; then
    install -m 600 "$quelle/.env" "$ZIEL/.env"
    echo "Aus $quelle/.env übernommen."
  else
    env_anlegen
  fi
  chmod 600 "$ZIEL/.env"
  jetson

  echo "== Befehl emily-up"
  # A small file in /usr/local/bin instead of an alias in .bashrc: works for every user and with sudo.
  printf '#!/bin/sh\n# created by EMILY install.sh\nexec bash "%s/linux/emily-up.sh" "$@"\n' "$ZIEL" > "$BEFEHL"
  chmod 755 "$BEFEHL"
  echo "$BEFEHL ist angelegt."

  echo
  exec "$BEFEHL"
}

main "$@"
