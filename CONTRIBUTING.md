# Contributing

Thanks for helping. Dial-in is small on purpose: the server is Python standard library only, and the interface is one Svelte app.

## Getting set up

```sh
git clone <your fork>
cd dial-in
git switch dev
python tests/test_backend.py   # should end with "0 failures"
python tests/demo.py           # the app with a pretend printer
```

To change the interface, run `npm install` once in `ui/`, then `npm run build` after each change. More in [docs/development.md](docs/development.md).

## Branches

- **`dev`**: day-to-day work. Fork the repo, make your changes on a branch in your fork, and open a pull request against `dev`. A maintainer reviews and approves it.
- **`beta`**: the next release, in testing. Published as pre-releases.
- **`main`**: stable releases only. Every merge into `main` publishes a new release automatically.

These are the only branches in this repository; new branches can't be created here, so work in your fork.

Details are in [docs/development.md](docs/development.md#branches).

## Windows and Linux stay in step

Every release ships for both Windows and Linux. If your change touches one platform, check whether it applies to the other, and make the matching change in the same pull request. If it really can't apply there, say why in the pull request.

These are the places where the two differ:

| Area | Windows | Linux |
|---|---|---|
| Slicer folders | `%APPDATA%\<Slicer>` | `~/.config`, `~/.local/share` and Flatpak folders (`app/slicers/base.py` and each adapter's `default_root`) |
| Is the slicer running? | `tasklist` names such as `OrcaSlicer.exe` | `/proc` names such as `orca-slicer` (each adapter's `exe_names`) |
| App window | Edge in app mode | First Chromium-based browser found, else a browser tab (`open_window` in `app/server.py`) |
| Data folder | `%LOCALAPPDATA%\Dial-in` | `~/.local/share/dial-in` (`default_data_dir`) |
| Install and uninstall | `packaging/installer.iss`, `packaging/build.ps1` | `packaging/build_linux.sh`, `packaging/linux/` |
| Self-update | Runs the new installer silently (`app/updater.py`) | Unpacks and runs `install.sh` (`app/updater.py`) |
| Release files | Installer and portable zip | Tarball (all built by `.github/workflows/release.yml`) |
| Docs | Windows paths and steps | Linux paths and steps, on the same pages |

For path or process changes, add a test for the Linux side too; the Linux-only tests in `tests/test_backend.py` show how. CI runs the tests on both platforms.

## Good first contributions

- **Diagnosis topics and advice** in `ui/src/lib/kb.js`. Explain *why* in the suggestion text; people read it.
- **Slicer edge cases.** If a preset of yours loads wrongly, a minimal made-up fixture that reproduces it is the most useful bug report there is.
- **Screen widgets** for the display designer (`ui/src/lib/lcd.js`).
- **macOS** support: slicer folders, packaging.

## Ground rules

- **Never commit real user data.** No real slicer folders, printer addresses, API keys, usernames or file paths in code, fixtures, screenshots or issues. Fixtures in `tests/fixtures` are made up; keep them that way.
- **Safety rules are not optional.** Anything that writes to a slicer or a printer must keep the guarantees in [docs/safety.md](docs/safety.md): back up first, refuse while busy, restore on failure. Add a test for it.
- **No new runtime dependencies** for the Python side without a very good reason. The interface may use npm packages, because they're compiled in.
- Keep the interface on theme tokens (`var(--…)`), never raw colours, so all five themes keep working.
- Rebuild `app/web` (`npm run build`) in the same pull request as any `ui/` change.

## Pull requests

- Target **`dev`**. One topic per pull request, with a sentence on what changed and how you tested it.
- `python tests/test_backend.py` must pass. CI runs it on Windows and Linux, and builds the interface.
- Changes that apply to both Windows and Linux are made for both (see [Windows and Linux stay in step](#windows-and-linux-stay-in-step)).
- Screenshots for visible changes, taken with `tests/demo.py` so no personal data shows.
