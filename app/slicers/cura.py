"""UltiMaker Cura settings.

Cura resolves every setting through two stacks of containers, top wins:

  extruder stack: user, quality_changes, intent, quality, material, variant, definition_changes, definition
  global stack:   user, quality_changes, intent, quality, material, variant, definition_changes, definition

A per-extruder setting looks in the extruder stack first, then the global stack.
Values are literals ("205") or formulas ("=speed_print / 2"); formulas are evaluated
here with a small whitelisted evaluator (no Python eval).

Dial-in writes only into your *custom profile* (quality_changes), the same place
Cura's own "Update profile with current settings" writes to.
"""
import ast
import configparser
import glob
import json
import math
import os
import re
import xml.etree.ElementTree as ET
from urllib.parse import unquote_plus, quote_plus

from .base import (SlicerAdapter, NotWritable, appdata, config_home, data_home, first_dir, flatpak, SAME, PCT_TO_RATIO, NUM_TO_PCT, PYBOOL, NEGATE, enum)

MATERIAL_XML_KEYS = {
    "print temperature": "default_material_print_temperature",
    "heated bed temperature": "default_material_bed_temperature",
    "standby temperature": "material_standby_temperature",
    "print cooling": "cool_fan_speed",
    "retraction amount": "retraction_amount",
    "retraction speed": "retraction_speed",
    "build volume temperature": "build_volume_temperature",
}


def _version_key(v):
    return [int(x) if x.isdigit() else 0 for x in re.split(r"[.\-]", v)]


def find_cura_resources(appdata_version=None):
    roots = []
    for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                 os.environ.get("LOCALAPPDATA") and os.path.join(os.environ["LOCALAPPDATA"], "Programs")):
        if base and os.path.isdir(base):
            for d in os.listdir(base):
                if re.match(r"(ulti)?maker cura|cura", d, re.I):
                    r = os.path.join(base, d, "share", "cura", "resources")
                    if os.path.isdir(r):
                        roots.append((d, r))
    if not roots and os.name != "nt":
        for r in ("/usr/share/cura/resources", "/usr/local/share/cura/resources",
                  "/var/lib/flatpak/app/com.ultimaker.cura/current/active/files/share/cura/resources",
                  os.path.expanduser("~/.local/share/flatpak/app/com.ultimaker.cura/current/active/files/share/cura/resources"),
                  "/Applications/UltiMaker Cura.app/Contents/Resources/share/cura/resources"):
            if os.path.isdir(r):
                return r
    if not roots:
        return None
    if appdata_version:
        same = [r for d, r in roots if appdata_version in d]
        if same:
            return sorted(same)[-1]
    return sorted(roots, key=lambda x: _version_key(re.sub(r"[^0-9.]", "", x[0]) or "0"))[-1][1]


def read_cfg(path):
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str
    cp.read(path, encoding="utf-8")
    return cp


def write_cfg(path, cp):
    tmp = path + ".dialin.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        cp.write(f)
    os.replace(tmp, path)


class Expr:
    """Tiny safe evaluator for Cura setting formulas."""
    OK = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.IfExp, ast.Call, ast.Name,
          ast.Load, ast.Constant, ast.Attribute, ast.List, ast.Tuple, ast.Subscript, ast.Index if hasattr(ast, "Index") else ast.Constant,
          ast.Slice, ast.comprehension, ast.ListComp, ast.GeneratorExp, ast.Dict,
          ast.Add, ast.Sub, ast.Mult, ast.Div, ast.FloorDiv, ast.Mod, ast.Pow, ast.USub, ast.UAdd, ast.Not,
          ast.And, ast.Or, ast.Eq, ast.NotEq, ast.Lt, ast.LtE, ast.Gt, ast.GtE, ast.In, ast.NotIn, ast.Is, ast.IsNot,
          ast.Store)

    def __init__(self, src):
        self.tree = ast.parse(src.strip(), mode="eval")
        for node in ast.walk(self.tree):
            if not isinstance(node, self.OK):
                raise ValueError("unsupported: %s" % type(node).__name__)
            if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
                raise ValueError("private attribute")

    def names(self):
        return {n.id for n in ast.walk(self.tree) if isinstance(n, ast.Name)}

    def run(self, env):
        code = compile(self.tree, "<cura>", "eval")
        return eval(code, {"__builtins__": {}}, env)  # names are restricted by the AST check above


class CuraAdapter(SlicerAdapter):
    id = "cura"
    name = "UltiMaker Cura"
    exe_names = ("UltiMaker-Cura.exe", "Cura.exe", "UltiMaker Cura.exe", "Ultimaker-Cura.exe", "ultimaker-cura")
    slot_labels = {"machine": "Printer", "process": "Profile", "filament": "Material"}
    file_ext = ".inst.cfg"

    KEYMAP = {
        "layer_height": ("layer_height", SAME),
        "initial_layer_print_height": ("layer_height_0", SAME),
        "wall_loops": ("wall_line_count", SAME),
        "top_shell_layers": ("top_layers", SAME),
        "bottom_shell_layers": ("bottom_layers", SAME),
        "sparse_infill_density": ("infill_sparse_density", NUM_TO_PCT),
        "outer_wall_speed": ("speed_wall_0", SAME),
        "inner_wall_speed": ("speed_wall_x", SAME),
        "sparse_infill_speed": ("speed_infill", SAME),
        "top_surface_speed": ("speed_topbottom", SAME),
        "travel_speed": ("speed_travel", SAME),
        "bridge_speed": ("bridge_wall_speed", SAME),
        "initial_layer_speed": ("speed_print_layer_0", SAME),
        "support_speed": ("speed_support", SAME),
        "default_acceleration": ("acceleration_print", SAME),
        "outer_wall_acceleration": ("acceleration_wall_0", SAME),
        "inner_wall_acceleration": ("acceleration_wall_x", SAME),
        "top_surface_acceleration": ("acceleration_topbottom", SAME),
        "sparse_infill_acceleration": ("acceleration_infill", SAME),
        "travel_acceleration": ("acceleration_travel", SAME),
        "initial_layer_acceleration": ("acceleration_layer_0", SAME),
        "bridge_flow": ("bridge_wall_material_flow", PCT_TO_RATIO),
        "line_width": ("line_width", SAME),
        "outer_wall_line_width": ("wall_line_width_0", SAME),
        "inner_wall_line_width": ("wall_line_width_x", SAME),
        "sparse_infill_line_width": ("infill_line_width", SAME),
        "seam_position": ("z_seam_type", enum({"shortest": "nearest", "sharpest_corner": "aligned",
                                               "back": "back", "random": "random"})),
        "elefant_foot_compensation": ("xy_offset_layer_0", NEGATE),
        "xy_hole_compensation": ("hole_xy_offset", SAME),
        "infill_wall_overlap": ("infill_overlap", NUM_TO_PCT),
        "top_bottom_infill_wall_overlap": ("skin_overlap", NUM_TO_PCT),
        "enable_support": ("support_enable", PYBOOL),
        "support_top_z_distance": ("support_top_distance", SAME),
        "brim_width": ("brim_width", SAME),
        "skirt_loops": ("skirt_line_count", SAME),
        "ironing_type": ("ironing_enabled", (lambda v: "top" if str(v).strip().lower() == "true" else "no ironing",
                                             lambda v: "False" if str(v).strip() == "no ironing" else "True")),
        "ironing_flow": ("ironing_flow", NUM_TO_PCT),
        "ironing_speed": ("speed_ironing", SAME),
        "ironing_spacing": ("ironing_line_spacing", SAME),
        "wall_sequence": ("inset_direction", (lambda v: "outer wall/inner wall" if v == "outside_in" else "inner wall/outer wall",
                                              lambda v: "outside_in" if str(v).startswith("outer") else "inside_out")),
        "nozzle_temperature": ("material_print_temperature", SAME),
        "nozzle_temperature_initial_layer": ("material_print_temperature_layer_0", SAME),
        "hot_plate_temp": ("material_bed_temperature", SAME),
        "hot_plate_temp_initial_layer": ("material_bed_temperature_layer_0", SAME),
        "filament_flow_ratio": ("material_flow", PCT_TO_RATIO),
        "fan_min_speed": ("cool_fan_speed_min", SAME),
        "fan_max_speed": ("cool_fan_speed_max", SAME),
        "overhang_fan_speed": ("bridge_fan_speed", SAME),
        "slow_down_layer_time": ("cool_min_layer_time", SAME),
        "slow_down_min_speed": ("cool_min_speed", SAME),
        "retraction_length": ("retraction_amount", SAME),
        "retraction_speed": ("retraction_retract_speed", SAME),
        "deretraction_speed": ("retraction_prime_speed", SAME),
        "z_hop": ("retraction_hop", SAME),
        "retraction_minimum_travel": ("retraction_min_travel", SAME),
        "nozzle_diameter": ("machine_nozzle_size", SAME),
        "filament_diameter": ("material_diameter", SAME),
        "gcode_flavor": ("machine_gcode_flavor", SAME),
        "machine_max_acceleration_x": ("machine_max_acceleration_x", SAME),
        "machine_max_acceleration_y": ("machine_max_acceleration_y", SAME),
        "machine_start_gcode": ("machine_start_gcode", SAME),
        "machine_end_gcode": ("machine_end_gcode", SAME),
    }

    def default_root(self):
        # Windows and macOS keep everything in one folder. On Linux, Cura splits it:
        # profiles in ~/.local/share/cura/<ver>, cura.cfg in ~/.config/cura/<ver>.
        base = first_dir(os.path.join(data_home(), "cura"), appdata("cura"),
                         flatpak("com.ultimaker.cura", "data", "cura"))
        if os.path.isdir(base):
            vers = [d for d in os.listdir(base) if re.match(r"^\d+\.\d+$", d)]
            if vers:
                return os.path.join(base, sorted(vers, key=_version_key)[-1])
        return os.path.join(base, "5.7")

    def _cfg_file(self):
        """cura.cfg: next to the profiles, or in the matching config folder on Linux."""
        ver = os.path.basename(self.root.rstrip("/\\"))
        for c in (os.path.join(self.root, "cura.cfg"),
                  os.path.join(config_home(), "cura", ver, "cura.cfg"),
                  self.root.replace(os.sep + "data" + os.sep + "cura" + os.sep, os.sep + "config" + os.sep + "cura" + os.sep) + os.sep + "cura.cfg"):
            if os.path.isfile(c):
                return c
        return os.path.join(self.root, "cura.cfg")

    # ------------------------------------------------------------------ loading
    def load(self):
        self.errors = []
        self.index = {}       # container id -> path
        self.defs = {}        # definition id -> raw json
        self.machines = {}    # machine name -> {"global": cfg path, "extruders": {pos: cfg path}}
        self.qc = {}          # profile name -> {"definition", "global": path, "extruders": {pos: path}}
        self.materials = {}   # base id -> {"name", "path"}
        if not self.found():
            self.errors.append("Cura settings folder not found at %s" % self.root)
            return
        self.res = find_cura_resources(os.path.basename(self.root))
        if not self.res:
            self.errors.append("Couldn't find Cura's install folder, so default values are missing.")
        for folder in ([os.path.join(self.root, d) for d in ("user", "quality_changes", "definition_changes",
                                                              "quality", "intent", "variants")] +
                       ([os.path.join(self.res, d) for d in ("quality", "intent", "variants")] if self.res else [])):
            for path in glob.glob(os.path.join(folder, "**", "*.inst.cfg"), recursive=True):
                cid = unquote_plus(os.path.basename(path)[:-len(".inst.cfg")])
                self.index.setdefault(cid, path)
        for folder in [os.path.join(self.root, "materials")] + ([os.path.join(self.res, "materials")] if self.res else []):
            for path in glob.glob(os.path.join(folder, "**", "*.xml.fdm_material"), recursive=True):
                base = unquote_plus(os.path.basename(path)[:-len(".xml.fdm_material")])
                if base not in self.materials:
                    self.materials[base] = {"path": path, "name": self._material_name(path) or base}
        for path in glob.glob(os.path.join(self.root, "machine_instances", "*.global.cfg")):
            cp = read_cfg(path)
            name = cp.get("general", "name", fallback=os.path.basename(path))
            self.machines.setdefault(name, {"global": path, "extruders": {}})
        for path in glob.glob(os.path.join(self.root, "extruders", "*.extruder.cfg")):
            cp = read_cfg(path)
            m = cp.get("metadata", "machine", fallback=None)
            pos = cp.get("metadata", "position", fallback="0")
            if m in self.machines:
                self.machines[m]["extruders"][pos] = path
        for path in glob.glob(os.path.join(self.root, "quality_changes", "*.inst.cfg")):
            cp = read_cfg(path)
            name = cp.get("general", "name", fallback=None)
            if not name:
                continue
            entry = self.qc.setdefault((cp.get("general", "definition", fallback=""), name),
                                       {"global": None, "extruders": {}})
            pos = cp.get("metadata", "position", fallback=None)
            if pos is None:
                entry["global"] = path
            else:
                entry["extruders"][pos] = path
        cfg = configparser.ConfigParser(interpolation=None, strict=False)
        try:
            cfg.read(self._cfg_file(), encoding="utf-8")
        except Exception:
            pass
        self.active_machine = cfg.get("cura", "active_machine", fallback=None) or next(iter(self.machines), None)

    def _material_name(self, path):
        try:
            root = ET.parse(path).getroot()
            ns = {"m": root.tag.split("}")[0].strip("{")} if root.tag.startswith("{") else {}
            find = (lambda q: root.find(".//m:" + q, ns)) if ns else (lambda q: root.find(".//" + q))
            parts = [find(x) for x in ("brand", "material", "color")]
            return " ".join(p.text.strip() for p in parts if p is not None and p.text and p.text.strip() not in ("Generic",)) or None
        except Exception:
            return None

    def _definition(self, did):
        if did in self.defs:
            return self.defs[did]
        path = None
        for folder in [os.path.join(self.root, "definitions")] + (
                [os.path.join(self.res, "definitions"), os.path.join(self.res, "extruders")] if self.res else []):
            p = os.path.join(folder, did + ".def.json")
            if os.path.exists(p):
                path = p
                break
        data = json.load(open(path, encoding="utf-8")) if path else None
        self.defs[did] = data
        return data

    def _def_settings(self, did):
        """Flattened setting properties for a definition (with its parents' overrides applied)."""
        key = ("flat", did)
        if key in self.defs:
            return self.defs[key]
        data = self._definition(did)
        if data is None:
            self.defs[key] = {}
            return {}
        flat = dict(self._def_settings(data["inherits"])) if data.get("inherits") else {}

        def walk(settings):
            for k, v in settings.items():
                if not isinstance(v, dict):
                    continue
                if v.get("type") != "category":
                    flat[k] = dict(flat.get(k, {}), **{p: v[p] for p in v if p != "children"})
                if "children" in v:
                    walk(v["children"])
        walk(data.get("settings", {}))
        for k, ov in (data.get("overrides") or {}).items():
            flat[k] = dict(flat.get(k, {}), **ov)
        self.defs[key] = flat
        return flat

    def _container_values(self, cid):
        if not cid or cid.startswith("empty"):
            return {}, None
        path = self.index.get(cid)
        if path:
            cp = read_cfg(path)
            return (dict(cp.items("values")) if cp.has_section("values") else {}), cp.get("general", "name", fallback=cid)
        # materials: "<base>_<machine definition>" or the base id itself
        for base, m in self.materials.items():
            if cid == base or cid.startswith(base + "_"):
                return self._material_values(m["path"]), m["name"]
        return {}, None

    def _material_values(self, path):
        out = {}
        try:
            root = ET.parse(path).getroot()
            for el in root.iter():
                tag = el.tag.split("}")[-1]
                if tag == "setting" and el.get("key") in MATERIAL_XML_KEYS and el.text:
                    out.setdefault(MATERIAL_XML_KEYS[el.get("key")], el.text.strip())
                if tag == "diameter" and el.text:
                    out.setdefault("material_diameter", el.text.strip())
        except Exception:
            pass
        return out

    # ------------------------------------------------------------------ selection
    def active(self):
        m = self.machines.get(self.active_machine)
        if not m:
            return {"machine": None, "process": None, "filament": None}
        g = read_cfg(m["global"])
        qc_id = g.get("containers", "1", fallback="")
        qc_name = self._container_values(qc_id)[1] if not qc_id.startswith("empty") else None
        mat = None
        if "0" in m["extruders"]:
            e = read_cfg(m["extruders"]["0"])
            mid = e.get("containers", "4", fallback="")
            for base, info in self.materials.items():
                if mid == base or mid.startswith(base + "_"):
                    mat = info["name"]
                    break
        return {"machine": self.active_machine, "process": qc_name, "filament": mat}

    def names(self, slot):
        if slot == "machine":
            return {"user": sorted(self.machines), "system": []}
        if slot == "process":
            d = self._machine_def(self.active_machine)
            return {"user": sorted({n for (defn, n) in self.qc if defn in d}), "system": []}
        return {"user": sorted({m["name"] for m in self.materials.values()}), "system": []}

    def _machine_def(self, machine):
        """Definition ids this machine's profiles can belong to (its definition and parents)."""
        m = self.machines.get(machine)
        if not m:
            return set()
        g = read_cfg(m["global"])
        did = g.get("containers", "7", fallback="")
        out = set()
        while did and did not in out:
            out.add(did)
            data = self._definition(did)
            did = data.get("inherits") if data else None
        return out

    # ------------------------------------------------------------------ resolving
    def _stack(self, cfg_path, qc_override=None, material_override=None):
        cp = read_cfg(cfg_path)
        ids = [cp.get("containers", str(i), fallback="") for i in range(8)]
        if qc_override is not None:
            ids[1] = qc_override
        if material_override is not None:
            ids[4] = material_override
        layers = []
        for i, cid in enumerate(ids[:7]):
            vals, name = self._container_values(cid)
            role = ("user", "quality_changes", "intent", "quality", "material", "variant", "definition_changes")[i]
            layers.append({"role": role, "values": vals, "name": name or cid, "path": self.index.get(cid)})
        return {"layers": layers, "definition": ids[7], "settings": self._def_settings(ids[7])}

    def build_native(self, sel):
        self.errors = [e for e in self.errors if not e.startswith("Formula")]
        machine = sel.get("machine") or self.active_machine
        m = self.machines.get(machine)
        if not m:
            return {"config": {}, "sources": {}, "presets": {}, "defaults_projects": 0}
        prof = sel.get("process")
        defs = self._machine_def(machine)
        qc = next((v for (d, n), v in self.qc.items() if n == prof and d in defs), None)
        mat_override = None
        if sel.get("filament"):
            for base, info in self.materials.items():
                if info["name"] == sel["filament"]:
                    mat_override = base
                    break
        g = self._stack(m["global"], qc_override=self._qc_id(qc and qc["global"]) if qc else None)
        e = self._stack(m["extruders"]["0"], qc_override=self._qc_id(qc and qc["extruders"].get("0")) if qc else None,
                        material_override=mat_override) if "0" in m["extruders"] else None
        settings = dict(g["settings"])
        if e:
            for k, v in e["settings"].items():
                settings[k] = dict(settings.get(k, {}), **v)
        resolver = _Resolver(settings, g, e, self)
        cfg, src = {}, {}
        for k in settings:
            val, source = resolver.get(k)
            if val is None:
                continue
            cfg[k] = _fmt_val(val)
            src[k] = source
        presets = {
            "machine": {"name": machine, "user": True, "found": True, "file": m["global"],
                        "chain": [{"name": machine, "user": True}, {"name": g["definition"], "user": False}]},
            "process": {"name": prof or "(not a custom profile)", "user": bool(qc), "found": bool(qc),
                        "file": qc and qc["global"], "chain": [{"name": prof or "Cura quality", "user": bool(qc)}]},
            "filament": {"name": sel.get("filament") or (e and e["layers"][4]["name"]) or "", "user": False,
                         "found": True, "file": None, "chain": [{"name": (e and e["layers"][4]["name"]) or "", "user": False}]},
        }
        if resolver.failed:
            self.errors.append("Formula values Dial-in couldn't work out (shown as Cura computes them): %d" % len(resolver.failed))
        return {"config": cfg, "sources": src, "presets": presets, "defaults_projects": 0,
                "per_extruder": sorted(k for k, v in settings.items() if v.get("settable_per_extruder"))}

    def _qc_id(self, path):
        return unquote_plus(os.path.basename(path)[:-len(".inst.cfg")]) if path else None

    # ------------------------------------------------------------------ writing
    def write_slot(self, slot):
        return "process"

    def target_file(self, slot, sel, key=None):
        machine = sel.get("machine") or self.active_machine
        prof = sel.get("process")
        defs = self._machine_def(machine)
        qc = next((v for (d, n), v in self.qc.items() if n == prof and d in defs), None)
        if not qc:
            raise NotWritable("no_custom_profile", slot="process", name=prof)
        nkey = self.KEYMAP.get(key, (key,))[0] if key else None
        flat = self._def_settings(next(iter(defs))) if defs else {}
        per_ex = bool(nkey and flat.get(nkey, {}).get("settable_per_extruder"))
        if per_ex and qc["extruders"].get("0"):
            return qc["extruders"]["0"]
        if qc["global"]:
            return qc["global"]
        raise NotWritable("no_custom_profile", slot="process", name=prof)

    def read_values(self, path):
        cp = read_cfg(path)
        return dict(cp.items("values")) if cp.has_section("values") else {}

    def write_values(self, path, values):
        cp = read_cfg(path)
        if cp.has_section("values"):
            cp.remove_section("values")
        cp.add_section("values")
        for k in sorted(values):
            cp.set("values", k, str(values[k]))
        write_cfg(path, cp)

    def preset_name_from_file(self, path):
        try:
            return read_cfg(path).get("general", "name")
        except Exception:
            return super().preset_name_from_file(path)


def _fmt_val(v):
    if isinstance(v, bool):
        return "True" if v else "False"
    if isinstance(v, float):
        if v != v:
            return "nan"
        if abs(v - round(v)) < 1e-9 and abs(v) < 1e12:
            return str(int(round(v)))
        return ("%.4f" % v).rstrip("0").rstrip(".")
    if isinstance(v, (list, dict)):
        return json.dumps(v)
    return str(v)


def _coerce(raw, typ):
    if isinstance(raw, str):
        s = raw.strip()
        try:
            if typ in ("float",):
                return float(s)
            if typ in ("int", "extruder", "optional_extruder"):
                return int(float(s))
            if typ == "bool":
                return s.lower() in ("true", "1")
            if typ in ("[int]", "polygon", "polygons"):
                return ast.literal_eval(s) if s else []
        except (ValueError, SyntaxError):
            return s
    return raw


class _Resolver:
    """Resolve Cura setting values across the extruder and global stacks, evaluating formulas."""

    def __init__(self, settings, g, e, adapter):
        self.s, self.g, self.e, self.a = settings, g, e, adapter
        self.memo, self.busy, self.failed = {}, set(), set()

    def _raw(self, key, stack):
        for layer in stack["layers"]:
            if key in layer["values"]:
                return layer["values"][key], {"preset": layer["name"], "user": layer["role"] in (
                    "user", "quality_changes", "definition_changes"), "type": _slot_of(layer["role"])}
        prop = stack["settings"].get(key) or self.s.get(key, {})
        if "value" in prop:
            return "=" + str(prop["value"]), {"preset": stack["definition"], "user": False, "type": "machine", "default": True}
        if "default_value" in prop:
            return prop["default_value"], {"preset": stack["definition"], "user": False, "type": "machine", "default": True}
        return None, None

    def get(self, key):
        if key in self.memo:
            return self.memo[key]
        if key in self.busy:
            return None, None
        self.busy.add(key)
        prop = self.s.get(key, {})
        stacks = [self.e, self.g] if (self.e and prop.get("settable_per_extruder")) else [self.g]
        raw, src = None, None
        for st in stacks:
            raw, src = self._raw(key, st)
            if raw is not None:
                break
        val = raw
        if isinstance(raw, str) and raw.startswith("="):
            try:
                val = self._eval(raw[1:])
            except Exception:
                self.failed.add(key)
                fallback = prop.get("default_value")
                val = fallback
                if src is not None:
                    src = dict(src, computed=True)
        val = _coerce(val, prop.get("type"))
        self.busy.discard(key)
        self.memo[key] = (val, src)
        return val, src

    def _eval(self, src):
        expr = Expr(src)
        env = {n: self.get(n)[0] for n in expr.names() if n in self.s}
        one = lambda k, *_: self.get(k)[0]  # noqa: E731
        env.update({
            "math": math, "min": min, "max": max, "round": round, "int": int, "float": float, "str": str,
            "len": len, "abs": abs, "sum": sum, "any": any, "all": all, "map": map, "list": list, "sorted": sorted,
            "True": True, "False": False, "None": None,
            "extruderValue": lambda _n, k: self.get(k)[0],
            "extruderValues": lambda k: [self.get(k)[0]],
            "resolveOrValue": one, "valueFromContainer": lambda *a: None,
            "defaultExtruderPosition": lambda: "0", "anyExtruderWithMaterial": lambda *_: "0",
            "anyExtruderNrWithOrDefault": lambda *_: "0", "extruderValueFromContainer": lambda *_: None,
        })
        return expr.run(env)


def _slot_of(role):
    return {"material": "filament", "definition_changes": "machine", "variant": "machine"}.get(role, "process")
