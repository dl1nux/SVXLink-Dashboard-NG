# SVXLink Dashboard NG

PHP-freies Dashboard für SVXLink auf Raspberry Pi OS mit Python/FastAPI-Backend und statischer HTML/CSS/JavaScript-Oberfläche.

## Enthalten
- Read-only-Auswertung von `svxlink.conf`
- Logfile-Tail mit Ereignis-Feed, Heard-Liste (Zeit, Rufzeichen, TG, TG-Name), QRZ-Verlinkung und umschaltbarer Ansicht (letzter Eintrag je exakt gleichem Rufzeichen oder vollständige Chronologie) sowie einfacher EchoLink-Erkennung
- Talkgroup-Verzeichnis mit Admin-Import der aktuellen offiziellen Liste von `https://dashboard.fm-funknetz.de/tgdb.php`
- Eigene Talkgroups separat gespeichert; sie bleiben bei offiziellen Updates erhalten und überschreiben bei gleicher ID den offiziellen Namen
- Talkgroup-Auswahl erzeugt `*{Prefix}{TG}#`; Prefix in YAML konfigurierbar
- Manuelle DTMF-Eingabe, Schnellwahltasten, CPU/RAM/Pi-Modell/OS/Architektur
- Adminbereich mit Anmeldung, Talkgroup-Verwaltung, Systemaktionen und kontrolliertem Dashboard-Update aus GitHub

> **Preview:** SVXLink-Logmeldungen variieren zwischen Versionen/Modulen. Heard- und EchoLink-Erkennung sind generische Startregeln und müssen mit einem echten Logfile validiert werden. Der DTMF-PTY-Pfad und die Rechte sind installationsabhängig.

## Installation

Zusätzliche Raspberry-Pi-OS-Pakete:
```bash
sudo apt update
sudo apt install -y git python3 python3-venv python3-pip apache2
sudo a2enmod proxy proxy_http headers
getent group svxlink-pty >/dev/null || sudo groupadd --system svxlink-pty
id -u svxlink-dashboard >/dev/null 2>&1 || sudo useradd --system --home /opt/svxlink-dashboard --shell /usr/sbin/nologin svxlink-dashboard
sudo usermod -aG svxlink-pty svxlink-dashboard
DASH_USER="$(id -un)"
sudo install -d -o "$DASH_USER" -g svxlink-dashboard -m 2750 /opt/svxlink-dashboard
sudo install -d -m 0750 -o root -g svxlink-dashboard /etc/svxlink-dashboard
sudo install -d -m 0750 -o svxlink-dashboard -g svxlink-dashboard /var/lib/svxlink-dashboard
```

Die folgenden Git- und Python-Befehle als normaler Linux-Benutzer ausführen (nicht als `root` und nicht mit `sudo`). Das Zielverzeichnis ist bereits leer angelegt. Repository klonen:
```bash
git clone https://github.com/dl1nux/SVXLink-Dashboard-NG.git /opt/svxlink-dashboard
```
Danach im Projektverzeichnis bleiben (`cd /opt/svxlink-dashboard`):
```bash
python3 -m venv /opt/svxlink-dashboard/venv
/opt/svxlink-dashboard/venv/bin/pip install -r /opt/svxlink-dashboard/requirements.txt
sudo install -o root -g svxlink-dashboard -m 0640 /opt/svxlink-dashboard/config.example.yaml /etc/svxlink-dashboard/config.yaml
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

Die Datei `deploy/sudoers-svxlink-dashboard` erlaubt ausschließlich drei feste Systemaktionen sowie den Start des root-eigenen Dashboard-Update-Skripts über `systemd-run`. Die verwendeten Programmpfade müssen auf dem Raspberry Pi vorhanden sein. Die Datei wird im Abschnitt „Installation vollständig abschließen“ geprüft und installiert. Keine pauschalen Shell-Rechte vergeben.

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

Es gibt zwei Wege. Der empfohlene Weg für normale Programmupdates ist der Button **„Dashboard aktualisieren“** im Adminbereich. Ein manuelles Git-Update ist weiterhin möglich, zum Beispiel zur Fehlerdiagnose.

### Einmalige Einrichtung des Admin-Update-Buttons

Voraussetzungen:
- Das Repository liegt unter `/opt/svxlink-dashboard`, der aktive Branch heißt `main`.
- Das Repository gehört einem normalen Linux-Installationsbenutzer (z. B. `pi`), nicht `root` und nicht `svxlink-dashboard`.
- Die virtuelle Umgebung liegt unter `/opt/svxlink-dashboard/venv`.
- Der Dienst läuft als `svxlink-dashboard`; das Verzeichnis `/var/lib/svxlink-dashboard` ist für diesen Benutzer beschreibbar.

Einmalig installieren bzw. aktualisieren:

```bash
cd /opt/svxlink-dashboard
sudo install -o root -g root -m 0755 deploy/svxlink-dashboard-update /usr/local/sbin/svxlink-dashboard-update
sudo visudo -cf deploy/sudoers-svxlink-dashboard
sudo install -o root -g root -m 0440 deploy/sudoers-svxlink-dashboard /etc/sudoers.d/svxlink-dashboard
sudo visudo -cf /etc/sudoers.d/svxlink-dashboard
sudo systemctl restart svxlink-dashboard
```

Die sudoers-Regel erlaubt dem Backend-Benutzer nur den fest vorgegebenen Aufruf von `/usr/bin/systemd-run` mit der dedizierten Unit und dem root-eigenen Skript. Das Skript muss root gehören und darf für `svxlink-dashboard` nicht beschreibbar sein. Es führt Git und gegebenenfalls pip als Eigentümer des Repositorys aus.

Beim Klick prüft das Skript die Remote-Adresse, den Branch `main`, den lokalen Git-Status und ob ein Fast-Forward möglich ist. Bei lokalen/geänderten oder nicht versionierten Dateien, einem anderen Branch, einer anderen Remote-Adresse oder einer abweichenden Historie bricht es ab, statt Dateien zu überschreiben. Bei geänderten Python-Abhängigkeiten wird `venv/bin/pip install -r requirements.txt` ausgeführt. Danach startet es den Dienst neu. Status und Fehlermeldungen werden im Adminbereich angezeigt.

**Wichtig – Grenzen des automatischen Updates:** Es aktualisiert die Programmdateien im Git-Arbeitsverzeichnis und bei Bedarf Python-Abhängigkeiten. Es installiert nicht automatisch geänderte Dateien aus `deploy/` in die Systempfade und ändert weder Apache-Konfiguration noch `/etc/svxlink-dashboard/config.yaml`, `auth.env`, SVXLink-Konfiguration oder Laufzeitdaten. Wenn ein Release Änderungen an systemd-Units, Apache, sudoers oder den DTMF-PTY-Hilfsdateien enthält, müssen die entsprechenden Installationsschritte aus diesem README manuell ausgeführt werden. Prüfe bei solchen Updates die Release-/Commit-Hinweise.

### Manuelles Programmupdate

Vor dem Update lokale Änderungen prüfen:

```bash
cd /opt/svxlink-dashboard
git status
```

Wenn das Arbeitsverzeichnis sauber ist, als Eigentümer des Repositorys aktualisieren:

```bash
git pull --ff-only origin main
/opt/svxlink-dashboard/venv/bin/pip install -r /opt/svxlink-dashboard/requirements.txt
sudo systemctl restart svxlink-dashboard
```

Die Paketinstallation kann auch dann ausgeführt werden, wenn sich `requirements.txt` nicht geändert hat. Bei Updates mit Änderungen unter `deploy/` zusätzlich die betroffenen Systemdateien wie im Installationsabschnitt beschrieben neu installieren und bei systemd-Änderungen `sudo systemctl daemon-reload` ausführen.

### Rechte bei bestehenden Installationen

Wenn Git meldet, dass im Repository nicht geschrieben werden kann, zuerst den tatsächlichen Eigentümer ermitteln:

```bash
stat -c '%U:%G %a %n' /opt/svxlink-dashboard
```

Das Repository muss einem normalen Installationsbenutzer gehören. Ersetze `<BENUTZER>` durch diesen Benutzer:

```bash
DASH_USER="$(stat -c '%U' /opt/svxlink-dashboard)"
sudo chown -R "$DASH_USER":svxlink-dashboard /opt/svxlink-dashboard
sudo chmod -R u+rwX,g+rX,o-rwx /opt/svxlink-dashboard
sudo find /opt/svxlink-dashboard -type d -exec chmod g+s {} +
```

Git-Befehle anschließend als dieser Benutzer ausführen, niemals mit `sudo git`. Der Modus `u+rwX,g+rX,o-rwx` erhält vorhandene Ausführungsrechte; keinen pauschalen `chmod 640` auf das Projektverzeichnis anwenden, da dadurch ausführbare Programme wie `venv/bin/uvicorn` nicht mehr startbar wären.

Die Laufzeitdaten und Zugangsdaten liegen außerhalb des Git-Verzeichnisses und dürfen bei Updates nicht gelöscht oder durch einen Checkout ersetzt werden:
- Konfiguration und Zugangsdaten: `/etc/svxlink-dashboard/`
- Talkgroup- und Update-Statusdateien: `/var/lib/svxlink-dashboard/`

### Installation vollständig abschließen

Vor dem ersten Start sicherstellen, dass der Benutzer `svxlink-dashboard` die konfigurierte SVXLink-Konfiguration und das Logfile lesen kann. Der Dienst läuft mit `User=svxlink-dashboard`, `Group=svxlink-dashboard` und `SupplementaryGroups=svxlink-pty`; Apache bleibt `www-data`. Die konkreten Leserechte auf `/etc/svxlink/svxlink.conf` und `/var/log/svxlink` hängen von der jeweiligen SVXLink-Installation ab und müssen auf dem Zielsystem passend eingerichtet werden. Nicht pauschal Apache oder `www-data` Zugriff geben.

Die sudoers-Datei für Systemaktionen und den Admin-Update-Button installieren:

```bash
sudo visudo -cf /opt/svxlink-dashboard/deploy/sudoers-svxlink-dashboard
sudo install -o root -g root -m 0440 /opt/svxlink-dashboard/deploy/sudoers-svxlink-dashboard /etc/sudoers.d/svxlink-dashboard
sudo visudo -cf /etc/sudoers.d/svxlink-dashboard
```

Prüfe, ob die in der Datei verwendeten Programmpfade (`/bin/systemctl`, `/sbin/reboot`, `/sbin/shutdown`, `/usr/bin/systemd-run`) auf deinem Raspberry Pi existieren. Bei abweichenden Pfaden Datei und Backend-Aufruf konsistent anpassen und erneut mit `visudo` prüfen. Der konfigurierte `svxlink.service_name` muss zur erlaubten systemctl-Regel passen; bei einem anderen Service-Namen die sudoers-Regel entsprechend ändern.

Das root-eigene Update-Skript installieren:

```bash
sudo install -o root -g root -m 0755 /opt/svxlink-dashboard/deploy/svxlink-dashboard-update /usr/local/sbin/svxlink-dashboard-update
sudo chown root:root /usr/local/sbin/svxlink-dashboard-update
sudo chmod 0755 /usr/local/sbin/svxlink-dashboard-update
```

Anschließend Dienste aktivieren bzw. neu starten:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now svxlink-dashboard
sudo systemctl restart apache2
```

Die Admin-Anmeldung wird nach erfolgreicher Prüfung als signiertes, **HttpOnly**-Cookie für 12 Stunden gespeichert. Das Passwort selbst wird nicht im Browser-Speicher abgelegt. Das Cookie gilt für denselben Hostnamen/dieselbe IP-Adresse, unter der das Dashboard geöffnet wurde. Bei HTTP ist das Cookie nicht transportverschlüsselt; deshalb nur im vertrauenswürdigen LAN verwenden oder HTTPS einrichten.

## Konfiguration
Alle installationsabhängigen Werte liegen in `/etc/svxlink-dashboard/config.yaml`. `config.example.yaml` enthält die Standardwerte:
- `svxlink.config_file`: Pfad zur nur lesend verwendeten `svxlink.conf`
- `svxlink.log_file`: Logdatei oder Logverzeichnis
- `svxlink.service_name`: systemd-Service
- `dtmf.control_pty`: SVXLink-Control-PTY; `auto` liest `DTMF_CTRL_PTY` aus den unter `GLOBAL/LOGICS` konfigurierten Logics, ein absoluter Pfad überschreibt die automatische Ermittlung
- `dtmf.talkgroup.prefix`: DTMF-Prefix (z. B. `91`)
- DTMF-Schnellaktionen: separat in `/var/lib/svxlink-dashboard/quick-buttons.json` gespeichert und im Adminbereich bearbeitbar; sie gehören nicht mehr in `config.yaml`
- `talkgroups.official_file`: lokal gespeicherte offizielle Talkgroup-Liste
- `talkgroups.custom_file`: separat gespeicherte eigene Talkgroups
- `talkgroups.metadata_file`: Zeitpunkt und Ergebnis des letzten erfolgreichen Imports
- `refresh.status_seconds`: Aktualisierungsintervall des Dashboard-Status einschließlich Heard-Liste und EchoLink-Infobox in Sekunden (Standard jetzt 1 Sekunde; zulässig sind 0,5 bis 30 Sekunden)

### DTMF-Schnellaktionen konfigurieren
Die DTMF-Schnellaktionen werden am unteren Rand der **Übersichtsseite** angezeigt. Auf den Unterseiten gibt es das DTMF-Eingabefeld in der Seitenleiste; die DTMF-Tastatur befindet sich zusätzlich auf `/dtmf`. Die Schnellwahltasten werden zentral in `/var/lib/svxlink-dashboard/quick-buttons.json` gespeichert und im Adminbereich unter **DTMF-Schnellwahltasten** verwaltet. Dort können Buttons hinzugefügt, entfernt, umbenannt, mit einem anderen DTMF-Code belegt, farblich angepasst und in der Reihenfolge verschoben werden. Es sind bis zu 30 Buttons möglich.

Bei der ersten Verwendung legt das Backend die JSON-Datei automatisch an. Falls in einer bestehenden `config.yaml` noch `dtmf.quick_buttons` vorhanden sind, werden diese Einträge einmalig übernommen. Danach ist ausschließlich die JSON-Datei maßgeblich; Änderungen an der YAML-Liste werden nicht mehr eingelesen. Wenn keine alte Liste vorhanden ist, werden diese Standard-Buttons angelegt:
- EchoLink — `2#` (grün)
- Zurück — `##` (grau)
- TG262 DL — `*91262#` (blau)

Die Datei liegt außerhalb des Git-Verzeichnisses und bleibt daher bei Dashboard-Updates erhalten. Der Dashboard-Dienstbenutzer `svxlink-dashboard` benötigt Schreibrechte auf `/var/lib/svxlink-dashboard/`. Bei bestehenden Installationen das Verzeichnis bei Bedarf so vorbereiten:

```bash
sudo install -d -o svxlink-dashboard -g svxlink-dashboard -m 0750 /var/lib/svxlink-dashboard
sudo systemctl restart svxlink-dashboard
```


Auf der DTMF-Unterseite sendet jede Taste (0–9, A–D, `*`, `#`) ihr Zeichen sofort einzeln an das Control-PTY. Ein kleines Eingabefeld zum Senden kompletter DTMF-Sequenzen befindet sich zusätzlich im Footer jeder Seite. DTMF-Tasten, Schnellwahltasten und die DTMF-Eingabe benötigen keine Admin-Anmeldung. Der DTMF-Endpunkt ist deshalb bewusst ohne HTTP Basic Auth erreichbar.

Die Talkgroup-Codes folgen dem Schema `start + prefix + TG-ID + suffix`; andere DTMF-Funktionen können als beliebige gültige Sequenz eingetragen werden. Erlaubte Zeichen sind `0-9`, `A-D`, `*` und `#`, maximal 48 Zeichen. Die Schnellaktionen werden aus der JSON-Datei geladen. Nach Änderungen im Adminbereich ist ein Dienstneustart nicht erforderlich; die Übersichtsseite lädt die aktualisierte Liste beim nächsten Statusabruf.

Wenn die gespeicherte offizielle Talkgroup-Datei leer oder ungültig ist, wird ersatzweise die mitgelieferte Datei `data/talkgroups.json` verwendet.

Im Adminbereich kann die offizielle Liste auf Abruf aktualisiert und können eigene Talkgroups hinzugefügt oder gelöscht werden. Ein fehlgeschlagener Download verändert die bisherige offizielle Liste nicht. Bei gleicher TG-ID hat der eigene Eintrag Vorrang. Der Import unterstützt PHP-Array-Zuordnungen, PHP-Array-Indexzuweisungen, serialisierte PHP-Skalarpaare sowie JSON- und einfache HTML-Tabellenantworten. Wenn die Quelle ein anderes Format liefert oder statt der Liste eine Fehler-/Hinweisseite zurückgibt, zeigt die Fehlermeldung nun zusätzlich den HTTP-Antworttyp und einen kurzen Anfang der Serverantwort. Die bisherige offizielle Liste bleibt bei jedem fehlgeschlagenen Import unverändert.

Rufzeichen, konfigurierte Logics und Module sowie Default-/Monitor-Talkgroups werden aus `svxlink.conf` gelesen. Laufzeitstatus für TX/RX und Reflektorverbindung wird anhand von Logmeldungen heuristisch erkannt; die konkreten Meldungstexte unterscheiden sich je nach SVXLink-Version und müssen auf der Zielinstallation geprüft werden. Unbekannte Werte werden als nicht erkannt angezeigt. Rufzeichen und Logik-/Modulparameter werden nicht separat im Dashboard gepflegt.

### Wichtige Konfigurations- und Laufzeitdateien

Die folgende Übersicht nennt die zentralen Dateien einer Standardinstallation. Wenn du bei der Installation andere Pfade gewählt hast, gelten die tatsächlich in `/etc/svxlink-dashboard/config.yaml`, in der systemd-Unit oder in SVXLink eingetragenen Pfade.

| Datei / Pfad | Zweck | Bearbeitung |
|---|---|---|
| `/etc/svxlink-dashboard/config.yaml` | Zentrale Dashboard-Konfiguration: SVXLink-Konfigurations- und Logpfad, Service-Name, DTMF-PTY, TG-DTMF-Präfix, Aktualisierungsintervalle und Systemaktionen | Manuell mit `sudo nano /etc/svxlink-dashboard/config.yaml`; danach Dashboard-Dienst neu starten |
| `/etc/svxlink-dashboard/auth.env` | Admin-Benutzername und Admin-Passwort für den Web-Adminbereich | Manuell mit `sudo nano /etc/svxlink-dashboard/auth.env`; danach Dashboard-Dienst neu starten. Datei nicht veröffentlichen oder ins Git-Repository übernehmen |
| `/etc/svxlink/svxlink.conf` | Originale SVXLink-Konfiguration; Dashboard liest sie nur. Hier werden u. a. Logic, Module und `DTMF_CTRL_PTY` konfiguriert | Mit `sudo nano /etc/svxlink/svxlink.conf`; Änderungen nach den Regeln der SVXLink-Konfiguration übernehmen und SVXLink neu starten |
| `/var/log/svxlink` | SVXLink-Logdatei bzw. Logverzeichnis für Status-, Heard- und EchoLink-Erkennung | Wird von SVXLink geschrieben; nicht mit dem Editor bearbeiten. Den tatsächlichen Pfad bei abweichender Installation in `config.yaml` eintragen |
| `/var/lib/svxlink-dashboard/quick-buttons.json` | DTMF-Schnellwahltasten einschließlich Bezeichnung, DTMF-Sequenz, Farbe und Reihenfolge | Bevorzugt im Adminbereich unter „DTMF-Schnellwahltasten“ bearbeiten. Manuelle Änderungen nur als gültiges JSON; kein Dienstneustart erforderlich |
| `/var/lib/svxlink-dashboard/talkgroups_official.json` | Zuletzt erfolgreich importierte offizielle Talkgroup-Liste | Automatisch durch den Admin-Import gepflegt; nicht manuell bearbeiten |
| `/var/lib/svxlink-dashboard/talkgroups_custom.json` | Eigene Talkgroups | Im Adminbereich hinzufügen und löschen; nicht manuell bearbeiten |
| `/var/lib/svxlink-dashboard/talkgroups_metadata.json` | Metadaten des letzten offiziellen Imports | Automatisch gepflegt; nicht manuell bearbeiten |
| `/var/lib/svxlink-dashboard/update-status.json` | Status und Ergebnis des letzten Dashboard-Updates | Automatisch durch das Update-Skript gepflegt; nicht manuell bearbeiten |
| `/etc/apache2/sites-available/svxlink-dashboard.conf` | Apache-vHost, ServerName und Reverse-Proxy-Ziel | Mit `sudo nano ...`; danach `sudo apache2ctl configtest` und Apache neu laden |
| `/etc/apache2/envvars` | Apache-Benutzer und -Gruppe; Standard auf Raspberry Pi OS ist `www-data` | Nur bei Bedarf mit `sudo nano /etc/apache2/envvars`; danach Apache neu starten |
| `/etc/systemd/system/svxlink-dashboard.service` | systemd-Unit des Python-Backends, Benutzer, EnvironmentFile, Startbefehl und Dateisystemrechte | Aus `deploy/svxlink-dashboard.service` installieren bzw. gezielt anpassen; danach `sudo systemctl daemon-reload` und Dashboard neu starten |
| `/etc/tmpfiles.d/svxlink-dtmf.conf` | Erstellt beim Boot das Laufzeitverzeichnis `/run/svxlink-dtmf` | Aus `deploy/svxlink-dtmf-tmpfiles.conf` installieren; nach Änderung `sudo systemd-tmpfiles --create /etc/tmpfiles.d/svxlink-dtmf.conf` |
| `/etc/systemd/system/svxlink.service.d/dtmf-pty.conf` | SVXLink systemd-Hooks für PTY-Bereinigung und Rechtevergabe | Aus `deploy/svxlink-dtmf-pty.conf` installieren; danach `sudo systemctl daemon-reload` und SVXLink neu starten |
| `/usr/local/sbin/svxlink-dtmf-pty-cleanup` und `/usr/local/sbin/svxlink-dtmf-pty-permissions` | Hilfsskripte für den DTMF-PTY beim SVXLink-Start | Nicht direkt im Betrieb editieren; aus den gleichnamigen Dateien in `deploy/` neu installieren |
| `/etc/sudoers.d/svxlink-dashboard` | Eng begrenzte sudo-Freigaben für Systemaktionen und Dashboard-Update | Ausschließlich mit `sudo visudo -f /etc/sudoers.d/svxlink-dashboard` bearbeiten; anschließend mit `sudo visudo -cf /etc/sudoers.d/svxlink-dashboard` prüfen |
| `/usr/local/sbin/svxlink-dashboard-update` | Root-eigenes Skript für den Admin-Update-Button | Nicht direkt editieren; aus `deploy/svxlink-dashboard-update` neu installieren |

#### 1. Dashboard-Konfiguration bearbeiten

Die Vorlage liegt im Repository unter `config.example.yaml`; die aktive Datei ist `/etc/svxlink-dashboard/config.yaml`. Öffnen:

```bash
sudo nano /etc/svxlink-dashboard/config.yaml
```

Wichtige Einstellungen:

- `svxlink.config_file`: tatsächlicher Pfad zur SVXLink-Konfiguration.
- `svxlink.log_file`: Logdatei oder Logverzeichnis, das SVXLink verwendet.
- `svxlink.service_name`: systemd-Service, der im Adminbereich neu gestartet werden darf. Bei einem anderen Namen muss auch die passende sudoers-Regel geprüft und angepasst werden.
- `dtmf.control_pty`: `auto` liest `DTMF_CTRL_PTY` aus der SVXLink-Konfiguration; alternativ kann hier ein absoluter PTY-Pfad angegeben werden.
- `dtmf.talkgroup.prefix`, `start` und `suffix`: bilden den DTMF-Code für die Talkgroup-Auswahl.
- `refresh.status_seconds`: Aktualisierung von Status, Heard-Liste und EchoLink-Anzeige (Standard 1 Sekunde; gültiger Bereich 0,5 bis 30 Sekunden).
- `refresh.system_info_seconds`: Aktualisierungsintervall der Systeminformationen.
- `system_actions`: schaltet die im Adminbereich angebotenen Systemaktionen ein oder aus.

YAML ist ein einrückungssensibles Format. Einrückungen mit Leerzeichen beibehalten, keine Tabs verwenden. Nach einer Änderung:

```bash
sudo systemctl restart svxlink-dashboard
sudo systemctl status svxlink-dashboard --no-pager
```

#### 2. Admin-Zugangsdaten ändern

Die Zugangsdaten stehen getrennt von der YAML-Datei in:

```bash
sudo nano /etc/svxlink-dashboard/auth.env
```

Beispielinhalt:

```ini
DASHBOARD_ADMIN_USER=admin
DASHBOARD_ADMIN_PASSWORD=EIN_LANGES_EIGENES_PASSWORT
```

Keine Anführungszeichen verwenden, sofern sie nicht Bestandteil des Passworts sein sollen. Die Datei enthält ein Klartext-Passwort und muss geschützt bleiben (empfohlen: Eigentümer `root`, Gruppe `svxlink-dashboard`, Modus `0640`). Danach:

```bash
sudo chown root:svxlink-dashboard /etc/svxlink-dashboard/auth.env
sudo chmod 640 /etc/svxlink-dashboard/auth.env
sudo systemctl restart svxlink-dashboard
```

#### 3. SVXLink-Konfiguration und DTMF-PTY

Die Dashboard-Konfiguration unter `/etc/svxlink-dashboard/config.yaml` verweist standardmäßig auf `/etc/svxlink/svxlink.conf`. Das Dashboard verändert diese Datei nicht. Für die empfohlene DTMF-Einrichtung muss im aktiven Logic-Abschnitt der SVXLink-Konfiguration stehen:

```ini
DTMF_CTRL_PTY=/run/svxlink-dtmf/simplex_dtmf_ctrl
```

Bearbeiten mit:

```bash
sudo nano /etc/svxlink/svxlink.conf
```

Danach SVXLink neu starten, damit es den PTY mit dem neuen Pfad erzeugt:

```bash
sudo systemctl restart svxlink
sudo systemctl restart svxlink-dashboard
```

Die PTY-Hilfsdateien werden nicht in der SVXLink-Konfigurationsdatei selbst gepflegt. Ihre Installation und die systemd-Verknüpfung sind im Abschnitt „DTMF-Control-PTY einrichten“ beschrieben.

#### 4. Schnellwahltasten und Talkgroups

Die Schnellwahltasten liegen in `/var/lib/svxlink-dashboard/quick-buttons.json`. Änderungen bitte bevorzugt im Adminbereich vornehmen; dadurch wird die JSON-Datei validiert und sicher gespeichert. Für eine manuelle Bearbeitung:

```bash
sudo -u svxlink-dashboard nano /var/lib/svxlink-dashboard/quick-buttons.json
```

Die Datei muss gültiges JSON enthalten. Nach manueller Änderung die Dashboard-Seite neu laden. Die offizielle und die eigene Talkgroup-Liste sowie Import-Metadaten liegen ebenfalls in `/var/lib/svxlink-dashboard/`, werden aber vom Dashboard verwaltet. Eigene Talkgroups daher im Adminbereich pflegen und die offizielle Liste über die Importfunktion aktualisieren.

Die mitgelieferte Fallback-Liste befindet sich im Git-Repository unter `/opt/svxlink-dashboard/data/talkgroups.json`. Sie wird verwendet, wenn keine gültige gespeicherte offizielle Liste verfügbar ist. Änderungen an dieser Datei sind manuelle Projektänderungen und können bei einem Git-Update zu Konflikten führen; für normale Anpassungen die Admin-Verwaltung verwenden.

#### 5. Apache, systemd und sudoers

Apache-vHost bearbeiten:

```bash
sudo nano /etc/apache2/sites-available/svxlink-dashboard.conf
sudo apache2ctl configtest
sudo systemctl reload apache2
```

Vor allem `ServerName` muss zum verwendeten Hostnamen passen. Apache bleibt unter `www-data` und leitet Anfragen nur an `127.0.0.1:8765` weiter.

Wenn die Dashboard-systemd-Unit geändert werden muss, ist die aktive Datei `/etc/systemd/system/svxlink-dashboard.service`. Die Vorlage ist `deploy/svxlink-dashboard.service` im Repository. Nach Änderungen an einer Unit oder einem Drop-in immer:

```bash
sudo systemctl daemon-reload
sudo systemctl restart svxlink-dashboard
```

Sudo-Regeln niemals mit einem normalen Editor verändern. Stattdessen:

```bash
sudo visudo -f /etc/sudoers.d/svxlink-dashboard
sudo visudo -cf /etc/sudoers.d/svxlink-dashboard
```

Die PTY-Dateien unter `/etc/tmpfiles.d/` und `/etc/systemd/system/svxlink.service.d/` sowie die Hilfsskripte unter `/usr/local/sbin/` werden aus den Vorlagen im Repository-Verzeichnis `deploy/` installiert. Bei Änderungen an diesen Vorlagen müssen die betroffenen Dateien erneut installiert werden; ein normales Dashboard-Git-Update kopiert sie nicht automatisch in die Systempfade.

## Diagnosemeldungen

Die Status-API prüft, ob `svxlink.conf` gelesen werden kann, ob das konfigurierte Logfile bzw. Log-Verzeichnis erreichbar und lesbar ist und ob der automatisch ermittelte oder fest konfigurierte DTMF-PTY-Pfad vorhanden ist. Fehler und Warnungen erscheinen im Diagnosebereich im Footer der Übersichtsseite. DTMF-Schreibfehler (fehlende Schreibrechte oder nicht verfügbares PTY) werden direkt nach dem Sendeversuch angezeigt. Bei Problemen zusätzlich `sudo journalctl -u svxlink -n 50 --no-pager` und `sudo journalctl -t svxlink-dtmf-pty -n 20 --no-pager` prüfen.

## Sicherheit / bekannte Grenzen
- Administrative Aktionen (SVXLink-Neustart, Raspberry-Pi-Neustart/Shutdown, Talkgroup-Import und Verwaltung eigener Talkgroups, DTMF-Schnellwahltasten sowie Dashboard-Update) benötigen eine Admin-Anmeldung. Nach erfolgreicher Anmeldung wird ein signiertes HttpOnly-Cookie für 12 Stunden verwendet; das Passwort wird nicht im Browser-Speicher abgelegt. DTMF-Senden ist bewusst ohne Anmeldung möglich. Jeder, der das Dashboard erreichen kann, kann daher DTMF-Sequenzen an SVXLink senden. Das kann je nach SVXLink-Konfiguration auch Steuerfunktionen auslösen. Dashboard nur in einem vertrauenswürdigen LAN oder hinter geeigneter Zugriffskontrolle betreiben; HTTPS wird bei Zugriff über nicht vertrauenswürdige Netze dringend empfohlen.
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
