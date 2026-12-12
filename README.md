# Raspberry-Pi-System aktualisieren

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
