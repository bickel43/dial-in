"""OctoPrint client. Read-only: status, job, printer profile, version, print history.

OctoPrint needs an API key (OctoPrint > Settings > Application Keys).
Dial-in never sends G-code or controls the printer through OctoPrint.
"""
import json
import ssl
import time
import urllib.error
import urllib.parse
import urllib.request

from .moonraker import normalize


class OctoPrintError(Exception):
    pass


class OctoPrint:
    kind = "octoprint"

    def __init__(self, url, api_key=None, timeout=6):
        self.base = normalize(url)
        self.api_key = api_key or None
        self.timeout = timeout
        self._ctx = ssl.create_default_context()

    def get(self, path, allow=()):
        req = urllib.request.Request(self.base + path, headers={"X-Api-Key": self.api_key} if self.api_key else {})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout,
                                        context=self._ctx if self.base.startswith("https") else None) as r:
                return json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            if e.code in allow:
                return None
            if e.code in (401, 403):
                raise OctoPrintError("OctoPrint refused the request (%d). Check the API key." % e.code)
            raise OctoPrintError("%s %s" % (e.code, e.reason))
        except (urllib.error.URLError, OSError) as e:
            raise OctoPrintError("Couldn't reach %s (%s)" % (self.base, getattr(e, "reason", e)))

    def probe(self):
        v = self.get("/api/version")
        conn = self.get("/api/connection") or {}
        return {"kind": self.kind, "url": self.base, "octoprint": v.get("server"), "api": v.get("api"),
                "connection": (conn.get("current") or {}).get("state")}

    def status(self):
        job = self.get("/api/job") or {}
        printer = self.get("/api/printer", allow=(409,))  # 409 = printer not connected
        temps = (printer or {}).get("temperature", {})
        heaters = {}
        if "tool0" in temps:
            heaters["extruder"] = {"temp": temps["tool0"].get("actual"), "target": temps["tool0"].get("target")}
        if "bed" in temps:
            heaters["heater_bed"] = {"temp": temps["bed"].get("actual"), "target": temps["bed"].get("target")}
        state_text = (job.get("state") or "").lower()
        state = ("printing" if "printing" in state_text else "paused" if "paus" in state_text
                 else "error" if "error" in state_text else "offline" if printer is None
                 else "standby")
        prog = (job.get("progress") or {})
        return {"state": state, "klippy": None, "message": job.get("state"),
                "file": ((job.get("job") or {}).get("file") or {}).get("name"),
                "progress": (prog.get("completion") or 0) / 100.0, "print_duration": prog.get("printTime"),
                "time_left": prog.get("printTimeLeft"), "heaters": heaters, "time": time.time()}

    def describe(self):
        prof = self.get("/api/printerprofiles/_default", allow=(404,)) or {}
        vol = prof.get("volume") or {}
        return {"display": None, "kinematics": "cartesian", "model": prof.get("model"),
                "bed": [vol.get("width"), vol.get("depth"), vol.get("height")],
                "heated_bed": prof.get("heatedBed")}

    def history(self, limit=20):
        files = self.get("/api/files?recursive=true", allow=(404,)) or {}
        out = []
        for f in files.get("files", []):
            st = (f.get("prints") or {})
            if st.get("last"):
                out.append({"file": f.get("display") or f.get("name"),
                            "status": "completed" if st["last"].get("success") else "error",
                            "start": st["last"].get("date"), "duration": st["last"].get("printTime")})
        return sorted(out, key=lambda x: -(x["start"] or 0))[:limit]
