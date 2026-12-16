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
- **`main`**: stable releases only.

These are the only branches in this repository; new branches can't be created here, so work in your fork.

Details are in [docs/development.md](docs/development.md#branches).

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
- Screenshots for visible changes, taken with `tests/demo.py` so no personal data shows.
