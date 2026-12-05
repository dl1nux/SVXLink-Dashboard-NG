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
```

Projekt nach `/opt/svxlink-dashboard` kopieren und Abhängigkeiten installieren:
```bash
sudo python3 -m venv /opt/svxlink-dashboard/venv
sudo /opt/svxlink-dashboard/venv/bin/pip install -r /opt/svxlink-dashboard/requirements.txt
sudo install -d -m 0750 -o root -g svxlink-dashboard /etc/svxlink-dashboard
sudo cp config.example.yaml /etc/svxlink-dashboard/config.yaml
sudo chmod 640 /etc/svxlink-dashboard/config.yaml
```

Admin-Zugangsdaten separat in `/etc/svxlink-dashboard/auth.env` hinterlegen (niemals committen):
```ini
DASHBOARD_ADMIN_USER=admin
DASHBOARD_ADMIN_PASSWORD=LANGES_EIGENES_PASSWORT
```
Datei mit `root:svxlink-dashboard`, Modus `0640` schützen.

Konfiguration:
- `svxlink.config_file`: Pfad zur nur lesend verwendeten `svxlink.conf`
- `svxlink.log_file`: Logdatei oder Logverzeichnis
- `svxlink.service_name`: systemd-Service
- `dtmf.control_pty`: SVXLink-Control-PTY
- `dtmf.talkgroup.prefix`: DTMF-Prefix (z. B. `91`)
- `data/talkgroups.json`: ID-zu-Name-Zuordnung aus dem Originalformat

systemd-Unit und Apache-vHost liegen in `deploy/`. Beispiel-Sudoers-Datei vor Verwendung prüfen und mit `visudo -cf` validieren. Nur die drei fest definierten Aktionen freigeben. Apache läuft nicht als SVXLink-Benutzer. HTTPS wird dringend empfohlen.

## Sicherheit / bekannte Grenzen
- Admin- und DTMF-Aktionen benötigen HTTP Basic Auth; ohne TLS nur im vertrauenswürdigen LAN betreiben.
- Keine frei übermittelten Shell-Kommandos; Systemaktionen sind fest whitelisted.
- Konfigurationsdatei wird nicht verändert.
- Logrotation wird anhand Inode/Dateigröße erkannt; bei komplexen Logsetups Pfad anpassen.
