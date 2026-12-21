# htb-tray

[Deutsche Version](README.de.md)

Tray tool for HackTheBox on Kali Linux (XFCE): connect/disconnect OpenVPN, copy your tun IP
and command snippets, and manage `/etc/hosts` with a GUI - no more `sudo nano`.

> Not affiliated with Hack The Box. The name and colors only refer to the platform it is used with.

[Install on Linux](#linux-installation) · [Windows preview](#windows-1011-x64-preview) · [Releases](https://github.com/Mori-Takahashi/htb-tray/releases)

## Linux installation

The installer downloads the latest stable Debian package, verifies SHA-256 and installs it.

```bash
curl -fsSL https://raw.githubusercontent.com/Mori-Takahashi/htb-tray/main/install.sh | bash
```

Or manually, from the [releases page](https://github.com/Mori-Takahashi/htb-tray/releases):

```bash
sha256sum -c --ignore-missing SHA256SUMS
sudo apt install ./htb-tray_2.0.0_all.deb
htb-tray &
```

On first start a setup dialog asks for language, passwordless mode, autostart, the Super+H
shortcut and the update check. All of it can be changed later via the tray menu ("Settings…").

Uninstall: `sudo apt remove htb-tray` (`sudo apt purge htb-tray` also removes the group `htb-tray`); from a checkout, `./install.sh --uninstall` does the same as remove. The managed block in
`/etc/hosts` is kept (even on purge); remove it by hand if you want it gone. `apt remove` also leaves your
autostart entry `~/.config/autostart/htb-tray.desktop` (it cannot touch home directories); `./install.sh --uninstall`
removes it, or switch autostart off in Settings before uninstalling.

### Upgrading from the old `install.sh` version

**Quit the old running tray first** (a running legacy instance holds the same socket name). The one-liner above migrates automatically. If you install the `.deb` by hand, run once afterwards:

```bash
/usr/bin/htb-tray --migrate
```

This removes `~/.local/bin/htb-tray` and the old desktop entry and points autostart and the
Super+H shortcut at the installed package. The package itself moves the user from the old
`/etc/sudoers.d/htb-tray` rule into the group `htb-tray` and removes the old helper in
`/usr/local/sbin`. Your hosts block and `~/.config/htb-tray/config.json` stay as they are.

## Usage

![htb-tray 2.0 with a sample VPN address and four example hosts](docs/dashboard-en.png)

| Action | How |
|---|---|
| Hosts window | Left-click the tray icon |
| Quick "Add host" dialog | Middle-click the icon, **Super+H**, or `htb-tray add` |
| Connect VPN | Right-click → Connect → pick a .ovpn (found in `~`, `~/Downloads`, `~/htb`, `~/vpn` …), or "Choose .ovpn file…" |
| Connect by drag & drop | Drop a `.ovpn` file onto the hosts window |
| Copy tun IP | Right-click → "Copy tun IP" |
| Copy command | Right-click → Hosts → box → "Copy command", or right-click a table row. Templates use `{ip} {host} {tun} {port}`; edit them in Settings |
| Entry on/off | Checkbox in the table (becomes `#off …`) |
| Box reset / new IP | Double-click the IP and enter the new one |
| Filter | Ctrl+F in the hosts window (IP, hostname, note) |
| Undo delete | "Undo" button in the status line (about 10 s) or Ctrl+Z |
| Auto-reconnect | Settings → "Reconnect VPN automatically when it drops" (needs passwordless mode; 3 attempts) |
| Updates / version | Right-click → "Check for updates" / "About htb-tray" |

The dashboard refreshes every two seconds and shows the first usable IPv4 on a tun or tap
adapter. Check the displayed interface if you use multiple VPNs. Connections started from
htb-tray also show the profile and duration. Disable the short startup screen under
**Settings → General**.

### Hosts window shortcuts

| Keys | Action |
|---|---|
| Ctrl+I | Copy your VPN address |
| Ctrl+K | Open local diagnostics |
| Alt+N / Alt+C | Open Nmap / Netcat shortcuts |
| Ctrl+L / Ctrl+N | Focus IP / hostname |
| Ctrl+Shift+L / Ctrl+, | Open VPN log / settings |

Local diagnostics is also in the tray menu. Nine shortcuts cover help, version, local
interfaces and single-port TCP checks on your own machine. Search with **Ctrl+F**.
Click a row or press **Ctrl+1** through **Ctrl+9** to copy a visible command. **Enter**
in search copies the first match. The app never runs these commands. The port defaults
to the value in **Settings → Copy command templates** and can be changed for the current
dialog. Running commands yourself requires the corresponding tool (Nmap or OpenBSD
Netcat for the IPv6 example).

**Input tricks** (in the hostnames field):

- `box dev api` → `box.htb dev.box.htb api.box.htb`
- the same IP again with `admin 8443` → `admin.box.htb` is added, port 8443 goes into the notes
- pasting URLs works: `http://api.box.htb:8080/login` → host `api.box.htb`, port `8080`
- everything in one field: `192.0.2.23 box dev`
- if an IP is in the clipboard, the quick dialog pre-fills it

Terminal:

```bash
htb-tray add 192.0.2.23 box dev -p 22,80
htb-tray list
htb-tray ip
htb-tray --version
```

## What happens under the hood

- The app runs as your normal user. Only `/usr/lib/htb-tray/htb-tray-helper` runs as root.
- The helper writes **only** the block between `# >>> htb-tray managed >>>` and
  `# <<< htb-tray managed <<<`; the rest of `/etc/hosts` is preserved. Hostnames you manage here
  are removed from old manual lines so they do not take precedence. A backup is made on first
  write: `/etc/hosts.htb-tray.bak`.
- The .ovpn is sanitized before it is started: scripts (`up`/`down`), plugins, file paths etc.
  are removed (shown in the log), and openvpn runs with `--script-security 1`. HTB profiles have
  inline certificates and work unchanged; a profile pointing at external cert files (`ca ca.crt`) will not work.
- Log: `/run/htb-tray/openvpn.log` (menu "Show VPN log").
- `/etc/hosts` has no ports - the ports/notes column is a comment on the line, a memo.

## Security model

The helper accepts only fixed, validated actions: `hosts-write` (rewrite the managed block),
`vpn-start` / `vpn-stop` (start/stop a sanitized openvpn) and `passwordless on|off` (add/remove
the calling user to/from the group `htb-tray`; the user is taken from `PKEXEC_UID`/`SUDO_UID`,
never from input).

- **Passwordless mode** = membership in the system group `htb-tray`. The package ships
  `/etc/sudoers.d/htb-tray-pkg` (`%htb-tray ALL=(root) NOPASSWD: /usr/lib/htb-tray/htb-tray-helper`).
  So every member of that group (and any process running as that user) can run the helper's actions
  as root without a password: change the hosts block, start/stop openvpn. Do not enable it on a
  machine where this is not acceptable. Turning it on asks for the password; turning it off needs none
  while the mode is still active. **Both take effect only after you log out and back in**, because sudo
  uses the group list captured at login (this deviates from the idea of an instant switch; the settings
  dialog shows a "pending" hint until then). Users migrated from the old install.sh version must also log
  out and back in once.
- **Without passwordless mode** the helper runs through `pkexec`. The polkit action uses
  `auth_admin` (not `auth_admin_keep`), so it asks **every time**; nothing is remembered.
- **Updates always ask for the password** (`pkexec apt-get install`), even in passwordless mode.
  The update is never installed through the passwordless helper.
- **SHA256SUMS protects against corrupted or tampered downloads, not against a compromised source.**
  It is not a signature: it comes from the same GitHub release, so someone controlling the GitHub
  account could replace both the `.deb` and the checksums.
- While the password prompt is open, the downloaded `.deb` sits in your own cache directory
  (`$XDG_CACHE_HOME/htb-tray/`). A process running as your user could swap it in that window.
  Attackers who already run code as your user are out of scope.

## Updates

- After initial setup, htb-tray checks GitHub for stable releases on startup and roughly every six
  hours while running. Network errors are retried after 15 minutes. A dialog shows the notes and offers "Install now", "Later" and "Skip this version".
  The menu entry "Check for updates" checks immediately.
- Only `api.github.com` and GitHub release downloads are contacted. No telemetry.
- Disable the automatic check in Settings ("Check for updates (contacts GitHub)").
- Prereleases are ignored unless you start with `HTB_TRAY_UPDATE_PRERELEASE=1` (used for testing).
- Installing is only offered when running from the package (`/usr/lib/htb-tray`); from source
  the dialog opens the release page instead.

## Architectures

The package is `Architecture: all` (pure Python on top of the distribution's `python3-pyqt6`).
CI installs and smoke-tests it in Kali containers on **amd64** and **arm64** (the arm64 runner
is available once the repository is public). i386 and armhf should work but are untested.

## Development

```bash
python3 -m htb_tray            # run from the source tree
ci/dev.sh pytest -q            # tests in a Kali container (Docker)
ci/dev.sh sh -c "ruff check . && pytest -q"
ci/dev.sh packaging/build-deb.sh   # build dist/htb-tray_<version>_all.deb
```

Manual acceptance checklist (German): [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md).

## Releasing

1. Bump `__version__` in `htb_tray/__init__.py` and add a matching section to `CHANGELOG.md`.
2. Commit.
3. `git tag vX.Y.Z && git push origin vX.Y.Z`

The release workflow checks that the tag matches `__version__`, runs the tests, builds the `.deb` and Windows installer,
creates `SHA256SUMS` and publishes a GitHub release using the changelog section as notes.
Tags starting with `v0.` become prereleases.

Pushing to `main` alone does not trigger a client update. Publish a stable release to offer it to
users. Legacy script installations need the one-time migration described above.

[Security and privacy](SECURITY.md) · [Contributing](CONTRIBUTING.md)

## Windows 10/11 x64 preview

Download the Windows installer and `SHA256SUMS` from the same [release](https://github.com/Mori-Takahashi/htb-tray/releases).
Compare `Get-FileHash .\htb-tray_2.0.0_windows_x64.exe` in PowerShell with the matching line.
Run the verified, unsigned installer as your regular user.

Middle-click the tray icon to copy the current VPN address. The “Copy local diagnostics”
menu includes Nmap, Ncat and ipconfig commands.

The Windows companion shows and copies the first active OpenVPN, TAP-Windows or Wintun IPv4 address.
Adapter detection does not prove an HTB connection. Double-click to open OpenVPN GUI (installed
separately in its default location). Edit hosts opens Notepad with a UAC prompt. Managed hosts,
profile sanitization and auto-reconnect are Linux features. Check for updates asks before downloading
the new installer, verifies SHA-256 and starts setup. Uninstall through Windows Settings → Apps.

## License

MIT, see [LICENSE](LICENSE).
