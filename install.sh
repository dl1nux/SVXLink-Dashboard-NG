#!/usr/bin/env bash
set -Eeuo pipefail
umask 022
APP=/opt/svxlink-dashboard
REPO=https://github.com/dl1nux/SVXLink-Dashboard-NG.git
SVC=svxlink-dashboard
PTY=svxlink-pty
ETC=/etc/svxlink-dashboard
DATA=/var/lib/svxlink-dashboard
BACKUPS=/var/backups/svxlink-dashboard-installer
CHECK=0
for arg in "$@"; do case "$arg" in --check) CHECK=1;; --help|-h) echo "sudo bash install.sh [--check]"; exit 0;; *) echo "Unknown option: $arg" >&2; exit 2;; esac; done
fail(){ echo "[FEHLER] $*" >&2; exit 1; }
log(){ echo; echo "[Dashboard] $*"; }
[[ $EUID -eq 0 ]] || fail "Bitte mit sudo starten."
[[ -r /etc/os-release ]] || fail "/etc/os-release fehlt."
. /etc/os-release
[[ "$ID" == raspbian || "$ID" == debian ]] || fail "Nur Raspberry Pi OS/Debian wird unterstützt."
[[ -d /run/systemd/system ]] || fail "systemd ist nicht aktiv."
if [[ $CHECK -eq 1 ]]; then
 echo "Prüfmodus – keine Änderungen."
 for c in git python3 apache2ctl a2enmod a2ensite visudo; do command -v "$c" >/dev/null && echo "OK $c" || echo "FEHLT $c"; done
 [[ -f /etc/svxlink/svxlink.conf ]] && echo "OK SVXLink-Konfiguration" || echo "HINWEIS: SVXLink-Konfiguration fehlt am Standardpfad"
 exit 0
fi
USER="${SUDO_USER:-}"
[[ -n "$USER" && "$USER" != root && "$USER" != "$SVC" ]] || fail "Bitte aus einem normalen Benutzerkonto mit sudo starten."
id "$USER" >/dev/null 2>&1 || fail "Benutzer $USER nicht gefunden."
id svxlink >/dev/null 2>&1 || fail "Der SVXLink-Systembenutzer svxlink fehlt. Bitte zuerst SVXLink installieren."
systemctl list-unit-files svxlink.service --no-legend 2>/dev/null | grep -q '^svxlink.service' || fail "svxlink.service fehlt. Bitte zuerst SVXLink installieren bzw. den Service-Namen prüfen."
log "Installiere benötigte Pakete."
export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y git python3 python3-venv python3-pip apache2 sudo
getent group "$PTY" >/dev/null || groupadd --system "$PTY"
getent group "$SVC" >/dev/null || groupadd --system "$SVC"
id "$SVC" >/dev/null 2>&1 || useradd --system --gid "$SVC" --home "$APP" --shell /usr/sbin/nologin "$SVC"
usermod -aG "$PTY" "$SVC"
if [[ ! -e "$APP" ]]; then
 install -d -o "$USER" -g "$SVC" -m 2750 "$APP"
elif [[ ! -d "$APP" ]]; then
 fail "$APP existiert, ist aber kein Verzeichnis."
elif [[ -z "$(find "$APP" -mindepth 1 -maxdepth 1 -print -quit)" ]]; then
 chown "$USER":"$SVC" "$APP"
 chmod 2750 "$APP"
fi
install -d -o root -g "$SVC" -m 0750 "$ETC"
install -d -o "$SVC" -g "$SVC" -m 0750 "$DATA"
install -d -o root -g root -m 0700 "$BACKUPS"

if [[ -d "$APP/.git" ]]; then
 [[ "$(stat -c %U "$APP")" == "$USER" ]] || fail "$APP muss $USER gehören."
 REMOTE="$(runuser -u "$USER" -- git -C "$APP" remote get-url origin)"
 [[ "$REMOTE" == "$REPO" || "$REMOTE" == "https://github.com/dl1nux/SVXLink-Dashboard-NG" ]] || fail "Falsche Git-Remote: $REMOTE"
 [[ "$(runuser -u "$USER" -- git -C "$APP" branch --show-current)" == main ]] || fail "Das Repository muss auf Branch main stehen."
 [[ -z "$(runuser -u "$USER" -- git -C "$APP" status --porcelain)" ]] || fail "Lokale Git-Änderungen gefunden. Bitte sichern; nichts überschrieben."
else
 [[ -z "$(find "$APP" -mindepth 1 -maxdepth 1 -print -quit)" ]] || fail "$APP ist belegt, aber kein passendes Git-Repository."
 SOURCE_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
 if [[ -d "$SOURCE_DIR/.git" ]]; then
  SOURCE_REMOTE="$(runuser -u "$USER" -- git -C "$SOURCE_DIR" remote get-url origin 2>/dev/null || true)"
  SOURCE_BRANCH="$(runuser -u "$USER" -- git -C "$SOURCE_DIR" branch --show-current 2>/dev/null || true)"
  [[ "$SOURCE_REMOTE" == "$REPO" || "$SOURCE_REMOTE" == "https://github.com/dl1nux/SVXLink-Dashboard-NG" ]] || fail "Das Quellverzeichnis hat eine andere Git-Remote-Adresse."
  [[ "$SOURCE_BRANCH" == main ]] || fail "Das Quellverzeichnis muss auf Branch main stehen."
  [[ -z "$(runuser -u "$USER" -- git -C "$SOURCE_DIR" status --porcelain)" ]] || fail "Das Quellverzeichnis enthält lokale Änderungen."
  log "Übernehme das bereits geklonte Repository lokal nach $APP."
  runuser -u "$USER" -- git clone --local --branch main "$SOURCE_DIR" "$APP"
  runuser -u "$USER" -- git -C "$APP" remote set-url origin "$REPO"
 else
  log "Klone Repository nach $APP."
  runuser -u "$USER" -- git clone --branch main "$REPO" "$APP"
 fi
fi
[[ -f "$APP/app.py" && -f "$APP/requirements.txt" ]] || fail "Repository unvollständig."
if [[ ! -x "$APP/venv/bin/python" ]]; then runuser -u "$USER" -- python3 -m venv "$APP/venv"; fi
runuser -u "$USER" -- "$APP/venv/bin/pip" install --upgrade pip
runuser -u "$USER" -- "$APP/venv/bin/pip" install -r "$APP/requirements.txt"

backup_install(){
 local src="$1" dst="$2" mode="$3" stamp parent
 if [[ -e "$dst" ]] && ! cmp -s "$src" "$dst"; then
  stamp="$(date +%Y%m%d-%H%M%S)"; parent="$BACKUPS$(dirname "$dst")"
  install -d -o root -g root -m 0700 "$parent"
  cp -a "$dst" "$parent/$(basename "$dst").$stamp"
  log "Backup erstellt: $parent/$(basename "$dst").$stamp"
 fi
 if [[ ! -e "$dst" ]] || ! cmp -s "$src" "$dst"; then install -D -o root -g root -m "$mode" "$src" "$dst"; fi
}
if [[ ! -e "$ETC/config.yaml" ]]; then install -o root -g "$SVC" -m 0640 "$APP/config.example.yaml" "$ETC/config.yaml"; else log "config.yaml bleibt erhalten."; fi
chown root:"$SVC" "$ETC/config.yaml"
chmod 0640 "$ETC/config.yaml"
if [[ ! -e "$ETC/auth.env" ]]; then
 [[ -t 0 ]] || fail "Admin-Passwort muss interaktiv eingegeben werden."
 read -r -p "Admin-Benutzer [admin]: " ADMIN_USER
 ADMIN_USER="${ADMIN_USER:-admin}"
 [[ "$ADMIN_USER" =~ ^[A-Za-z0-9_.-]{1,40}$ ]] || fail "Ungültiger Benutzername."
 while :; do
  read -r -s -p "Admin-Passwort (mind. 8 Zeichen, Buchstaben/Ziffern und . _ ! @ # % + = : -): " PASS; echo
  read -r -s -p "Wiederholen: " PASS2; echo
  [[ "$PASS" == "$PASS2" ]] || { echo "Passwörter stimmen nicht überein."; continue; }
  [[ "$PASS" =~ ^[A-Za-z0-9._!@#%+=:-]{8,}$ ]] || { echo "Passwortformat/Länge ungültig."; continue; }
  break
 done
 install -o root -g "$SVC" -m 0640 /dev/null "$ETC/auth.env"
 printf 'DASHBOARD_ADMIN_USER=%s\nDASHBOARD_ADMIN_PASSWORD=%s\n' "$ADMIN_USER" "$PASS" > "$ETC/auth.env"
 chown root:"$SVC" "$ETC/auth.env"; chmod 0640 "$ETC/auth.env"; unset PASS PASS2
else log "auth.env bleibt erhalten."; fi
chown root:"$SVC" "$ETC/auth.env"
chmod 0640 "$ETC/auth.env"

SERVER_DEFAULT=hotspot
if [[ -f /etc/apache2/sites-available/svxlink-dashboard.conf ]]; then
 SERVER_DEFAULT="$(awk '/^[[:space:]]*ServerName[[:space:]]+/ {print $2; exit}' /etc/apache2/sites-available/svxlink-dashboard.conf)"
 SERVER_DEFAULT="${SERVER_DEFAULT:-hotspot}"
fi
SERVER="$SERVER_DEFAULT"
if [[ -t 0 ]]; then read -r -p "Apache-ServerName [$SERVER_DEFAULT]: " answer; SERVER="${answer:-$SERVER_DEFAULT}"; fi
[[ "$SERVER" =~ ^[A-Za-z0-9][A-Za-z0-9.-]*$ ]] || fail "Ungültiger ServerName."
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
sed "s/^ ServerName hotspot$/ ServerName $SERVER/" "$APP/deploy/apache-svxlink-dashboard.conf" > "$TMP/apache.conf"
backup_install "$APP/deploy/svxlink-dashboard.service" /etc/systemd/system/svxlink-dashboard.service 0644
backup_install "$TMP/apache.conf" /etc/apache2/sites-available/svxlink-dashboard.conf 0644
backup_install "$APP/deploy/svxlink-dtmf-tmpfiles.conf" /etc/tmpfiles.d/svxlink-dtmf.conf 0644
install -d -o root -g root -m 0755 /etc/systemd/system/svxlink.service.d
backup_install "$APP/deploy/svxlink-dtmf-pty.conf" /etc/systemd/system/svxlink.service.d/dtmf-pty.conf 0644
backup_install "$APP/deploy/svxlink-dtmf-pty-cleanup" /usr/local/sbin/svxlink-dtmf-pty-cleanup 0755
backup_install "$APP/deploy/svxlink-dtmf-pty-permissions" /usr/local/sbin/svxlink-dtmf-pty-permissions 0755
backup_install "$APP/deploy/svxlink-dashboard-update" /usr/local/sbin/svxlink-dashboard-update 0755
backup_install "$APP/deploy/svxlink-dashboard-restart" /usr/local/sbin/svxlink-dashboard-restart 0755
backup_install "$APP/deploy/svxlink-system-update" /usr/local/sbin/svxlink-system-update 0755
# Enforce the exact permissions even when an identical destination file already exists.
install -o root -g root -m 0755 "$APP/deploy/svxlink-system-update" /usr/local/sbin/svxlink-system-update
[[ -f /usr/local/sbin/svxlink-system-update && -x /usr/local/sbin/svxlink-system-update ]] || fail "Systemupdate-Skript konnte nicht korrekt nach /usr/local/sbin installiert werden."
[[ "$(stat -c '%U:%G:%a' /usr/local/sbin/svxlink-system-update)" == "root:root:755" ]] || fail "Falsche Berechtigungen für /usr/local/sbin/svxlink-system-update."
log "Systemupdate-Skript ist unter /usr/local/sbin/svxlink-system-update installiert."
install -o root -g root -m 0440 "$APP/deploy/sudoers-svxlink-dashboard" "$TMP/sudoers"
visudo -cf "$TMP/sudoers" >/dev/null || fail "sudoers-Vorlage fehlerhaft."
backup_install "$TMP/sudoers" /etc/sudoers.d/svxlink-dashboard 0440
visudo -cf /etc/sudoers.d/svxlink-dashboard >/dev/null || fail "Installierte sudoers-Datei fehlerhaft."
a2enmod proxy proxy_http headers >/dev/null
a2ensite svxlink-dashboard >/dev/null
systemd-tmpfiles --create /etc/tmpfiles.d/svxlink-dtmf.conf
systemctl daemon-reload
apache2ctl configtest || fail "Apache-Konfiguration fehlerhaft; Apache wurde nicht neu geladen."
systemctl enable --now "$SVC"
systemctl reload apache2
[[ ! -f /etc/svxlink/svxlink.conf ]] || runuser -u "$SVC" -- test -r /etc/svxlink/svxlink.conf || echo "WARNUNG: SVXLink-Konfiguration nicht lesbar für $SVC."
[[ ! -d /var/log/svxlink ]] || runuser -u "$SVC" -- test -r /var/log/svxlink || echo "WARNUNG: Logverzeichnis nicht lesbar für $SVC."
sleep 2
systemctl is-active --quiet "$SVC" && echo "Dashboard-Dienst läuft." || echo "WARNUNG: journalctl -u $SVC -n 50 prüfen."
python3 - <<'PY'
import urllib.request
try:
    with urllib.request.urlopen("http://127.0.0.1:8765/api/status", timeout=4) as r:
        print("Backend erreichbar." if r.status == 200 else "WARNUNG: HTTP-Status", r.status)
except Exception as e:
    print("WARNUNG: Backend-Prüfung fehlgeschlagen:", e)
PY
cat <<EOF

Installation abgeschlossen.
Dashboard: http://$SERVER/  (oder http://<IP-des-Raspberry-Pi>/)
Admin:     http://$SERVER/admin

DTMF: Im aktiven Logic-Abschnitt von /etc/svxlink/svxlink.conf setzen:
DTMF_CTRL_PTY=/run/svxlink-dtmf/dtmf_ctrl
Danach SVXLink neu starten: sudo systemctl restart svxlink

Konfiguration/Zugangsdaten: $ETC
Laufzeitdaten: $DATA
Backups geänderter Systemdateien: $BACKUPS
Andere Apache-Sites und /etc/svxlink/svxlink.conf werden nicht automatisch verändert.
EOF
