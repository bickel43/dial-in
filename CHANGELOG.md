# Changelog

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
