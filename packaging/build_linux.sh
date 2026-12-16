#!/bin/sh
# Builds dist/Dial-in-<version>-linux-x86_64.tar.gz (app + install.sh + menu entry).
# Needs Python 3.10+ (with venv) and, unless --skip-ui, Node 20+.
#   sh packaging/build_linux.sh [--skip-ui]
set -eu
ROOT=$(cd "$(dirname "$0")/.." && pwd)
cd "$ROOT"
VERSION=$(python3 packaging/version_info.py)
echo "Dial-in $VERSION"

if [ "${1:-}" != "--skip-ui" ]; then
  (cd ui && npm ci --no-audit --no-fund && npm run build)
fi

if [ -n "${DIALIN_NO_VENV:-}" ]; then
  PY=python3   # PyInstaller already importable (CI, or PYTHONPATH set)
else
  VENV="$ROOT/.build-venv-linux"
  [ -x "$VENV/bin/python" ] || python3 -m venv "$VENV"
  "$VENV/bin/python" -m pip install -q -r packaging/requirements-build.txt
  PY="$VENV/bin/python"
fi
"$PY" -m PyInstaller --noconfirm --clean --distpath dist --workpath build/linux packaging/dial-in.spec

STAGE="dist/Dial-in-$VERSION-linux"
rm -rf "$STAGE"
mkdir -p "$STAGE"
cp -R dist/dial-in "$STAGE/dial-in"
cp packaging/linux/install.sh packaging/linux/uninstall.sh packaging/linux/dial-in.desktop "$STAGE/"
cp packaging/dial-in.png "$STAGE/dial-in.png"
chmod +x "$STAGE/install.sh" "$STAGE/uninstall.sh" "$STAGE/dial-in/dial-in"
tar -C dist -czf "dist/Dial-in-$VERSION-linux-x86_64.tar.gz" "Dial-in-$VERSION-linux"
echo "Built dist/Dial-in-$VERSION-linux-x86_64.tar.gz"
