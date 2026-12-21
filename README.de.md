# htb-tray

[English version](README.md)

Tray-Tool für HackTheBox auf Kali Linux (XFCE): OpenVPN verbinden/trennen, tun-IP und
Befehls-Vorlagen kopieren und `/etc/hosts` grafisch pflegen - ohne `sudo nano`.

> Nicht mit Hack The Box verbunden oder von ihr unterstützt. Name und Farben beziehen sich nur auf die Plattform, mit der das Tool genutzt wird.

[Linux installieren](#linux--installation) · [Windows-Vorschau](#windows-1011-x64-vorschau) · [Releases](https://github.com/Mori-Takahashi/htb-tray/releases)

## Linux – Installation

Der Installer lädt das neueste stabile Debian-Paket, prüft die SHA-256-Summe und installiert es.

```bash
curl -fsSL https://raw.githubusercontent.com/Mori-Takahashi/htb-tray/main/install.sh | bash
```

Oder manuell von der [Release-Seite](https://github.com/Mori-Takahashi/htb-tray/releases):

```bash
sha256sum -c --ignore-missing SHA256SUMS
sudo apt install ./htb-tray_2.0.0_all.deb
htb-tray &
```

Beim ersten Start fragt ein Einrichtungsdialog nach Sprache, passwortlosem Modus, Autostart,
Super+H-Kürzel und Update-Prüfung. Alles lässt sich später im Tray-Menü ändern („Einstellungen…").

Deinstallieren: `sudo apt remove htb-tray` (`sudo apt purge htb-tray` entfernt zusätzlich die Gruppe `htb-tray`); aus einem Checkout geht alternativ `./install.sh --uninstall` (entspricht remove). Der verwaltete Block in
`/etc/hosts` bleibt erhalten (auch bei purge); wer ihn loswerden will, entfernt ihn von Hand. `apt remove` lässt außerdem den Autostart-Eintrag
`~/.config/autostart/htb-tray.desktop` stehen (Home-Verzeichnisse fasst apt nicht an); `./install.sh --uninstall`
entfernt ihn, oder Autostart vor dem Deinstallieren in den Einstellungen ausschalten.

### Upgrade von der alten `install.sh`-Version

**Beende zuerst den alten laufenden Tray** (eine laufende Alt-Instanz belegt denselben Socket-Namen). Der Einzeiler oben übernimmt die Altinstallation automatisch. Bei manueller `.deb`-Installation
danach einmal ausführen:

```bash
/usr/bin/htb-tray --migrate
```

Das entfernt `~/.local/bin/htb-tray` und den alten Desktop-Eintrag und lässt Autostart und
Super+H-Kürzel auf das installierte Paket zeigen. Das Paket selbst übernimmt den Nutzer aus der
alten Regel `/etc/sudoers.d/htb-tray` in die Gruppe `htb-tray` und entfernt den alten Helfer in
`/usr/local/sbin`. Hosts-Block und `~/.config/htb-tray/config.json` bleiben unverändert.

## Bedienung

![htb-tray 2.0 mit einer VPN-Testadresse und vier Beispielhosts](docs/dashboard-de.png)

| Aktion | Wie |
|---|---|
| Hosts-Fenster | Linksklick aufs Tray-Icon |
| Schnell-Dialog „Host hinzufügen" | Mittelklick aufs Icon, **Super+H** oder `htb-tray add` |
| VPN verbinden | Rechtsklick → Verbinden → .ovpn (findet `~`, `~/Downloads`, `~/htb`, `~/vpn` …) oder „.ovpn-Datei wählen…" |
| Per Drag & Drop verbinden | `.ovpn`-Datei auf das Hosts-Fenster ziehen |
| tun-IP kopieren | Rechtsklick → „tun-IP kopieren" |
| Befehl kopieren | Rechtsklick → Hosts → Box → „Befehl kopieren" oder Rechtsklick auf eine Tabellenzeile. Vorlagen nutzen `{ip} {host} {tun} {port}`, bearbeitbar in den Einstellungen |
| Eintrag an/aus | Häkchen in der Tabelle (wird zu `#off …`) |
| Box-Reset / neue IP | Doppelklick auf die IP und neue eintragen |
| Filter | Strg+F im Hosts-Fenster (IP, Hostname, Notiz) |
| Löschen rückgängig | Button „Rückgängig" in der Statuszeile (ca. 10 s) oder Strg+Z |
| Auto-Reconnect | Einstellungen → „VPN bei Abbruch automatisch neu verbinden" (braucht passwortlosen Modus; 3 Versuche) |
| Updates / Version | Rechtsklick → „Nach Updates suchen" / „Über htb-tray" |

Die Anzeige aktualisiert sich alle zwei Sekunden und zeigt die erste nutzbare IPv4-Adresse
eines tun- oder tap-Adapters. Bei mehreren VPNs prüfe den angezeigten Adapternamen.
Bei einer von htb-tray gestarteten Verbindung erscheinen auch Profil und Dauer.
Den kurzen Startbildschirm kannst du unter **Einstellungen → Allgemein** ausschalten.

### Tastenkürzel im Hosts-Fenster

| Tasten | Aktion |
|---|---|
| Strg+I | Eigene VPN-IP kopieren |
| Strg+K | Lokale Diagnose öffnen |
| Alt+N / Alt+C | Nmap / Netcat öffnen |
| Strg+L / Strg+N | Zum IP-Feld / Hostnamen springen |
| Strg+Umschalt+L / Strg+, | VPN-Log / Einstellungen öffnen |

Die Diagnose ist auch direkt über das Tray-Menü verfügbar. Die neun Vorlagen zeigen
Hilfe, Version, lokale Schnittstellen oder einen einzelnen TCP-Port auf dem eigenen Rechner.
Suche mit **Strg+F**. Ein Klick oder **Strg+1** bis **Strg+9** kopiert die entsprechende
sichtbare Zeile. **Enter** im Suchfeld kopiert den ersten Treffer. Die App startet keine
Befehle. Der Port kommt aus **Einstellungen → Vorlagen** und kann für die Dauer des
Dialogs geändert werden. Zum manuellen Ausführen brauchst du das jeweilige Tool
(Nmap bzw. OpenBSD Netcat für die IPv6-Variante).

**Eingabe-Tricks** (im Hostnamen-Feld):

- `box dev api` → `box.htb dev.box.htb api.box.htb`
- dieselbe IP noch mal mit `admin 8443` → `admin.box.htb` wird ergänzt, Port 8443 zu den Notizen
- URLs einfügen geht: `http://api.box.htb:8080/login` → Host `api.box.htb`, Port `8080`
- alles in ein Feld: `192.0.2.23 box dev`
- steht eine IP in der Zwischenablage, wird sie im Schnell-Dialog vorausgefüllt

Terminal:

```bash
htb-tray add 192.0.2.23 box dev -p 22,80
htb-tray list
htb-tray ip
htb-tray --version
```

## Was passiert unter der Haube

- Die Linux-App läuft als normaler User. Nur `/usr/lib/htb-tray/htb-tray-helper` läuft als root.
- Der Helfer schreibt **nur** den Block zwischen `# >>> htb-tray managed >>>` und
  `# <<< htb-tray managed <<<`. Der Rest von `/etc/hosts` bleibt erhalten. Hostnamen, die du hier
  verwaltest, werden aus alten manuellen Zeilen entfernt, damit sie keinen Vorrang haben. Beim ersten
  Schreiben wird ein Backup angelegt: `/etc/hosts.htb-tray.bak`.
- Die .ovpn wird vor dem Start bereinigt: Skripte (`up`/`down`), Plugins, Dateipfade usw. werden
  entfernt (steht im Log), und openvpn läuft mit `--script-security 1`. HTB-Profile haben die
  Zertifikate inline und funktionieren so unverändert; ein Profil mit externen Zertifikatsdateien
  (`ca ca.crt`) geht damit nicht.
- Log: `/run/htb-tray/openvpn.log` (Menü „VPN-Log anzeigen").
- „/etc/hosts kann keine Ports" - die Spalte Ports/Notizen ist ein Kommentar in der Zeile und dient als Merkzettel.

## Sicherheitsmodell

Der Helfer akzeptiert nur feste, validierte Aktionen: `hosts-write` (verwalteten Block neu
schreiben), `vpn-start` / `vpn-stop` (bereinigtes openvpn starten/stoppen) und `passwordless on|off`
(aufrufenden Nutzer zur Gruppe `htb-tray` hinzufügen/entfernen; der Nutzer kommt aus
`PKEXEC_UID`/`SUDO_UID`, nie aus einer Eingabe).

- **Passwortloser Modus** = Mitgliedschaft in der Systemgruppe `htb-tray`. Das Paket bringt
  `/etc/sudoers.d/htb-tray-pkg` mit (`%htb-tray ALL=(root) NOPASSWD: /usr/lib/htb-tray/htb-tray-helper`).
  Jedes Mitglied der Gruppe (und jeder Prozess, der als dieser Nutzer läuft) kann die Aktionen des
  Helfers ohne Passwort als root ausführen: Hosts-Block ändern, openvpn starten/stoppen. Nicht auf
  Rechnern einschalten, auf denen das nicht akzeptabel ist. Einschalten fragt nach dem Passwort,
  Ausschalten geht ohne, solange der Modus noch aktiv ist. **Beides gilt erst nach Ab- und erneutem
  Anmelden**, weil sudo die beim Login erfasste Gruppenliste nutzt (Abweichung von einem sofortigen
  Umschalten; der Einstellungsdialog zeigt bis dahin einen Hinweis „ausstehend"). Von der alten
  install.sh-Version migrierte Nutzer müssen sich ebenfalls einmal ab- und anmelden.
- **Ohne passwortlosen Modus** läuft der Helfer über `pkexec`. Die polkit-Aktion nutzt `auth_admin`
  (nicht `auth_admin_keep`) und fragt daher **jedes Mal**; nichts wird gemerkt.
- **Updates fragen immer nach dem Passwort** (`pkexec apt-get install`), auch im passwortlosen Modus.
  Ein Update läuft nie über den passwortlosen Helfer.
- **SHA256SUMS schützt vor kaputten oder manipulierten Downloads, nicht vor einer kompromittierten Quelle.**
  Es ist keine Signatur: die Summen stammen aus demselben GitHub-Release; wer das GitHub-Konto
  kontrolliert, könnte `.deb` und Prüfsummen gemeinsam austauschen.
- Solange die Passwortabfrage offen ist, liegt das heruntergeladene `.deb` in deinem eigenen
  Cache-Verzeichnis (`$XDG_CACHE_HOME/htb-tray/`). Ein Prozess, der als dein Nutzer läuft, könnte es
  in dieser Zeit austauschen. Angreifer, die bereits Code als dein Nutzer ausführen, sind nicht Teil des Bedrohungsmodells.

## Updates

- Nach abgeschlossener Ersteinrichtung prüft htb-tray beim Start und danach etwa alle sechs Stunden
  auf neue stabile Releases. Bei Netzwerkfehlern versucht es die App nach 15 Minuten erneut. Ein Dialog zeigt die Release-Notes und bietet „Jetzt installieren", „Später" und
  „Diese Version überspringen". Der Menüpunkt „Nach Updates suchen" prüft sofort.
- Kontaktiert werden nur `api.github.com` und GitHub-Release-Downloads. Keine Telemetrie.
- Die automatische Prüfung lässt sich in den Einstellungen abschalten („Nach Updates suchen (kontaktiert GitHub)").
- Prereleases werden ignoriert, außer du startest mit `HTB_TRAY_UPDATE_PRERELEASE=1` (zum Testen).
- Installieren wird nur angeboten, wenn die App aus dem Paket läuft (`/usr/lib/htb-tray`); aus dem
  Quellcode öffnet der Dialog stattdessen die Release-Seite.

## Architekturen

Das Paket ist `Architecture: all` (reines Python auf dem `python3-pyqt6` der Distribution). Die CI
installiert und testet es in Kali-Containern auf **amd64** und **arm64** (der arm64-Runner steht
zur Verfügung, sobald das Repo öffentlich ist). i386 und armhf sollten laufen, sind aber ungetestet.

## Entwicklung

```bash
python3 -m htb_tray            # aus dem Quellbaum starten
ci/dev.sh pytest -q            # Tests in einem Kali-Container (Docker)
ci/dev.sh sh -c "ruff check . && pytest -q"
ci/dev.sh packaging/build-deb.sh   # dist/htb-tray_<version>_all.deb bauen
```

Manuelle Abnahme-Checkliste: [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md).

## Releasing

1. `__version__` in `htb_tray/__init__.py` anheben und passenden Abschnitt in `CHANGELOG.md` ergänzen.
2. Committen.
3. `git tag vX.Y.Z && git push origin vX.Y.Z`

Der Release-Workflow prüft, dass der Tag zu `__version__` passt, führt die Tests aus, baut das `.deb` und den Windows-Installer,
erzeugt `SHA256SUMS` und veröffentlicht ein GitHub-Release mit dem Changelog-Abschnitt als Notes.
Tags mit `v0.` werden zu Prereleases.

Ein Push auf `main` allein löst kein Update aus. Erst ein veröffentlichtes stabiles Release
wird regulär angeboten. Für alte Skript-Installationen ist der oben beschriebene Umstieg einmal nötig.

[Datenschutz und Sicherheitsmeldungen](SECURITY.md) · [Mitwirken](CONTRIBUTING.md)

## Windows 10/11 x64 (Vorschau)

Lade den Windows-Installer und `SHA256SUMS` aus demselben [Release](https://github.com/Mori-Takahashi/htb-tray/releases).
Vergleiche in PowerShell die Ausgabe von `Get-FileHash .\htb-tray_2.0.0_windows_x64.exe` mit der
passenden Zeile. Starte die geprüfte Datei als normaler Benutzer. Der Installer ist nicht signiert.

Ein Mittelklick auf das Tray-Icon kopiert die aktuelle VPN-IP. Unter „Copy local diagnostics“
findest du Vorlagen für Nmap, Ncat und ipconfig.

Die englische Windows-Version zeigt die IPv4-Adresse des ersten aktiven OpenVPN-, TAP-Windows-
oder Wintun-Adapters und kopiert sie auf Klick. Das ist ein Hinweis auf einen aktiven Adapter,
keine Bestätigung einer HTB-Verbindung. Ein Doppelklick öffnet das separat installierte OpenVPN GUI
(Standardpfad). „Edit hosts“ öffnet den Windows-Editor mit Administratorabfrage. Das grafische
Verwalten des Hosts-Blocks, die Profilbereinigung und Auto-Reconnect gibt es bisher nur unter Linux.
„Check for updates“ lädt nach Bestätigung den neuen Installer, prüft SHA-256 und startet ihn.
Die Deinstallation erfolgt über die Windows-Einstellungen unter Apps.

## Lizenz

MIT, siehe [LICENSE](LICENSE).
