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

A release is a tag (`v2.1.0`) plus a GitHub release page with the downloads. Every published release stays on the **Releases** page, so people can download any version. The README's download link always points at the newest stable one.

**Every merge into `main` publishes a release.** Merging is the approval, so there's no separate tagging or publishing step for stable versions. Versions are set on `dev` and travel up like any other change.

### A stable release

1. On `dev`, set `app/version.py` to the new version (`2.1.0`) and add a `## 2.1.0` entry at the top of `CHANGELOG.md`. Push.
2. Open a pull request **dev → beta** and merge it. Then open **beta → main**.
3. The **Release version** check on that pull request makes sure the version is new, stable (no `-beta`) and has a changelog entry. It must pass before the pull request can merge.
4. Merge it. The **Release** workflow (Actions tab) then, in about 10 minutes:
   - runs the tests on Windows and Linux;
   - builds `Dial-in-Setup-<version>.exe`, `Dial-in-<version>-portable.zip` and `Dial-in-<version>-linux-x86_64.tar.gz`, set to check this repository for updates;
   - writes `SHA256SUMS.txt`, which in-app updates need;
   - tags the merge commit `v<version>` and **publishes** the release, with the changelog entry as its notes.

   If either platform fails to build, nothing is tagged or released. Fix it on `dev` and promote again.

Changes that shouldn't ship yet (docs, small fixes) can wait on `dev` or `beta` until the next release. If `main` ever gets a merge without a new version, the workflow skips the release and shows a warning.

### A beta (pre-release)

Betas are tagged by hand, and land as a draft to check before publishing.

1. On `dev`, set `app/version.py` to `2.1.0-beta.1` and add a `## 2.1.0-beta.1` changelog entry. Push.
2. Open a pull request **dev → beta** and merge it.
3. Tag the merged commit on `beta` and push the tag:

   ```sh
   git fetch origin
   git tag v2.1.0-beta.1 origin/beta
   git push origin v2.1.0-beta.1
   ```

4. The Release workflow builds everything and creates a **draft** pre-release. Check the files on **Releases**, then press **Publish release**.

### After a release

- Stable releases are offered as an update to everyone; betas only to people with **Include beta versions** on.
- Never delete or re-tag a published version (GitHub blocks moving or deleting `v*` tags). If something's wrong, release a new one (`2.1.1`).
- If a workflow didn't start, start it by hand: `gh workflow run Release --ref main` (or `--ref v2.1.0-beta.1`).
