"""Release builds: record which GitHub repository this build should check for updates.

    python packaging/set_update_repo.py owner/name

Rewrites UPDATE_REPO in app/version.py (CI passes ${{ github.repository }}).
"""
import os
import re
import sys

repo = sys.argv[1].strip() if len(sys.argv) > 1 else ""
if repo and not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9._-]+", repo):
    sys.exit("expected owner/name, got %r" % repo)
p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "version.py")
s = open(p, encoding="utf-8").read()
s = re.sub(r'^UPDATE_REPO = ".*"$', 'UPDATE_REPO = "%s"' % repo, s, flags=re.M)
open(p, "w", encoding="utf-8", newline="\n").write(s)
print("UPDATE_REPO =", repo or "(none)")
