"""Checks that app/version.py is ready to be released.

    python packaging/check_release_version.py --base origin/main --stable

Every merge into main publishes a release, so a pull request into main must:
  - set a new version in app/version.py, newer than the base branch's version;
  - use a stable version (2.1.0, not 2.1.0-beta.1) when --stable is given;
  - not reuse a version that already has a tag;
  - have a "## <version>" entry in CHANGELOG.md.
Prints every problem it finds and exits 1 if there are any.
"""
import argparse
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
from updater import newer, parse_version  # noqa: E402

VERSION_RE = re.compile(r'__version__\s*=\s*"(.+?)"')


def git(*args):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", help="git ref of the branch being merged into, e.g. origin/main")
    ap.add_argument("--stable", action="store_true", help="refuse pre-release versions")
    args = ap.parse_args()

    version = VERSION_RE.search(open(os.path.join(ROOT, "app", "version.py"), encoding="utf-8").read()).group(1)
    problems = []

    nums, pre = parse_version(version)
    if pre == "?":
        problems.append(f"app/version.py has '{version}', which isn't a version like 2.1.0")
    if args.stable and pre:
        problems.append(f"{version} is a pre-release; main only takes stable versions like {'.'.join(map(str, nums))}")

    if git("rev-parse", "-q", "--verify", f"refs/tags/v{version}") is not None:
        problems.append(f"v{version} is already released; set a new version in app/version.py")

    if args.base:
        old = git("show", f"{args.base}:app/version.py")
        m = VERSION_RE.search(old or "")
        if not m:
            problems.append(f"couldn't read app/version.py on {args.base}")
        elif not newer(version, m.group(1)):
            problems.append(f"{version} must be newer than {m.group(1)} on {args.base}")

    changelog = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()
    if not re.search(rf"^##\s+v?{re.escape(version)}\b", changelog, re.M):
        problems.append(f"CHANGELOG.md has no '## {version}' entry")

    if problems:
        print(f"Version {version} isn't ready to release:")
        for p in problems:
            print(f"  - {p}")
        return 1
    print(f"Version {version} is ready to release.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
