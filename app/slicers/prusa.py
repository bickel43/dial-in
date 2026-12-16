"""PrusaSlicer and SuperSlicer presets.

  %APPDATA%/PrusaSlicer/PrusaSlicer.ini           [presets] print=, filament=, printer=
  %APPDATA%/PrusaSlicer/{print,filament,printer}/*.ini   your presets ("key = value", inherits = parent)
  %APPDATA%/PrusaSlicer/vendor/<Vendor>.ini       vendor bundles: [print:Name], [filament:Name], [printer:Name]

Vendor presets can inherit from several parents ("inherits = *0.15mm*; *MK3*"), applied left to right.
"""
import os
import re

from .base import SlicerAdapter, NotWritable, appdata, first_dir, flatpak, SAME

SLOT_DIR = {"machine": "printer", "process": "print", "filament": "filament"}
DIR_SLOT = {v: k for k, v in SLOT_DIR.items()}

# Printer settings that hold one value per extruder, comma separated
PER_EXTRUDER = {"retract_length", "retract_speed", "deretract_speed", "retract_lift", "retract_before_travel",
                "retract_restart_extra", "wipe", "nozzle_diameter", "retract_layer_change", "min_layer_height",
                "max_layer_height", "extruder_offset", "retract_before_wipe"}


class PrusaAdapter(SlicerAdapter):
    id = "prusa"
    name = "PrusaSlicer"
    exe_names = ("prusa-slicer.exe", "PrusaSlicer.exe", "prusa-slicer", "prusaslicer")
    ini_name = "PrusaSlicer.ini"
    slot_labels = {"machine": "Printer", "process": "Print", "filament": "Filament"}
    file_ext = ".ini"

    KEYMAP = {
        # process
        "layer_height": ("layer_height", SAME),
        "initial_layer_print_height": ("first_layer_height", SAME),
        "wall_loops": ("perimeters", SAME),
        "top_shell_layers": ("top_solid_layers", SAME),
        "bottom_shell_layers": ("bottom_solid_layers", SAME),
        "sparse_infill_density": ("fill_density", SAME),
        "sparse_infill_pattern": ("fill_pattern", SAME),
        "outer_wall_speed": ("external_perimeter_speed", SAME),
        "inner_wall_speed": ("perimeter_speed", SAME),
        "sparse_infill_speed": ("infill_speed", SAME),
        "internal_solid_infill_speed": ("solid_infill_speed", SAME),
        "top_surface_speed": ("top_solid_infill_speed", SAME),
        "gap_infill_speed": ("gap_fill_speed", SAME),
        "travel_speed": ("travel_speed", SAME),
        "bridge_speed": ("bridge_speed", SAME),
        "initial_layer_speed": ("first_layer_speed", SAME),
        "support_speed": ("support_material_speed", SAME),
        "default_acceleration": ("default_acceleration", SAME),
        "outer_wall_acceleration": ("external_perimeter_acceleration", SAME),
        "inner_wall_acceleration": ("perimeter_acceleration", SAME),
        "top_surface_acceleration": ("top_solid_infill_acceleration", SAME),
        "sparse_infill_acceleration": ("infill_acceleration", SAME),
        "internal_solid_infill_acceleration": ("solid_infill_acceleration", SAME),
        "bridge_acceleration": ("bridge_acceleration", SAME),
        "travel_acceleration": ("travel_acceleration", SAME),
        "initial_layer_acceleration": ("first_layer_acceleration", SAME),
        "bridge_flow": ("bridge_flow_ratio", SAME),
        "line_width": ("extrusion_width", SAME),
        "outer_wall_line_width": ("external_perimeter_extrusion_width", SAME),
        "inner_wall_line_width": ("perimeter_extrusion_width", SAME),
        "sparse_infill_line_width": ("infill_extrusion_width", SAME),
        "internal_solid_infill_line_width": ("solid_infill_extrusion_width", SAME),
        "top_surface_line_width": ("top_infill_extrusion_width", SAME),
        "initial_layer_line_width": ("first_layer_extrusion_width", SAME),
        "seam_position": ("seam_position", SAME),
        "elefant_foot_compensation": ("elefant_foot_compensation", SAME),
        "infill_wall_overlap": ("infill_overlap", SAME),
        "enable_support": ("support_material", SAME),
        "support_top_z_distance": ("support_material_contact_distance", SAME),
        "brim_width": ("brim_width", SAME),
        "brim_type": ("brim_type", SAME),
        "skirt_loops": ("skirts", SAME),
        "ironing_type": ("ironing", (lambda v: "top" if str(v).strip() == "1" else "no ironing",
                                     lambda v: "0" if str(v).strip() == "no ironing" else "1")),
        "ironing_flow": ("ironing_flowrate", SAME),
        "ironing_speed": ("ironing_speed", SAME),
        "ironing_spacing": ("ironing_spacing", SAME),
        "wall_sequence": ("external_perimeters_first",
                          (lambda v: "outer wall/inner wall" if str(v) == "1" else "inner wall/outer wall",
                           lambda v: "1" if str(v).startswith("outer") else "0")),
        "detect_thin_wall": ("thin_walls", SAME),
        "slowdown_for_curled_perimeters": ("overhangs", SAME),
        # filament
        "nozzle_temperature": ("temperature", SAME),
        "nozzle_temperature_initial_layer": ("first_layer_temperature", SAME),
        "hot_plate_temp": ("bed_temperature", SAME),
        "hot_plate_temp_initial_layer": ("first_layer_bed_temperature", SAME),
        "filament_flow_ratio": ("extrusion_multiplier", SAME),
        "filament_max_volumetric_speed": ("filament_max_volumetric_speed", SAME),
        "fan_min_speed": ("min_fan_speed", SAME),
        "fan_max_speed": ("max_fan_speed", SAME),
        "overhang_fan_speed": ("bridge_fan_speed", SAME),
        "slow_down_layer_time": ("slowdown_below_layer_time", SAME),
        "slow_down_min_speed": ("min_print_speed", SAME),
        "close_fan_the_first_x_layers": ("disable_fan_first_layers", SAME),
        "filament_retraction_length": ("filament_retract_length", SAME),
        "filament_retraction_speed": ("filament_retract_speed", SAME),
        "filament_z_hop": ("filament_retract_lift", SAME),
        "filament_diameter": ("filament_diameter", SAME),
        # printer
        "retraction_length": ("retract_length", SAME),
        "retraction_speed": ("retract_speed", SAME),
        "deretraction_speed": ("deretract_speed", SAME),
        "z_hop": ("retract_lift", SAME),
        "retraction_minimum_travel": ("retract_before_travel", SAME),
        "retract_restart_extra": ("retract_restart_extra", SAME),
        "wipe": ("wipe", SAME),
        "nozzle_diameter": ("nozzle_diameter", SAME),
        "gcode_flavor": ("gcode_flavor", SAME),
        "machine_max_acceleration_x": ("machine_max_acceleration_x", SAME),
        "machine_max_acceleration_y": ("machine_max_acceleration_y", SAME),
        "machine_max_acceleration_extruding": ("machine_max_acceleration_extruding", SAME),
        "machine_max_acceleration_travel": ("machine_max_acceleration_travel", SAME),
        "machine_start_gcode": ("start_gcode", SAME),
        "machine_end_gcode": ("end_gcode", SAME),
    }

    def default_root(self):
        return first_dir(appdata("PrusaSlicer"), os.path.expanduser("~/.PrusaSlicer"),
                         flatpak("com.prusa3d.PrusaSlicer", "config", "PrusaSlicer"))

    # ---- loading
    def load(self):
        self.errors = []
        self.user, self.system, self.selected = {}, {}, {}
        if not self.found():
            self.errors.append("%s data folder not found at %s" % (self.name, self.root))
            return
        ini = parse_ini_sections(os.path.join(self.root, self.ini_name))
        self.selected = ini.get("presets", {})
        for slot, d in SLOT_DIR.items():
            folder = os.path.join(self.root, d)
            if os.path.isdir(folder):
                for fn in sorted(os.listdir(folder)):
                    if fn.endswith(".ini"):
                        full = os.path.join(folder, fn)
                        vals = parse_flat_ini(full)
                        self.user[(slot, fn[:-4])] = {"values": vals, "file": full,
                                                      "inherits": vals.pop("inherits", "")}
        vdir = os.path.join(self.root, "vendor")
        if os.path.isdir(vdir):
            for fn in sorted(os.listdir(vdir)):
                if not fn.endswith(".ini"):
                    continue
                try:
                    sections = parse_ini_sections(os.path.join(vdir, fn))
                except Exception as e:  # noqa
                    self.errors.append("Couldn't read vendor bundle %s: %s" % (fn, e))
                    continue
                for sec, vals in sections.items():
                    if ":" not in sec:
                        continue
                    kind, name = sec.split(":", 1)
                    slot = DIR_SLOT.get(kind)
                    if slot:
                        vals = dict(vals)
                        self.system.setdefault((slot, name), {"values": vals, "file": None,
                                                              "inherits": vals.pop("inherits", ""),
                                                              "source": fn})

    def active(self):
        return {slot: (self.selected.get(d) or "").split(";")[0] or None for slot, d in SLOT_DIR.items()}

    def names(self, slot):
        u = sorted(n for (s, n) in self.user if s == slot)
        sysn = sorted(n for (s, n) in self.system if s == slot and not n.startswith("*"))
        return {"user": u, "system": sysn}

    def _find(self, slot, name):
        if (slot, name) in self.user:
            return self.user[(slot, name)], True
        return self.system.get((slot, name)), False

    def _resolve(self, slot, name, depth=0, seen=None):
        """Values from the whole inheritance tree, parents first."""
        seen = seen if seen is not None else set()
        p, is_user = self._find(slot, name)
        if not p or (slot, name) in seen or depth > 20:
            if depth and not p:
                msg = "Base profile '%s' wasn't found in %s." % (name, self.name)
                if msg not in self.errors:
                    self.errors.append(msg)
            return {}, {}, []
        seen.add((slot, name))
        vals, srcs, chain = {}, {}, []
        for parent in [x.strip() for x in (p.get("inherits") or "").split(";") if x.strip()]:
            v, s, c = self._resolve(slot, parent, depth + 1, seen)
            vals.update(v)
            srcs.update(s)
            chain = c + chain
        for k, v in p["values"].items():
            vals[k] = v
            srcs[k] = {"preset": name, "user": is_user}
        return vals, srcs, [{"name": name, "user": is_user}] + chain

    def build_native(self, sel):
        cfg, src, presets = {}, {}, {}
        for slot in ("machine", "process", "filament"):
            name = sel.get(slot)
            if not name:
                continue
            v, s, chain = self._resolve(slot, name)
            p, is_user = self._find(slot, name)
            presets[slot] = {"name": name, "user": is_user, "found": p is not None,
                             "file": p.get("file") if p else None, "chain": chain}
            for k, val in v.items():
                if k in PER_EXTRUDER and "," in val:
                    val = [x.strip() for x in val.split(",")]
                cfg[k] = val
                src[k] = dict(s[k], type=slot)
        return {"config": cfg, "sources": src, "presets": presets, "defaults_projects": 0}

    # ---- writing
    def target_file(self, slot, sel, key=None):
        name = sel.get(slot)
        p = self.user.get((slot, name))
        if not p:
            raise NotWritable("system_preset", slot=slot, name=name)
        return p["file"]

    def read_values(self, path):
        return parse_flat_ini(path)

    def write_values(self, path, values):
        write_flat_ini(path, values)

    def to_native(self, canon, value, current):
        nkey, nval = super().to_native(canon, value, current if not isinstance(current, str) else None)
        if nkey in PER_EXTRUDER and isinstance(current, str) and "," in current:
            parts = [x.strip() for x in current.split(",")]
            parts[0] = nval
            return nkey, ",".join(parts)
        if isinstance(nval, list):
            nval = ",".join(nval)
        return nkey, nval


class SuperSlicerAdapter(PrusaAdapter):
    id = "superslicer"
    name = "SuperSlicer"
    exe_names = ("superslicer.exe", "SuperSlicer.exe", "superslicer")
    ini_name = "SuperSlicer.ini"

    def default_root(self):
        return first_dir(appdata("SuperSlicer"), os.path.expanduser("~/.SuperSlicer"))


# --------------------------------------------------------------------- ini helpers

_KV = re.compile(r"^\s*([^#;=\s][^=]*?)\s*=\s?(.*)$")


def parse_flat_ini(path):
    """'key = value' lines (PrusaSlicer preset files). Comments start with '#'."""
    vals = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if not line or line.lstrip().startswith("#"):
                continue
            m = _KV.match(line)
            if m:
                vals[m.group(1).strip()] = m.group(2)
    return vals


def parse_ini_sections(path):
    out, cur = {}, None
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\r\n")
            s = line.strip()
            if not s or s.startswith("#") or s.startswith(";"):
                continue
            if s.startswith("[") and s.endswith("]"):
                cur = out.setdefault(s[1:-1], {})
                continue
            m = _KV.match(line)
            if m and cur is not None:
                cur[m.group(1).strip()] = m.group(2)
    return out


def write_flat_ini(path, values):
    """Rewrite the file keeping its order and comment lines; new keys go at the end, sorted."""
    lines, seen = [], set()
    if os.path.exists(path):
        with open(path, encoding="utf-8", errors="replace") as f:
            for line in f:
                raw = line.rstrip("\r\n")
                m = _KV.match(raw) if raw and not raw.lstrip().startswith("#") else None
                if m:
                    k = m.group(1).strip()
                    if k not in values:
                        continue  # removed by a revert
                    seen.add(k)
                    lines.append("%s = %s" % (k, values[k]))
                else:
                    lines.append(raw)
    for k in sorted(values):
        if k not in seen:
            lines.append("%s = %s" % (k, values[k]))
    tmp = path + ".dialin.tmp"
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines).rstrip("\n") + "\n")
    os.replace(tmp, path)
