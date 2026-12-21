"""Moonraker client (the API behind Mainsail, Fluidd and KlipperScreen).

Works with a local printer ("192.168.1.50", "mainsailos.local") or a hosted address
("https://...") with an optional API key. Every request has a short timeout.

Safety: the only things that change the printer are config writes, restarts and
software updates, and all of them refuse while a print is running or paused.
Config writes always back up the old file first and put it back if Klipper doesn't
come back ready.
"""
import json
import re
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

BUSY = ("printing", "paused")
STATUS_OBJECTS = ("webhooks", "print_stats", "virtual_sdcard", "display_status", "extruder", "heater_bed",
                  "toolhead", "fan", "gcode_move", "idle_timeout", "system_stats", "bed_mesh", "mcu")
LOG_PATTERNS = [
    (r"Timer too close", "MCU timing error (Timer too close). Usually USB/serial noise or an overloaded host."),
    (r"Lost communication with MCU", "Lost communication with the printer board. Check the USB cable and power."),
    (r"Heater (\w+) not heating at expected rate", "Heater {0} not heating at the expected rate (thermal protection tripped)."),
    (r"ADC out of range", "Temperature reading out of range. Check the thermistor and its wiring."),
    (r"Move out of range", "A move went outside the printer's limits. Check the slicer's bed size and start G-code."),
    (r"MCU '(\w+)' shutdown: (.+)", "Board '{0}' shut down: {1}"),
    (r"Rescheduled timer in the past", "Host couldn't keep up (Rescheduled timer in the past)."),
    (r"Stepper too far in past", "Step timing error (Stepper too far in past)."),
    (r"Probe triggered prior to movement", "Probe already triggered before moving. Check the CR Touch/BLTouch."),
    (r"BLTouch failed to verify sensor state", "BLTouch/CR Touch failed its self-check. Check wiring and pin settings."),
    (r"No trigger on probe after full movement", "Probe never triggered. Nozzle may be too high or the probe failed."),
    (r"Must home axis first", "A move was sent before homing."),
]


class MoonrakerError(Exception):
    pass


class Moonraker:
    kind = "moonraker"

    def __init__(self, url, api_key=None, timeout=6):
        self.base = normalize(url)
        self.api_key = api_key or None
        self.timeout = timeout
        self._ctx = ssl.create_default_context()

    # ------------------------------------------------------------------ transport
    def _req(self, path, data=None, method=None, raw=False, headers=None, timeout=None):
        url = self.base + path
        body = None
        hdrs = dict(headers or {})
        if data is not None and not isinstance(data, bytes):
            body = json.dumps(data).encode()
            hdrs["Content-Type"] = "application/json"
        elif isinstance(data, bytes):
            body = data
        if self.api_key:
            hdrs["X-Api-Key"] = self.api_key
        req = urllib.request.Request(url, data=body, method=method or ("POST" if body is not None else "GET"), headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=timeout or self.timeout,
                                        context=self._ctx if url.startswith("https") else None) as r:
                out = r.read()
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = json.loads(e.read()).get("error", {}).get("message", "")
            except Exception:
                pass
            if e.code in (401, 403):
                raise MoonrakerError("The printer refused the request (%d). Check the API key." % e.code)
            raise MoonrakerError("%s %s" % (e.code, detail or e.reason))
        except (urllib.error.URLError, OSError) as e:
            raise MoonrakerError("Couldn't reach %s (%s)" % (self.base, getattr(e, "reason", e)))
        if raw:
            return out
        return json.loads(out or b"{}").get("result")

    def get(self, path, **kw):
        return self._req(path, **kw)

    def post(self, path, data=None, **kw):
        return self._req(path, data=data if data is not None else {}, method="POST", **kw)

    # ------------------------------------------------------------------ reading
    def probe(self):
        """Who is this? Used by 'Test connection'."""
        server = self.get("/server/info")
        try:
            pinfo = self.get("/printer/info")
        except MoonrakerError:
            pinfo = {}
        return {"kind": self.kind, "url": self.base, "moonraker": server.get("moonraker_version"),
                "klippy_state": server.get("klippy_state"), "hostname": pinfo.get("hostname"),
                "klipper": pinfo.get("software_version"), "components": server.get("components", [])}

    def status(self):
        q = "&".join(STATUS_OBJECTS)
        st = self.get("/printer/objects/query?" + q)["status"]
        ps = st.get("print_stats", {})
        vs = st.get("virtual_sdcard", {})
        progress = st.get("display_status", {}).get("progress") or vs.get("progress") or 0
        dur = ps.get("print_duration") or 0
        left = (dur / progress - dur) if progress and progress > 0.01 and ps.get("state") == "printing" else None
        heaters = {}
        for name in ("extruder", "heater_bed"):
            if name in st:
                heaters[name] = {"temp": st[name].get("temperature"), "target": st[name].get("target"),
                                 "power": st[name].get("power")}
        return {
            "state": ps.get("state") or "unknown",
            "klippy": st.get("webhooks", {}).get("state"),
            "message": st.get("webhooks", {}).get("state_message") or st.get("display_status", {}).get("message"),
            "file": ps.get("filename"), "progress": progress, "print_duration": dur, "time_left": left,
            "layer": (ps.get("info") or {}).get("current_layer"), "layers": (ps.get("info") or {}).get("total_layer"),
            "heaters": heaters, "fan": st.get("fan", {}).get("speed"),
            "position": st.get("toolhead", {}).get("position"), "homed": st.get("toolhead", {}).get("homed_axes"),
            "speed_factor": st.get("gcode_move", {}).get("speed_factor"),
            "z_offset": _z(st.get("gcode_move", {}).get("homing_origin")),
            "mesh": {"profile": st.get("bed_mesh", {}).get("profile_name"),
                     "range": _mesh_range(st.get("bed_mesh", {}).get("probed_matrix"))},
            "mcu": {"version": st.get("mcu", {}).get("mcu_version"),
                    "chip": (st.get("mcu", {}).get("mcu_constants") or {}).get("MCU"),
                    "load": (st.get("mcu", {}).get("last_stats") or {}).get("mcu_task_avg")},
            "host": {"load": (st.get("system_stats") or {}).get("sysload"),
                     "cpu_temp": None},
            "time": time.time(),
        }

    def objects(self, names):
        """Raw Klipper objects (read-only), for the LCD preview."""
        q = "&".join(urllib.parse.quote(n) for n in names)
        return self.get("/printer/objects/query?" + q)["status"]

    def busy(self):
        try:
            return self.status()["state"] in BUSY
        except MoonrakerError:
            return True  # can't tell: treat as busy

    def config_settings(self):
        """Parsed printer.cfg (with includes) as Klipper sees it."""
        return self.get("/printer/objects/query?configfile=settings,warnings")["status"]["configfile"]

    def describe(self):
        """Hardware facts for the printer card: board, display, kinematics, probe, firmware."""
        s = self.config_settings()
        settings = s.get("settings", {})
        disp = settings.get("display", {})
        printer = settings.get("printer", {})
        probe = next((k for k in settings if k in ("bltouch", "probe", "beacon", "cartographer", "probe_eddy_current")), None)
        mcu = settings.get("mcu", {})
        return {"display": disp.get("lcd_type"), "kinematics": printer.get("kinematics"),
                "max_accel": printer.get("max_accel"), "max_velocity": printer.get("max_velocity"),
                "probe": probe, "serial": mcu.get("serial"),
                "pressure_advance": settings.get("extruder", {}).get("pressure_advance"),
                "input_shaper": settings.get("input_shaper"), "bed_mesh": "bed_mesh" in settings,
                "warnings": s.get("warnings", [])}

    def first_layer(self):
        """What decides the nozzle's height on the first layer. Read-only.

        saved: the Z offset in printer.cfg, from the probe or the Z endstop. A bigger number puts
               the nozzle closer to the bed.
        live:  the offset set since Klipper started (Mainsail's Z-offset buttons, SET_GCODE_OFFSET).
               A bigger number puts the nozzle farther from the bed.
        """
        st = self.get("/printer/objects/query?gcode_move&bed_mesh&toolhead&print_stats"
                      "&configfile=settings,save_config_pending,save_config_pending_items")["status"]
        cf = st.get("configfile") or {}
        settings = cf.get("settings") or {}
        section = next((k for k in ("bltouch", "smart_effector", "probe") if k in settings), None)
        probe = settings.get(section) or {}
        stepper = settings.get("stepper_z") or {}
        virtual = "virtual_endstop" in str(stepper.get("endstop_pin") or "")
        source, saved = None, None
        if virtual and section:
            source, saved = "probe", _num(probe.get("z_offset"))
        elif stepper and not virtual:
            source, section, saved = "endstop", "stepper_z", _num(stepper.get("position_endstop"))
        mesh = st.get("bed_mesh") or {}
        matrix = mesh.get("probed_matrix")
        at_home = None
        home = (settings.get("safe_z_home") or {}).get("home_xy_position")
        if source == "probe" and isinstance(home, (list, tuple)) and len(home) == 2:
            at_home = _mesh_at(mesh, _num(home[0], 0) + _num(probe.get("x_offset"), 0),
                               _num(home[1], 0) + _num(probe.get("y_offset"), 0))
        return {"supported": True, "source": source, "section": section, "saved": saved,
                "live": _z((st.get("gcode_move") or {}).get("homing_origin")),
                "pending": bool(cf.get("save_config_pending")),
                "pending_items": sorted(cf.get("save_config_pending_items") or {}),
                "homed": "z" in str((st.get("toolhead") or {}).get("homed_axes") or ""),
                "state": (st.get("print_stats") or {}).get("state"),
                "mesh": {"configured": "bed_mesh" in settings, "loaded": _mesh_range(matrix) is not None,
                         "profile": mesh.get("profile_name") or None, "range": _mesh_range(matrix),
                         "at_home": at_home}}

    def updates(self):
        r = self.get("/machine/update/status?refresh=false")
        out = []
        for name, v in (r.get("version_info") or {}).items():
            if name == "system":
                out.append({"name": "system", "label": "System packages", "updates": v.get("package_count", 0),
                            "packages": v.get("package_list", [])[:30]})
                continue
            cur, rem = v.get("version") or v.get("full_version_string"), v.get("remote_version")
            out.append({"name": name, "label": name.capitalize(), "version": cur, "remote": rem,
                        "updates": bool(rem and cur and rem != cur and rem != "?"),
                        "commits_behind": len(v.get("commits_behind") or []),
                        "dirty": v.get("is_dirty"), "valid": v.get("is_valid", True),
                        "channel": v.get("channel"), "type": v.get("configured_type")})
        return {"busy": r.get("busy"), "components": out}

    def config_files(self):
        files = self.get("/server/files/list?root=config") or []
        return sorted(({"path": f["path"], "size": f.get("size"), "modified": f.get("modified")} for f in files),
                      key=lambda f: f["path"])

    def read_config(self, path):
        return self._req("/server/files/config/" + urllib.parse.quote(path), raw=True).decode("utf-8", "replace")

    def history(self, limit=20):
        r = self.get("/server/history/list?limit=%d&order=desc" % limit) or {}
        return [{"file": j.get("filename"), "status": j.get("status"), "start": j.get("start_time"),
                 "duration": j.get("print_duration"), "filament": j.get("filament_used")} for j in r.get("jobs", [])]

    def log_issues(self, max_bytes=400000):
        """Scan the end of klippy.log for known problems."""
        try:
            raw = self._req("/server/files/klippy.log", raw=True, headers={"Range": "bytes=-%d" % max_bytes},
                            timeout=15)
        except MoonrakerError:
            raw = self._req("/server/files/logs/klippy.log", raw=True, headers={"Range": "bytes=-%d" % max_bytes},
                            timeout=15)
        text = raw[-max_bytes:].decode("utf-8", "replace")
        found = {}
        for line in text.splitlines():
            for pat, msg in LOG_PATTERNS:
                m = re.search(pat, line)
                if m:
                    key = msg.format(*m.groups())
                    f = found.setdefault(key, {"message": key, "count": 0, "example": line.strip()[:300]})
                    f["count"] += 1
                    f["example"] = line.strip()[:300]
        restarts = len(re.findall(r"Start printer at", text))
        return {"issues": sorted(found.values(), key=lambda x: -x["count"]), "restarts": restarts,
                "bytes": len(text)}

    # ------------------------------------------------------------------ safe actions
    def _require_idle(self):
        st = self.status()["state"]
        if st in BUSY:
            raise MoonrakerError("The printer is %s. This waits until the print is finished." % st)
        return st

    def upload_config(self, name, data):
        b = uuid.uuid4().hex
        head = ('--%s\r\nContent-Disposition: form-data; name="root"\r\n\r\nconfig\r\n'
                '--%s\r\nContent-Disposition: form-data; name="file"; filename="%s"\r\n'
                'Content-Type: application/octet-stream\r\n\r\n' % (b, b, name)).encode()
        body = head + data + ("\r\n--%s--\r\n" % b).encode()
        return self._req("/server/files/upload", data=body, method="POST",
                         headers={"Content-Type": "multipart/form-data; boundary=" + b}, timeout=20)

    def klippy_state(self):
        r = self.get("/printer/info")
        return r.get("state"), r.get("state_message", "")

    def wait_ready(self, timeout=45):
        end, last = time.time() + timeout, ("unknown", "")
        time.sleep(3)
        while time.time() < end:
            try:
                last = self.klippy_state()
                if last[0] in ("ready", "error", "shutdown"):
                    return last
            except MoonrakerError:
                pass
            time.sleep(1.5)
        return last

    def write_config(self, path, text, restart=True, expect_old=None):
        """Back up, upload, restart, and restore the backup if Klipper doesn't come back ready."""
        log = []
        st = self._require_idle()
        log.append("Printer is idle (%s)." % st)
        try:
            old = self._req("/server/files/config/" + urllib.parse.quote(path), raw=True)
        except MoonrakerError:
            old = None
        if expect_old is not None and old is not None and old.decode("utf-8", "replace") != expect_old:
            raise MoonrakerError("%s changed on the printer since you opened it. Reload it first." % path)
        backup = None
        if old is not None:
            stem, dot, ext = path.rpartition(".")
            backup = "%s_bak_%s.%s" % (stem or path, time.strftime("%Y%m%d_%H%M%S"), ext if dot else "cfg")
            self.upload_config(backup, old)
            log.append("Backed up the current file as %s." % backup)
        self.upload_config(path, text.encode("utf-8"))
        log.append("Uploaded %s." % path)
        if not restart:
            return {"ok": True, "log": log, "backup": backup}
        self.post("/printer/restart")
        log.append("Restarting Klipper to load it...")
        state, msg = self.wait_ready()
        if state == "ready":
            log.append("Klipper is ready.")
            return {"ok": True, "log": log, "backup": backup}
        log.append("Klipper reported '%s': %s" % (state, msg))
        if old is not None:
            log.append("Putting the backup back...")
            self.upload_config(path, old)
            self.post("/printer/restart")
            state2, _ = self.wait_ready()
            log.append("After restoring, Klipper is '%s'." % state2)
        return {"ok": False, "log": log, "backup": backup}

    def update(self, name):
        self._require_idle()
        # Moonraker 0.9+ has one endpoint for everything; older versions have one per kind
        try:
            self.post("/machine/update/upgrade?name=" + urllib.parse.quote(name), timeout=30)
            return {"ok": True, "started": name}
        except MoonrakerError as e:
            if not str(e).startswith("404"):
                raise
        if name == "system":
            self.post("/machine/update/system", timeout=30)
        elif name in ("klipper", "moonraker"):
            self.post("/machine/update/" + name, timeout=30)
        else:
            self.post("/machine/update/client?name=" + urllib.parse.quote(name), timeout=30)
        return {"ok": True, "started": name}

    def restart(self, firmware=False):
        self._require_idle()
        self.post("/printer/firmware_restart" if firmware else "/printer/restart")
        state, msg = self.wait_ready()
        return {"ok": state == "ready", "state": state, "message": msg}


def normalize(url):
    url = (url or "").strip().rstrip("/")
    if not url:
        raise MoonrakerError("No printer address set.")
    if not re.match(r"^https?://", url):
        url = "http://" + url
    return url


def connect(url, api_key=None):
    """Try the address as given (Mainsail/Fluidd proxy Moonraker on port 80), then port 7125."""
    first = Moonraker(url, api_key)
    try:
        return first, first.probe()
    except MoonrakerError as e:
        parsed = urllib.parse.urlparse(first.base)
        if parsed.port is None and parsed.scheme == "http":
            alt = Moonraker("%s://%s:7125%s" % (parsed.scheme, parsed.hostname, parsed.path), api_key)
            try:
                return alt, alt.probe()
            except MoonrakerError:
                pass
        raise e


def _num(v, default=None):
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def _z(origin):
    try:
        return round(float(origin[2]), 4)
    except (TypeError, ValueError, IndexError):
        return None


def _mesh_at(mesh, x, y):
    """The mesh's height at a point (straight-line interpolation), or None outside the mesh."""
    try:
        m = mesh["probed_matrix"]
        (x0, y0), (x1, y1) = mesh["mesh_min"], mesh["mesh_max"]
        rows, cols = len(m), len(m[0])
        if rows < 2 or cols < 2 or not (x0 <= x <= x1 and y0 <= y <= y1):
            return None
        fx, fy = (x - x0) / (x1 - x0) * (cols - 1), (y - y0) / (y1 - y0) * (rows - 1)
        c, r = min(int(fx), cols - 2), min(int(fy), rows - 2)
        fx, fy = fx - c, fy - r
        low = m[r][c] * (1 - fx) + m[r][c + 1] * fx
        high = m[r + 1][c] * (1 - fx) + m[r + 1][c + 1] * fx
        return round(low * (1 - fy) + high * fy, 4)
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        return None


def _mesh_range(matrix):
    try:
        flat = [v for row in matrix for v in row]
        return round(max(flat) - min(flat), 3) if flat else None
    except (TypeError, ValueError):
        return None
