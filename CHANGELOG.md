# Changelog

## 2.1.0

- **Z offset and bed mesh checks (Klipper with Moonraker).** Dial-in now reads the things no slicer shows: the saved Z offset, the live offset, the bed mesh and anything waiting for `SAVE_CONFIG`. Health warns about:
  - a nozzle that's farther from or closer to the bed than on your last good first layer;
  - a Z offset that isn't saved;
  - printing without a mesh, an uneven bed, or a mesh that shifts the Z offset;
  - a Z offset set in the slicer as well.
- **"First layer is good" button** (Overview → Nozzle height): remembers the height that worked, so Dial-in can tell when it changes.
- **Nozzle height advice** in *First layer not sticking*, *Elephant's foot* and the *First layer* guide. Say what the lines look like and get a small step up or down, with the command to copy. Dial-in never moves the printer itself.
- OctoPrint doesn't report the Z offset, so there you get the advice without the readings.

## 2.0.2

- **Fixed: "Lost the connection to the Dial-in server" after Dial-in sat idle.** Browsers slow down timers in minimized and hidden windows (and everything pauses while the computer sleeps), so the window's check-ins came too rarely and the background server stopped itself. The server now stays running for as long as Dial-in's window is open, however long it's hidden. It stops when the window says it's closing, or when the browser showing it exits. The window also checks in as soon as it's shown again. Windows and Linux.

## 2.0.1

No changes to the app itself. This release is about how Dial-in is built and released.

- **Releases are automatic:** every merge into `main` builds the Windows installer, the Windows portable zip and the Linux tarball, and publishes them as a release with checksums. If either platform fails to build, nothing is released.
- **Release notes** come from this changelog.
- **For contributors:** a rule and checklist for keeping Windows and Linux in step (`CONTRIBUTING.md`), a matching pull request checkbox, and `CLAUDE.md` with the project's rules for AI coding assistants.

## 2.0.0

The first public release.

- **Printers:** any number of printers. Each one has a slicer, an optional print server, a firmware type, an extruder type and a screen.
- **Slicers:** OrcaSlicer, Bambu Studio, PrusaSlicer, SuperSlicer and UltiMaker Cura. Settings folders are detected automatically, or chosen in Settings → Slicers.
- **Print servers:**
  - Moonraker (Mainsail, Fluidd): live status, hardware facts, klippy.log scan, update management, restarts, and a config editor with diffs.
  - OctoPrint: read-only status and history.
- **Diagnose:** 22 print problems, each with questions and suggestions, plus a health check that compares the slicer with the machine's limits.
- **Tune slicer:** feature guides and a list of every setting in effect.
- **Change plan:** in the left nav. It's kept per printer and survives restarts. Apply backs up the preset and creates a checkpoint you can rate, revert, or roll all the way back to the original.
- **Display designer:** for Klipper 128×64 LCDs, with live preview, checks, and deploy with backup and auto-restore.
- **Themes:** five of them (OLED, Swiss, Paper, Terminal, Bauhaus) and a compact density.
- **Windows:** a per-user installer that needs no admin rights, plus a portable zip. Data is kept in `%LOCALAPPDATA%\Dial-in`.
- **Updates:** checks GitHub releases at startup (optional) and installs updates in one click on installed copies, after verifying SHA-256 checksums. You can remind later, skip a version, opt into betas, or install automatically.
- **Linux:** an x86_64 tarball with a per-user `install.sh` that adds a menu entry. It finds slicers in `~/.config`, Flatpak and Cura's split folders. Data is kept in `~/.local/share/dial-in`.
