#!/usr/bin/env bash
# Updates EMILY and (re)starts it: git pull, build, back up the data, start, wait until it is healthy.
# install.sh creates the command "emily-up" in /usr/local/bin, which runs this file from the project
# folder. So a git pull also updates the command itself.
set -euo pipefail

# Backups contain the children's Lernstand, the PIN hash and the API key: readable for root only.
SICHERUNGEN=/var/backups/emily
BEHALTEN=20

fehler() { echo "FEHLER: $*" >&2; exit 1; }

# value of a setting in .env, or the default
wert() {
  local w
  w=$(sed -n "s/^$1=//p" .env | tail -n 1 | tr -d '\r')
  echo "${w:-$2}"
}

# "healthy", "unhealthy", "starting", or the plain state for a container without a health check
zustand() {
  local id
  id=$(docker compose ps -a -q "$1")
  [ -n "$id" ] || { echo fehlt; return; }
  docker inspect -f '{{if .State.Health}}{{.State.Health.Status}}{{else}}{{.State.Status}}{{end}}' "$id"
}

# commit the current image was built from, for the name of the backup
laufende_version() {
  local v=""
  if docker image inspect emily-app:latest >/dev/null 2>&1; then
    v=$(docker compose run --rm --no-deps -T --entrypoint cat app /app/version.json 2>/dev/null |
      sed -n 's/.*"commit": *"\([0-9a-f]\{7\}\).*/\1/p' | head -n 1) || true
  fi
  echo "${v:-unbekannt}"
}

# Saves the volume "data" while the app is stopped, so all files belong together.
sichern() {
  local ziel teil alte
  if ! docker volume inspect "${COMPOSE_PROJECT_NAME:-emily}_data" >/dev/null 2>&1; then
    echo "Noch keine Daten vorhanden."
    return
  fi
  mkdir -p "$SICHERUNGEN"
  chmod 700 "$SICHERUNGEN"
  ziel="$SICHERUNGEN/emily-daten-$(date +%Y-%m-%d-%H%M%S)-$1.tar.gz"
  teil=$(mktemp "$SICHERUNGEN/.teil.XXXXXX")   # mode 600
  docker compose stop app
  if ! docker compose run --rm --no-deps -T --entrypoint tar app -C /data -czf - . > "$teil" ||
    ! tar -tzf "$teil" >/dev/null; then
    rm -f "$teil"
    docker compose start app || true
    fehler "Die Sicherung ist fehlgeschlagen. Das Update wurde nicht gestartet, die bisherige Version läuft weiter."
  fi
  mv "$teil" "$ziel"
  echo "$ziel"
  # the names sort by date; keep the newest ones
  alte=("$SICHERUNGEN"/emily-daten-*.tar.gz)
  if [ "${#alte[@]}" -gt "$BEHALTEN" ]; then
    rm -f -- "${alte[@]:0:${#alte[@]}-BEHALTEN}"
  fi
}

warten() {
  local dienst stand ende=$((SECONDS + 600))
  for dienst in app stt tts caddy; do
    while true; do
      stand=$(zustand "$dienst")
      case "$stand" in healthy | running) echo "  $dienst: bereit"; break ;; esac
      if [ "$SECONDS" -ge "$ende" ]; then
        docker compose logs --tail 20 "$dienst" >&2
        fehler "$dienst ist nach 10 Minuten nicht bereit (Zustand: $stand)."
      fi
      sleep 3
    done
  done
}

# Everything runs inside a function: bash has read the whole file before git pull may replace it.
main() {
  local ordner port vorher nachher version
  ordner=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
  [ "$(id -u)" -eq 0 ] || exec sudo bash "$ordner/linux/emily-up.sh" "$@"
  cd "$ordner"
  [ -f .env ] || fehler "$ordner/.env fehlt. Bitte zuerst: sudo bash $ordner/install.sh"

  # The folder may belong to another user than root.
  git() { command git -c safe.directory="$ordner" "$@"; }
  git symbolic-ref -q HEAD >/dev/null ||
    fehler "EMILY steht fest auf einer Version, nicht auf einem Zweig. Zum Aktualisieren: cd $ordner && sudo git switch main"

  echo "== Neue Version holen"
  vorher=$(git rev-parse HEAD)
  git pull --ff-only || fehler "git pull ist fehlgeschlagen. EMILY läuft unverändert weiter."
  nachher=$(git rev-parse HEAD)
  [ "$vorher" = "$nachher" ] || git --no-pager log --oneline "$vorher..$nachher"

  echo "== Bauen"
  version=$(laufende_version)   # before the build replaces the image
  docker compose build || fehler "Bauen ist fehlgeschlagen, siehe oben. Die bisherige Version läuft weiter."

  echo "== Daten sichern"
  sichern "$version"

  echo "== Starten"
  docker compose up -d || fehler "Starten ist fehlgeschlagen, siehe oben."

  echo "== Warten, bis alles bereit ist"
  warten

  port=$(wert HTTPS_PORT 443)
  [ "$port" = 443 ] && port="" || port=":$port"
  echo
  echo "EMILY läuft: $(git describe --tags --always)"
  echo "  Kinderseite:   https://$(wert EMILY_HOST_IP 127.0.0.1)$port/emily/"
  echo "  Elternbereich: https://$(wert EMILY_HOST_IP 127.0.0.1)$port/emily/eltern"
  exit 0
}

main "$@"
