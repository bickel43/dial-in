"""Common shape for every slicer Dial-in can read and tune.

The tuning knowledge base speaks OrcaSlicer's setting names ("canonical" keys).
Each adapter translates its own slicer's settings to and from those names, so the
rest of the app never needs to know which slicer it is talking to.

Values on the canonical side are always Orca's text form: a string, or a list of
strings for per-extruder settings (e.g. "0.98", "15%", ["205"]).
"""
import os
import subprocess
import sys
import time

SLOTS = ("machine", "process", "filament")


class NotWritable(Exception):
    """The selected preset can't be edited (built-in profile, no custom profile, ...)."""

    def __init__(self, code, **info):
        super().__init__(code)
        self.code = code
        self.info = info


# --------------------------------------------------------------------- converters
# Each converter is (to_canonical, to_native) working on single string values.

def _num(s):
    try:
        return float(str(s).strip().rstrip("%"))
    except (TypeError, ValueError):
        return None


def _fmt(v):
    if v is None:
        return ""
    if abs(v - round(v)) < 1e-9:
        return str(int(round(v)))
    return ("%.4f" % v).rstrip("0").rstrip(".")


SAME = (lambda v: v, lambda v: v)
# Cura stores ratios as percent numbers: material_flow 98  <->  filament_flow_ratio 0.98
PCT_TO_RATIO = (lambda v: _fmt(_num(v) / 100) if _num(v) is not None else v,
                lambda v: _fmt(_num(v) * 100) if _num(v) is not None else v)
# Cura infill density 15  <->  "15%"
NUM_TO_PCT = (lambda v: (_fmt(_num(v)) + "%") if _num(v) is not None else v,
              lambda v: _fmt(_num(v)) if _num(v) is not None else v)
# Python bools in Cura  <->  "1"/"0"
PYBOOL = (lambda v: "1" if str(v).strip().lower() in ("true", "1") else "0",
          lambda v: "True" if str(v).strip().lower() in ("1", "true") else "False")
NEGATE = (lambda v: _fmt(-_num(v)) if _num(v) is not None else v,
          lambda v: _fmt(-_num(v)) if _num(v) is not None else v)


def enum(mapping):
    """native value -> canonical value, and back."""
    back = {c: n for n, c in mapping.items()}
    return (lambda v: mapping.get(str(v).strip(), v), lambda v: back.get(str(v).strip(), v))


def _process_names():
    """Lower-case program names of running processes, without '.exe'."""
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/NH", "/FO", "CSV"], capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        names = {line.split('","')[0].strip('"') for line in out.splitlines() if line.startswith('"')}
    elif os.path.isdir("/proc"):
        names = set()
        for pid in os.listdir("/proc"):
            if not pid.isdigit():
                continue
            try:
                with open("/proc/%s/cmdline" % pid, "rb") as f:
                    argv0 = f.read().split(b"\0", 1)[0].decode("utf-8", "replace")
                with open("/proc/%s/comm" % pid, encoding="utf-8", errors="replace") as f:
                    comm = f.read().strip()
            except OSError:
                continue
            names.add(os.path.basename(argv0))
            names.add(comm)
    else:  # macOS and other Unix
        out = subprocess.run(["ps", "-axo", "comm="], capture_output=True, text=True, timeout=10).stdout
        names = {os.path.basename(line.strip()) for line in out.splitlines()}
    return {n.lower()[:-4] if n.lower().endswith(".exe") else n.lower() for n in names if n}


def tasklist_running(exe_names, _cache={}):
    """True if any of the given programs is running (names with or without .exe). Cached for 2 s."""
    key = tuple(exe_names)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < 2:
        return hit[1]
    want = {n.lower()[:-4] if n.lower().endswith(".exe") else n.lower() for n in exe_names}
    try:
        running = bool(want & _process_names())
    except Exception:
        running = False
    _cache[key] = (time.time(), running)
    return running


def config_home():
    """Where slicers keep per-user settings on this OS."""
    if os.name == "nt":
        return os.environ.get("APPDATA") or os.path.expanduser("~/AppData/Roaming")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support")
    return os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")


def data_home():
    if os.name == "nt" or sys.platform == "darwin":
        return config_home()
    return os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")


def appdata(*parts):
    return os.path.join(config_home(), *parts)


def flatpak(app_id, kind, *parts):
    """A Flatpak app's private config or data folder (Linux)."""
    return os.path.join(os.path.expanduser("~/.var/app"), app_id, kind, *parts)


def first_dir(*candidates):
    """The first candidate folder that exists, else the first candidate."""
    cands = [c for c in candidates if c]
    for c in cands:
        if os.path.isdir(c):
            return c
    return cands[0]


class SlicerAdapter:
    id = "base"
    name = "Slicer"
    exe_names = ()
    slot_labels = {"machine": "Printer", "process": "Process", "filament": "Filament"}
    file_ext = ".json"
    # canonical key -> (native key, (to_canonical, to_native)); empty = same names as Orca
    KEYMAP = {}
    supports_projects = False

    def __init__(self, root=None, test=False):
        self.root = root or self.default_root()
        self.test = test
        self.errors = []

    # ---- discovery
    def default_root(self):
        raise NotImplementedError

    def found(self):
        return os.path.isdir(self.root)

    def running(self):
        return False if self.test else tasklist_running(self.exe_names)

    def info(self):
        return {"id": self.id, "name": self.name, "found": self.found(), "root": self.root,
                "running": self.running() if self.found() else False, "slots": self.slot_labels,
                "projects": self.supports_projects}

    # ---- reading (implemented per slicer)
    def load(self):
        pass

    def active(self):
        return {s: None for s in SLOTS}

    def names(self, slot):
        return {"user": [], "system": []}

    def build_native(self, sel):
        """Return {config, sources, presets} using the slicer's own key names."""
        raise NotImplementedError

    # ---- key translation
    def native_key(self, canon):
        m = self.KEYMAP.get(canon)
        return m[0] if m else (canon if not self.KEYMAP else None)

    def build(self, sel):
        """Resolved settings in canonical names, plus native-only keys as-is."""
        nat = self.build_native(sel)
        if not self.KEYMAP:
            nat["native"] = {}
            return nat
        cfg, src, native = {}, {}, {}
        used = set()
        for canon, (nkey, conv) in self.KEYMAP.items():
            if nkey in nat["config"]:
                v = nat["config"][nkey]
                cfg[canon] = [conv[0](x) for x in v] if isinstance(v, list) else conv[0](v)
                src[canon] = nat["sources"].get(nkey, {})
                native[canon] = nkey
                used.add(nkey)
        for nkey, v in nat["config"].items():
            if nkey not in used and nkey not in cfg:
                cfg[nkey] = v
                src[nkey] = nat["sources"].get(nkey, {})
        nat.update(config=cfg, sources=src, native=native)
        return nat

    def to_native(self, canon, value, current):
        """(native_key, native_value) for writing a canonical value into a preset file.

        `current` is what the preset file holds for that native key now (or None)."""
        if self.KEYMAP:
            if canon not in self.KEYMAP:
                return None, None
            nkey, conv = self.KEYMAP[canon]
        else:
            nkey, conv = canon, SAME
        v = conv[1](str(value))
        if isinstance(current, list):
            out = list(current) or [v]
            out[0] = v
            return nkey, out
        return nkey, v

    # ---- writing (implemented per slicer)
    def write_slot(self, slot):
        """Which preset slot a change in `slot` is filed under (Cura keeps everything in one profile)."""
        return slot

    def target_file(self, slot, sel, key=None):
        """Path of the user file a change to `slot` should be written to, or raise NotWritable."""
        raise NotWritable("unsupported")

    def read_values(self, path):
        raise NotImplementedError

    def write_values(self, path, values):
        raise NotImplementedError

    def preset_name_from_file(self, path):
        return os.path.splitext(os.path.basename(path))[0]
