# Troubleshooting

**Windows says "Windows protected your PC".**
The installer isn't code-signed. Choose **More info → Run anyway**. If you'd rather not, [build it yourself](development.md) from source.

**My slicer shows "not found".**
Open the slicer once, so it creates its settings folder. For a portable install or another drive, go to **Settings → Slicers → Folder** and paste the folder that holds its settings. That's the one containing `OrcaSlicer.conf`, `BambuStudio.conf`, `PrusaSlicer.ini`, `SuperSlicer.ini` or `cura.cfg`. For Cura, pick the version folder, for example `%APPDATA%\cura\5.7`.

**"Close the slicer first" even though it's closed.**
Check Task Manager for a leftover slicer process; some slicers keep running in the tray for a moment after their window closes.

**"… is a built-in preset and can't be edited."**
Save your own copy in the slicer ("Save as"; in Cura, "Create profile from current settings"), select it, then press **Reload** on the Tune page.

**"Lost the connection to the Dial-in server".**
Dial-in's window talks to a small server running in the background, which stops shortly after the window closes. Before 2.0.2 it also stopped when the window sat minimized, hidden behind other windows or asleep for a few minutes, because browsers slow down hidden windows. Update to 2.0.2 or later. If you see it after closing Dial-in yourself, just start Dial-in again.

**The printer shows "Offline" or "Not connected".**

- Open the same address in your browser. If Mainsail, Fluidd or OctoPrint loads there, use exactly that address in Dial-in.
- Moonraker with authorization: add an API key, or add your network to `trusted_clients`.
- Hosted over HTTPS: the certificate must be valid. Self-signed certificates are refused.

**The Display page is missing.**
It only appears for a printer with a supported 128×64 screen. Press **Test connection** in the printer's settings so Dial-in can read `[display]` from Klipper, or set **Screen** by hand.

**Deploy or Save says the printer is busy.**
Config changes, deploys, updates and restarts wait until the printer is idle. That's deliberate (see [Safety](safety.md)).

**Klipper didn't come back after a save.**
Dial-in puts the previous file back automatically, and the log shows what happened. Backups are left on the printer as `name_bak_<date>.cfg`.

**I want to start over.**
Close Dial-in and delete its data folder: `%LOCALAPPDATA%\Dial-in` on Windows, `~/.local/share/dial-in` on Linux. Your slicer presets and printers aren't affected, but your change history and preset backups go with it.

**Linux: the window opens as a browser tab.**
Dial-in opens its own app-style window when it finds Chrome, Chromium, Edge, Brave or Vivaldi. Install one of them, or keep using the tab. Closing the tab stops Dial-in after about a minute.

**Linux: `dial-in: command not found`.**
Add `~/.local/bin` to your `PATH`, or start Dial-in from the app menu.

**Where are the logs?**
Errors appear in the app. To see the server's own output, run Dial-in from a terminal:

```powershell
& "$env:LOCALAPPDATA\Programs\Dial-in\Dial-in.exe" --no-window --port 8777
```

On Linux, run `dial-in --no-window --port 8777`; the output appears in the terminal.

Then open http://127.0.0.1:8777 in a browser.

Still stuck? [Open an issue](../../../issues/new/choose) with what you did, what you expected, and what happened. Leave out API keys and printer addresses.
