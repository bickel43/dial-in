"""OrcaSlicer and Bambu Studio presets (same format; Orca is a fork of Bambu Studio).

Orca stores:
  %APPDATA%/OrcaSlicer/OrcaSlicer.conf              -> which presets are selected
  %APPDATA%/OrcaSlicer/user/<id>/{process,filament,machine}/*.json  -> your presets (overrides only)
  %APPDATA%/OrcaSlicer/system/*.opc                 -> packed vendor profiles your presets inherit from

All values are normalised to Orca's own text form: a string, or a list of strings
for per-extruder ("vector") settings, the same shape as Orca's JSON and .3mf files.
"""
import json
import os
import re
import struct
import zipfile

from .base import SlicerAdapter, NotWritable, appdata, first_dir, flatpak

PRESET_DIRS = {"process": "process", "filament": "filament", "machine": "machine"}


def orca_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~/AppData/Roaming")
    return os.path.join(base, "OrcaSlicer")


def _fmt_num(v):
    if v != v:  # NaN encodes Orca's "nil" (filament override not set)
        return "nil"
    if v == int(v) and abs(v) < 1e15:
        return str(int(v))
    s = ("%.6f" % v).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


# --------------------------------------------------------------------------- .opc

class OpcFile:
    """Parser for Orca's packed vendor profile bundle (magic 'ZCRO', version 2)."""

    T_FLOAT, T_INT, T_STRING, T_PERCENT, T_FLOAT_OR_PERCENT, T_POINT, T_BOOL, T_ENUM = 1, 2, 3, 4, 5, 6, 8, 9
    VECTOR = 0x4000

    def __init__(self, path):
        self.path = path
        self.b = open(path, "rb").read()
        self.presets = {}  # name -> {"type", "inherits", "values"}
        self._parse()

    def _u64(self, o):
        return struct.unpack_from("<Q", self.b, o)[0], o + 8

    def _str(self, o):
        n, o = self._u64(o)
        if n > 1_000_000:
            raise ValueError("bad string length")
        return self.b[o:o + n].decode("utf-8", "replace"), o + n

    def _scalar(self, t, o):
        b = self.b
        if t in (self.T_FLOAT, self.T_PERCENT):
            v = struct.unpack_from("<d", b, o)[0]
            f = _fmt_num(v)
            return (f + "%" if t == self.T_PERCENT and f != "nil" else f), o + 8
        if t == self.T_INT:
            return str(struct.unpack_from("<i", b, o)[0]), o + 4
        if t == self.T_STRING:
            return self._str(o)
        if t == self.T_FLOAT_OR_PERCENT:
            v = struct.unpack_from("<d", b, o)[0]
            f = _fmt_num(v)
            return f + ("%" if b[o + 8] and f != "nil" else ""), o + 9
        if t == self.T_POINT:
            x, y = struct.unpack_from("<dd", b, o)
            return "%sx%s" % (_fmt_num(x), _fmt_num(y)), o + 16
        if t == self.T_BOOL:
            return {0: "0", 1: "1"}.get(b[o], "nil"), o + 1
        if t == self.T_ENUM:
            _raw, idx = struct.unpack_from("<IH", b, o)
            return (self.enums[idx] if idx < len(self.enums) else "nil"), o + 6
        raise ValueError("unknown type %d" % t)

    def _value(self, t, o):
        if t == (self.VECTOR | self.T_ENUM):
            n = struct.unpack_from("<I", self.b, o)[0]
            o += 4
            if n > 10000:
                raise ValueError("bad vector length")
            out = []
            for _ in range(n):
                i = struct.unpack_from("<H", self.b, o)[0]
                o += 2
                if i == 0:  # not a named value: raw int follows (0x7fffffff = nil)
                    raw = struct.unpack_from("<i", self.b, o)[0]
                    o += 4
                    out.append("nil" if raw == 0x7FFFFFFF else str(raw))
                else:
                    out.append(self.enums[i] if i < len(self.enums) else "nil")
            return out, o
        if t & self.VECTOR:
            n, o = self._u64(o)
            if n > 10000:
                raise ValueError("bad vector length")
            out = []
            for _ in range(n):
                v, o = self._scalar(t & 0xFF, o)
                out.append(v)
            return out, o
        return self._scalar(t, o)

    def _parse(self):
        b = self.b
        if b[:4] != b"ZCRO":
            raise ValueError("not an Orca profile bundle")
        o = 0x18
        self.vendor, o = self._str(o)
        self.version, o = self._str(o)
        nk, o = self._u64(o)
        self.keys = []
        for _ in range(nk):
            s, o = self._str(o)
            self.keys.append(s)
        nt, o = self._u64(o)
        self.types = struct.unpack_from("<%dH" % nt, b, o)
        o += 2 * nt
        ne, o = self._u64(o)
        self.enums = []
        for _ in range(ne):
            s, o = self._str(o)
            self.enums.append(s)
        # Preset records: <name><sub_path "type/....json"><u32 count>{<u16 key><value>}*<inherits>...
        for m in re.finditer(rb"(process|filament|machine)/[^\x00-\x1f]{1,300}?\.json", b):
            p = m.start()
            if p < 16 or struct.unpack_from("<Q", b, p - 8)[0] != m.end() - p:
                continue
            name = None
            for L in range(1, 400):
                s = p - 8 - L - 8
                if s < 0:
                    break
                if struct.unpack_from("<Q", b, s)[0] == L:
                    try:
                        name = b[s + 8:p - 8].decode("utf-8")
                    except UnicodeDecodeError:
                        continue
                    break
            if not name:
                continue
            try:
                j = m.end()
                cnt = struct.unpack_from("<I", b, j)[0]
                j += 4
                if cnt > len(self.keys):
                    continue
                vals = {}
                for _ in range(cnt):
                    k = struct.unpack_from("<H", b, j)[0]
                    j += 2
                    if k >= len(self.keys):
                        raise ValueError("key out of range")
                    v, j = self._value(self.types[k], j)
                    vals[self.keys[k]] = v
                inherits, j = self._str(j)
            except (ValueError, IndexError, struct.error):
                continue
            ptype = m.group(1).decode()
            vals.pop("inherits", None)
            self.presets[name] = {"type": ptype, "inherits": inherits, "values": vals,
                                  "source": os.path.basename(self.path)}


# --------------------------------------------------------------------------- library

class OrcaLibrary:
    def __init__(self, root=None, conf_name="OrcaSlicer.conf", label="OrcaSlicer"):
        self.root = root or orca_dir()
        self.conf_name = conf_name
        self.label = label
        self.errors = []
        self.system = {}      # name -> preset
        self.user = {}        # name -> preset (with "file")
        self.key_type = {}    # key -> process/filament/machine
        self.vector_keys = set()
        self.conf = {}
        self._load()

    # ---- loading
    def _load(self):
        if not os.path.isdir(self.root):
            self.errors.append("%s data folder not found at %s" % (self.label, self.root))
            return
        try:
            s = open(os.path.join(self.root, self.conf_name), encoding="utf-8").read()
            self.conf, _ = json.JSONDecoder().raw_decode(s)
        except Exception as e:  # noqa
            self.errors.append("Couldn't read %s: %s" % (self.conf_name, e))
        sysdir = os.path.join(self.root, "system")
        if os.path.isdir(sysdir):
            for fn in sorted(os.listdir(sysdir)):
                full = os.path.join(sysdir, fn)
                if fn.endswith(".opc"):
                    try:
                        opc = OpcFile(full)
                        for k, t in zip(opc.keys, opc.types):
                            if t & OpcFile.VECTOR:
                                self.vector_keys.add(k)
                        for n, p in opc.presets.items():
                            self.system.setdefault(n, p)
                            for k in p["values"]:
                                self.key_type.setdefault(k, p["type"])
                    except Exception as e:  # noqa
                        self.errors.append("Couldn't read %s: %s" % (fn, e))
                elif os.path.isdir(full):  # older Orca: plain JSON profile folders
                    self._load_json_tree(full, self.system, user=False)
        udir = os.path.join(self.root, "user")
        if os.path.isdir(udir):
            for sub in os.listdir(udir):
                if os.path.isdir(os.path.join(udir, sub)):
                    self._load_json_tree(os.path.join(udir, sub), self.user, user=True)

    def _load_json_tree(self, folder, into, user):
        for ptype in PRESET_DIRS:
            d = os.path.join(folder, ptype)
            if not os.path.isdir(d):
                continue
            for dirpath, _dirs, files in os.walk(d):
                for fn in files:
                    if not fn.endswith(".json"):
                        continue
                    full = os.path.join(dirpath, fn)
                    try:
                        data = json.load(open(full, encoding="utf-8"))
                    except Exception:
                        continue
                    name = data.get("name") or fn[:-5]
                    vals = {k: (v if isinstance(v, list) else str(v)) for k, v in data.items()
                            if k not in ("name", "inherits", "from", "type", "instantiation", "setting_id")}
                    for k, v in vals.items():
                        if isinstance(v, list):
                            self.vector_keys.add(k)
                        self.key_type.setdefault(k, ptype)
                    into[name] = {"type": ptype, "inherits": data.get("inherits", ""), "values": vals,
                                  "file": full if user else None, "source": "user" if user else fn}

    # ---- lookup
    def find(self, name):
        if name in self.user:
            return self.user[name], True
        if name in self.system:
            return self.system[name], False
        return None, False

    def names(self, ptype):
        u = sorted(n for n, p in self.user.items() if p["type"] == ptype)
        s = sorted(n for n, p in self.system.items() if p["type"] == ptype
                   and not n.startswith("fdm_") and "common" not in n.lower())
        return {"user": u, "system": s}

    def active(self):
        presets = self.conf.get("presets", {}) or {}
        machine = presets.get("machine")
        process = presets.get("print") or presets.get("process")
        filament = presets.get("filament")
        if not filament and isinstance(presets.get("filaments"), list) and presets["filaments"]:
            filament = presets["filaments"][0]  # Bambu Studio keeps a list, one per AMS slot
        for entry in self.conf.get("orca_presets", []) or []:
            if entry.get("machine") == machine:
                process = process or entry.get("process")
                filament = filament or entry.get("filament")
                break
        return {"machine": machine, "process": process, "filament": filament}

    def resolve(self, name):
        """Flatten a preset with its inheritance chain. Returns (values, sources, chain)."""
        chain = []
        seen = set()
        cur = name
        while cur and cur not in seen:
            seen.add(cur)
            p, is_user = self.find(cur)
            if not p:
                msg = ("Base profile '%s' wasn't found; some values may be %s defaults." % (cur, self.label))
                if cur != name and msg not in self.errors:
                    self.errors.append(msg)
                break
            chain.append((cur, p, is_user))
            cur = p.get("inherits")
        values, sources = {}, {}
        for cname, p, is_user in reversed(chain):
            for k, v in p["values"].items():
                values[k] = v
                sources[k] = {"preset": cname, "user": is_user}
        return values, sources, [{"name": c, "user": u} for c, _p, u in chain]

    # ---- projects
    def recent_projects(self):
        rp = self.conf.get("recent_projects", {}) or {}
        out = []
        for _k, path in sorted(rp.items(), reverse=True):
            if path and os.path.exists(path):
                out.append(path)
        return out

    def orca_defaults(self, limit=12):
        """Orca's built-in defaults for keys no preset sets.

        A saved .3mf holds every setting. Any key that the project's own preset chain
        doesn't set came from Orca's defaults (or a one-off project tweak), so take the
        most common value across your recent projects.
        """
        if getattr(self, "_defaults", None) is not None:
            return self._defaults
        from collections import Counter
        votes = {}
        used = 0
        for path in self.recent_projects():
            if used >= limit:
                break
            try:
                c = read_3mf(path)
            except Exception:
                continue
            fil = c.get("filament_settings_id")
            fil = fil[0] if isinstance(fil, list) and fil else fil
            chain_keys = set()
            ok = False
            for name in (c.get("printer_settings_id"), c.get("print_settings_id"), fil):
                if name and self.find(name)[0]:
                    ok = True
                    chain_keys.update(self.resolve(name)[0].keys())
            if not ok:
                continue
            used += 1
            for k, v in c.items():
                if k not in chain_keys:
                    votes.setdefault(k, Counter())[json.dumps(v)] += 1
        self._defaults = {k: json.loads(cnt.most_common(1)[0][0]) for k, cnt in votes.items()}
        self.defaults_projects = used
        return self._defaults

    # ---- combined view
    def build(self, machine, process, filament):
        cfg, src, presets = {}, {}, {}
        for ptype, name in (("machine", machine), ("process", process), ("filament", filament)):
            if not name:
                continue
            v, s, chain = self.resolve(name)
            p, is_user = self.find(name)
            presets[ptype] = {"name": name, "user": is_user, "found": p is not None,
                              "file": p.get("file") if p else None, "chain": chain}
            for k, val in v.items():
                cfg[k] = val
                src[k] = dict(s[k], type=ptype)
        for k, val in self.orca_defaults().items():
            if k not in cfg:
                cfg[k] = val
                src[k] = {"preset": "%s default" % self.label, "user": False, "type": self.key_type.get(k), "default": True}
        return {"config": cfg, "sources": src, "presets": presets,
                "defaults_projects": getattr(self, "defaults_projects", 0)}


def read_3mf(path):
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read("Metadata/project_settings.config"))


# --------------------------------------------------------------------------- writing

def read_preset_file(path):
    return json.load(open(path, encoding="utf-8"))


def write_preset_file(path, data):
    text = json.dumps(data, indent="\t", sort_keys=True, ensure_ascii=False)
    text = text.replace("\n", "\r\n") + "\r\n"
    tmp = path + ".dialin.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


# --------------------------------------------------------------------------- adapters

class OrcaAdapter(SlicerAdapter):
    id = "orca"
    name = "OrcaSlicer"
    exe_names = ("orca-slicer.exe", "OrcaSlicer.exe", "orca-slicer", "orcaslicer")
    conf_name = "OrcaSlicer.conf"
    supports_projects = True

    def default_root(self):
        return first_dir(appdata("OrcaSlicer"),
                         flatpak("io.github.softfever.OrcaSlicer", "config", "OrcaSlicer"),
                         flatpak("com.orcaslicer.OrcaSlicer", "config", "OrcaSlicer"))

    def load(self):
        self.lib = OrcaLibrary(self.root, self.conf_name, self.name)
        self.errors = self.lib.errors

    def active(self):
        return self.lib.active()

    def names(self, slot):
        return self.lib.names(slot)

    def build_native(self, sel):
        b = self.lib.build(sel.get("machine"), sel.get("process"), sel.get("filament"))
        b["key_types"] = self.lib.key_type
        return b

    def target_file(self, slot, sel, key=None):
        name = sel.get(slot)
        p = self.lib.user.get(name)
        if not p or not p.get("file"):
            raise NotWritable("system_preset", slot=slot, name=name)
        return p["file"]

    def read_values(self, path):
        return read_preset_file(path)

    def write_values(self, path, values):
        write_preset_file(path, values)

    def preset_name_from_file(self, path):
        try:
            return read_preset_file(path).get("name") or super().preset_name_from_file(path)
        except Exception:
            return super().preset_name_from_file(path)

    def to_native(self, canon, value, current):
        # per-extruder settings are lists; keep the other extruders' values
        if current is None and canon in self.lib.vector_keys:
            current = [str(value)]
        return super().to_native(canon, value, current)


class BambuAdapter(OrcaAdapter):
    id = "bambu"
    name = "Bambu Studio"
    exe_names = ("bambu-studio.exe", "BambuStudio.exe", "bambu-studio", "bambustudio")
    conf_name = "BambuStudio.conf"

    def default_root(self):
        return first_dir(appdata("BambuStudio"), flatpak("com.bambulab.BambuStudio", "config", "BambuStudio"))
