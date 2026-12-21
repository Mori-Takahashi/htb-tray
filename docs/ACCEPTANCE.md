# Abnahme-Checkliste (Kali-VM)

Die Menünamen beziehen sich auf die deutsche Linux-Oberfläche. Verwende eine Test-VM mit synthetischen Daten.

## Installation und Ersteinrichtung

- [ ] `sudo apt install ./htb-tray_2.0.0_all.deb` → Installation ohne Fehler, `htb-tray --version` zeigt die Version.
- [ ] `htb-tray &` starten → Tray-Icon erscheint im XFCE-Panel.
- [ ] Erster Start → Einrichtungsdialog („Willkommen") mit Sprache, Passwortlos, Autostart, Super+H, Update-Prüfung erscheint; nach „OK" erscheint er nicht mehr.
- [ ] Sprache auf „Automatisch" bei deutscher Systemsprache → Oberfläche ist Deutsch.

## Passwortlos und pkexec

- [ ] Passwortlos AUS: Host im Schnell-Dialog hinzufügen → pkexec-Dialog erscheint mit dem Text „Zum Ändern von /etc/hosts, der VPN-Verbindung oder des passwortlosen Modus von htb-tray ist eine Authentifizierung erforderlich".
- [ ] Gleiche Aktion direkt noch einmal → pkexec fragt erneut (kein Merken).
- [ ] Einstellungen → Passwortlos einschalten → Passwortabfrage (pkexec), danach Meldung „Gilt nach Ab- und erneutem Anmelden"; Einstellungen zeigt bis dahin den Hinweis „Ausstehend".
- [ ] Ab- und wieder anmelden → `sudo -n -l /usr/lib/htb-tray/htb-tray-helper` → Exit-Code 0, Pfad wird ausgegeben, keine Passwortabfrage; Hinweis „Ausstehend" ist weg.
- [ ] Passwortlos AN (nach Neu-Login): Host hinzufügen/ändern → kein Passwortdialog.
- [ ] Einstellungen → Passwortlos ausschalten → keine Passwortabfrage, Meldung „Gilt nach Ab- und erneutem Anmelden"; danach ab-/anmelden → Hosts-Änderung zeigt wieder den pkexec-Dialog.

## Hosts und Bedienung

- [ ] Super+H → Schnell-Dialog „Host hinzufügen" öffnet sich; `box dev` + IP + Enter → Eintrag `box.htb dev.box.htb` in `/etc/hosts` im Block `# >>> htb-tray managed >>>`.
- [ ] Mittelklick aufs Tray-Icon → Schnell-Dialog öffnet sich.
- [ ] Linksklick aufs Icon → Hosts-Fenster öffnet sich.
- [ ] Hosts-Fenster: Eintrag hinzufügen, per Doppelklick bearbeiten, Häkchen aus/an (Zeile wird `#off` und wieder aktiv), löschen → `cat /etc/hosts` entspricht jeweils.
- [ ] Nach Löschen: „Rückgängig" (bzw. Strg+Z) innerhalb ca. 10 s → Eintrag ist wieder da.
- [ ] Strg+F, Text eingeben → Tabelle zeigt nur passende Zeilen (IP, Hostname, Notiz).
- [ ] Kopier-Vorlagen: Tray → Hosts → Box → „Befehl kopieren" → Befehl in der Zwischenablage, `{ip}`/`{host}` ersetzt; Vorlage mit `{tun}` ist ohne VPN als „(VPN?)" markiert/ausgegraut.
- [ ] Vorlage bearbeiten (Einstellungen → Vorlagen für Befehle kopieren) → geänderte Vorlage erscheint im Menü.

## Start und Diagnose

- [ ] Beim normalen Start verschwindet der Startbildschirm nach etwa einer Sekunde. Nach Deaktivierung unter Allgemein bleibt er beim nächsten Start aus.
- [ ] Strg+K zeigt neun lokale Vorlagen. Alt+N und Alt+C öffnen die jeweilige Gruppe.
- [ ] Suche nach IPv6, ändere den lokalen Port und prüfe die Zwischenablage mit Strg+1 und Strg+2. Es wird kein Terminal geöffnet.
- [ ] Eigene Vorlagen und der gespeicherte Port sind nach Schließen der Diagnose unverändert.

## VPN

- [ ] `.ovpn` aufs Hosts-Fenster ziehen (Drag & Drop) → VPN verbindet, Status „VPN verbunden".
- [ ] Tray → Verbinden → Profil wählen → verbindet; Hosts-Fenster zeigt ● VPN verbunden, tun-Interface/IP, Profilname und Dauer.
- [ ] Strg+I oder „tun-IP kopieren" → `htb-tray ip` und Zwischenablage zeigen dieselbe IP.
- [ ] Kopier-Vorlage mit `{tun}` ist jetzt aktiv und enthält die tun-IP und den Port.
- [ ] „Trennen" → VPN weg, Status „VPN getrennt", kein Auto-Reconnect.
- [ ] Auto-Reconnect (Passwortlos AN, Option an), VPN verbunden, `sudo pkill openvpn` → Meldungen „verbinde neu (Versuch n/3)", Verbindung steht wieder.
- [ ] Auto-Reconnect bei ausgeschaltetem Passwortlos → Option ist ausgegraut mit Hinweis.

## Desktop-Integration und Sprache

- [ ] Einstellungen → Autostart an → `~/.config/autostart/htb-tray.desktop` existiert und zeigt auf `/usr/bin/htb-tray`; nach Neu-Login startet die App.
- [ ] Einstellungen → Sprache auf English, htb-tray neu starten → Oberfläche (Menü, Fenster, Dialoge) Englisch; zurück auf Deutsch funktioniert ebenso.
- [ ] Menü „Über htb-tray" → Version und Repo-Link stimmen.

## Migration der alten install.sh-Installation

- [ ] Frische VM/Snapshot mit alter Installation (`~/.local/bin/htb-tray`, `/usr/local/sbin/htb-tray-helper`, `/etc/sudoers.d/htb-tray`, Autostart, Super+H) → `.deb` installieren.
- [ ] `htb-tray --migrate` → Meldungen über entfernte Alt-Dateien; `~/.local/bin/htb-tray` und alter Desktop-Eintrag sind weg.
- [ ] Autostart-Eintrag und Super+H zeigen jetzt auf `/usr/bin/htb-tray` (`xfconf-query -c xfce4-keyboard-shortcuts -lv | grep htb`).
- [ ] Alter Sudoers-Nutzer ist jetzt in der Gruppe `htb-tray` (`getent group htb-tray`), `/etc/sudoers.d/htb-tray` und `/usr/local/sbin/htb-tray-helper` sind entfernt.
- [ ] Der Hosts-Block und `~/.config/htb-tray/config.json` sind unverändert erhalten.
- [ ] Die Installation zeigt den Hinweis (alten Tray beenden, `htb-tray --migrate`, ab-/anmelden); nach dem Neu-Login funktioniert Passwortlos ohne Dialog.

## Veröffentlichung

- [ ] Die CI-Jobs für Kali amd64, Kali arm64 und Windows sind erfolgreich.

### Einzeiler

- [ ] In frischer VM/Snapshot: `curl -fsSL https://raw.githubusercontent.com/Mori-Takahashi/htb-tray/main/install.sh | bash` → installiert die neueste stabile Version.

### Update-Ablauf

- [ ] Älteres Paket installieren und über „Nach Updates suchen“ das aktuelle stabile Release anzeigen.
- [ ] „Jetzt installieren“ zeigt den Download und fragt per pkexec nach dem Passwort.
- [ ] Nach dem Neustart stimmen Versionsnummer, Einstellungen und Hosts-Block.
- [ ] „Diese Version überspringen“ unterdrückt die automatische Meldung. Die manuelle Suche bietet das Release erneut an.
- [ ] Ohne bestätigte Ersteinrichtung oder nach Abschalten der automatischen Suche startet keine Hintergrundprüfung.

### Windows x64

- [ ] Prüfsumme vergleichen, Installer als normaler Benutzer starten und Startmenü-Eintrag prüfen.
- [ ] OpenVPN GUI öffnen. Bei aktivem Adapter die kopierte Adresse mit der Adapteranzeige vergleichen.
- [ ] „Edit hosts“ fragt per UAC und öffnet die richtige Datei. Abbruch lässt die Datei unverändert.
- [ ] Update auf die nächste stabile Version bestätigen und anschließend die App deinstallieren.

## Deinstallation

- [ ] `sudo apt remove htb-tray` → App weg; der Block in `/etc/hosts` bleibt.
- [ ] `sudo apt purge htb-tray` → Gruppe `htb-tray` ist weg; der Block in `/etc/hosts` bleibt weiterhin.
