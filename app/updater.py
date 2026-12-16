"""Update checks and in-place updates from the project's GitHub Releases.

The repository to check comes from version.UPDATE_REPO. Release builds fill it in from the
repository that built them, so forks update from their own releases and nothing is hard-coded.
Source checkouts leave it empty unless DIALIN_UPDATE_REPO is set.

Talks only to api.github.com and GitHub's download hosts. Every download is checked against
the release's SHA256SUMS.txt before anything runs.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request

from version import __version__, UPDATE_REPO

FROZEN = bool(getattr(sys, "frozen", False))
DOWNLOAD_HOSTS = ("github.com", "objects.githubusercontent.com", "release-assets.githubusercontent.com")
USER_AGENT = "Dial-in/%s (update check)" % __version__


class UpdateError(Exception):
    pass


def api():
    return os.environ.get("DIALIN_UPDATE_API") or "https://api.github.com"  # override for tests


def repo():
    return os.environ.get("DIALIN_UPDATE_REPO") or UPDATE_REPO or ""


def parse_version(v):
    """'v2.1.0-beta.2' -> ((2, 1, 0), 'beta.2'). Pre-releases sort before the release."""
    m = re.match(r"^v?(\d+)(?:\.(\d+))?(?:\.(\d+))?(?:[-+]?(.*))?$", (v or "").strip())
    if not m:
        return (0, 0, 0), "?"
    return tuple(int(x or 0) for x in m.groups()[:3]), (m.group(4) or "")


def newer(a, b):
    """True if version a is newer than b."""
    (na, pa), (nb, pb) = parse_version(a), parse_version(b)
    if na != nb:
        return na > nb
    if bool(pa) != bool(pb):
        return not pa  # 2.1.0 is newer than 2.1.0-beta.1
    return pa > pb


def install_kind(exe=None):
    """How this copy was installed, which decides how it can update itself."""
    if not FROZEN:
        return "source"
    exe = exe or sys.executable
    folder = os.path.dirname(os.path.abspath(exe))
    if os.name == "nt":
        return "windows-installer" if os.path.exists(os.path.join(folder, "unins000.exe")) else "windows-portable"
    if sys.platform.startswith("linux"):
        installed = os.path.realpath(os.path.expanduser("~/.local/opt/dial-in"))
        return "linux-installed" if os.path.realpath(folder) == installed else "linux-portable"
    return "other"


def can_self_update(kind=None):
    return (kind or install_kind()) in ("windows-installer", "linux-installed")


def _get(url, timeout=15, accept="application/vnd.github+json"):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": accept})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def fetch_latest(beta=False):
    """The newest published release, or None. With beta, pre-releases count too."""
    r = repo()
    if not r:
        raise UpdateError("Update checks aren't set up for this copy (no GitHub repository).")
    try:
        if beta:
            rels = json.loads(_get("%s/repos/%s/releases?per_page=15" % (api(), r)))
            rels = [x for x in rels if not x.get("draft")]
        else:
            rels = [json.loads(_get("%s/repos/%s/releases/latest" % (api(), r)))]
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        if e.code == 403:
            raise UpdateError("GitHub is rate-limiting update checks. Try again later.")
        raise UpdateError("GitHub returned an error (%s)." % e.code)
    except (urllib.error.URLError, OSError) as e:
        raise UpdateError("Couldn't reach GitHub: %s" % getattr(e, "reason", e))
    best = None
    for rel in rels:
        tag = rel.get("tag_name") or ""
        if best is None or newer(tag, best["tag_name"]):
            best = rel
    if not best:
        return None
    return {"version": best["tag_name"].lstrip("v"), "tag": best["tag_name"], "name": best.get("name") or best["tag_name"],
            "notes": (best.get("body") or "")[:6000], "url": best.get("html_url"), "prerelease": bool(best.get("prerelease")),
            "published": best.get("published_at"),
            "assets": [{"name": a["name"], "url": a["browser_download_url"], "size": a.get("size")} for a in best.get("assets", [])]}


def pick_asset(release, kind=None):
    kind = kind or install_kind()
    pat = {"windows-installer": r"^Dial-in-Setup-.+\.exe$", "windows-portable": r"^Dial-in-.+-portable\.zip$",
           "linux-installed": r"^Dial-in-.+-linux-x86_64\.tar\.gz$", "linux-portable": r"^Dial-in-.+-linux-x86_64\.tar\.gz$"}.get(kind)
    if not pat:
        return None
    return next((a for a in release["assets"] if re.match(pat, a["name"])), None)


def _check_host(url):
    host = urllib.parse.urlparse(url).hostname or ""
    test_api = urllib.parse.urlparse(api()).hostname if os.environ.get("DIALIN_UPDATE_API") else None
    if not (host in DOWNLOAD_HOSTS or host == test_api):
        raise UpdateError("Refusing to download from %s." % host)


def download(release, asset, dest_dir, progress=None):
    """Download an asset and verify it against the release's SHA256SUMS.txt. Returns the file path."""
    sums = next((a for a in release["assets"] if a["name"] == "SHA256SUMS.txt"), None)
    if not sums:
        raise UpdateError("This release has no SHA256SUMS.txt, so the download can't be verified.")
    _check_host(sums["url"])
    _check_host(asset["url"])
    expected = None
    for line in _get(sums["url"], accept="application/octet-stream").decode("utf-8", "replace").splitlines():
        parts = line.strip().split()
        if len(parts) == 2 and parts[1].lstrip("*") == asset["name"]:
            expected = parts[0].lower()
    if not expected:
        raise UpdateError("%s isn't listed in SHA256SUMS.txt." % asset["name"])
    os.makedirs(dest_dir, exist_ok=True)
    path = os.path.join(dest_dir, asset["name"])
    h = hashlib.sha256()
    req = urllib.request.Request(asset["url"], headers={"User-Agent": USER_AGENT, "Accept": "application/octet-stream"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r, open(path + ".part", "wb") as f:
            total, done = int(r.headers.get("Content-Length") or asset.get("size") or 0), 0
            while True:
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                f.write(chunk)
                h.update(chunk)
                done += len(chunk)
                if progress:
                    progress(done, total)
    except (urllib.error.URLError, OSError) as e:
        raise UpdateError("Download failed: %s" % getattr(e, "reason", e))
    if h.hexdigest() != expected:
        os.remove(path + ".part")
        raise UpdateError("The download didn't match its checksum, so it was deleted.")
    os.replace(path + ".part", path)
    return path


def launch_installer(path, kind=None, relaunch_args=()):
    """Start the update in a separate process, then the caller exits so files can be replaced."""
    kind = kind or install_kind()
    exe = sys.executable
    if kind == "windows-installer":
        folder = os.path.dirname(exe)
        pf = [os.path.normcase(p) for p in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")) if p]
        scope = "/ALLUSERS" if any(os.path.normcase(folder).startswith(p) for p in pf) else "/CURRENTUSER"
        args = " ".join('"%s"' % a for a in relaunch_args)
        script = os.path.join(tempfile.gettempdir(), "dial-in-update.cmd")
        with open(script, "w", encoding="utf-8") as f:
            f.write('@echo off\r\nping -n 3 127.0.0.1 >nul\r\n'
                    '"%s" /SILENT /SUPPRESSMSGBOXES /NORESTART /NOCANCEL %s /DIR="%s"\r\n'
                    'start "" "%s" %s\r\n' % (path, scope, folder, exe, args))
        subprocess.Popen(["cmd.exe", "/c", script], creationflags=0x00000008 | 0x00000200 | 0x08000000,  # detached, new group, no window
                         close_fds=True)
        return
    if kind == "linux-installed":
        work = tempfile.mkdtemp(prefix="dial-in-update-")
        args = " ".join("'%s'" % a.replace("'", "'\\''") for a in relaunch_args)
        script = os.path.join(work, "update.sh")
        with open(script, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nset -e\nsleep 2\ncd "%s"\ntar xzf "%s"\nsh ./Dial-in-*-linux/install.sh\n'
                    'nohup "$HOME/.local/opt/dial-in/dial-in" %s >/dev/null 2>&1 &\n' % (work, path, args))
        subprocess.Popen(["sh", script], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         close_fds=True)
        return
    raise UpdateError("This copy can't update itself. Download the new version instead.")


class Updater:
    """State machine behind the Settings → Updates page. Prefs live in the app's prefs.json."""
    DEFAULTS = {"check_on_start": True, "beta": False, "auto_install": False, "skip": None, "remind_after": 0}

    def __init__(self, app):
        self.app = app
        self.kind = install_kind()
        self.state = {"checking": False, "latest": None, "error": None, "checked": None,
                      "downloading": False, "progress": 0, "installing": False}

    def prefs(self):
        return dict(self.DEFAULTS, **(self.app.prefs().get("updates") or {}))

    def set_prefs(self, body):
        p = self.app.prefs()
        u = dict(self.DEFAULTS, **(p.get("updates") or {}))
        for k in ("check_on_start", "beta", "auto_install"):
            if k in body:
                u[k] = bool(body[k])
        if "skip" in body:
            u["skip"] = body["skip"] or None
        if "remind_days" in body:
            days = float(body["remind_days"] or 0)
            u["remind_after"] = time.time() + days * 86400 if days > 0 else 0
        p["updates"] = u
        self.app.save_json("prefs.json", p)
        return self.status()

    def status(self):
        prefs = self.prefs()
        latest = self.state["latest"]
        available = bool(latest and newer(latest["version"], __version__))
        asset = pick_asset(latest, self.kind) if latest else None
        return {
            "current": __version__, "repo": repo(), "enabled": bool(repo()), "kind": self.kind,
            "can_install": can_self_update(self.kind) and bool(asset),
            "prefs": prefs, "latest": latest, "available": available,
            "skipped": bool(available and prefs.get("skip") == latest["version"]),
            "deferred": bool(available and prefs.get("remind_after", 0) > time.time()),
            "checking": self.state["checking"], "checked": self.state["checked"], "error": self.state["error"],
            "downloading": self.state["downloading"], "progress": self.state["progress"],
            "installing": self.state["installing"],
        }

    def check(self, manual=True):
        if not repo():
            self.state["error"] = "Update checks aren't set up for this copy."
            return self.status()
        self.state.update(checking=True, error=None)
        try:
            self.state["latest"] = fetch_latest(beta=self.prefs()["beta"])
        except UpdateError as e:
            self.state["error"] = str(e)
        finally:
            self.state["checking"] = False
            self.state["checked"] = time.time()
        if manual:  # a manual check clears "remind me later"
            p = self.app.prefs()
            if (p.get("updates") or {}).get("remind_after"):
                p["updates"]["remind_after"] = 0
                self.app.save_json("prefs.json", p)
        return self.status()

    def on_startup(self, relaunch_args=()):
        """Background check at startup, if enabled; installs right away only if the user opted in."""
        prefs = self.prefs()
        if not prefs["check_on_start"] or not repo():
            return
        st = self.check(manual=False)
        if st["available"] and not st["skipped"] and not st["deferred"] and prefs["auto_install"] and st["can_install"]:
            try:
                self.install(relaunch_args)
                self.app.request_exit()
            except UpdateError as e:
                self.state["error"] = str(e)

    def install(self, relaunch_args=()):
        latest = self.state["latest"]
        if not latest or not newer(latest["version"], __version__):
            raise UpdateError("There's no newer version to install.")
        if not can_self_update(self.kind):
            raise UpdateError("This copy can't update itself. Download the new version instead.")
        asset = pick_asset(latest, self.kind)
        if not asset:
            raise UpdateError("The release has no download for this system.")
        self.state.update(downloading=True, progress=0, error=None)
        try:
            path = download(latest, asset, os.path.join(self.app.data_dir, "updates"),
                            progress=lambda d, t: self.state.update(progress=(d / t) if t else 0))
        finally:
            self.state["downloading"] = False
        self.state["installing"] = True
        launch_installer(path, self.kind, relaunch_args)
        return self.status()
