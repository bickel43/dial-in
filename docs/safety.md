# Safety: what Dial-in will and won't do

Dial-in is built to be safe to leave open next to a running printer. These rules are enforced in the app's server, not just greyed out in the interface.

## On this computer

- The app's server listens on `127.0.0.1` only, so other devices on your network can't reach it. It rejects requests whose `Host` or `Origin` isn't the app itself, which stops web pages in your browser from calling it.
- It sends nothing about you to the internet: no telemetry, no accounts, no fonts from a CDN. Network traffic goes only to the print servers you add, and to GitHub to check for updates (you can turn that off in Settings → Updates; see [Updates](updates.md)).
- Updates are checked against the release's SHA-256 checksums before they run, and come only from the GitHub repository the build was made from.
- Its own files live in your data folder (`%LOCALAPPDATA%\Dial-in` on Windows, `~/.local/share/dial-in` on Linux). Uninstalling keeps them unless you choose otherwise.

## Your slicer presets

| Dial-in will | Dial-in won't |
|---|---|
| Read presets, including inherited vendor profiles | Write while the slicer is running |
| Write the settings you picked into **your own** presets | Edit built-in or vendor presets |
| Back up a preset before its first change, and before every apply, revert and restore | Change settings you didn't pick, or reformat the rest of the file (Orca and Bambu are written in the slicer's own JSON layout) |
| Ask before reverting over an edit you made in the slicer | Silently overwrite your edits |

## Your printer (Moonraker)

| Dial-in will | Dial-in won't |
|---|---|
| Read status, logs, config files, update status, history | Heat, move, home or start anything; send G-code |
| Save a config file you edited, after showing a diff | Save while printing or paused, or if the file changed on the printer since you opened it |
| Deploy the LCD screen file | Deploy while printing or paused |
| Back up every file before overwriting it, as `name_bak_<date>.cfg` | Leave a broken config: if Klipper doesn't come back ready after a save, the backup goes back automatically |
| Run Klipper, Moonraker, web UI and OS updates and restarts when you press the button | Run them while printing or paused |

## Your printer (OctoPrint)

Read only. Dial-in never sends commands, G-code or files to OctoPrint.

## Credentials

Print-server API keys are stored in `printers.json` in your data folder. They're protected by your user account, and are not encrypted. They're sent only to the server they belong to, and never back to the app window.

## Reporting a problem

Found a way around one of these rules? See [SECURITY.md](../SECURITY.md).
