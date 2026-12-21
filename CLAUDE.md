# Dial-in: instructions for Claude

Dial-in is a desktop app for Windows and Linux. It diagnoses 3D print problems, tunes slicer presets with checkpoints and undo, monitors Klipper (Moonraker) and OctoPrint printers, and designs Klipper LCD screens. It's open source (MIT) at github.com/bickel43/dial-in.

Read `docs/development.md` for how it's built, and `CONTRIBUTING.md` for the rules contributors follow. If `CLAUDE.local.md` exists, it holds the maintainer's own setup; follow it too.

## Layout
- `app/server.py`: Python standard-library HTTP server on 127.0.0.1, plus the JSON API. No runtime dependencies.
- `app/slicers/`: one adapter per slicer family (Orca/Bambu, Prusa/SuperSlicer, Cura). `app/servers/`: Moonraker and OctoPrint. `app/display/`: LCD designer. `app/updater.py`: updates from GitHub Releases. `app/version.py`: version and update repo.
- `ui/`: Svelte 5 interface, built into `app/web/` (committed).
- `packaging/`: Windows (PyInstaller + Inno Setup) and Linux (PyInstaller + tarball with `install.sh`).
- `tests/test_backend.py`: all backend tests. `tests/demo.py`: the whole app with a pretend printer. `tests/fixtures/`: made-up slicer profiles.

## Commands
- Tests (must end with `0 failures`): `python tests/test_backend.py` and `node tests/test_firstlayer.mjs`
- Run from source: `python app/server.py` (add `--no-window --port 8777` to serve without opening a window)
- Demo with a fake printer: `python tests/demo.py`
- Rebuild the interface after any `ui/` change: `cd ui && npm ci && npm run build`
- Windows build: `powershell -ExecutionPolicy Bypass -File packaging\build.ps1` (`-SkipUi`, `-NoInstaller` to go faster)
- Linux build: `sh packaging/build_linux.sh` (`--skip-ui`)

## Rules
1. **Windows and Linux stay in step.** Every release ships both. When a change touches one platform, make the matching change for the other in the same commit, wherever it applies. The table of places they differ is in `CONTRIBUTING.md` ("Windows and Linux stay in step"). Run the tests on both (WSL works for Linux locally; CI runs both).
2. **Only three branches: `main`, `beta`, `dev`.** Never create another branch, locally or on GitHub; GitHub rejects new branches anyway. Work and commit on `dev`. Promote with pull requests only: `dev` → `beta` → `main`. Never force-push, rebase published history, or delete these branches.
3. **Every merge into `main` publishes a release** (`.github/workflows/release.yml`). So a pull request into `main` must bump `app/version.py` to a new stable version and add its `## X.Y.Z` entry to `CHANGELOG.md`; the required **Release version** check enforces this. Don't promote to `main` unless a release is intended. Betas are tagged by hand on `beta` (`vX.Y.Z-beta.N`) and come out as drafts. Details: `docs/development.md` → Releasing. If a workflow didn't start, use `gh workflow run Release --ref main`. Never delete or re-tag a published version.
4. **Never touch real printers or real slicer folders while developing or testing.** Use `tests/fixtures`, temp copies and `tests/demo.py`. Reading is fine. Any write, restart, update or deploy against a real printer needs the maintainer's explicit OK first.
5. **No personal data in the repo, ever.** That covers real printer addresses, API keys, usernames, home paths, preset and print file names, emails and names. Example address: `192.168.1.50`. Screenshots come from `tests/demo.py` only. Commits use the maintainer's GitHub noreply email, never a personal one; check `git config user.email` before committing.
6. **Interface changes:** use theme tokens (`var(--…)`), never raw colours, so all five themes keep working. Rebuild `app/web` in the same commit.
7. **Safety guarantees stay:** slicer writes only to user presets, only while the slicer is closed, after a backup, with undo. Printer writes are refused while printing, back up first, and roll back on failure. Add a test for anything that writes.
8. **Keep docs current** in the same change: README, `docs/`, `CHANGELOG.md`, for both platforms.
