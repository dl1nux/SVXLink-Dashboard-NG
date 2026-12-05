# SVXLink Dashboard NG

PHP-freies Dashboard für SVXLink auf Raspberry Pi OS (erster Preview-Stand).

## Enthalten
- Read-only-Auswertung von `svxlink.conf`
- Logfile-Tail mit Ereignis-Feed, Heard-Liste (Zeit, Rufzeichen, TG, TG-Name) und einfacher EchoLink-Erkennung
- Talkgroup-Verzeichnis als JSON-Datenmapping, aus dem ursprünglichen `include/tgdb.php` übernommen
- Talkgroup-Auswahl erzeugt `*{Prefix}{TG}#`; Prefix in YAML konfigurierbar
- Manuelle DTMF-Eingabe, Schnellwahltasten, CPU/RAM/Pi-Modell/OS/Architektur
- Basic-authentifizierter Adminbereich für feste Systemaktionen

> **Preview:** SVXLink-Logmeldungen variieren zwischen Versionen/Modulen. Heard- und EchoLink-Erkennung sind generische Startregeln und müssen mit einem echten Logfile validiert werden. Der DTMF-PTY-Pfad und die Rechte sind installationsabhängig.

## Installation

Zusätzliche Raspberry-Pi-OS-Pakete:
```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip apache2
sudo a2enmod proxy proxy_http headers
sudo useradd --system --home /opt/svxlink-dashboard --shell /usr/sbin/nologin svxlink-dashboard
sudo install -d -o svxlink-dashboard -g svxlink-dashboard /opt/svxlink-dashboard
sudo install -d -m 0750 -o root -g svxlink-dashboard /etc/svxlink-dashboard
```

Projektdateien nach `/opt/svxlink-dashboard` kopieren. Dann:
```bash
sudo python3 -m venv /opt/svxlink-dashboard/venv
sudo /opt/svxlink-dashboard/venv/bin/pip install -r /opt/svxlink-dashboard/requirements.txt
sudo cp config.example.yaml /etc/svxlink-dashboard/config.yaml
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
sudo cp deploy/svxlink-dashboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now svxlink-dashboard
sudo cp deploy/apache-svxlink-dashboard.conf /etc/apache2/sites-available/svxlink-dashboard.conf
sudo a2ensite svxlink-dashboard
sudo systemctl reload apache2
```
Dashboard: `http://<raspberry-pi-ip>/`. HTTPS wird dringend empfohlen, insbesondere bei Zugriff außerhalb eines vertrauenswürdigen LAN.

## Konfiguration
Alle installationsabhängigen Werte liegen in `/etc/svxlink-dashboard/config.yaml`. `config.example.yaml` enthält die Standardwerte:
- `svxlink.config_file`: Pfad zur nur lesend verwendeten `svxlink.conf`
- `svxlink.log_file`: Logdatei oder Logverzeichnis
- `svxlink.service_name`: systemd-Service
- `dtmf.control_pty`: SVXLink-Control-PTY
- `dtmf.talkgroup.prefix`: DTMF-Prefix (z. B. `91`)
- `data/talkgroups.json`: ID-zu-Name-Zuordnung aus dem Originalformat

Rufzeichen und Logik-/Modulparameter werden aus `svxlink.conf` gelesen; sie werden nicht separat im Dashboard gepflegt.

## Sicherheit / bekannte Grenzen
- Admin- und DTMF-Aktionen benötigen HTTP Basic Auth; ohne TLS nur im vertrauenswürdigen LAN betreiben.
- Keine frei übermittelten Shell-Kommandos; Systemaktionen sind fest whitelisted.
- Die SVXLink-Konfiguration wird nicht verändert.
- Logrotation wird anhand Inode/Dateigröße erkannt; bei komplexen Logsetups Logpfad anpassen.
