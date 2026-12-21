"""Dial-in: local server + app window. Printer management, diagnosis and slicer tuning.

Run with pythonw (no console):  pythonw server.py
Options:  --no-window          start the server only and print the URL
          --data-dir P         where printers, checkpoints and backups are kept
                               (default: DIALIN_DATA_DIR, else a "data" folder next to app/ if
                               there is one, else %LOCALAPPDATA%/Dial-in or the platform equivalent)
          --slicer-root ID=P   use a different folder for a slicer (tests), e.g. orca=C:/copy
          --test               needs --slicer-root; ignores whether the slicer is open
"""
import argparse
import io
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# In the installed build (PyInstaller) the bundled files live under sys._MEIPASS.
FROZEN = bool(getattr(sys, "frozen", False))
HERE = getattr(sys, "_MEIPASS", None) or os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from version import __version__  # noqa: E402
import slicers  # noqa: E402
import servers  # noqa: E402
import display  # noqa: E402
import updater  # noqa: E402

WEB = os.path.join(HERE, "web")
TYPES = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon",
         ".woff2": "font/woff2", ".woff": "font/woff", ".json": "application/json"}
LIVE_TTL = 2.0


class ApiError(Exception):
    def __init__(self, code, error, **extra):
        super().__init__(error)
        self.code, self.body = code, dict(error=error, **extra)


def safe_name(s):
    return "".join(ch if ch.isalnum() or ch in " -_.@()" else "_" for ch in (s or ""))


class App:
    def __init__(self, data_dir, roots=None, test=False):
        self.data_dir = data_dir
        self.cli_roots = dict(roots or {})  # --slicer-root wins over the folder picked in Settings
        self.test = test
        os.makedirs(os.path.join(data_dir, "backups"), exist_ok=True)
        self.lock = threading.RLock()
        self.adapters = {}
        self.live_cache = {}
        self.last_ping = time.time()
        self.closing = None        # when the window last said it was closing
        self.window = None         # the browser process showing the window, if Dial-in started one
        self.window_started = 0
        self.httpd = None
        self.relaunch_args = []
        self.updater = updater.Updater(self)
        self._migrate()

    # ------------------------------------------------------------------ storage
    def _path(self, *parts):
        return os.path.join(self.data_dir, *parts)

    def load_json(self, name, default):
        try:
            return json.load(open(self._path(name), encoding="utf-8"))
        except Exception:
            return default

    def save_json(self, name, data):
        path = self._path(name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
        os.replace(tmp, path)

    def _migrate(self):
        """Data from the Orca-only version: checkpoints and backups keep working."""
        cps = self.load_json("checkpoints.json", [])
        changed = False
        for c in cps:
            if "slicer" not in c:
                c["slicer"] = "orca"
                changed = True
        if changed:
            self.save_json("checkpoints.json", cps)
        old = self._path("backups", "original")
        if os.path.isdir(old) and any(n in os.listdir(old) for n in ("process", "filament", "machine")):
            dest = self._path("backups", "original", "orca")
            os.makedirs(dest, exist_ok=True)
            for n in ("process", "filament", "machine"):
                if os.path.isdir(os.path.join(old, n)):
                    shutil.move(os.path.join(old, n), os.path.join(dest, n))

    # ------------------------------------------------------------------ prefs
    def prefs(self):
        p = self.load_json("prefs.json", {})
        p.setdefault("theme", "swiss")
        p.setdefault("density", "comfortable")
        p.setdefault("motion", "system")
        return p

    def set_prefs(self, body):
        p = self.prefs()
        for k in ("theme", "density", "motion", "onboarded", "units", "lcd"):
            if k in body:
                p[k] = body[k]
        self.save_json("prefs.json", p)
        return p

    # ------------------------------------------------------------------ printers
    def registry(self):
        reg = self.load_json("printers.json", None)
        if reg is None:
            reg = {"active": None, "printers": []}
            first = self._first_printer()
            if first:
                reg["printers"].append(first)
                reg["active"] = first["id"]
            self.save_json("printers.json", reg)
        return reg

    def _first_printer(self):
        """On first run, make a printer from whatever slicer is installed."""
        old = self.load_json("prefs.json", {})
        for sid in ("orca", "bambu", "prusa", "superslicer", "cura"):
            a = self.adapter(sid)
            if a.found():
                act = a.active()
                name = (act.get("machine") or "My printer").split(" - ")[0].split("@")[0].strip()
                sel = old.get("selection") or {"follow": True}
                return {"id": uuid.uuid4().hex[:8], "name": name or "My printer", "model": "",
                        "firmware": "unknown", "board": "", "extruder": old.get("extruder") or "",
                        "display": "auto", "server": {"type": "none", "url": "", "api_key": ""},
                        "slicer": {"id": sid, "selection": sel}, "notes": "", "created": time.time()}
        return None

    def printer(self, pid=None):
        reg = self.registry()
        pid = pid or reg.get("active")
        p = next((x for x in reg["printers"] if x["id"] == pid), None)
        if not p and reg["printers"]:
            p = reg["printers"][0]
        if not p:
            raise ApiError(404, "no_printer")
        return p

    def public_printer(self, p):
        q = json.loads(json.dumps(p))
        if q.get("server", {}).get("api_key"):
            q["server"]["api_key"] = "********"
            q["server"]["has_key"] = True
        facts = q.get("facts") or {}
        lcd = facts.get("display") if q.get("display") in (None, "", "auto") else q.get("display")
        q["display_resolved"] = lcd
        q["display_supported"] = display.compatible(lcd) and q.get("firmware") in ("klipper", "unknown", None, "")
        q["display_label"] = display.LABELS.get((lcd or "").lower(), lcd)
        return q

    def save_printer(self, body):
        reg = self.registry()
        pid = body.get("id")
        existing = next((x for x in reg["printers"] if x["id"] == pid), None) if pid else None
        p = existing or {"id": uuid.uuid4().hex[:8], "created": time.time(), "slicer": {"id": "orca", "selection": {"follow": True}}}
        for k in ("name", "model", "firmware", "board", "extruder", "display", "notes", "mcu"):
            if k in body:
                p[k] = body[k]
        if "server" in body:
            s = dict(p.get("server") or {})
            for k in ("type", "url", "web_url"):
                if k in body["server"]:
                    s[k] = (body["server"][k] or "").strip()
            key = body["server"].get("api_key")
            if key is not None and key != "********":
                s["api_key"] = key.strip()
            if s.get("url") != (p.get("server") or {}).get("url"):
                p.pop("first_layer_good", None)  # may be a different printer now
            p["server"] = s
        if "slicer" in body and body["slicer"].get("id") in slicers.ADAPTERS:
            if p.get("slicer", {}).get("id") != body["slicer"]["id"]:
                p["slicer"] = {"id": body["slicer"]["id"], "selection": {"follow": True}}
        if not p.get("name"):
            raise ApiError(400, "name_required")
        if not existing:
            reg["printers"].append(p)
            if not reg.get("active"):
                reg["active"] = p["id"]
        self.save_json("printers.json", reg)
        self.live_cache.pop(p["id"], None)
        return self.public_printer(p)

    def delete_printer(self, pid):
        reg = self.registry()
        reg["printers"] = [x for x in reg["printers"] if x["id"] != pid]
        if reg.get("active") == pid:
            reg["active"] = reg["printers"][0]["id"] if reg["printers"] else None
        self.save_json("printers.json", reg)
        return {"ok": True}

    def activate(self, pid):
        reg = self.registry()
        if any(x["id"] == pid for x in reg["printers"]):
            reg["active"] = pid
            self.save_json("printers.json", reg)
        return {"active": reg["active"]}

    def _update_printer(self, pid, fn):
        with self.lock:
            reg = self.registry()
            for x in reg["printers"]:
                if x["id"] == pid:
                    fn(x)
            self.save_json("printers.json", reg)

    # ------------------------------------------------------------------ print server
    def client(self, p):
        s = p.get("server") or {}
        if s.get("type") in (None, "", "none") or not s.get("url"):
            return None
        return servers.client(s)

    def need_client(self, p, write=False):
        c = self.client(p)
        if not c:
            raise ApiError(400, "no_server")
        if write and not servers.KINDS.get(p["server"]["type"], {}).get("can_write"):
            raise ApiError(400, "read_only_server")
        return c

    def test_server(self, body):
        s = dict(body.get("server") or {})
        if s.get("api_key") == "********" and body.get("id"):
            s["api_key"] = self.printer(body["id"]).get("server", {}).get("api_key")
        try:
            c, info = servers.test(s)
        except servers.ERRORS as e:
            return {"ok": False, "error": str(e)}
        out = {"ok": True, "info": info, "url": c.base}
        try:
            out["facts"] = c.describe()
        except servers.ERRORS + (KeyError, TypeError) as e:
            out["facts_error"] = str(e)
        return out

    def live(self, pid=None):
        p = self.printer(pid)
        hit = self.live_cache.get(p["id"])
        if hit and time.time() - hit[0] < LIVE_TTL:
            return hit[1]
        c = self.client(p)
        if not c:
            out = {"connected": False, "configured": False}
        else:
            try:
                out = {"connected": True, "configured": True, "status": c.status(), "kind": c.kind}
            except servers.ERRORS as e:
                out = {"connected": False, "configured": True, "error": str(e)}
        self.live_cache[p["id"]] = (time.time(), out)
        return out

    def refresh_facts(self, pid=None):
        p = self.printer(pid)
        c = self.need_client(p)
        try:
            info = c.probe()
            facts = c.describe()
        except servers.ERRORS as e:
            raise ApiError(502, "server", detail=str(e))
        facts.update({"server": info, "updated": time.time()})

        def upd(x):
            x["facts"] = facts
            if x.get("firmware") in (None, "", "unknown") and info.get("klipper"):
                x["firmware"] = "klipper"
        self._update_printer(p["id"], upd)
        return self.public_printer(self.printer(p["id"]))

    def first_layer(self, pid=None):
        """Z offset, mesh and pending saves, read fresh from the printer. Never changes it."""
        p = self.printer(pid)
        c = self.need_client(p)
        if not hasattr(c, "first_layer"):  # OctoPrint has no way to read it without sending G-code
            return {"supported": False}
        try:
            return c.first_layer()
        except servers.ERRORS + (KeyError, TypeError) as e:
            raise ApiError(502, "server", detail=str(e))

    def first_layer_good(self, pid=None, clear=False):
        """Remember the current Z offset as one that printed a good first layer (kept by Dial-in)."""
        p = self.printer(pid)
        good = None
        if not clear:
            fl = self.first_layer(p["id"])
            if not fl.get("supported") or fl.get("live") is None:
                raise ApiError(400, "server", detail="The printer didn't report its Z offset.")
            good = {"source": fl["source"], "section": fl["section"], "saved": fl["saved"], "live": fl["live"],
                    "mesh": fl["mesh"]["profile"], "at": time.time()}
        self._update_printer(p["id"], lambda x: x.update({"first_layer_good": good}))
        return self.public_printer(self.printer(p["id"]))

    def server_call(self, pid, what, **kw):
        p = self.printer(pid)
        c = self.need_client(p, write=what in ("write_config", "update", "restart"))
        try:
            if what == "updates":
                return c.updates()
            if what == "files":
                return {"files": c.config_files()}
            if what == "file":
                return {"path": kw["path"], "text": c.read_config(kw["path"])}
            if what == "history":
                return {"jobs": c.history(kw.get("limit", 20))}
            if what == "logs":
                return c.log_issues()
            if what == "write_config":
                return c.write_config(kw["path"], kw["text"], restart=kw.get("restart", True),
                                      expect_old=kw.get("expect_old"))
            if what == "update":
                return c.update(kw["name"])
            if what == "restart":
                return c.restart(firmware=bool(kw.get("firmware")))
        except servers.ERRORS as e:
            raise ApiError(409 if "printer is" in str(e).lower() else 502, "server", detail=str(e))
        raise ApiError(404, "not_found")

    # ------------------------------------------------------------------ slicers
    def root_for(self, sid):
        return self.cli_roots.get(sid) or (self.prefs().get("slicer_roots") or {}).get(sid) or None

    def adapter(self, sid, reload=False):
        if reload or sid not in self.adapters:
            self.adapters[sid] = slicers.make(sid, root=self.root_for(sid), test=self.test)
        return self.adapters[sid]

    def slicer_list(self):
        out = []
        for sid, cls in slicers.ADAPTERS.items():
            a = self.adapters.get(sid) or cls(root=self.root_for(sid), test=self.test)
            info = a.info()
            info["custom"] = bool(self.root_for(sid))
            info["locked"] = sid in self.cli_roots
            out.append(info)
        return out

    def set_slicer_root(self, body):
        """Use a different settings folder for a slicer (portable installs, other drives). Empty path = default."""
        sid = body.get("id")
        if sid not in slicers.ADAPTERS:
            raise ApiError(400, "unknown_slicer")
        path = (body.get("path") or "").strip().strip('"')
        if path and not os.path.isdir(path):
            raise ApiError(400, "server", detail="That folder doesn't exist: %s" % path)
        with self.lock:
            p = self.prefs()
            roots = dict(p.get("slicer_roots") or {})
            if path:
                roots[sid] = os.path.abspath(path)
            else:
                roots.pop(sid, None)
            p["slicer_roots"] = roots
            self.save_json("prefs.json", p)
            self.adapters.pop(sid, None)
        return self.slicer_list()

    def _selection(self, p, a):
        sel = (p.get("slicer") or {}).get("selection") or {"follow": True}
        act = a.active()
        if sel.get("follow", True):
            chosen = dict(act)
        else:
            chosen = {k: sel.get(k) or act.get(k) for k in slicers.SLOTS}
        return chosen, act, sel.get("follow", True)

    def slicer_state(self, pid=None):
        p = self.printer(pid)
        sid = (p.get("slicer") or {}).get("id") or "orca"
        a = self.adapter(sid)
        if not a.found():
            return {"slicer": a.info(), "found": False, "errors": a.errors}
        chosen, act, follow = self._selection(p, a)
        built = a.build(chosen)
        cps = [c for c in self.load_json("checkpoints.json", []) if c.get("slicer", "orca") == sid]
        return {
            "slicer": a.info(), "found": True, "active": act, "selected": chosen, "follow": follow,
            "presets": built["presets"], "config": built["config"], "sources": built["sources"],
            "native": built.get("native", {}), "key_types": built.get("key_types", {}),
            "defaults_projects": built.get("defaults_projects", 0),
            "names": {t: a.names(t) for t in slicers.SLOTS},
            "errors": a.errors, "running": a.running(), "checkpoints": cps,
        }

    def select(self, pid, body):
        p = self.printer(pid)

        def upd(x):
            x.setdefault("slicer", {"id": "orca"})["selection"] = body
        self._update_printer(p["id"], upd)
        return self.slicer_state(p["id"])

    # ---- apply / revert (any slicer)
    @staticmethod
    def _stem(path, ext):
        base = os.path.basename(path)
        return safe_name(base[:-len(ext)] if base.endswith(ext) else os.path.splitext(base)[0])

    def _baseline(self, sid, slot, path, ext):
        """First-ever copy of a preset file, kept for 'Restore original'. Named after the file,
        because Cura keeps one profile in two files with the same name."""
        d = self._path("backups", "original", sid, slot)
        os.makedirs(d, exist_ok=True)
        dest = os.path.join(d, self._stem(path, ext) + ext)
        if not os.path.exists(dest):
            shutil.copy2(path, dest)

    def apply(self, pid, body):
        p = self.printer(pid)
        sid = p["slicer"]["id"]
        a = self.adapter(sid)
        if a.running():
            raise ApiError(409, "slicer_running", slicer=a.name)
        chosen, _act, _f = self._selection(p, a)
        built = a.build(chosen)
        changes = body.get("changes") or []
        # Plan every write before touching any file
        plan = {}
        for ch in changes:
            ch = dict(ch, ptype=a.write_slot(ch.get("ptype") or "process"))
            try:
                path = a.target_file(ch["ptype"], chosen, ch["key"])
            except slicers.NotWritable as e:
                raise ApiError(400, e.code, slicer=a.name, **e.info)
            plan.setdefault(path, {"slot": ch["ptype"], "changes": []})["changes"].append(ch)
        cp_id = time.strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:4]
        cp_dir = self._path("backups", cp_id)
        os.makedirs(cp_dir, exist_ok=True)
        records = []
        for path, item in plan.items():
            name = a.preset_name_from_file(path)
            self._baseline(sid, item["slot"], path, a.file_ext)
            shutil.copy2(path, os.path.join(cp_dir, item["slot"] + "-" + safe_name(name) + a.file_ext))
            data = a.read_values(path)
            for ch in item["changes"]:
                nkey = a.native_key(ch["key"]) or ch["key"]
                current = data.get(nkey)
                if current is None:
                    resolved = built["config"].get(ch["key"])
                    current = resolved if isinstance(resolved, list) else None
                nkey, after = a.to_native(ch["key"], ch["value"], current)
                if not nkey:
                    raise ApiError(400, "unsupported_setting", key=ch["key"], slicer=a.name)
                before = data.get(nkey)
                data[nkey] = after
                records.append({"key": ch["key"], "native": nkey, "ptype": item["slot"], "preset": name, "file": path,
                                "before": before, "after": after, "label": ch.get("label", ch["key"]),
                                "shown_before": ch.get("shown_before"), "shown_after": ch.get("shown_after")})
            a.write_values(path, data)
        cps = self.load_json("checkpoints.json", [])
        cp = {"id": cp_id, "time": time.time(), "title": body.get("title") or "Changes", "slicer": sid,
              "printer": p["id"], "topic": body.get("topic"), "answers": body.get("answers"), "changes": records,
              "status": "applied", "outcome": None, "note": ""}
        cps.insert(0, cp)
        self.save_json("checkpoints.json", cps)
        self.adapter(sid, reload=True)
        return {"checkpoint": cp}

    def revert(self, body):
        cps = self.load_json("checkpoints.json", [])
        cp = next((c for c in cps if c["id"] == body.get("id")), None)
        if not cp:
            raise ApiError(404, "not_found")
        if cp["status"] == "reverted":
            raise ApiError(400, "already_reverted")
        a = self.adapter(cp.get("slicer", "orca"))
        if a.running():
            raise ApiError(409, "slicer_running", slicer=a.name)
        files, conflicts = {}, []
        for ch in cp["changes"]:
            if ch["file"] not in files:
                if not os.path.exists(ch["file"]):
                    raise ApiError(400, "missing_file", file=ch["file"])
                files[ch["file"]] = a.read_values(ch["file"])
            nkey = ch.get("native", ch["key"])
            now = files[ch["file"]].get(nkey)
            if now != ch["after"]:
                conflicts.append({"key": ch["key"], "label": ch.get("label"), "expected": ch["after"], "now": now})
        if conflicts and not body.get("force"):
            raise ApiError(409, "conflict", conflicts=conflicts)
        for path in files:
            shutil.copy2(path, self._path("backups", cp["id"], "before-revert-" + os.path.basename(path)))
        for ch in cp["changes"]:
            data, nkey = files[ch["file"]], ch.get("native", ch["key"])
            if ch["before"] is None:
                data.pop(nkey, None)
            else:
                data[nkey] = ch["before"]
        for path, data in files.items():
            a.write_values(path, data)
        cp["status"], cp["reverted_time"] = "reverted", time.time()
        self.save_json("checkpoints.json", cps)
        self.adapter(cp.get("slicer", "orca"), reload=True)
        return {"checkpoint": cp}

    def outcome(self, body):
        cps = self.load_json("checkpoints.json", [])
        for c in cps:
            if c["id"] == body.get("id"):
                if "outcome" in body:
                    c["outcome"] = body["outcome"]
                if "note" in body:
                    c["note"] = body["note"]
                self.save_json("checkpoints.json", cps)
                return {"checkpoint": c}
        raise ApiError(404, "not_found")

    def drift(self, pid=None):
        p = self.printer(pid)
        sid = p["slicer"]["id"]
        a = self.adapter(sid)
        root = self._path("backups", "original", sid)
        out = []
        if not os.path.isdir(root):
            return {"presets": out}
        cps = self.load_json("checkpoints.json", [])
        files = {}
        for c in cps:
            for ch in c.get("changes", []):
                if c.get("slicer", "orca") == sid:
                    files[(ch["ptype"], self._stem(ch["file"], a.file_ext))] = ch["file"]
        for slot in sorted(os.listdir(root)):
            for fn in sorted(os.listdir(os.path.join(root, slot))):
                orig_path = os.path.join(root, slot, fn)
                stem = fn[:-len(a.file_ext)] if fn.endswith(a.file_ext) else os.path.splitext(fn)[0]
                cur_path = files.get((slot, stem))
                orig = a.read_values(orig_path)
                cur = a.read_values(cur_path) if cur_path and os.path.exists(cur_path) else None
                diffs = []
                if cur is not None:
                    for k in sorted(set(orig) | set(cur)):
                        if k in ("version", "updated_time") or orig.get(k) == cur.get(k):
                            continue
                        diffs.append({"key": k, "original": orig.get(k), "now": cur.get(k)})
                out.append({"ptype": slot, "name": a.preset_name_from_file(orig_path), "file": cur_path,
                            "stem": stem, "exists": cur is not None, "diffs": diffs})
        return {"presets": out}

    def restore_original(self, pid, body):
        p = self.printer(pid)
        sid = p["slicer"]["id"]
        a = self.adapter(sid)
        if a.running():
            raise ApiError(409, "slicer_running", slicer=a.name)
        entry = next((d for d in self.drift(pid)["presets"] if d["ptype"] == body.get("ptype")
                      and (d["stem"] == body.get("stem") if body.get("stem") else d["name"] == body.get("name"))), None)
        if not entry or not entry["file"]:
            raise ApiError(404, "not_found")
        src = self._path("backups", "original", sid, entry["ptype"], entry["stem"] + a.file_ext)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        shutil.copy2(entry["file"], self._path("backups", "before-restore-%s-%s%s" % (stamp, entry["stem"], a.file_ext)))
        shutil.copy2(src, entry["file"])
        cps = self.load_json("checkpoints.json", [])
        for c in cps:
            if c.get("slicer", "orca") == sid and c["status"] == "applied" and any(
                    ch["file"] == entry["file"] for ch in c["changes"]):
                c["status"], c["reverted_time"] = "reverted", time.time()
                c["note"] = (c.get("note") or "") + " (restored to original)"
        self.save_json("checkpoints.json", cps)
        self.adapter(sid, reload=True)
        return {"ok": True}

    def load_project(self, raw, name):
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                cfg = json.loads(z.read("Metadata/project_settings.config"))
        except Exception as e:  # noqa
            raise ApiError(400, "bad_3mf", detail=str(e))
        fil = cfg.get("filament_settings_id")
        return {"name": name, "config": cfg,
                "selected": {"machine": cfg.get("printer_settings_id"), "process": cfg.get("print_settings_id"),
                             "filament": fil[0] if isinstance(fil, list) and fil else fil}}

    # ------------------------------------------------------------------ display designer
    def display_layout(self, pid):
        p = self.printer(pid)
        path = self._path("display", p["id"], "layout.json")
        if os.path.exists(path):
            return json.load(open(path, encoding="utf-8"))
        seed = display.seed_layout()
        return json.loads(seed) if seed else None

    def save_display_layout(self, pid, layout):
        p = self.printer(pid)
        self.save_json(os.path.join("display", p["id"], "layout.json"), layout)
        return {"ok": True}

    def display_current(self, pid):
        p = self.printer(pid)
        c = self.need_client(p)
        try:
            txt = c.read_config(display.CFG_NAME)
        except servers.ERRORS as e:
            raise ApiError(502, "server", detail=str(e))
        return {"cfg": txt, "extra": display.extract_extra(txt)}

    def display_deploy(self, pid, cfg):
        if not cfg.strip() or "[display_data" not in cfg:
            raise ApiError(400, "empty_config")
        return self.server_call(pid, "write_config", path=display.CFG_NAME, text=cfg, restart=True)

    def display_live(self, pid):
        p = self.printer(pid)
        c = self.need_client(p)
        if c.kind != "moonraker":
            raise ApiError(400, "read_only_server")
        try:
            return {"status": c.objects(display.LIVE_OBJECTS)}
        except servers.ERRORS as e:
            raise ApiError(502, "server", detail=str(e))

    # ------------------------------------------------------------------ window lifetime
    # The server runs while its window is open and quits soon after it closes. Browsers slow
    # down or pause timers in minimized and hidden windows, and nothing runs while the
    # computer sleeps, so missing pings alone don't mean the window was closed.
    BYE_GRACE = 20            # the window said it's closing; a reload pings again well within this
    GONE_GRACE = 20           # the browser process showing the window has exited
    HANDOFF = 15              # a launch that exits this quickly handed the window to another process
    SILENT_LIMIT = 2 * 3600   # nothing to watch and no ping for this long

    def seen(self, path):
        """Any request shows the window is alive; anything but /api/bye cancels a pending close."""
        self.last_ping = time.time()
        if path != "/api/bye":
            self.closing = None

    def bye(self):
        self.closing = time.time()
        return {"ok": True}

    def window_closed(self, now):
        """True once the window is gone and the server should quit."""
        if self.closing is not None and now - self.closing > self.BYE_GRACE:
            return True
        quiet = now - self.last_ping
        if self.window is not None:
            if self.window.poll() is None:
                return False  # its browser is still running: the window may just be hidden or asleep
            if now - self.window_started < self.HANDOFF:
                self.window = None  # can't watch a browser we didn't keep; fall back to pings
            else:
                return quiet > self.GONE_GRACE
        return quiet > self.SILENT_LIMIT

    def ping(self, pid=None):
        try:
            p = self.printer(pid)
        except ApiError:
            return {"ok": True}
        a = self.adapters.get((p.get("slicer") or {}).get("id"))
        return {"ok": True, "slicer_running": a.running() if a and a.found() else False}

    # ------------------------------------------------------------------ bootstrap
    def bootstrap(self):
        reg = self.registry()
        return {"printers": [self.public_printer(p) for p in reg["printers"]], "active": reg.get("active"),
                "slicers": self.slicer_list(), "prefs": self.prefs(), "server_kinds": servers.KINDS,
                "display_types": display.LABELS, "data_dir": self.data_dir, "version": __version__,
                "update": self.updater.status()}

    # ------------------------------------------------------------------ updates
    def update_call(self, what, body=None):
        try:
            if what == "check":
                return self.updater.check(manual=True)
            if what == "prefs":
                return self.updater.set_prefs(body or {})
            if what == "install":
                st = self.updater.install(self.relaunch_args)
                self.request_exit()
                return st
        except updater.UpdateError as e:
            raise ApiError(400, "server", detail=str(e))
        return self.updater.status()

    def request_exit(self, delay=1.5):
        """Stop the server shortly (after the reply is sent), so an update can replace its files."""
        if self.httpd:
            threading.Timer(delay, self.httpd.shutdown).start()


# ---------------------------------------------------------------------- HTTP

def make_handler(app):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj=None, raw=None, ctype="application/json"):
            body = raw if raw is not None else json.dumps(obj).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store" if ctype == "application/json" or ctype.startswith("text/html") else "max-age=3600")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _local_only(self):
            # Refuse requests from other sites in the browser (CSRF) and from other hosts
            origin = self.headers.get("Origin")
            host = self.headers.get("Host", "")
            if origin and not origin.startswith("http://127.0.0.1:"):
                return False
            return host.startswith("127.0.0.1:")

        def _q(self):
            return {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query).items()}

        def _run(self, fn):
            try:
                with app.lock:
                    return self._send(200, fn())
            except ApiError as e:
                return self._send(e.code, e.body)
            except Exception as e:  # noqa
                return self._send(500, {"error": "internal", "detail": "%s: %s" % (type(e).__name__, e)})

        def do_GET(self):
            if not self._local_only():
                return self._send(403, {"error": "forbidden"})
            path = urllib.parse.urlparse(self.path).path
            app.seen(path)
            q = self._q()
            pid = q.get("printer")
            routes = {
                "/api/bootstrap": lambda: app.bootstrap(),
                "/api/update": lambda: app.updater.status(),
                "/api/ping": lambda: app.ping(pid),
                "/api/display/live": lambda: app.display_live(pid),
                "/api/slicer": lambda: app.slicer_state(pid),
                "/api/drift": lambda: app.drift(pid),
                "/api/live": lambda: app.live(pid),
                "/api/printer/first_layer": lambda: app.first_layer(pid),
                "/api/printer/updates": lambda: app.server_call(pid, "updates"),
                "/api/printer/files": lambda: app.server_call(pid, "files"),
                "/api/printer/file": lambda: app.server_call(pid, "file", path=q.get("path", "")),
                "/api/printer/history": lambda: app.server_call(pid, "history", limit=int(q.get("limit", 20))),
                "/api/printer/logs": lambda: app.server_call(pid, "logs"),
                "/api/display/glyphs": lambda: display.glyphs(),
                "/api/display/layout": lambda: {"layout": app.display_layout(pid), "default_extra": display.default_extra()},
                "/api/display/current": lambda: app.display_current(pid),
            }
            if path in routes:
                if path in ("/api/live", "/api/printer/updates", "/api/printer/files", "/api/printer/file",
                            "/api/printer/history", "/api/printer/logs", "/api/display/current", "/api/display/live",
                            "/api/printer/first_layer"):
                    # network calls: don't hold the app lock while waiting on the printer
                    try:
                        return self._send(200, routes[path]())
                    except ApiError as e:
                        return self._send(e.code, e.body)
                    except Exception as e:  # noqa
                        return self._send(500, {"error": "internal", "detail": str(e)})
                return self._run(routes[path])
            if path == "/" or not os.path.splitext(path)[1]:
                path = "/index.html"
            full = os.path.normpath(os.path.join(WEB, path.lstrip("/")))
            if not full.startswith(WEB) or not os.path.isfile(full):
                return self._send(404, {"error": "not_found"})
            return self._send(200, raw=open(full, "rb").read(),
                              ctype=TYPES.get(os.path.splitext(full)[1], "application/octet-stream"))

        def do_POST(self):
            if not self._local_only():
                return self._send(403, {"error": "forbidden"})
            path = urllib.parse.urlparse(self.path).path
            app.seen(path)
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(n) if n else b""
            if path == "/api/project":
                return self._run(lambda: app.load_project(raw, self.headers.get("X-Filename", "project.3mf")))
            try:
                body = json.loads(raw or b"{}")
            except ValueError:
                return self._send(400, {"error": "bad_json"})
            pid = body.get("printer") or self._q().get("printer")
            routes = {
                "/api/bye": lambda: app.bye(),
                "/api/prefs": lambda: app.set_prefs(body),
                "/api/slicers/root": lambda: app.set_slicer_root(body),
                "/api/update/prefs": lambda: app.update_call("prefs", body),
                "/api/printers/save": lambda: app.save_printer(body),
                "/api/printers/delete": lambda: app.delete_printer(body.get("id")),
                "/api/printers/activate": lambda: app.activate(body.get("id")),
                "/api/slicer/select": lambda: app.select(pid, body.get("selection") or {}),
                "/api/slicer/reload": lambda: (app.adapter(app.printer(pid)["slicer"]["id"], reload=True), app.slicer_state(pid))[1],
                "/api/apply": lambda: app.apply(pid, body),
                "/api/revert": lambda: app.revert(body),
                "/api/outcome": lambda: app.outcome(body),
                "/api/restore_original": lambda: app.restore_original(pid, body),
                "/api/display/layout": lambda: app.save_display_layout(pid, body.get("layout")),
            }
            slow = {
                "/api/update/check": lambda: app.update_call("check"),
                "/api/update/install": lambda: app.update_call("install"),
                "/api/printers/test": lambda: app.test_server(body),
                "/api/printers/refresh": lambda: app.refresh_facts(pid),
                "/api/printer/first_layer_good": lambda: app.first_layer_good(pid, bool(body.get("clear"))),
                "/api/printer/write_config": lambda: app.server_call(pid, "write_config", path=body.get("path"),
                                                                     text=body.get("text", ""), restart=body.get("restart", True),
                                                                     expect_old=body.get("expect_old")),
                "/api/printer/update": lambda: app.server_call(pid, "update", name=body.get("name")),
                "/api/printer/restart": lambda: app.server_call(pid, "restart", firmware=body.get("firmware")),
                "/api/display/deploy": lambda: app.display_deploy(pid, body.get("cfg", "")),
            }
            if path in routes:
                return self._run(routes[path])
            if path in slow:
                try:
                    return self._send(200, slow[path]())
                except ApiError as e:
                    return self._send(e.code, e.body)
                except Exception as e:  # noqa
                    return self._send(500, {"error": "internal", "detail": str(e)})
            return self._send(404, {"error": "not_found"})
    return H


# ---------------------------------------------------------------------- window

def find_app_browser():
    """A Chromium-based browser that can open Dial-in as its own window (--app)."""
    if os.name == "nt":
        for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
            if base:
                p = os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe")
                if os.path.exists(p):
                    return p
        return None
    if sys.platform == "darwin":
        for app in ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser"):
            p = "/Applications/%s.app/Contents/MacOS/%s" % (app, app)
            if os.path.exists(p):
                return p
        return None
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
                 "microsoft-edge", "microsoft-edge-stable", "brave-browser", "vivaldi"):
        p = shutil.which(name)
        if p:
            return p
    return None


def open_window(url, data_dir):
    """Opens the Dial-in window. Returns the browser process when Dial-in started one, else None."""
    browser = find_app_browser()
    if browser:
        profile = os.path.join(data_dir, "window-profile")
        try:
            return subprocess.Popen([browser, "--app=" + url, "--user-data-dir=" + profile, "--window-size=1480,940",
                              "--no-first-run", "--no-default-browser-check", "--disable-features=Translate",
                              "--class=Dial-in"],
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=os.name != "nt")
        except OSError:
            pass
    webbrowser.open(url)
    return None


def existing_instance(data_dir):
    try:
        info = json.load(open(os.path.join(data_dir, "instance.json")))
        with socket.create_connection(("127.0.0.1", info["port"]), timeout=0.5):
            return info["port"]
    except Exception:
        return None


def default_data_dir():
    """Where Dial-in keeps its own files. Never inside the install folder."""
    if os.environ.get("DIALIN_DATA_DIR"):
        return os.environ["DIALIN_DATA_DIR"]
    if not FROZEN:
        portable = os.path.join(os.path.dirname(HERE), "data")
        if os.path.isdir(portable):  # running from a source folder that already has data
            return portable
    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~/AppData/Local")
        return os.path.join(base, "Dial-in")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support/Dial-in")
    return os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "dial-in")


def main():
    if sys.stdout is None:  # the installed build has no console; keep print/argparse from failing
        sys.stdout = sys.stderr = open(os.devnull, "w")
    ap = argparse.ArgumentParser(prog="dial-in", description="Printer management, diagnosis and slicer tuning.")
    ap.add_argument("--version", action="version", version="Dial-in " + __version__)
    ap.add_argument("--no-window", action="store_true")
    ap.add_argument("--data-dir", default=None)
    ap.add_argument("--slicer-root", action="append", default=[], help="ID=folder, e.g. orca=C:/copy/OrcaSlicer")
    ap.add_argument("--orca-dir", default=None, help="same as --slicer-root orca=...")
    ap.add_argument("--port", type=int, default=0)
    ap.add_argument("--test", action="store_true", help="needs --slicer-root; ignores whether the slicer is open")
    args = ap.parse_args()
    args.data_dir = args.data_dir or default_data_dir()
    os.makedirs(args.data_dir, exist_ok=True)
    roots = dict(x.split("=", 1) for x in args.slicer_root)
    if args.orca_dir:
        roots["orca"] = args.orca_dir

    if not args.no_window:
        port = existing_instance(args.data_dir)
        if port:
            open_window("http://127.0.0.1:%d/" % port, args.data_dir)
            return
    if args.test and not roots:
        ap.error("--test needs --slicer-root pointing at a copy of the slicer folder")

    app = App(args.data_dir, roots=roots, test=args.test)
    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), make_handler(app))
    port = httpd.server_address[1]
    url = "http://127.0.0.1:%d/" % port
    app.httpd = httpd
    app.relaunch_args = [a for a in sys.argv[1:]]
    threading.Thread(target=app.updater.on_startup, args=(app.relaunch_args,), daemon=True).start()
    json.dump({"port": port, "pid": os.getpid()}, open(os.path.join(args.data_dir, "instance.json"), "w"))
    if args.no_window:
        if sys.stdout:  # the installed build has no console
            print(url, flush=True)
    else:
        app.window, app.window_started = open_window(url, args.data_dir), time.time()

        def watchdog():
            # Quit soon after the window closes (see App.window_closed).
            last = time.time()
            while True:
                time.sleep(5)
                now = time.time()
                if now - last > 30:  # the computer was asleep: give the window time to wake up and ping
                    app.last_ping = now
                last = now
                if app.window_closed(now):
                    httpd.shutdown()
                    return
        app.last_ping = time.time() + 60
        threading.Thread(target=watchdog, daemon=True).start()
    try:
        httpd.serve_forever()
    finally:
        try:
            os.remove(os.path.join(args.data_dir, "instance.json"))
        except OSError:
            pass


if __name__ == "__main__":
    main()
