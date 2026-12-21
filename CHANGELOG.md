# Changelog

## [2.0.0]

### Linux

- See your assigned VPN IPv4, interface and session details in the new dashboard. Copy the address with Ctrl+I.
- Open local diagnostics with Ctrl+K, Alt+N for Nmap or Alt+C for Netcat. Filter nine shortcuts and copy the displayed command with a click or Ctrl+1 through Ctrl+9. Nothing runs automatically.
- Use the profile picker directly from Connect. The IP display skips down interfaces and unusable addresses.
- See how many hosts match a filter, get guidance for empty lists and see newly added hosts even with a filter active.
- Switch off the short startup screen under General. Existing settings and custom command templates carry over.

### Windows x64 preview

- Get a brief startup screen, refresh the VPN address from the menu or middle-click to copy it.
- Copy local Nmap, Ncat and adapter information commands from the tray.

### Downloads

- Linux — `htb-tray_2.0.0_all.deb`
- Windows x64 — `htb-tray_2.0.0_windows_x64.exe` (unsigned)
- Verify the download against `SHA256SUMS` from this release.

## [1.0.0]

First public release of htb-tray.

### Linux

- Install the Debian package on Kali Linux. Existing script installations can migrate their settings and hosts entries.
- Connect to OpenVPN, copy the tunnel address and manage hosts entries from the tray.
- Choose German or English, configure autostart and optionally enable reconnect.
- Check for updates on demand or automatically every six hours. Installation requires confirmation.

### Windows x64 preview

- Install for the current user, copy the detected VPN address and open OpenVPN GUI or the Windows hosts editor.
- Check for installer updates from the tray menu.

### Downloads

- Linux users can install `htb-tray_1.0.0_all.deb` with apt.
- Windows users can run `htb-tray_1.0.0_windows_x64.exe`. The installer is unsigned.
- Verify downloads against `SHA256SUMS` from this release.
