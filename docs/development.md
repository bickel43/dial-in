# Development

Dial-in is a small Python server and a compiled Svelte interface:

```
app/            Python 3 standard library only; no pip packages needed to run
  server.py     HTTP API + static files, single instance, opens the app window
  slicers/      one reader/writer per slicer (orcalike.py, prusa.py, cura.py)
  servers/      Moonraker and OctoPrint clients
  display/      Klipper LCD config support
  web/          the built interface (committed, so running needs no Node)
ui/             Svelte 5 + Vite source for app/web
tests/          backend tests, made-up slicer fixtures, demo mode
packaging/      PyInstaller spec, Inno Setup script, icon, build script
```

## Run from source

Needs Python 3.10 or newer.

```sh
python app/server.py        # Windows: or double-click Dial-in.bat
```

The same works on Linux and macOS. Useful flags:

| Flag | Does |
|---|---|
| `--no-window` | Start the server only and print the URL |
| `--port N` | Fixed port (default: any free one) |
| `--data-dir PATH` | Where printers, checkpoints and backups go (default `%LOCALAPPDATA%\Dial-in` or `~/.local/share/dial-in`; the env var `DIALIN_DATA_DIR` also works) |
| `--slicer-root ID=PATH` | Use another folder for a slicer: `orca`, `bambu`, `prusa`, `superslicer` or `cura` |
| `--test` | Ignore whether the slicer is running (needs `--slicer-root`) |

If a `data` folder exists next to `app\`, a source checkout uses it instead of `%LOCALAPPDATA%`, which keeps a portable setup self-contained.

## Demo mode: no printer needed

```powershell
python tests\demo.py
```

This copies the made-up profiles in `tests/fixtures` to a temp folder and starts a pretend Klipper printer in the middle of a print. It then opens Dial-in against both. Add `--idle` for an idle printer (so deploy and updates are allowed), or `--no-window --port 8777` to use your own browser. The temp folder is deleted when you stop it. Your real slicer folders are never touched.

## Tests

```powershell
python tests\test_backend.py
```

Covers, against fixture copies:

- apply, read-back, drift, revert and restore for every slicer;
- conflict detection;
- Cura's custom-profile rule;
- the custom slicer folder setting;
- against a fake Moonraker: deploy with backup, auto-restore on a failed restart, refusing while printing, stale-edit detection, update listing and live status.

## Working on the interface

Needs Node 20+.

```powershell
cd ui
npm install
npm run build      # writes ../app/web
```

Restart Dial-in (or the demo) to see changes. Theme tokens live in `ui/src/app.css`. Components use tokens only, never raw colours.

The diagnosis knowledge base is `ui/src/lib/kb.js`. Each topic has:

- questions;
- suggested changes, each with a condition and a reason;
- mechanical checks;
- test prints.

Settings use OrcaSlicer's names. Each slicer adapter's `KEYMAP` translates them.

## Adding a slicer

Subclass `SlicerAdapter` in `app/slicers/`, implement discovery (`default_root`, `found`), reading (`load`, `active`, `names`, `build_native`), writing (`target_file`, `read_values`, `write_values`) and a `KEYMAP`, then register it in `slicers/__init__.py`. Add a fixture under `tests/fixtures/` and a case in `tests/test_backend.py`.

## Building

### Windows installer

Needs Python, Node and [Inno Setup](https://jrsoftware.org/isinfo.php) (6 or 7).

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build.ps1
```

It builds the UI, bundles the app with PyInstaller into `dist\Dial-in\`, zips a portable copy, and compiles `dist\Dial-in-Setup-<version>.exe`. Options:

| Option | Does |
|---|---|
| `-SkipUi` | Use the committed `app/web` |
| `-NoInstaller` | Build the exe and zip only |
| `-Iscc <path>` | Point at `ISCC.exe` |

### Linux tarball

Needs Python 3.10+ (with `venv`) and Node 20+.

```sh
sh packaging/build_linux.sh            # --skip-ui to use the committed app/web
```

This builds `dist/Dial-in-<version>-linux-x86_64.tar.gz`, containing the PyInstaller app folder, `install.sh`, `uninstall.sh`, the menu entry and the icon. Build on the oldest distro you want to support, because the result needs that glibc or newer. CI uses Ubuntu 22.04.

The version comes from `app/version.py` for both.

### Update checks

`app/version.py` also has `UPDATE_REPO`, the GitHub repository whose releases a build checks for updates. It's empty in the source, so source runs and local builds don't check. The release workflow fills it in with `packaging/set_update_repo.py ${{ github.repository }}` before building, so forks update from their own releases.

To try the update flow from source:

```sh
DIALIN_UPDATE_REPO=owner/name python app/server.py
```

`DIALIN_UPDATE_API` points the checker at another API base URL. The tests use it with a fake GitHub server. A release must include `SHA256SUMS.txt`, which the release workflow writes; without it, in-app installs are refused.

## Branches

| Branch | What's on it | Releases from it |
|---|---|---|
| `main` | The latest stable release. Only `beta` merges into it. | Stable: `v2.1.0` |
| `beta` | The next release, being tested. `dev` merges into it when a feature set is ready. | Pre-release: `v2.1.0-beta.1` |
| `dev` | Day-to-day work. **Pull requests go here.** | None |

These are the only three branches, and GitHub refuses to create any other. Changes flow one way: `dev` → `beta` → `main`. An urgent fix goes through the same path quickly: fix it on `dev`, then open pull requests to `beta` and `main`.

Who can change what:

| | `dev` | `beta` | `main` |
|---|---|---|---|
| Maintainers (write access) | Push directly | Pull request from `dev` | Pull request from `beta` |
| Everyone else | Pull request from a fork, approved by a code owner | No | No |

- Nobody can force-push or delete these branches.
- Pull requests into `beta` and `main` need a code owner's approval. A repository admin can merge without a second reviewer.
- Only admins can create release tags (`v*`).
- CI from outside contributors' pull requests runs only after a maintainer approves it.

Contributors work on branches in **their own fork**, named however they like.

Installed copies follow stable releases. With **Include beta versions** on (Settings → Updates), they also get pre-releases from `beta`.

## Releasing

1. On `beta`, set `app/version.py` to the version (for example `2.1.0-beta.1`) and update `CHANGELOG.md`.
2. Tag the release on its branch and push the tag:
   - beta: `git tag v2.1.0-beta.1` on `beta`;
   - stable: merge `beta` into `main`, set the version to `2.1.0`, then `git tag v2.1.0` on `main`.

   Then `git push origin <tag>`.
3. The **Release** workflow:
   - checks that the tag matches `app/version.py`, and is on `main` (stable) or `beta` (pre-release);
   - runs the tests;
   - builds the Windows installer, the Windows portable zip and the Linux tarball;
   - attaches them to a draft GitHub release with SHA-256 checksums, marked as a pre-release for beta tags.
4. Review the draft and publish it.
