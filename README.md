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
getent group svxlink-pty >/dev/null || sudo groupadd --system svxlink-pty
sudo useradd --system --home /opt/svxlink-dashboard --shell /usr/sbin/nologin svxlink-dashboard
sudo usermod -aG svxlink-pty svxlink-dashboard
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

Der **Backend-Dienst** `svxlink-dashboard` benötigt Leserechte auf die konfigurierte SVXLink-Konfiguration und das Logfile sowie Schreibrechte auf die DTMF-Control-PTY. Für die empfohlene PTY-Einrichtung wird dafür die gemeinsame Gruppe `svxlink-pty` verwendet. Der Benutzer `svxlink-dashboard` wird Mitglied dieser Gruppe; Apache (`www-data`) erhält ausdrücklich keinen Zugriff auf die PTY. Die vollständige Einrichtung einschließlich systemd-Hooks folgt im Abschnitt „DTMF-Control-PTY einrichten“.

Die Datei `deploy/sudoers-svxlink-dashboard` ist ein eng begrenztes Beispiel für die drei Systemaktionen. Vor Verwendung Service-Namen und Programmpfade prüfen, bei Bedarf anpassen, nach `/etc/sudoers.d/` installieren und mit `visudo -cf` validieren. Die Datei erlaubt absichtlich nur festgelegte Befehle; keine pauschalen Shell-Rechte vergeben.

### DTMF-Control-PTY einrichten (empfohlene Installation)

SVXLink erzeugt für `DTMF_CTRL_PTY` ein Pseudo-Terminal (PTY) und legt am konfigurierten Pfad einen symbolischen Link auf das zugehörige Gerät unter `/dev/pts/` an. Das Dashboard öffnet diesen Pfad zum Schreiben der DTMF-Zeichen. Dafür müssen sowohl das PTY-Gerät als auch der Verzeichnisweg erreichbar sein.

Wir verwenden dafür ein eigenes Verzeichnis unter `/run`:

```text
/run/svxlink-dtmf/simplex_dtmf_ctrl
```

**Warum nicht `/dev/shm`?** `/dev/shm` ist üblicherweise ein gemeinsam beschreibbares Sticky-Verzeichnis (Modus `1777`). Bei aktiviertem `fs.protected_symlinks=1` darf ein anderer Benutzer einem dort liegenden Symlink unter bestimmten Bedingungen nicht folgen. Außerdem muss SVXLink seinen eigenen Symlink beim Neustart ersetzen können. Wird der Symlink auf `svxlink-dashboard` um-eigentümert, kann SVXLink als Ersteller (`svxlink`) ihn wegen des Sticky-Bits nicht mehr löschen. Genau das führte zu „Failed to create PTY slave symlink“. Deshalb bleibt der Symlink Eigentum von `svxlink`; nur das Zielgerät wird für die Gruppe `svxlink-pty` freigegeben. Der Symlink-Schutz des Kernels bleibt eingeschaltet.

1. **Gruppe und Mitgliedschaft anlegen** (falls noch nicht durch die Paket-/Benutzeranlage erledigt):
   ```bash
   getent group svxlink-pty >/dev/null || sudo groupadd --system svxlink-pty
   sudo usermod -aG svxlink-pty svxlink-dashboard
   ```
   Die Gruppenmitgliedschaft wird beim nächsten Start des Dashboard-Dienstes übernommen. Die systemd-Unit im Repository enthält zusätzlich `SupplementaryGroups=svxlink-pty`, damit die benötigte Gruppe explizit festgelegt ist.

2. **PTY-Pfad in der aktiven SVXLink-Logic konfigurieren.** In `/etc/svxlink/svxlink.conf` im aktiven Logic-Abschnitt (in diesem Beispiel `[SimplexLogic]`) muss stehen:
   ```ini
   DTMF_CTRL_PTY=/run/svxlink-dtmf/simplex_dtmf_ctrl
   ```
   Nicht nur einen auskommentierten Beispielwert ändern. Bei mehreren aktiven Logics den Pfad in der Logic eintragen, die vom Dashboard gesteuert werden soll. Mit `dtmf.control_pty: auto` liest das Dashboard diesen Wert automatisch aus der SVXLink-Konfiguration.

3. **Das flüchtige Verzeichnis bei jedem Boot erzeugen.** `/run` ist ein temporäres Dateisystem und wird beim Neustart neu aufgebaut. Die tmpfiles-Regel legt das Verzeichnis mit Eigentümer `svxlink`, Gruppe `svxlink-pty` und Modus `0770` an:
   ```bash
   sudo install -o root -g root -m 0644 deploy/svxlink-dtmf-tmpfiles.conf /etc/tmpfiles.d/svxlink-dtmf.conf
   sudo systemd-tmpfiles --create /etc/tmpfiles.d/svxlink-dtmf.conf
   ```
   Der Benutzer `svxlink` kann darin seinen PTY-Link anlegen und entfernen. Mitglieder der Gruppe `svxlink-pty` können den Pfad erreichen.

4. **Die beiden Hilfsskripte installieren.**
   ```bash
   sudo install -o root -g root -m 0755 deploy/svxlink-dtmf-pty-cleanup /usr/local/sbin/svxlink-dtmf-pty-cleanup
   sudo install -o root -g root -m 0755 deploy/svxlink-dtmf-pty-permissions /usr/local/sbin/svxlink-dtmf-pty-permissions
   ```
   Das Cleanup-Skript entfernt vor dem SVXLink-Start nur einen veralteten Link an genau diesem Pfad und nur dann, wenn dessen Ziel ein PTY unter `/dev/pts/` ist. Das zweite Skript wartet nach dem Start bis zu 15 Sekunden auf das neu angelegte PTY und setzt am **PTY-Gerät** Gruppe `svxlink-pty` und Modus `0660`. Es ändert ausdrücklich nicht den Eigentümer des Symlinks.

5. **systemd-Drop-in installieren.**
   ```bash
   sudo install -d -o root -g root -m 0755 /etc/systemd/system/svxlink.service.d
   sudo install -o root -g root -m 0644 deploy/svxlink-dtmf-pty.conf /etc/systemd/system/svxlink.service.d/dtmf-pty.conf
   ```
   Das Drop-in führt das Cleanup vor und die Rechtekorrektur nach dem Start von `svxlink.service` aus. Die originale Unit unter `/usr/lib/systemd/system/` wird nicht verändert.

6. **Alten Pfad bereinigen und Dienste neu starten.** Wenn die bisherige Installation `/dev/shm/simplex_dtmf_ctrl` verwendet hat, SVXLink zuerst stoppen und den alten Link entfernen:
   ```bash
   sudo systemctl stop svxlink
   sudo rm -f /dev/shm/simplex_dtmf_ctrl
   sudo systemctl daemon-reload
   sudo systemd-tmpfiles --create /etc/tmpfiles.d/svxlink-dtmf.conf
   sudo systemctl start svxlink
   sudo systemctl restart svxlink-dashboard
   ```
   `rm -f` hier nur für den zuvor verwendeten, bekannten DTMF-Link ausführen; keine anderen Dateien in `/dev/shm` löschen.

7. **Einrichtung kontrollieren.**
   ```bash
   sudo ls -l /run/svxlink-dtmf/simplex_dtmf_ctrl
   sudo ls -lL /run/svxlink-dtmf/simplex_dtmf_ctrl
   sudo journalctl -t svxlink-dtmf-pty -n 10 --no-pager
   sudo -u svxlink-dashboard python3 -c "open('/run/svxlink-dtmf/simplex_dtmf_ctrl','w').close()"
   ```
   Der letzte Befehl öffnet das PTY nur zum Schreiben und schließt es sofort; er sendet keine DTMF-Zeichen. Keine Fehlermeldung bedeutet, dass der Benutzer das PTY öffnen kann. Danach die DTMF-Funktion zusätzlich über das Dashboard testen.

**Rechte im Überblick:**

| Objekt | Eigentümer / Gruppe | Modus | Zweck |
|---|---|---:|---|
| `/run/svxlink-dtmf` | `svxlink:svxlink-pty` | `0770` | SVXLink verwaltet den Link; Dashboard kann den Pfad erreichen |
| Symlink `simplex_dtmf_ctrl` | `svxlink` | `0777` (Symlink-Standard) | Bleibt bei SVXLink, damit SVXLink ihn ersetzen kann |
| PTY-Ziel unter `/dev/pts/` | `svxlink:svxlink-pty` | `0660` | SVXLink und Mitglieder der PTY-Gruppe dürfen lesen/schreiben |

Weder `fs.protected_symlinks` deaktivieren noch Apache/`www-data` zur PTY-Gruppe hinzufügen. `PrivateDevices=yes` darf für den Dashboard-Dienst ebenfalls nicht aktiviert werden, weil der Dienst sonst eine isolierte Geräteansicht erhalten kann.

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

Wenn ein Update Dateien unter `deploy/` für das DTMF-PTY oder die systemd-Unit ändert, müssen diese Dateien zusätzlich in ihre Systempfade installiert werden; `git pull` kopiert sie nicht automatisch. Für das hier dokumentierte PTY-Setup lauten die Installationsbefehle:

```bash
sudo install -o root -g root -m 0644 deploy/svxlink-dashboard.service /etc/systemd/system/svxlink-dashboard.service
sudo install -o root -g root -m 0644 deploy/svxlink-dtmf-tmpfiles.conf /etc/tmpfiles.d/svxlink-dtmf.conf
sudo install -o root -g root -m 0755 deploy/svxlink-dtmf-pty-cleanup /usr/local/sbin/svxlink-dtmf-pty-cleanup
sudo install -o root -g root -m 0755 deploy/svxlink-dtmf-pty-permissions /usr/local/sbin/svxlink-dtmf-pty-permissions
sudo install -o root -g root -m 0644 deploy/svxlink-dtmf-pty.conf /etc/systemd/system/svxlink.service.d/dtmf-pty.conf
sudo systemctl daemon-reload
sudo systemd-tmpfiles --create /etc/tmpfiles.d/svxlink-dtmf.conf
sudo systemctl restart svxlink
sudo systemctl restart svxlink-dashboard
```

Falls Git meldet, dass `.git/FETCH_HEAD` nicht geschrieben werden kann, stimmen die Eigentümer-/Schreibrechte des Repositorys noch nicht. Den oben gezeigten `chown`- und `chmod`-Block erneut ausführen. Nicht `sudo git pull` verwenden: `root` hat eine separate Git-Konfiguration und benötigt eine eigene `safe.directory`-Freigabe.

Wichtig: **Keinen pauschalen `chmod 640` auf alle Dateien anwenden.** Das entfernt Ausführungsrechte von `venv/bin/uvicorn` und anderen Programmen und führt zum systemd-Fehler `203/EXEC`. Verwende zur Reparatur ausschließlich `sudo chmod -R u+rwX,g+rX,o-rwx /opt/svxlink-dashboard`; dieser Modus erhält vorhandene Ausführungsrechte. Die Rechteänderung betrifft ausschließlich das Programmverzeichnis. Die Laufzeitdaten und Zugangsdaten bleiben getrennt:
- Konfiguration und Zugangsdaten: `/etc/svxlink-dashboard/`
- Talkgroup-Daten: `/var/lib/svxlink-dashboard/`

Diese Verzeichnisse bei Updates nicht löschen oder durch den Git-Checkout ersetzen. Nach Updates mit geänderten Abhängigkeiten (z. B. `requirements.txt`) zusätzlich die dokumentierten Installationsschritte für Python-Pakete ausführen.

### Dashboard-Update per Admin-Oberfläche

Der Update-Button in der Administration verwendet ein fest installiertes, root-eigenes Skript. Git wird ausschließlich im fest vorgegebenen Dashboard-Repository als dessen Eigentümer ausgeführt. Das Skript akzeptiert nur den Branch `main`, prüft die Git-Remote-Adresse und bricht bei lokalen oder nicht versionierten Änderungen sowie bei Branch-Abweichungen ab. Es überschreibt keine lokalen Änderungen. Wenn sich `requirements.txt` ändert, aktualisiert es die Pakete in der vorhandenen virtuellen Umgebung und startet anschließend den Dashboard-Dienst neu.

Einmalig nach dem Klonen bzw. bei einer bestehenden Installation ausführen:

```bash
cd /opt/svxlink-dashboard
sudo install -o root -g root -m 0755 deploy/svxlink-dashboard-update /usr/local/sbin/svxlink-dashboard-update
sudo visudo -cf deploy/sudoers-svxlink-dashboard
sudo install -o root -g root -m 0440 deploy/sudoers-svxlink-dashboard /etc/sudoers.d/svxlink-dashboard
sudo visudo -cf /etc/sudoers.d/svxlink-dashboard
```

Die sudoers-Datei erlaubt dem Backend-Benutzer nur den Aufruf dieses fest installierten Update-Skripts zusätzlich zu den bereits dokumentierten Systemaktionen. Das Skript ist root-eigen und nicht durch den Webdienst beschreibbar. Es verändert keine Dateien unter `/etc/svxlink-dashboard/` oder `/var/lib/svxlink-dashboard/`; Konfiguration, Zugangsdaten und Talkgroup-Daten bleiben erhalten.

Danach erscheint im Adminbereich **„Dashboard aktualisieren“**. Der Status wird dort angezeigt. Bei lokalen Änderungen, einem unerwarteten Git-Branch oder einer abweichenden Remote-Adresse wird das Update sicherheitshalber abgebrochen. Bei Fehlern helfen `sudo journalctl -u svxlink-dashboard -n 100 --no-pager` und `sudo journalctl -t svxlink-dashboard-update -n 50 --no-pager`.

### Installation vollständig abschließen
Vor dem ersten Start die Leserechte auf `/etc/svxlink/svxlink.conf` und das konfigurierte Logfile prüfen. Für die DTMF-Control-PTY die oben beschriebene Einrichtung verwenden; sie setzt die erforderlichen Gruppenrechte bei jedem SVXLink-Start neu. Nicht pauschal Apache oder `www-data` Zugriff geben.

Die Admin-Anmeldung wird nach erfolgreicher Prüfung als signiertes, **HttpOnly**-Cookie für 12 Stunden gespeichert. Das Passwort selbst wird nicht im Browser-Speicher abgelegt. Das Cookie gilt für denselben Hostnamen/dieselbe IP-Adresse, unter der das Dashboard geöffnet wurde. Bei HTTP ist das Cookie nicht transportverschlüsselt; deshalb nur im vertrauenswürdigen LAN verwenden oder HTTPS einrichten.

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
- `dtmf.quick_buttons`: frei belegbare DTMF-Schnellaktionen am unteren Rand aller Seiten (Beschriftung, DTMF-Code und optionale Button-/Textfarbe)
- `talkgroups.official_file`: lokal gespeicherte offizielle Talkgroup-Liste
- `talkgroups.custom_file`: separat gespeicherte eigene Talkgroups
- `talkgroups.metadata_file`: Zeitpunkt und Ergebnis des letzten erfolgreichen Imports

### DTMF-Schnellaktionen konfigurieren
Die DTMF-Schnellaktionen werden am unteren Rand **aller Dashboard-Seiten** angezeigt. Es gibt keinen separaten Schnellwahltasten-Kasten mehr. Sie werden in `/etc/svxlink-dashboard/config.yaml` unter `dtmf.quick_buttons` festgelegt. Jede Taste hat eine Beschriftung (`label`) und einen DTMF-Code (`code`). Optional lassen sich Hintergrundfarbe (`color`) und Textfarbe (`text_color`) als Hex-Farben im Format `#RRGGBB` festlegen. Beispiel:
```yaml
dtmf:
  talkgroup:
    start: "*"
    prefix: "91"
    suffix: "#"
  quick_buttons:
    - {label: "TG 262 Deutschland", code: "*91262#", color: "#1769aa", text_color: "#ffffff"}
    - {label: "TG 91 Worldwide", code: "*9191#", color: "#1769aa", text_color: "#ffffff"}
    - {label: "EchoLink", code: "2#", color: "#16803c", text_color: "#ffffff"}
    - {label: "Zurück", code: "##", color: "#555555", text_color: "#ffffff"}
```
Für automatische PTY-Ermittlung setze `dtmf.control_pty: auto`. Das Backend sucht dann in den in `[GLOBAL] LOGICS` aufgeführten Logic-Abschnitten nach `DTMF_CTRL_PTY`. Wenn mehrere verschiedene Pfade gefunden werden, wird der erste Pfad der Logic-Liste verwendet und eine Diagnose angezeigt. Für Tests kann stattdessen ein fester Pfad eingetragen werden, zum Beispiel `control_pty: /run/svxlink-dtmf/simplex_dtmf_ctrl`. Bei der empfohlenen Installation bleibt `control_pty: auto` bestehen; maßgeblich ist dann der aktive `DTMF_CTRL_PTY`-Eintrag in `svxlink.conf`.

Auf der DTMF-Unterseite sendet jede Taste (0–9, A–D, `*`, `#`) ihr Zeichen sofort einzeln an das Control-PTY. Ein kleines Eingabefeld zum Senden kompletter DTMF-Sequenzen befindet sich zusätzlich im Footer jeder Seite. DTMF-Tasten, Schnellwahltasten und die DTMF-Eingabe benötigen keine Admin-Anmeldung. Der DTMF-Endpunkt ist deshalb bewusst ohne HTTP Basic Auth erreichbar.

Die Talkgroup-Codes folgen dem Schema `start + prefix + TG-ID + suffix`; andere DTMF-Funktionen können als beliebige gültige Sequenz eingetragen werden. Erlaubte Zeichen sind `0-9`, `A-D`, `*` und `#`, maximal 48 Zeichen. Die Schnellaktionen werden aus der Konfiguration geladen; nach dem Bearbeiten der Datei die Seite neu laden (ein Dienstneustart ist normalerweise nicht nötig). Die Konfiguration muss gültiges YAML bleiben und die Einrückung ist wichtig.

Wenn die gespeicherte offizielle Talkgroup-Datei leer oder ungültig ist, wird ersatzweise die mitgelieferte Datei `data/talkgroups.json` verwendet.

Im Adminbereich kann die offizielle Liste auf Abruf aktualisiert und können eigene Talkgroups hinzugefügt oder gelöscht werden. Ein fehlgeschlagener Download verändert die bisherige offizielle Liste nicht. Bei gleicher TG-ID hat der eigene Eintrag Vorrang. Der Import unterstützt PHP-Array-Zuordnungen, PHP-Array-Indexzuweisungen, serialisierte PHP-Skalarpaare sowie JSON- und einfache HTML-Tabellenantworten. Wenn die Quelle ein anderes Format liefert oder statt der Liste eine Fehler-/Hinweisseite zurückgibt, zeigt die Fehlermeldung nun zusätzlich den HTTP-Antworttyp und einen kurzen Anfang der Serverantwort. Die bisherige offizielle Liste bleibt bei jedem fehlgeschlagenen Import unverändert.

Rufzeichen, konfigurierte Logics und Module sowie Default-/Monitor-Talkgroups werden aus `svxlink.conf` gelesen. Laufzeitstatus für TX/RX und Reflektorverbindung wird anhand von Logmeldungen heuristisch erkannt; die konkreten Meldungstexte unterscheiden sich je nach SVXLink-Version und müssen auf der Zielinstallation geprüft werden. Unbekannte Werte werden als nicht erkannt angezeigt. Rufzeichen und Logik-/Modulparameter werden nicht separat im Dashboard gepflegt.

## Diagnosemeldungen

Die Status-API prüft, ob `svxlink.conf` gelesen werden kann, ob das konfigurierte Logfile bzw. Log-Verzeichnis erreichbar und lesbar ist und ob der automatisch ermittelte oder fest konfigurierte DTMF-PTY-Pfad vorhanden ist. Fehler und Warnungen erscheinen im Diagnosebereich im Footer aller Seiten. DTMF-Schreibfehler (fehlende Schreibrechte oder nicht verfügbares PTY) werden direkt nach dem Sendeversuch angezeigt. Bei Problemen zusätzlich `sudo journalctl -u svxlink -n 50 --no-pager` und `sudo journalctl -t svxlink-dtmf-pty -n 20 --no-pager` prüfen.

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
