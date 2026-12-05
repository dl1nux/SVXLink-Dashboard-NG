# SVXLink Dashboard NG

PHP-freies Dashboard für SVXLink auf Raspberry Pi OS (erster Preview-Stand).

## Enthalten
- Read-only-Auswertung von `svxlink.conf`
- Logfile-Tail mit Ereignis-Feed, Heard-Liste (Zeit, Rufzeichen, TG, TG-Name) und einfacher EchoLink-Erkennung
- Talkgroup-Verzeichnis mit Admin-Import der aktuellen offiziellen Liste von `https://dashboard.fm-funknetz.de/tgdb.php`
- Eigene Talkgroups separat gespeichert; sie bleiben bei offiziellen Updates erhalten und überschreiben bei gleicher ID den offiziellen Namen
- Talkgroup-Auswahl erzeugt `*{Prefix}{TG}#`; Prefix in YAML konfigurierbar
- Manuelle DTMF-Eingabe, Schnellwahltasten, CPU/RAM/Pi-Modell/OS/Architektur
- Basic-authentifizierter Adminbereich für feste Systemaktionen

> **Preview:** SVXLink-Logmeldungen variieren zwischen Versionen/Modulen. Heard- und EchoLink-Erkennung sind generische Startregeln und müssen mit einem echten Logfile validiert werden. Der DTMF-PTY-Pfad und die Rechte sind installationsabhängig.

## Installation

Zusätzliche Raspberry-Pi-OS-Pakete:
```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip apache2
sudo a2enmod proxy proxy_http headers
sudo useradd --system --home /opt/svxlink-dashboard --shell /usr/sbin/nologin svxlink-dashboard
sudo install -d -o pi -g svxlink-dashboard -m 2750 /opt/svxlink-dashboard
sudo install -d -m 0750 -o root -g svxlink-dashboard /etc/svxlink-dashboard
sudo install -d -m 0750 -o svxlink-dashboard -g svxlink-dashboard /var/lib/svxlink-dashboard
```

Die folgenden Git- und Python-Befehle als Benutzer `pi` ausführen (oder `pi` durch deinen normalen Linux-Benutzernamen ersetzen). Das Zielverzeichnis ist bereits leer angelegt. Repository klonen:
```bash
git clone https://github.com/dl1nux/SVXLink-Dashboard-NG.git /opt/svxlink-dashboard
```
Danach im Projektverzeichnis bleiben (`cd /opt/svxlink-dashboard`):
```bash
python3 -m venv /opt/svxlink-dashboard/venv
/opt/svxlink-dashboard/venv/bin/pip install -r /opt/svxlink-dashboard/requirements.txt
sudo cp /opt/svxlink-dashboard/config.example.yaml /etc/svxlink-dashboard/config.yaml
sudo chown root:svxlink-dashboard /etc/svxlink-dashboard/config.yaml
sudo chmod 640 /etc/svxlink-dashboard/config.yaml
```

Admin-Zugangsdaten separat in `/etc/svxlink-dashboard/auth.env` hinterlegen (niemals committen):
```bash
sudo install -o root -g svxlink-dashboard -m 0640 /dev/null /etc/svxlink-dashboard/auth.env
sudo nano /etc/svxlink-dashboard/auth.env
```
Inhalt:
```ini
DASHBOARD_ADMIN_USER=admin
DASHBOARD_ADMIN_PASSWORD=LANGES_EIGENES_PASSWORT
```

### Rechte und Dienste

**Apache bleibt beim Raspberry-Pi-OS-Standardbenutzer `www-data`.** Apache dient hier nur als Reverse Proxy zu FastAPI auf `127.0.0.1:8765`; er liest weder SVXLink-Konfiguration noch Logdateien und benötigt keinen Zugriff auf die DTMF-PTY. Stelle Apache daher nicht auf den Benutzer `svxlink` um und füge `www-data` auch nicht zur SVXLink-Gruppe hinzu.

Prüfe bei einer bestehenden Installation die Apache-Benutzereinstellung:
```bash
grep -E '^export APACHE_RUN_(USER|GROUP)=' /etc/apache2/envvars
```
Auf Raspberry Pi OS sollten dort normalerweise `www-data` und `www-data` stehen. Falls für die frühere Dashboard-Version `svxlink` eingetragen wurde, ändere die beiden Werte in `/etc/apache2/envvars` wieder auf:
```bash
export APACHE_RUN_USER=www-data
export APACHE_RUN_GROUP=www-data
```
Anschließend:
```bash
sudo apache2ctl configtest
sudo systemctl restart apache2
```

Der **Backend-Dienst** `svxlink-dashboard` benötigt Leserechte auf die konfigurierte SVXLink-Konfiguration und das Logfile sowie Schreibrechte auf die DTMF-PTY. Gib diese Rechte ausschließlich diesem Backend-Benutzer, beispielsweise über eine passende, installationsabhängige Gruppenmitgliedschaft oder gezielte ACLs. Prüfe die tatsächlichen Eigentümer und Rechte mit `namei -l /etc/svxlink/svxlink.conf` beziehungsweise für deinen konfigurierten Log- und PTY-Pfad. Apache selbst benötigt diese Rechte nicht.

Die Datei `deploy/sudoers-svxlink-dashboard` ist ein eng begrenztes Beispiel für die drei Systemaktionen. Vor Verwendung Service-Namen und Programmpfade prüfen, bei Bedarf anpassen, nach `/etc/sudoers.d/` installieren und mit `visudo -cf` validieren. Die Datei erlaubt absichtlich nur festgelegte Befehle; keine pauschalen Shell-Rechte vergeben.

systemd-Unit und Apache-vHost installieren:
```bash
sudo cp /opt/svxlink-dashboard/deploy/svxlink-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now svxlink-dashboard
sudo cp /opt/svxlink-dashboard/deploy/apache-svxlink-dashboard.conf /etc/apache2/sites-available/svxlink-dashboard.conf
sudo nano /etc/apache2/sites-available/svxlink-dashboard.conf
```
In der Datei muss ein passender ServerName stehen (z. B. `hotspot` oder der lokale DNS-Name). Der Inhalt soll so aussehen:
```apache
<VirtualHost *:80>
    ServerName hotspot
    ProxyPreserveHost On
    ProxyPass / http://127.0.0.1:8765/
    ProxyPassReverse / http://127.0.0.1:8765/
    ErrorLog ${APACHE_LOG_DIR}/svxlink-dashboard-error.log
    CustomLog ${APACHE_LOG_DIR}/svxlink-dashboard-access.log combined
</VirtualHost>
```
Dann Standardseite deaktivieren, Dashboard aktivieren und Apache prüfen:
```bash
sudo a2dissite 000-default.conf
sudo a2ensite svxlink-dashboard
sudo apache2ctl configtest
sudo systemctl reload apache2
```
Dashboard: `http://<raspberry-pi-ip>/`. Unterseiten: `/talkgroups` (Talkgroups), `/dtmf` (DTMF) und `/admin` (Administration). Die URLs sind bewusst endungsfrei und werden direkt vom Python-Backend bedient. Die Endungen sind nur URL-Pfade; das Dashboard bleibt vollständig Python-basiert. HTTPS wird dringend empfohlen, insbesondere bei Zugriff außerhalb eines vertrauenswürdigen LAN.

## Dashboard aktualisieren

Das Repository wird vom Linux-Benutzer `pi` gepflegt (wenn dein Benutzer anders heißt, `pi` in den Befehlen durch deinen tatsächlichen Benutzernamen ersetzen); der Dienst läuft weiterhin getrennt als `svxlink-dashboard`. Damit Updates per Git ohne `sudo` möglich sind, müssen die Projektdateien dem Benutzer `pi` und der Gruppe `svxlink-dashboard` gehören. Die Gruppe erhält Leserechte, aber keine Schreibrechte.

Bei einer bestehenden Installation einmalig ausführen:

```bash
sudo chown -R pi:svxlink-dashboard /opt/svxlink-dashboard
sudo chmod -R u+rwX,g+rX,o-rwx /opt/svxlink-dashboard
sudo find /opt/svxlink-dashboard -type d -exec chmod g+s {} +
git config --global --add safe.directory /opt/svxlink-dashboard
```

Danach Updates als Benutzer `pi` und **ohne `sudo`** einspielen:

```bash
cd /opt/svxlink-dashboard
git pull
sudo systemctl restart svxlink-dashboard
```

Falls Git meldet, dass `.git/FETCH_HEAD` nicht geschrieben werden kann, stimmen die Eigentümer-/Schreibrechte des Repositorys noch nicht. Den oben gezeigten `chown`- und `chmod`-Block erneut ausführen. Nicht `sudo git pull` verwenden: `root` hat eine separate Git-Konfiguration und benötigt eine eigene `safe.directory`-Freigabe.

Wichtig: **Keinen pauschalen `chmod 640` auf alle Dateien anwenden.** Das entfernt Ausführungsrechte von `venv/bin/uvicorn` und anderen Programmen und führt zum systemd-Fehler `203/EXEC`. Verwende zur Reparatur ausschließlich `sudo chmod -R u+rwX,g+rX,o-rwx /opt/svxlink-dashboard`; dieser Modus erhält vorhandene Ausführungsrechte. Die Rechteänderung betrifft ausschließlich das Programmverzeichnis. Die Laufzeitdaten und Zugangsdaten bleiben getrennt:
- Konfiguration und Zugangsdaten: `/etc/svxlink-dashboard/`
- Talkgroup-Daten: `/var/lib/svxlink-dashboard/`

Diese Verzeichnisse bei Updates nicht löschen oder durch den Git-Checkout ersetzen. Nach Updates mit geänderten Abhängigkeiten (z. B. `requirements.txt`) zusätzlich die dokumentierten Installationsschritte für Python-Pakete ausführen.

### Installation vollständig abschließen
Vor dem ersten Start die Berechtigungen auf die tatsächlich verwendeten SVXLink-Dateien abstimmen. Der Backend-Benutzer `svxlink-dashboard` benötigt Leserechte auf `/etc/svxlink/svxlink.conf` und das konfigurierte Logfile sowie Schreibrechte auf die Control-PTY. Beispielhaft kann eine gemeinsame Gruppe verwendet werden; die konkreten Gruppen- und PTY-Rechte hängen von der SVXLink-Installation ab. Nicht pauschal Apache oder `www-data` Zugriff geben.

Die sudoers-Datei für Systemaktionen nur installieren, wenn diese Aktionen gewünscht sind:
```bash
sudo visudo -cf /opt/svxlink-dashboard/deploy/sudoers-svxlink-dashboard
sudo install -o root -g root -m 0440 /opt/svxlink-dashboard/deploy/sudoers-svxlink-dashboard /etc/sudoers.d/svxlink-dashboard
sudo visudo -cf /etc/sudoers.d/svxlink-dashboard
```
Prüfe, ob die in der Datei verwendeten Programmpfade (`/bin/systemctl`, `/sbin/reboot`, `/sbin/shutdown`) auf deinem Raspberry Pi existieren. Bei abweichenden Pfaden Datei anpassen und erneut mit `visudo` prüfen.

## Konfiguration
Alle installationsabhängigen Werte liegen in `/etc/svxlink-dashboard/config.yaml`. `config.example.yaml` enthält die Standardwerte:
- `svxlink.config_file`: Pfad zur nur lesend verwendeten `svxlink.conf`
- `svxlink.log_file`: Logdatei oder Logverzeichnis
- `svxlink.service_name`: systemd-Service
- `dtmf.control_pty`: SVXLink-Control-PTY; `auto` liest `DTMF_CTRL_PTY` aus den unter `GLOBAL/LOGICS` konfigurierten Logics, ein absoluter Pfad überschreibt die automatische Ermittlung
- `dtmf.talkgroup.prefix`: DTMF-Prefix (z. B. `91`)
- `dtmf.quick_buttons`: frei belegbare Schnellwahltasten auf der DTMF-Seite (Beschriftung und DTMF-Code)
- `talkgroups.official_file`: lokal gespeicherte offizielle Talkgroup-Liste
- `talkgroups.custom_file`: separat gespeicherte eigene Talkgroups
- `talkgroups.metadata_file`: Zeitpunkt und Ergebnis des letzten erfolgreichen Imports

### Schnellwahltasten konfigurieren
Die Schnellwahltasten auf der Seite `/dtmf` werden in `/etc/svxlink-dashboard/config.yaml` unter `dtmf.quick_buttons` festgelegt. Für jede Taste gibt es eine sichtbare Beschriftung (`label`) und den zu sendenden DTMF-Code (`code`). Beispiel:
```yaml
dtmf:
  talkgroup:
    start: "*"
    prefix: "91"
    suffix: "#"
  quick_buttons:
    - {label: "TG 262 Deutschland", code: "*91262#"}
    - {label: "TG 91 Worldwide", code: "*9191#"}
    - {label: "EchoLink", code: "2#"}
    - {label: "Zurück", code: "##"}
```
Für automatische PTY-Ermittlung setze `dtmf.control_pty: auto`. Das Backend sucht dann in den in `[GLOBAL] LOGICS` aufgeführten Logic-Abschnitten nach `DTMF_CTRL_PTY`. Wenn mehrere verschiedene Pfade gefunden werden, wird der erste Pfad der Logic-Liste verwendet und eine Diagnose angezeigt. Für Tests kann stattdessen ein fester Pfad eingetragen werden, zum Beispiel `control_pty: /dev/shm/simplex_dtmf_ctrl`. Bei einer bereits installierten Instanz muss dieser Wert einmalig in `/etc/svxlink-dashboard/config.yaml` geändert werden.

Auf der DTMF-Unterseite sendet jede Taste (0–9, A–D, `*`, `#`) ihr Zeichen sofort einzeln an das Control-PTY. Ein kleines Eingabefeld zum Senden kompletter DTMF-Sequenzen befindet sich zusätzlich im Footer jeder Seite. DTMF-Tasten, Schnellwahltasten und die DTMF-Eingabe benötigen keine Admin-Anmeldung. Der DTMF-Endpunkt ist deshalb bewusst ohne HTTP Basic Auth erreichbar.

Die Talkgroup-Codes folgen dem Schema `start + prefix + TG-ID + suffix`; andere DTMF-Funktionen können als beliebige gültige Sequenz eingetragen werden. Erlaubte Zeichen sind `0-9`, `A-D`, `*` und `#`, maximal 48 Zeichen. Die Schnellwahltasten werden aus der Konfiguration geladen; nach dem Bearbeiten der Datei die Seite neu laden (ein Dienstneustart ist normalerweise nicht nötig). Die Konfiguration muss gültiges YAML bleiben und die Einrückung ist wichtig.

Wenn die gespeicherte offizielle Talkgroup-Datei leer oder ungültig ist, wird ersatzweise die mitgelieferte Datei `data/talkgroups.json` verwendet.

Im Adminbereich kann die offizielle Liste auf Abruf aktualisiert und können eigene Talkgroups hinzugefügt oder gelöscht werden. Ein fehlgeschlagener Download verändert die bisherige offizielle Liste nicht. Bei gleicher TG-ID hat der eigene Eintrag Vorrang. Der Import erwartet die PHP-Array-Zuordnungen aus der genannten Quelle; falls deren Format geändert wird, meldet der Import einen Fehler und behält den letzten Datenstand.

Rufzeichen, konfigurierte Logics und Module sowie Default-/Monitor-Talkgroups werden aus `svxlink.conf` gelesen. Laufzeitstatus für TX/RX und Reflektorverbindung wird anhand von Logmeldungen heuristisch erkannt; die konkreten Meldungstexte unterscheiden sich je nach SVXLink-Version und müssen auf der Zielinstallation geprüft werden. Unbekannte Werte werden als nicht erkannt angezeigt. Rufzeichen und Logik-/Modulparameter werden nicht separat im Dashboard gepflegt.

## Diagnosemeldungen

Die Status-API prüft, ob `svxlink.conf` gelesen werden kann, ob das konfigurierte Logfile bzw. Log-Verzeichnis erreichbar und lesbar ist und ob der automatisch ermittelte oder fest konfigurierte DTMF-PTY-Pfad vorhanden ist. Fehler und Warnungen erscheinen im Diagnosebereich im Footer aller Seiten. DTMF-Schreibfehler (fehlende Schreibrechte oder nicht verfügbares PTY) werden direkt nach dem Sendeversuch angezeigt.

## Sicherheit / bekannte Grenzen
- Nur administrative Aktionen (SVXLink-Neustart, Raspberry-Pi-Neustart/Shutdown sowie Talkgroup-Import und Verwaltung eigener Talkgroups) benötigen HTTP Basic Auth. DTMF-Senden ist bewusst ohne Anmeldung möglich. Jeder, der das Dashboard erreichen kann, kann daher DTMF-Sequenzen an SVXLink senden. Das kann je nach SVXLink-Konfiguration auch Steuerfunktionen auslösen. Dashboard nur in einem vertrauenswürdigen LAN oder hinter geeigneter Zugriffskontrolle betreiben; HTTPS wird bei Zugriff über nicht vertrauenswürdige Netze dringend empfohlen.
- Keine frei übermittelten Shell-Kommandos; Systemaktionen sind fest whitelisted.
- Die SVXLink-Konfiguration wird nicht verändert.
- Logrotation wird anhand Inode/Dateigröße erkannt; bei komplexen Logsetups Logpfad anpassen.

### Talkgroup-Daten
Die zur Laufzeit aktualisierten Dateien liegen standardmäßig in `/var/lib/svxlink-dashboard/`. Stelle sicher, dass dieses Verzeichnis dem Benutzer `svxlink-dashboard` gehört und beschreibbar ist. Bei einer bestehenden Installation nach dem Update:
```bash
sudo install -d -o svxlink-dashboard -g svxlink-dashboard -m 0750 /var/lib/svxlink-dashboard
sudo systemctl restart svxlink-dashboard
```
Danach im Adminbereich „Offizielle Liste jetzt einlesen“ wählen. Eigene Einträge werden separat gespeichert und überleben jeden Import.
