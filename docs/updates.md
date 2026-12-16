# Updates

Dial-in can keep itself up to date from the project's GitHub releases. Everything is in **Settings → Updates**.

## How it works

1. **Check.** When Dial-in starts, it makes one request to GitHub to ask for the newest release. Nothing about you, your printers or your presets is sent. You can also press **Check now** at any time.
2. **Tell you.** If there's a newer version, an **Update available** button appears at the bottom of the left nav. Settings → Updates shows the release notes.
3. **Install.** Press **Install**. Dial-in:
   - downloads the new version;
   - checks it against the release's `SHA256SUMS.txt`, and deletes it if it doesn't match;
   - closes, installs the update, and reopens.

   It takes under a minute. Your printers, history and preset backups are kept.

## Settings

| Setting | Default | What it does |
|---|---|---|
| Check for updates when Dial-in starts | On | One request to GitHub per start. Turn it off to check only when you press **Check now**. |
| Install updates automatically | Off | Installs a new version at startup without asking, then reopens. Skipped and snoozed versions are left alone. |
| Include beta versions | Off | Also offers pre-releases. |

When an update is available, you can also:

- **Remind me tomorrow** or **Next week**: hides the notice until then. Pressing **Check now** brings it back.
- **Skip this version**: never shows that version again. A newer one still shows up.

## Which copies can update themselves

| How you installed it | Updates |
|---|---|
| Windows installer | One click, in the app |
| Linux `install.sh` | One click, in the app |
| Windows portable zip | The app tells you, and links to the download. Unzip the new version over the old folder. |
| Linux, run from the unpacked folder | The app tells you, and links to the download. |
| From source | `git pull`. Update checks are off unless you set `DIALIN_UPDATE_REPO`. |

## Where updates come from

Each release build records the GitHub repository it was built from. That copy checks only that repository's releases, so a fork's builds update from the fork. Nothing else is contacted except GitHub's download servers. Downloads from any other address are refused.

Updates never touch your printer or your slicer presets: only Dial-in itself is replaced.

## If something goes wrong

- **"GitHub is rate-limiting update checks."** GitHub allows 60 checks an hour from one network address without an account. Wait a while and try again.
- **"The download didn't match its checksum."** The file was damaged or changed on the way. It has already been deleted. Try again later, or download from the releases page.
- **The update didn't reopen.** Start Dial-in from the Start menu or app menu. If it still shows the old version, download the installer from the releases page and run it. It installs over the old one and keeps your data.
