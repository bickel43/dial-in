# PyInstaller spec: builds dist/Dial-in/Dial-in.exe on Windows, dist/dial-in/dial-in on Linux
# (one folder, no console window). Run from the repo root:  pyinstaller packaging/dial-in.spec
import os
import sys

WINDOWS = sys.platform == "win32"
NAME = "Dial-in" if WINDOWS else "dial-in"

ROOT = os.path.abspath(".")
APP = os.path.join(ROOT, "app")

a = Analysis(
    [os.path.join(APP, "server.py")],
    pathex=[APP],
    datas=[
        (os.path.join(APP, "web"), "web"),
        (os.path.join(APP, "display", "display_default.cfg"), "display"),
        (os.path.join(APP, "display", "default_menus.cfg"), "display"),
        (os.path.join(APP, "display", "default_layout.json"), "display"),
    ],
    hiddenimports=["slicers.orcalike", "slicers.prusa", "slicers.cura", "servers.moonraker", "servers.octoprint"],
    excludes=["tkinter", "unittest", "pydoc", "test"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name=NAME,
    icon=os.path.join(ROOT, "packaging", "dial-in.ico") if WINDOWS else None,
    version=os.path.join(ROOT, "packaging", "version_info.txt") if WINDOWS else None,
    console=not WINDOWS,  # on Linux the launcher is the .desktop entry; a console flag changes nothing there
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name=NAME, upx=False)
