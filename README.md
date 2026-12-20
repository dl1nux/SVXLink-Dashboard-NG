# SVXLink Dashboard NG

## Hinweis des Autors zu diesem Repository

Warum noch ein Dashboard für SVXLINK? Es gibt doch schon welche!

Ja, das stimmt. Aber keines erfüllte bisher meine persönlichen Anforderungen. Oft sind diese mit Funktionen überfrachtet, die man eh kaum nutzt. Das macht es unübersichtlich und führt auch oft zu Problemen, was Anwender frustrieren kann.

Was sollte ein Dashboard können?

- Es soll die Aktivität auf dem Hotspot/Relais nachvollziehen können
- Es soll Aktionen wie TG-Wechsel oder andere DTMF-Kommandos einfach ermöglichen 
- Es soll die jeweils aktuelle TG-Liste vom FM-Funknetz laden können, damit der Name der TG angezeigt werden kann
- Eigene TGs sollen hinzugefügt werden können, welche unabhängig von der offiziellen Liste sind
- Es soll vollständig ohne PHP laufen. PHP ist eine beliebte Web-Programmiersprache, aber dadurch auch anfällig für Sicherheitslücken.
- Es soll einfach zu installieren und einzurichten sein

Was soll es nicht können und ist auch nicht vorgesehen?

- Editierien von Einstellungen im SVXLINK. Sicher und einfach geht das über SSH (svxlink.conf usw. editieren)
- Ungefragt Aktionen oder updates durchführen.
- Den Anwender überfordern

Ich habe versucht, die ursprünglichen Funktionen des alten PHP Dashboards und auch das gewohnte Aussehen zu erhaltenDas Dashboard wurde jedoch von Grund auf neu entwickelt. Es basiert nicht mehr auf PHP, sondern verwendet Python im Backend sowie HTML, CSS und JavaScript im Frontend.

Das Dashboard ist für die Verwendung mit dem FM-Funknetz und für den deutschen Sprachraum ausgelegt, funktioniert theoretisch aber auch mit anderen Reflektoren. Der Import von Talkgroups funktioniert derzeit nur mit dem FM-Funknetz. Auch ist eine Übersetzung in andere Sprachen derzeit nicht vorgesehen.

Installation in Kürze (ausführlich siehe unten)
- Repository von Githunb herunterladen
- Installationsskript laufen lassen
- Den Pfad für die DMTF-Kommandos in der svxlink.conf anpassen (DTMF_CTRL_PTY in der Simplex/Repeater-Logic)

## Screenshots

Die folgenden Bildschirmfotos zeigen die wichtigsten Bereiche des Dashboards.

| Übersicht | Talkgroups |
|---|---|
| ![Dashboard-Übersicht](docs/screenshots/01-uebersicht.png) | ![Talkgroup-Verzeichnis](docs/screenshots/02-talkgroups.png) |

| DTMF | Administrator-Anmeldung |
|---|---|
| ![DTMF-Eingabe](docs/screenshots/03-dtmf.png) | ![Administrator-Anmeldung](docs/screenshots/04-anmeldung.png) |

| Administration |
|---|
| ![Administration](docs/screenshots/05-administration.png) |


### Bekannte Funktionalitäten im Überblick

- **Infobox:** Die Infobox links auf jeder Seite zeigt den aktuellen Status von SVXLink und enthält eine kleine DTMF-Box für individuelle DTMF-Kommandos.
- **Übersicht:** Auf der Übersichtsseite befinden sich eine Heard-Liste mit den aktuellen Aktivitäten und eine Quick-Button-Box. Mit ihr kann man schnell zu anderen Talkgroups wechseln oder andere DTMF-gesteuerte Funktionen ausführen. Diese Buttons sind im Adminbereich frei konfigurierbar.
- **Talkgroups:** Auf der Seite „Talkgroups“ befindet sich die Liste aller Talkgroups, die dem Dashboard bekannt sind.
- **DTMF:** Auf der DTMF-Seite gibt es ein großes DTMF-Eingabepanel zum Aussenden individueller DTMF-Codes. Jeder Tastendruck sendet den DTMF-Ton sofort.
- **Administration:** Auf der Adminseite stehen diverse administrative Einstellungen zur Verfügung. Dieser Bereich ist passwortgeschützt.
- **FM-Funknetz:** Ein zusätzlicher grüner Tab öffnet das FM-Funknetz-Dashboard `https://dashboard.fm-funknetz.de/` in einem neuen Browser-Tab.

### Eingebaute Verbesserungen im neuen Dashboard

- **Infobox**
  - Zeigt direkt verbundene EchoLink-Stationen an und hebt das Rufzeichen hervor, wenn diese Station gerade spricht.
- **Heard-Liste**
  - Zeigt den vollständigen Zeitstempel inklusive Datum an und sortiert auch über den Tageswechsel hinweg korrekt.
  - Zeigt auch die Aktivitäten von EchoLink-Stationen an, die mit der eigenen Station verbunden sind.
  - EchoLink- und lokale Funk-Aussendungen werden nach Möglichkeit als getrennte Quellen („EchoLink“ bzw. „Funk“) angezeigt. Bei identischem Rufzeichen bleiben beide Quellen in der zusammengefassten Ansicht getrennt.
  - Die Erkennung der eigenen lokalen Aussendung erfolgt anhand des SVXLink-Sendezustands. Eine eindeutige Quellenerkennung ist nur möglich, soweit SVXLink entsprechende Logereignisse liefert.
  - Kann deutlich mehr Einträge anzeigen und ist scrollbar.
  - Kann in zwei Varianten dargestellt werden (Umschaltbar über die Schaltfläche „Alle Einträge“ bzw. „Zusammengefasst“
    - In der klassischen, zusammengefassten Ansicht wird jede Station nur einmal mit dem jeweils letzten Zeitstempel angezeigt.
    - In der chronologischen Ansicht wird jede Aktivität separat mit allen Zeitstempeln angezeigt.
- **Administration**
  - Dashboard-Aktualisierung direkt aus dem GitHub-Repository (alternativ auch über SSH möglich).
  - Linux-System Aktualisierung durchführen (sudo apt update & sudo apt upgrade)
  - Einlesen der offiziellen TG-Liste vom FM-Funknetz-Server.
  - Eigene Talkgroups hinzufügen, falls diese nicht in der offiziellen Liste enthalten sind. Diese bleiben auch nach einem Update der offiziellen Liste erhalten.
  - Systemaktionen durchführen (SVXLink-Neustart, Reboot, Shutdown, Dashboard-Dienst neu starten)
  - Schnellwahltasten (Quick-Buttons) frei konfigurieren.
  - Eigene Einstellungen exportieren und importieren (eigene Talkgroups und Schnellwahltasten).

### Ein wichtiger Hinweis in eigener Sache

Dieses Dashboard wurde maßgeblich unter Zuhilfenahme künstlicher Intelligenz (KI) entwickelt. Der Autor selbst ist kein Programmierer und kann daher nicht jede einzelne Codezeile vollständig verstehen, prüfen oder verifizieren. Auch KI-generierter Code kann Fehler, Sicherheitslücken oder unerwartete Nebenwirkungen enthalten. Bitte betrachtet dieses Dashboard deshalb als rein experimentelle Entwicklung. Es ist ausdrücklich kein fertiges Produkt. Die Benutzung erfolgt auf eigene Gefahr. Ich übernehme keinerlei Haftung für Schäden an Software oder Hardware.

Vor der Installation ist unbedingt eine Kopie bzw. Sicherung der SD-Karte zu erstellen, um zum Ursprungszustand zurückkehren zu können. Das Dashboard sollte nur in geschlossenen Netzwerken verwendet und nicht über das Internet erreichbar gemacht werden. Für bereits bestehende und zukünftige Sicherheitslücken kann keine Garantie übernommen werden. Das Linux-System sollte stets aktuell gehalten werden (`sudo apt update; sudo apt upgrade`).

Support erfolgt ausschließlich über GitHub. Das Dashboard ist kostenfrei und kann gerne geforkt und anderweitig weiterentwickelt werden, sofern dies keinen kommerziellen Hintergrund hat.

Bei Installationsproblemen empfehle ich ChatGPT oder ClaudeCode zu nutzen, dieses Repository zu verlinken und dann das Problem zu schildern. Die KI weiß da schnell zu helfen :-) Falls ihr Fehler im Code feststellt, bitte ein Issue eröffnen und diesen ausführlich beschreiben.

**vy 73 de Attila DL1NUX**


## SVXLINK Dashboard von DL1NUX

PHP-freies Dashboard für SVXLink auf Raspberry Pi OS. Die Oberfläche basiert auf HTML/CSS/JavaScript, das Backend auf Python/FastAPI. Apache2 wird als vorgeschalteter Webserver (Reverse Proxy) verwendet: Der Browser verbindet sich ohne Portangabe über HTTP auf Port 80 mit Apache. Apache leitet die Anfragen intern an Uvicorn/FastAPI auf `127.0.0.1:8765` weiter. Dadurch bleibt der Python-Dienst auf dem Netzwerkinterface nicht direkt erreichbar und benötigt keine Root-Rechte für Port 80.

Apache2 liefert in dieser Architektur nicht die Dashboard-Anwendung aus und führt kein PHP aus. Die Anwendungslogik und API laufen vollständig in Python. PHP wird nicht benötigt. Apache übernimmt den öffentlichen HTTP-Endpunkt und kann bei Bedarf später auch HTTPS bereitstellen.

## Schnellinstallation

Voraussetzung ist ein Raspberry Pi mit Raspberry Pi OS, auf dem SVXLink bereits installiert und eingerichtet ist. Eine Netzwerkverbindung und ein normaler Linux-Benutzer mit sudo-Rechten werden benötigt.

~~~bash
git clone https://github.com/dl1nux/SVXLink-Dashboard-NG.git ~/SVXLink-Dashboard-NG
cd ~/SVXLink-Dashboard-NG
sudo bash install.sh
~~~

Der Installer installiert benötigte Pakete einschließlich Apache2, richtet Dienstbenutzer und Verzeichnisse ein, erstellt die Python-Umgebung, fragt Admin-Zugangsdaten und den Apache-Servernamen ab und installiert systemd-, Apache-, DTMF-PTY- und sudoers-Dateien.

**Warum Apache2?** Apache lauscht auf Port 80 und ist der einzige aus dem LAN angesprochene Webserver. Er leitet die Anfragen als Reverse Proxy an den nur lokal erreichbaren Python-/Uvicorn-Dienst auf `127.0.0.1:8765` weiter. Deshalb kann das Dashboard im Browser einfach mit `http://RASPBERRY-PI-IP/` geöffnet werden. Uvicorn läuft weiterhin als unprivilegierter Benutzer `svxlink-dashboard`; Apache erhält weder Zugriff auf SVXLink-Dateien noch auf den DTMF-PTY. PHP ist nicht installiert und wird nicht verwendet. Nginx oder ein weiterer Proxy sind nicht erforderlich.

- Admin-Benutzername: frei wählbar, Standard admin.
- Admin-Passwort: mindestens 8 Zeichen; erlaubt sind Buchstaben, Ziffern und . _ ! @ # % + = : -
- Apache-ServerName: Hostname, lokale DNS-Adresse oder IP-Adresse, unter der das Dashboard aufgerufen wird. Wenn du es direkt über die IP öffnest, gib hier diese IP ein.
- Der Installer deaktiviert keine anderen Apache-Sites. Wenn bereits ein anderes Dashboard unter `/var/www/html` läuft, kann deshalb weiterhin die alte Apache-Standardseite angezeigt werden. In diesem Fall die Apache-Site wie im Abschnitt **„Wenn nach der Installation noch das alte Dashboard erscheint“** prüfen; der Installer schaltet bestehende Sites absichtlich nicht automatisch ab.
- Bestehende Konfigurationen und Zugangsdaten bleiben erhalten.
- Vorhandene Systemdateien, die der Installer aktualisieren muss, werden vor dem Austausch unter /var/backups/svxlink-dashboard-installer/ gesichert.
- Die originale SVXLink-Konfiguration wird nicht automatisch geändert.

Nur die Voraussetzungen prüfen, ohne Änderungen vorzunehmen:

~~~bash
sudo bash install.sh --check
~~~

Nach erfolgreicher Installation das Dashboard im Browser öffnen:

- http://SERVERNAME/
- http://RASPBERRY-PI-IP/
- Administration: /admin

### Umstieg von einem bestehenden PHP-Dashboard

Der Installer kann neben einem vorhandenen PHP-Dashboard installiert werden. Er löscht weder Dateien unter `/var/www/html` noch deaktiviert er bestehende Apache-Sites oder entfernt PHP automatisch. Plane den Wechsel deshalb in diesen Schritten:

1. **Bestehende Installation prüfen.** Ermittle zuerst die aktiven Apache-Sites und den tatsächlich verwendeten DocumentRoot:
   ```bash
   sudo apache2ctl -S
   ls -l /etc/apache2/sites-enabled/
   ```
   Prüfe außerdem, ob unter `/var/www/html` wirklich nur das alte Dashboard liegt. Das Verzeichnis kann weitere Webseiten oder Dateien enthalten.
2. **Altes Dashboard entfernen (nur wenn es dort ausschließlich liegt).** Entferne nur die Dateien des alten Dashboards. Lösche nicht pauschal `/var/www/html`, wenn dort noch andere Inhalte gebraucht werden. Der neue Installer benötigt dieses Verzeichnis nicht.
3. **PHP optional entfernen.** Das neue Dashboard benötigt kein PHP. Wenn auf dem Raspberry Pi keine andere PHP-Anwendung mehr läuft, deaktiviere zuerst das Apache-PHP-Modul und entferne danach die installierten PHP-Pakete.

   **Apache-PHP-Modul deaktivieren:** Prüfe zuerst die tatsächlich installierten PHP-Pakete und die Versionsnummer des Apache-Moduls:
   ```bash
   dpkg -l | grep -i php
   ```
   Bei einem Paket wie `libapache2-mod-php8.5` lautet der Modulname `php8.5`. Deaktiviere genau dieses Modul und lade Apache neu:
   ```bash
   sudo a2dismod php8.5
   sudo systemctl reload apache2
   ```
   Die Versionsnummer im Befehl muss zu deinem installierten Paket passen (zum Beispiel `php8.4` oder `php8.5`). Falls kein Paket `libapache2-mod-php...` installiert ist, gibt es möglicherweise kein entsprechendes Apache-Modul zum Deaktivieren; fahre dann nicht blind mit `a2dismod` fort.

   **PHP-Pakete entfernen:** Entferne anschließend nur die in der Paketliste tatsächlich installierten PHP-Pakete, indem du ihre Namen einzeln an `sudo apt purge` übergibst. Prüfe die von APT angezeigte Entfernungsliste vor der Bestätigung. **Keine Wildcards wie `'php*'` verwenden.** PHP nicht entfernen, wenn andere Webseiten es noch benötigen. `apt autoremove` ist für die Dashboard-Installation nicht erforderlich.
4. **Neues Dashboard installieren.** Folge der Schnellinstallation und dem Prüfmodus weiter oben. Der Installer richtet einen eigenen Backend-Dienst und einen Apache-vHost ein. Er ändert weder die originale `/etc/svxlink/svxlink.conf` noch den Apache-Benutzer. Auf Raspberry Pi OS ist Apache normalerweise `www-data`; falls die vorhandene Installation bewusst einen anderen Apache-Benutzer verwendet, wird dieser vom Installer nicht automatisch umgestellt.
5. **Apache-Zieladresse beachten.** Bei der Abfrage `Apache-ServerName` den Hostnamen oder die IP-Adresse eingeben, die später im Browser verwendet wird. Wenn du das Dashboard beispielsweise über `http://10.0.0.100/` aufrufst, gib `10.0.0.100` ein und nicht den Standardwert `hotspot`.
6. **Alte Apache-Site gegebenenfalls gezielt deaktivieren.** Der Installer lässt bestehende Sites absichtlich aktiv. Wenn `apache2ctl -S` zeigt, dass `000-default.conf` als Standard-vHost vor dem Dashboard ausgewählt wird, und diese Standardseite nicht mehr gebraucht wird, deaktiviere nur diese Site:
   ```bash
   sudo a2dissite 000-default
   sudo apache2ctl configtest
   sudo systemctl reload apache2
   ```
   Bei einer anderen alten Dashboard-Site verwende deren tatsächlichen Namen aus `sites-enabled`. Nicht pauschal alle Apache-Sites deaktivieren.

Die DTMF-PTY-Einrichtung ist ein eigener Schritt. Beachte dazu den Abschnitt **DTMF einmalig aktivieren**. Für den normalen Dashboard-Start ist kein Neustart von SVXLink erforderlich; starte SVXLink nur neu, wenn du dessen DTMF-Konfiguration tatsächlich geändert hast. Eine kurze Funkunterbrechung ist dann möglich.

### DTMF einmalig aktivieren

Das Dashboard sendet DTMF über ein gemeinsames Pseudo-Terminal (PTY), das SVXLink bereitstellt. Der empfohlene Pfad lautet:

~~~ini
DTMF_CTRL_PTY=/run/svxlink-dtmf/dtmf_ctrl
~~~

**Bei einer Umstellung von einem älteren Dashboard:** Ein vorhandener Eintrag wie `DTMF_CTRL_PTY=/dev/shm/simplex_dtmf_ctrl` oder ein anderer alter PTY-Pfad wird vom Installer nicht automatisch in der originalen SVXLink-Konfiguration ersetzt. Prüfe deshalb zuerst den aktiven Eintrag:

~~~bash
grep -n 'DTMF_CTRL_PTY' /etc/svxlink/svxlink.conf
~~~

Bearbeite die Datei:

~~~bash
sudo nano /etc/svxlink/svxlink.conf
~~~

Ändere den Eintrag im tatsächlich verwendeten Logic-Abschnitt auf den neuen Pfad:

~~~ini
DTMF_CTRL_PTY=/run/svxlink-dtmf/dtmf_ctrl
~~~

Prüfe außerdem die Dashboard-Einstellung:

~~~bash
grep -n 'control_pty' /etc/svxlink-dashboard/config.yaml
~~~

Empfohlen ist `control_pty: auto`. Damit liest das Dashboard den PTY-Pfad aus der SVXLink-Konfiguration. Wenn dort ein fester alter Pfad eingetragen ist, ändere ihn auf `auto` oder auf `/run/svxlink-dtmf/dtmf_ctrl`.

**Systemdateien und PTY-Helfer aktualisieren:** Wenn eine bestehende Installation auf die aktuelle PTY-Einrichtung umgestellt wird, zuerst das Repository aktualisieren und den Installer erneut ausführen. Der Installer installiert bzw. aktualisiert die benötigten systemweiten PTY-Helfer und systemd-Dateien. Er überschreibt nicht die originale SVXLink-Konfiguration:

~~~bash
cd /opt/svxlink-dashboard
git status
git pull --ff-only origin main
sudo bash install.sh
~~~

Danach SVXLink neu starten, damit es den neuen PTY-Link anlegt. Eine kurze Funkunterbrechung ist möglich:

~~~bash
sudo systemctl restart svxlink
sudo systemctl restart svxlink-dashboard
~~~

Kontrolle:

~~~bash
sudo ls -lL /run/svxlink-dtmf/dtmf_ctrl
sudo readlink -f /run/svxlink-dtmf/dtmf_ctrl
~~~

Der Link muss auf ein Gerät unter `/dev/pts/` zeigen. Das eigentliche PTY-Gerät sollte typischerweise dem Benutzer `svxlink` gehören, die Gruppe `svxlink-pty` haben und Gruppen-Schreibrechte besitzen (zum Beispiel `crw-rw----`). Der Dashboard-Dienst ist Mitglied der Gruppe `svxlink-pty`; Apache erhält absichtlich keinen PTY-Zugriff.

Wenn das Dashboard weiterhin keinen Schreibzugriff meldet oder DTMF nicht funktioniert, prüfe die Gruppen- und Prozessrechte im Abschnitt **„DTMF-PTY und Berechtigungen“** sowie die Diagnosebefehle weiter unten. Nicht mit `chmod 777` oder durch Änderungen an den Rechten von `/dev/shm` umgehen.

### Wenn nach der Installation noch das alte Dashboard erscheint

Das neue Dashboard wird von Apache als eigener virtueller Host eingerichtet und leitet Anfragen an das Python-Backend auf `127.0.0.1:8765` weiter. Eine ältere Dashboard-Installation unter `/var/www/html` kann aber weiterhin über eine bereits aktivierte Apache-Site (häufig `000-default.conf`) ausgeliefert werden. Das Verzeichnis `/var/www/html` wird vom Installer bewusst weder gelöscht noch verändert.

Zuerst prüfen, welche virtuellen Hosts Apache tatsächlich verwendet:

~~~bash
sudo apache2ctl -S
ls -l /etc/apache2/sites-enabled/
~~~

Rufe das Dashboard mit genau dem Hostnamen bzw. der IP-Adresse auf, die du im Installer als Apache-ServerName eingetragen hast. Soll es direkt über die Raspberry-Pi-IP erreichbar sein, muss diese IP beim ServerName eingetragen sein. Wenn der Browser die IP aufruft, aber nur ein anderer ServerName konfiguriert ist, kann Apache stattdessen den zuerst geladenen Standard-vHost auswählen.

Wenn `000-default.conf` oder eine andere alte Dashboard-Site noch aktiv ist und nicht mehr benötigt wird, diese gezielt deaktivieren. Beispiel für die Debian/Raspberry-Pi-OS-Standardseite:

~~~bash
sudo a2dissite 000-default
sudo apache2ctl configtest
sudo systemctl reload apache2
~~~

Bei einer eigenen alten Dashboard-Site statt `000-default` deren tatsächlichen Site-Namen aus `/etc/apache2/sites-enabled/` verwenden, zum Beispiel:

~~~bash
sudo a2dissite alter-dashboard.conf
sudo apache2ctl configtest
sudo systemctl reload apache2
~~~

Danach erneut prüfen:

~~~bash
sudo apache2ctl -S
~~~

**Wichtig:** Nicht pauschal alle Apache-Sites deaktivieren. Wenn auf dem Raspberry Pi weitere Webseiten laufen, diese aktiviert lassen und die vHost-Zuordnung gezielt anhand von `apache2ctl -S` korrigieren. Auch `/var/www/html` nicht blind löschen: Das Verzeichnis kann weitere Webseiten oder Dateien enthalten. Falls die alte Startseite nach der Apache-Korrektur nur im Browser weiter erscheint, die Seite mit Strg+F5 neu laden oder in einem privaten Browserfenster testen.

### Wenn das Dashboard nicht lädt oder das Backend nicht erreichbar ist

Wenn der Browser noch eine Apache-Standardseite wie `Index of /` zeigt, ist meist noch eine andere Apache-Site als Standard-vHost aktiv. Prüfe den Abschnitt **„Wenn nach der Installation noch das alte Dashboard erscheint“** und kontrolliere insbesondere `sudo apache2ctl -S`.

Wenn der Installer meldet `Backend-Prüfung fehlgeschlagen: Connection refused`, bedeutet das, dass auf `127.0.0.1:8765` zum Prüfzeitpunkt keine Verbindung angenommen wurde. Die Meldung allein sagt noch nicht, warum. `systemctl is-active` bzw. die Meldung „Dashboard-Dienst läuft“ ersetzt deshalb nicht die Prüfung des HTTP-Backends. Führe diese Diagnosebefehle aus:

~~~bash
sudo systemctl status svxlink-dashboard --no-pager -l
sudo journalctl -u svxlink-dashboard -n 50 --no-pager
sudo ss -ltnp | grep 8765
curl -i --max-time 5 http://127.0.0.1:8765/api/status
~~~

- Wenn `systemctl status` einen Fehler oder wiederholte Neustarts zeigt, zuerst die konkrete Fehlermeldung im Journal beheben.
- Wenn `ss` keine Zeile für Port `8765` zeigt, lauscht das Backend nicht. Das Journal enthält normalerweise den Grund.
- Wenn das Backend lokal mit `curl` antwortet, aber der Browser nicht, Apache-vHost und Weiterleitung prüfen: `sudo apache2ctl -S`, `sudo apache2ctl configtest` und `ls -l /etc/apache2/sites-enabled/`.
- Nach einer Apache-Konfigurationsänderung erst `apache2ctl configtest` ausführen und Apache nur bei `Syntax OK` neu laden: `sudo systemctl reload apache2`.

Apache-Fehler wie `AH00558` (fehlender globaler ServerName) sind zunächst nur eine Warnung. Wenn `apache2ctl configtest` trotzdem `Syntax OK` meldet, verhindert diese Warnung die Dashboard-Weiterleitung nicht.

Nicht vorsorglich SVXLink neu starten oder `/etc/svxlink/svxlink.conf` ändern, um einen Backend- oder Apache-Fehler zu beheben. Diese Komponenten sind getrennt. SVXLink nur dann neu starten, wenn du dessen DTMF-PTY-Eintrag wie im DTMF-Abschnitt beschrieben geändert hast.

## Funktionen

- Statusübersicht mit aktiven Logics, Modulen, Talkgroup, Repeater-/TX-Status, Reflektor/Funknetz, EchoLink und Systeminformationen
- Heard-Liste mit Zeit, Rufzeichen, Talkgroup und Talkgroup-Name, QRZ-Verlinkung und umschaltbarer Ansicht
- EchoLink-Verbindungsanzeige und einfache Heard-Erkennung
- Talkgroup-Verzeichnis mit Import der offiziellen Liste sowie separaten eigenen Talkgroups
- Talkgroup-Auswahl, die den konfigurierten DTMF-Code sendet
- Manuelle DTMF-Eingabe und im Adminbereich bearbeitbare Schnellwahltasten
- Adminbereich mit Systemaktionen, kontrolliertem Dashboard-Update aus GitHub sowie Browser-Export und -Import eigener Einstellungen

> Hinweis: SVXLink-Logmeldungen unterscheiden sich je nach Version und Modulen. Heard- und EchoLink-Erkennung sind generische Regeln und sollten mit dem tatsächlichen Logfile geprüft werden.

## Installation im Detail

### Was der Installer einrichtet

| Komponente | Einrichtung |
|---|---|
| Pakete | git, Python 3, venv/pip, Apache2 (Reverse Proxy) und sudo |
| Dienstkonto | svxlink-dashboard mit eigener Gruppe |
| PTY-Gruppe | svxlink-pty; Apache/www-data wird nicht Mitglied |
| Programm | /opt/svxlink-dashboard; Git-Repository gehört dem aufrufenden normalen Linux-Benutzer |
| Python | Virtuelle Umgebung unter /opt/svxlink-dashboard/venv |
| Konfiguration | /etc/svxlink-dashboard/config.yaml und auth.env werden nur angelegt, wenn sie fehlen |
| Laufzeitdaten | /var/lib/svxlink-dashboard/ |
| Backend | systemd-Dienst svxlink-dashboard, gebunden an 127.0.0.1:8765 |
| Webserver | Apache Reverse Proxy auf Port 80 |
| DTMF-PTY | /run/svxlink-dtmf/, tmpfiles-Regel, SVXLink-Drop-in und Hilfsskripte |
| Admin-Aktionen | Eng begrenzte sudoers-Regeln und root-eigenes Update-Skript |

Der Installer kann erneut ausgeführt werden. Er behält lokale YAML-Konfiguration, Zugangsdaten und Laufzeitdaten bei. Geänderte, vom Installer verwaltete Systemdateien werden vor dem Austausch gesichert. Ein vorhandenes Git-Arbeitsverzeichnis mit lokalen Änderungen wird nicht überschrieben; der Installer bricht in diesem Fall ab.

Der Installer installiert das Repository nach /opt/svxlink-dashboard. Wird er aus einem bereits geklonten Repository gestartet, verwendet er dieses als lokale Quelle. Andernfalls klont er die offizielle main-Branch.

### Eigene Einstellungen exportieren und importieren

Im Adminbereich können die eigenen DTMF-Schnellwahltasten und eigenen Talkgroups gemeinsam als JSON-Datei exportiert und auf einem anderen Gerät wieder importiert werden. Der Download und die Dateiauswahl erfolgen direkt im Browser; SSH, FTP oder ein manueller Dateitransfer auf den Raspberry Pi sind dafür nicht erforderlich. Die exportierte Datei kann beispielsweise auf dem PC gespeichert und beim neuen Dashboard über „Einstellungen importieren“ ausgewählt werden.

Der Import zeigt vor dem Speichern die Anzahl der enthaltenen Schnellwahltasten und Talkgroups und fragt nach einer Bestätigung. Er ersetzt anschließend die vorhandenen eigenen Schnellwahltasten und eigenen Talkgroups vollständig. Offizielle Talkgroups, Admin-Zugangsdaten, SVXLink-Konfiguration, Dashboard-Konfiguration und andere Laufzeitdaten werden nicht exportiert oder verändert. Die Importdatei wird auf Formatversion und Einträge geprüft; maximal 30 Schnellwahltasten und 1000 eigene Talkgroups sind zulässig.

Die Exportdatei enthält persönliche DTMF-Codes und sollte entsprechend vertraulich aufbewahrt werden. Sie ist kein vollständiges System-Backup und enthält keine Zugangsdaten.

### Wichtige Pfade

| Pfad | Zweck | Bearbeitung |
|---|---|---|
| /etc/svxlink-dashboard/config.yaml | Dashboard-Einstellungen wie SVXLink-Konfigurations-/Logpfad, DTMF-Prefix und Aktualisierungsintervalle | Mit sudo nano bearbeiten; danach Dashboard-Dienst neu starten |
| /etc/svxlink-dashboard/auth.env | Admin-Benutzer und Passwort | Mit sudo nano bearbeiten; Rechte root:svxlink-dashboard, 0640; danach Dashboard neu starten |
| /etc/svxlink/svxlink.conf | Originale SVXLink-Konfiguration einschließlich Logic und DTMF_CTRL_PTY | Mit sudo nano bearbeiten; danach SVXLink neu starten |
| /var/log/svxlink | SVXLink-Logdatei bzw. Logverzeichnis | Wird von SVXLink geschrieben; tatsächlichen Pfad ggf. in config.yaml eintragen |
| /var/lib/svxlink-dashboard/quick-buttons.json | DTMF-Schnellwahltasten | Im Adminbereich bearbeiten |
| /var/lib/svxlink-dashboard/talkgroups_official.json | Zuletzt erfolgreich importierte offizielle TG-Liste | Automatisch gepflegt |
| /var/lib/svxlink-dashboard/talkgroups_custom.json | Eigene Talkgroups | Im Adminbereich bearbeiten |
| /var/lib/svxlink-dashboard/talkgroups_metadata.json | Import-Metadaten | Automatisch gepflegt |
| /var/lib/svxlink-dashboard/update-status.json | Status des letzten Dashboard-Updates | Automatisch gepflegt |
| /etc/apache2/sites-available/svxlink-dashboard.conf | Apache-vHost und ServerName | Mit sudo nano bearbeiten; apache2ctl configtest, danach Apache neu laden |
| /etc/systemd/system/svxlink-dashboard.service | Backend-Dienst, Benutzer und Dateisystemrechte | Vorlage deploy/svxlink-dashboard.service; nach Änderung systemctl daemon-reload |
| /etc/tmpfiles.d/svxlink-dtmf.conf | Erstellt /run/svxlink-dtmf beim Boot | Vorlage deploy/svxlink-dtmf-tmpfiles.conf |
| /etc/systemd/system/svxlink.service.d/dtmf-pty.conf | PTY-Hooks beim SVXLink-Start | Vorlage deploy/svxlink-dtmf-pty.conf; danach systemctl daemon-reload |
| /usr/local/sbin/svxlink-dtmf-pty-* | PTY-Bereinigung und Rechtevergabe | Aus den gleichnamigen Vorlagen in deploy/ installieren |
| /etc/sudoers.d/svxlink-dashboard | Freigaben für Systemaktionen und Dashboard-Update | Ausschließlich mit visudo bearbeiten und prüfen |
| /usr/local/sbin/svxlink-dashboard-update | Root-eigenes Dashboard-Update-Skript | Vorlage deploy/svxlink-dashboard-update |
| /usr/local/sbin/svxlink-system-update | Root-eigenes apt-Systemupdate-Skript | Vorlage deploy/svxlink-system-update |

### Dashboard-Konfiguration

Die Vorlage befindet sich im Repository unter config.example.yaml. Die aktive Datei liegt unter /etc/svxlink-dashboard/config.yaml.

Wichtige Einstellungen:

- svxlink.config_file: Pfad zur nur lesend verwendeten SVXLink-Konfiguration.
- svxlink.log_file: Logdatei oder Logverzeichnis.
- svxlink.log_format: Optionales Format der Log-Zeitstempel. `standard` (Standardwert) verwendet die bisherige SVXLink-Zeitstempelerkennung. Mit `iso8601` wird das alternative Parsing für ISO-8601-/systemd-Journal-Zeilen aktiviert, z. B. `2026-12-06T10:14:35.909023+01:00 HOST svxlink[904]: ReflectorLogic: Talker start ...`. Der Zeitstempel wird inklusive Zeitzonenoffset eingelesen und für die Heard-Liste in die lokale Zeitzone des Raspberry Pi umgerechnet; angezeigt wird er wie bisher sekundengenau. Die Einstellung wirkt sowohl auf die Heard-Zeitstempel als auch auf die rückwärts eingelesene Log-Historie. Beispiel in `/etc/svxlink-dashboard/config.yaml`:
  ```yaml
  svxlink:
    log_format: iso8601
  ```
  Die Einstellung ist optional; ohne diesen Eintrag bleibt das bisherige Parsing aktiv.
- svxlink.service_name: systemd-Service; die mitgelieferte sudoers-Regel ist auf svxlink ausgelegt.
- dtmf.control_pty: auto liest DTMF_CTRL_PTY aus den konfigurierten Logics; ein absoluter Pfad überschreibt die automatische Ermittlung.
- dtmf.talkgroup.prefix, start und suffix: bilden den DTMF-Code zur Talkgroup-Auswahl.
- refresh.status_seconds: Aktualisierung von Status, Heard-Liste und EchoLink (Standard 1 Sekunde; gültig 0,5 bis 30 Sekunden).
- refresh.history_days: Beim Start rückwärts ermittelte Log-Historie, die eingelesen wird (Standard 3 Tage; gültig 1 bis 365 Tage). Ältere Logzeilen werden bereits beim Start übersprungen; neue Ereignisse werden danach fortlaufend verarbeitet.
- refresh.system_info_seconds: Aktualisierungsintervall der Systeminformationen.
- system_actions: schaltet Systemaktionen im Adminbereich ein oder aus.

YAML ist ein einrückungssensibles Format. Leerzeichen statt Tabs verwenden. Nach Änderungen an config.yaml den Dashboard-Dienst neu starten.

### DTMF-PTY und Berechtigungen

SVXLink erzeugt für DTMF_CTRL_PTY ein Pseudo-Terminal und einen symbolischen Link auf das Gerät unter /dev/pts/. Die Einrichtung verwendet /run/svxlink-dtmf/dtmf_ctrl.

- /run/svxlink-dtmf wird bei jedem Boot durch systemd-tmpfiles mit svxlink:svxlink-pty, Modus 0770, angelegt.
- Der Symlink bleibt Eigentum von svxlink, damit SVXLink ihn beim Neustart ersetzen kann.
- Das PTY-Zielgerät erhält Gruppe svxlink-pty und Modus 0660.
- svxlink-dashboard ist Mitglied der Gruppe svxlink-pty.
- Apache/www-data erhält keinen PTY-Zugriff.

Der Kernel-Symlink-Schutz bleibt eingeschaltet. Nicht auf /dev/shm ausweichen, den Symlink nicht auf svxlink-dashboard um-eigentümern und PrivateDevices=yes für den Dashboard-Dienst nicht aktivieren.

Der normale Benutzer `pi` ist absichtlich nicht automatisch Mitglied von `svxlink-pty`. Deshalb kann er das Verzeichnis und den PTY-Link ohne zusätzliche Berechtigung nicht auflisten oder auflösen. Für reine Diagnose reichen die folgenden Befehle mit `sudo`:

~~~bash
sudo ls -l /run/svxlink-dtmf/dtmf_ctrl
sudo readlink -f /run/svxlink-dtmf/dtmf_ctrl
~~~

Optional kann `pi` dauerhaft in die PTY-Gruppe aufgenommen werden:

~~~bash
sudo usermod -aG svxlink-pty pi
~~~

Danach vollständig abmelden und neu anmelden. Diese Gruppenmitgliedschaft gewährt nicht nur Lesemöglichkeit für den Link, sondern direkten Zugriff auf das PTY und damit die Möglichkeit, DTMF-Steuersequenzen zu senden. Sie ist für den normalen Dashboard-Betrieb nicht erforderlich. Weder die Verzeichnisrechte aufweichen noch `chmod 777` verwenden.

### Rechte auf SVXLink-Konfiguration und Logdateien

Das Backend läuft als svxlink-dashboard. Es benötigt Leserechte auf die konfigurierte svxlink.conf und das SVXLink-Log. Die konkreten Eigentümer und Gruppen unterscheiden sich je nach Installation. Prüfen:

~~~bash
sudo -u svxlink-dashboard test -r /etc/svxlink/svxlink.conf && echo lesbar
sudo -u svxlink-dashboard test -r /var/log/svxlink && echo lesbar
~~~

Bei abweichenden Pfaden die tatsächlichen Pfade verwenden und svxlink.config_file bzw. svxlink.log_file anpassen. Nicht pauschal Apache oder www-data Zugriff auf SVXLink-Dateien geben.

## Raspberry-Pi-System aktualisieren

Im Adminbereich steht zusätzlich **„Systemupdate starten“** zur Verfügung. Die Funktion führt nacheinander `apt-get update` und `apt-get upgrade` aus. Sie verwendet ausdrücklich **kein** `full-upgrade` und entfernt keine Pakete automatisch. Vorhandene Paket-Konfigurationsdateien werden bei Rückfragen bevorzugt beibehalten.

Das Update läuft als eigener systemd-Hintergrunddienst mit einem fest vorgegebenen Root-Skript. Der Dashboard-Prozess erhält keine allgemeine Root-Shell oder beliebigen Root-Befehle; sudoers erlaubt nur den Start dieses festgelegten Skripts. Ein laufendes Update wird durch das Schließen des Browsers nicht beendet. Es kann immer nur ein Systemupdate gleichzeitig laufen.

Der Adminbereich zeigt unabhängig vom optionalen Ausgabefenster einen der folgenden Zustände:
- Update läuft
- Update erfolgreich abgeschlossen
- Update mit Fehler abgebrochen
- Neustart erforderlich

Über **„Update-Ausgabe anzeigen“** lässt sich die laufende bzw. zuletzt gespeicherte Konsolenausgabe in einem Popup öffnen. Angezeigt werden maximal die letzten 100 KB. Status und Ausgabe sind nur nach Admin-Anmeldung abrufbar. Ein erkannter Neustartbedarf wird anhand von `/var/run/reboot-required` gemeldet; der Neustart wird nicht automatisch ausgeführt.

Die Funktion aktualisiert das Betriebssystem und installierte Debian-Pakete, nicht die Dashboard-Programmversion. Sie kann auch SVXLink-, Apache- oder Kernel-Pakete aktualisieren. Daher nur starten, wenn eine mögliche kurze Unterbrechung des Funk-/Dashboard-Betriebs vertretbar ist. Nach einem Update mit Neustart-Hinweis den Raspberry Pi zu einem geeigneten Zeitpunkt manuell neu starten.

Der Installer installiert das fest definierte Skript nach `/usr/local/sbin/svxlink-system-update` und ergänzt die eng begrenzte sudoers-Freigabe. Zusätzlich synchronisiert ab dieser Version auch der normale **Dashboard aktualisieren**-Button das Systemupdate-Skript und die zugehörige sudoers-Regel. Eine bestehende Installation muss dieses aktualisierte Dashboard-Update-Skript zunächst einmalig übernehmen: Dazu nach dem Dashboard-Update den Installer einmal erneut ausführen. Danach werden diese Hilfsdateien bei jedem normalen Dashboard-Update automatisch mit aktualisiert.

## Dashboard aktualisieren

Der normale Weg ist der Button „Dashboard aktualisieren“ im Adminbereich. Er prüft Branch, Remote-Adresse, Git-Status und Fast-Forward-Möglichkeit. Bei lokalen oder nicht versionierten Änderungen bricht er ab, ohne Dateien zu überschreiben. Python-Abhängigkeiten werden nur neu installiert, wenn sich requirements.txt geändert hat.

Voraussetzungen für den Update-Button werden durch den Installer eingerichtet. Das Repository muss unter /opt/svxlink-dashboard einem normalen Linux-Benutzer gehören und auf main stehen.

Grenze des automatischen Updates: Es aktualisiert die Programmdateien und bei Bedarf Python-Abhängigkeiten. Es kopiert Änderungen aus deploy/ nicht automatisch in die Systempfade und verändert weder /etc/svxlink-dashboard/ noch /etc/svxlink/svxlink.conf oder Laufzeitdaten. Wenn ein Release Änderungen an systemd, Apache, sudoers oder den PTY-Hilfsdateien enthält, den Installer erneut ausführen oder die betroffenen Dateien aus deploy/ gezielt installieren. Vorhandene lokale Anpassungen an verwalteten Systemdateien werden dabei im Backup-Verzeichnis gesichert.

Manuelles Programmupdate als Eigentümer des Repositorys (nicht mit sudo git):

~~~bash
cd /opt/svxlink-dashboard
git status
git pull --ff-only origin main
/opt/svxlink-dashboard/venv/bin/pip install -r /opt/svxlink-dashboard/requirements.txt
sudo systemctl restart svxlink-dashboard
~~~

## Diagnose

~~~bash
sudo systemctl status svxlink-dashboard --no-pager
sudo journalctl -u svxlink-dashboard -n 50 --no-pager
sudo journalctl -u svxlink -n 50 --no-pager
sudo journalctl -t svxlink-dtmf-pty -n 20 --no-pager
sudo apache2ctl configtest
~~~

Die Übersichtsseite zeigt Diagnosehinweise zu nicht lesbarer Konfiguration, nicht erreichbarem Logfile und fehlendem DTMF-PTY. DTMF-Schreibfehler werden beim Sendeversuch angezeigt.

## Sicherheit und bekannte Grenzen

- Administrative Aktionen (SVXLink-Neustart, Pi-Neustart/Shutdown, Talkgroup-Import und -Verwaltung, Schnellwahltasten und Dashboard-Update) benötigen eine Admin-Anmeldung. Die Anmeldung verwendet ein signiertes HttpOnly-Cookie für 12 Stunden.
- DTMF-Senden ist absichtlich ohne Anmeldung möglich. Jeder, der das Dashboard erreichen kann, kann DTMF-Sequenzen an SVXLink senden. Je nach SVXLink-Konfiguration können diese Steuerfunktionen auslösen.
- Das Dashboard nur in einem vertrauenswürdigen LAN oder hinter geeigneter Zugriffskontrolle betreiben. Bei Zugriff über nicht vertrauenswürdige Netze HTTPS verwenden.
- Apache2 ist der vorgeschaltete Reverse Proxy auf Port 80 (optional später auch HTTPS). Er leitet ausschließlich an Uvicorn auf `127.0.0.1:8765` weiter. Der Python-Dienst bleibt an localhost gebunden und läuft als unprivilegierter Benutzer `svxlink-dashboard`.
- Apache benötigt weder PHP noch Zugriff auf SVXLink-Konfiguration, Logdateien oder DTMF-PTY.
- Die SVXLink-Konfiguration wird vom Dashboard nicht verändert.
- Heard- und EchoLink-Erkennung hängen von den tatsächlichen SVXLink-Logmeldungen ab und müssen bei abweichenden Versionen/Modulen geprüft werden.
