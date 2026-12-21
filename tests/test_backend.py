"""Backend tests. Run from the repo root:  python tests/test_backend.py

Uses made-up slicer profiles from tests/fixtures (copied to a temp folder first)
and a fake Moonraker server. Never touches a real slicer folder or printer.
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "app")
FIX = os.path.join(ROOT, "tests", "fixtures")
sys.path.insert(0, APP)
import server  # noqa: E402

TMP = tempfile.mkdtemp(prefix="dialin-test-")
data = os.path.join(TMP, "data")
roots = {}
for sid, fixture in (("orca", "orca"), ("bambu", "orca"), ("prusa", "prusa"), ("superslicer", "prusa"), ("cura", "cura")):
    roots[sid] = os.path.join(TMP, sid)
    shutil.copytree(os.path.join(FIX, fixture), roots[sid])
# Bambu Studio and SuperSlicer use the same formats under a different settings file name
os.rename(os.path.join(roots["bambu"], "OrcaSlicer.conf"), os.path.join(roots["bambu"], "BambuStudio.conf"))
os.rename(os.path.join(roots["superslicer"], "PrusaSlicer.ini"), os.path.join(roots["superslicer"], "SuperSlicer.ini"))
app = server.App(data, roots=roots, test=True)
fails = []


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name, extra)
    if not cond:
        fails.append(name)


def snapshot(folder):
    out = {}
    for dp, _d, fs in os.walk(folder):
        for f in fs:
            p = os.path.join(dp, f)
            out[p] = open(p, "rb").read()
    return out


reg = app.registry()
pid = reg["active"]
check("first printer created from slicer", bool(pid), reg["printers"][0]["name"])

for sid, changes in [
    ("orca", [("bridge_flow", "process", "0.87"), ("nozzle_temperature", "filament", "200"), ("travel_acceleration", "process", "1500")]),
    ("bambu", [("bridge_flow", "process", "0.9"), ("nozzle_temperature", "filament", "205")]),
    ("superslicer", [("bridge_flow", "process", "0.85"), ("nozzle_temperature", "filament", "200")]),
    ("prusa", [("bridge_flow", "process", "0.85"), ("nozzle_temperature", "filament", "200"), ("retraction_length", "machine", "1.2"),
               ("wall_sequence", "process", "inner wall/outer wall")]),
    ("cura", [("outer_wall_speed", "process", "30"), ("nozzle_temperature", "process", "205"), ("filament_flow_ratio", "process", "0.95")]),
]:
    app.save_printer({"id": pid, "slicer": {"id": sid}})
    before = snapshot(roots[sid])
    st = app.slicer_state(pid)
    check(f"{sid}: state loads", st["found"] and len(st["config"]) > 10, f"{len(st['config'])} keys, errors={st['errors'][:2]}")
    res = app.apply(pid, {"title": "Test", "changes": [{"key": k, "ptype": slot, "value": v, "label": k} for k, slot, v in changes]})
    cp = res["checkpoint"]
    st2 = app.slicer_state(pid)
    for k, slot, v in changes:
        got = st2["config"].get(k)
        got0 = got[0] if isinstance(got, list) else got
        check(f"{sid}: {k} reads back {v}", str(got0) == v, f"got {got!r}")
    after = snapshot(roots[sid])
    changed_files = [p for p in after if after[p] != before.get(p)]
    check(f"{sid}: only target files changed", 0 < len(changed_files) <= 3, [os.path.basename(p) for p in changed_files])
    d = app.drift(pid)
    check(f"{sid}: drift shows changes", any(p["diffs"] for p in d["presets"]), [(p["name"], len(p["diffs"])) for p in d["presets"]])
    check(f"{sid}: one baseline per changed file", len(d["presets"]) == len(changed_files), len(d["presets"]))
    if sid == "cura":
        for e in d["presets"]:
            app.restore_original(pid, {"ptype": e["ptype"], "stem": e["stem"]})
        cp_now = next(c for c in app.load_json("checkpoints.json", []) if c["id"] == cp["id"])
        check("cura: restore original marks checkpoint reverted", cp_now["status"] == "reverted")
        rs = snapshot(roots[sid])
        check("cura: restore original is byte-identical", all(rs[p] == before[p] for p in changed_files))
        continue
    app.revert({"id": cp["id"]})
    restored = snapshot(roots[sid])
    diff = [os.path.basename(p) for p in restored if restored[p] != before.get(p)]
    if sid in ("orca", "bambu"):
        check(f"{sid}: revert is byte-identical", not diff, diff)
    else:
        # INI/cfg rewrites may normalise spacing; compare parsed values instead
        a = app.adapter(sid)
        vals_equal = True
        for p in changed_files:
            tmp = p + ".orig"
            open(tmp, "wb").write(before[p])
            if a.read_values(tmp) != a.read_values(p):
                vals_equal = False
            os.remove(tmp)
        check(f"{sid}: revert restores every value", vals_equal, diff)

# conflict detection
app.save_printer({"id": pid, "slicer": {"id": "orca"}})
cp = app.apply(pid, {"changes": [{"key": "bridge_flow", "ptype": "process", "value": "0.9"}]})["checkpoint"]
f = cp["changes"][0]["file"]
dd = json.load(open(f, encoding="utf-8")); dd["bridge_flow"] = "0.8"; json.dump(dd, open(f, "w", encoding="utf-8"))
try:
    app.revert({"id": cp["id"]}); check("conflict detected", False)
except server.ApiError as e:
    check("conflict detected", e.body["error"] == "conflict")
app.revert({"id": cp["id"], "force": True})

# cura: built-in quality (no custom profile) is refused
app.save_printer({"id": pid, "slicer": {"id": "cura"}})
app.select(pid, {"follow": False, "process": "Nonexistent profile"})
try:
    app.apply(pid, {"changes": [{"key": "outer_wall_speed", "ptype": "process", "value": "30"}]}); check("cura refuses non-custom profile", False)
except server.ApiError as e:
    check("cura refuses non-custom profile", e.body["error"] == "no_custom_profile", e.body)


# ---------------------------------------------------------------- fake Moonraker
FILES = {"display_custom.cfg": b"[display_data __stock_plus x]\nposition: 0, 0\ntext: hi\n", "printer.cfg": b"[printer]\nkinematics: cartesian\n"}
STATE = {"print": "standby", "klippy": "ready", "fail_restart": False}


ZSTATE = {
    "gcode_move": {"homing_origin": [0.0, 0.0, -0.05, 0.0]}, "toolhead": {"homed_axes": "xyz"}, "print_stats": {"state": "standby"},
    "bed_mesh": {"profile_name": "default", "mesh_min": [10, 10], "mesh_max": [210, 210],
                 "probed_matrix": [[0.0, 0.1, 0.2], [0.0, 0.1, 0.2], [0.0, 0.1, 0.2]]},
    "configfile": {"save_config_pending": True, "save_config_pending_items": {"bltouch": {"z_offset": "1.9"}},
                   "settings": {"bltouch": {"z_offset": 1.85, "x_offset": -40.0, "y_offset": -10.0}, "bed_mesh": {},
                                "stepper_z": {"endstop_pin": "probe:z_virtual_endstop"},
                                "safe_z_home": {"home_xy_position": [100.0, 120.0]}}},
}


class Fake(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def j(self, obj, code=200):
        b = json.dumps({"result": obj}).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        p = self.path
        if p.startswith("/server/info"):
            return self.j({"moonraker_version": "fake", "klippy_state": STATE["klippy"], "components": []})
        if p.startswith("/printer/info"):
            return self.j({"state": STATE["klippy"], "state_message": "", "hostname": "fake", "software_version": "v0.14"})
        if p.startswith("/printer/objects/query?configfile"):
            return self.j({"status": {"configfile": {"settings": {"display": {"lcd_type": "st7920"}, "printer": {"kinematics": "cartesian", "max_accel": 2500}}, "warnings": []}}})
        if p.startswith("/printer/objects/query?gcode_move&bed_mesh"):
            return self.j({"status": ZSTATE})
        if p.startswith("/printer/objects/query"):
            return self.j({"status": {"print_stats": {"state": STATE["print"], "filename": "", "print_duration": 0}, "webhooks": {"state": STATE["klippy"]}}})
        if p.startswith("/server/files/config/"):
            name = p[len("/server/files/config/"):]
            if name in FILES:
                b = FILES[name]; self.send_response(200); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b); return
            self.send_response(404); self.end_headers(); return
        if p.startswith("/server/files/list"):
            return self.j([{"path": k, "size": len(v), "modified": 0} for k, v in FILES.items()])
        if p.startswith("/machine/update/status"):
            return self.j({"busy": False, "version_info": {"klipper": {"version": "v1", "remote_version": "v2", "commits_behind": [1]}}})
        self.send_response(404); self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0); body = self.rfile.read(n)
        if self.path.startswith("/server/files/upload"):
            import re
            m = re.search(rb'filename="([^"]+)"\r\nContent-Type: application/octet-stream\r\n\r\n(.*)\r\n--', body, re.S)
            FILES[m.group(1).decode()] = m.group(2)
            return self.j({"ok": True})
        if self.path.startswith("/printer/restart"):
            if STATE["fail_restart"] and b"BROKEN" in FILES["display_custom.cfg"]:
                STATE["klippy"] = "error"
            else:
                STATE["klippy"] = "ready"
            return self.j("ok")
        if self.path.startswith("/machine/update/"):
            return self.j("ok")
        self.send_response(404); self.end_headers()


fake = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=fake.serve_forever, daemon=True).start()
url = "127.0.0.1:%d" % fake.server_address[1]
import servers.moonraker as mr  # noqa: E402
_orig_wait = mr.Moonraker.wait_ready
mr.Moonraker.wait_ready = lambda self, timeout=45: (time.sleep(0.1), self.klippy_state())[1]

t = app.test_server({"server": {"type": "moonraker", "url": url}})
check("test connection to fake moonraker", t["ok"] and t["facts"]["display"] == "st7920", t.get("error"))
p = app.save_printer({"id": pid, "firmware": "klipper", "server": {"type": "moonraker", "url": url}})
p = app.refresh_facts(pid)
check("display designer offered for st7920", p["display_supported"], p["display_label"])
lay = app.display_layout(pid)
check("default LCD layout used", lay and len(lay["screens"]) == 2, [s["label"] for s in lay["screens"]])

STATE["print"] = "printing"
try:
    app.display_deploy(pid, "[display_data a]\nposition: 0,0\ntext: x\n"); check("deploy refused while printing", False)
except server.ApiError as e:
    check("deploy refused while printing", e.code == 409, e.body)
try:
    app.server_call(pid, "update", name="klipper"); check("update refused while printing", False)
except server.ApiError as e:
    check("update refused while printing", e.code == 409)
STATE["print"] = "standby"
r = app.display_deploy(pid, "[display_data a]\nposition: 0,0\ntext: NEW\n")
check("deploy ok + backup made", r["ok"] and r["backup"] in FILES and b"NEW" in FILES["display_custom.cfg"], r["log"])
STATE["fail_restart"] = True
good = FILES["display_custom.cfg"]
r = app.display_deploy(pid, "[display_data a]\nposition: 0,0\ntext: BROKEN\n")
check("failed restart restores backup", (not r["ok"]) and FILES["display_custom.cfg"] == good, r["log"])
STATE["fail_restart"] = False; STATE["klippy"] = "ready"
try:
    app.server_call(pid, "write_config", path="printer.cfg", text="x", expect_old="something else"); check("stale edit refused", False)
except server.ApiError as e:
    check("stale edit refused", "changed on the printer" in e.body.get("detail", ""), e.body)
check("updates listed", app.server_call(pid, "updates")["components"][0]["updates"] is True)
live = app.live(pid)
check("live status", live["connected"] and live["status"]["state"] == "standby", live)

# first layer: Z offset, mesh and the remembered good height
fl = app.first_layer(pid)
check("Z offset read from the probe", (fl["source"], fl["section"], fl["saved"], fl["live"]) == ("probe", "bltouch", 1.85, -0.05), fl)
check("waiting SAVE_CONFIG is seen", fl["pending"] and fl["pending_items"] == ["bltouch"])
check("mesh height where the probe homes", fl["mesh"]["range"] == 0.2 and abs(fl["mesh"]["at_home"] - 0.05) < 1e-6, fl["mesh"])
before_files = dict(FILES)
g = app.first_layer_good(pid)["first_layer_good"]
check("good first layer remembered", g["saved"] == 1.85 and g["live"] == -0.05 and app.printer(pid)["first_layer_good"] == g)
check("remembering it writes nothing to the printer", FILES == before_files)
app.save_printer({"id": pid, "notes": "x"})
check("editing the printer keeps it", app.printer(pid).get("first_layer_good") == g)
check("clearing it", app.first_layer_good(pid, clear=True)["first_layer_good"] is None)
app.first_layer_good(pid)
_z_settings = ZSTATE["configfile"]["settings"]
ZSTATE["configfile"]["settings"] = {"stepper_z": {"endstop_pin": "PA7", "position_endstop": 0.5}}
ZSTATE["bed_mesh"] = {"profile_name": "", "probed_matrix": [[]]}
fl = app.first_layer(pid)
check("Z endstop instead of a probe, no mesh", fl["source"] == "endstop" and fl["saved"] == 0.5 and not fl["mesh"]["loaded"] and fl["mesh"]["at_home"] is None, fl)
ZSTATE["configfile"]["settings"] = {}
ZSTATE["gcode_move"] = {}
check("missing Z details don't break it", app.first_layer(pid)["saved"] is None)
try:
    app.first_layer_good(pid); check("nothing to remember is refused", False)
except server.ApiError as e:
    check("nothing to remember is refused", e.code == 400)
app.save_printer({"id": pid, "server": {"type": "octoprint", "url": url}})
check("OctoPrint: says it can't read the Z offset", app.first_layer(pid) == {"supported": False})
app.save_printer({"id": pid, "server": {"type": "moonraker", "url": "192.168.1.50"}})
check("new printer address forgets the old good height", "first_layer_good" not in app.printer(pid))
fake.shutdown()

# slicer folder picked in Settings (no --slicer-root)
app2 = server.App(os.path.join(TMP, "data2"), roots={}, test=True)
lst = {x["id"]: x for x in app2.set_slicer_root({"id": "prusa", "path": roots["prusa"]})}
check("custom slicer folder is used", lst["prusa"]["found"] and lst["prusa"]["custom"] and lst["prusa"]["root"] == os.path.abspath(roots["prusa"]))
check("custom slicer folder is remembered", server.App(os.path.join(TMP, "data2"), test=True).root_for("prusa") == os.path.abspath(roots["prusa"]))
try:
    app2.set_slicer_root({"id": "prusa", "path": os.path.join(TMP, "nope")}); check("missing folder refused", False)
except server.ApiError as e:
    check("missing folder refused", e.code == 400)
lst = {x["id"]: x for x in app2.set_slicer_root({"id": "prusa", "path": ""})}
check("use default folder again", not lst["prusa"]["custom"])
check("--slicer-root locks the folder", {x["id"]: x for x in app.slicer_list()}["prusa"]["locked"])

# running-slicer detection works on this OS (finds this very interpreter)
import slicers.base as sb  # noqa: E402
check("process detection", sb.tasklist_running((os.path.basename(sys.executable),)) and not sb.tasklist_running(("no-such-program-xyz",)))

# Linux: slicers found in XDG folders, Cura's profiles and cura.cfg in separate places
if os.name != "nt" and sys.platform != "darwin":
    xc, xd = os.path.join(TMP, "xdg-config"), os.path.join(TMP, "xdg-data")
    os.environ["XDG_CONFIG_HOME"], os.environ["XDG_DATA_HOME"] = xc, xd
    shutil.copytree(os.path.join(FIX, "orca"), os.path.join(xc, "OrcaSlicer"))
    shutil.copytree(os.path.join(FIX, "cura"), os.path.join(xd, "cura", "5.7"), ignore=shutil.ignore_patterns("cura.cfg"))
    os.makedirs(os.path.join(xc, "cura", "5.7"))
    shutil.copy(os.path.join(FIX, "cura", "cura.cfg"), os.path.join(xc, "cura", "5.7", "cura.cfg"))
    import slicers  # noqa: E402
    o = slicers.make("orca")
    check("linux: OrcaSlicer found in ~/.config", o.found() and o.root == os.path.join(xc, "OrcaSlicer"), o.root)
    c = slicers.make("cura")
    c.load()
    check("linux: Cura profiles in ~/.local/share, cura.cfg in ~/.config",
          c.root == os.path.join(xd, "cura", "5.7") and c.active().get("process") == "Demo Fast", (c.root, c.active()))
    del os.environ["XDG_CONFIG_HOME"], os.environ["XDG_DATA_HOME"]

# ---------------------------------------------------------------- updates (fake GitHub)
import hashlib  # noqa: E402
import updater  # noqa: E402
updater.__version__ = "2.0.0"  # the pretend releases below are 2.1.0, whatever this version really is

check("version compare", updater.newer("2.1.0", "2.0.9") and updater.newer("v2.1.0", "2.1.0-beta.2")
      and not updater.newer("2.0.0", "2.0.0") and updater.newer("2.1.0-beta.2", "2.1.0-beta.1") and not updater.newer("1.9", "2.0.0"))

PAYLOAD = b"pretend installer bytes"
GH = {"sums_ok": True}


class FakeGitHub(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send(self, body, ctype="application/json", code=200):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def rel(self, tag, pre=False):
        base = "http://127.0.0.1:%d/dl/%s/" % (self.server.server_address[1], tag)
        names = ["Dial-in-Setup-%s.exe" % tag[1:], "Dial-in-%s-linux-x86_64.tar.gz" % tag[1:], "SHA256SUMS.txt"]
        return {"tag_name": tag, "name": tag, "body": "Notes for " + tag, "html_url": "https://example.invalid/" + tag,
                "prerelease": pre, "draft": False, "assets": [{"name": n, "browser_download_url": base + n, "size": len(PAYLOAD)} for n in names]}

    def do_GET(self):
        if self.path.endswith("/releases/latest"):
            return self.send(self.rel("v2.1.0"))
        if "/releases?" in self.path:
            return self.send([self.rel("v2.1.0"), self.rel("v2.2.0-beta.1", True), dict(self.rel("v3.0.0"), draft=True)])
        if self.path.startswith("/dl/") and self.path.endswith("SHA256SUMS.txt"):
            digest = hashlib.sha256(PAYLOAD if GH["sums_ok"] else b"other").hexdigest()
            tag = self.path.split("/")[2][1:]
            return self.send(("%s  Dial-in-Setup-%s.exe\n%s  Dial-in-%s-linux-x86_64.tar.gz\n" % (digest, tag, digest, tag)).encode(), "text/plain")
        if self.path.startswith("/dl/"):
            return self.send(PAYLOAD, "application/octet-stream")
        self.send({"message": "Not Found"}, code=404)


gh = ThreadingHTTPServer(("127.0.0.1", 0), FakeGitHub)
threading.Thread(target=gh.serve_forever, daemon=True).start()
os.environ["DIALIN_UPDATE_API"] = "http://127.0.0.1:%d" % gh.server_address[1]
os.environ["DIALIN_UPDATE_REPO"] = "example/dial-in"
up = app.updater
st = up.check()
check("update found", st["available"] and st["latest"]["version"] == "2.1.0" and st["latest"]["notes"] == "Notes for v2.1.0", st.get("error"))
check("source copy can't self-update", st["kind"] == "source" and not st["can_install"])
st = up.set_prefs({"skip": "2.1.0"})
check("skip this version", st["skipped"])
st = up.set_prefs({"skip": None, "remind_days": 1})
check("remind me later", st["deferred"] and not st["skipped"])
st = up.check()
check("manual check clears the reminder", not st["deferred"])
st = up.set_prefs({"beta": True})
st = up.check()
check("beta channel sees pre-releases, not drafts", st["latest"]["version"] == "2.2.0-beta.1", st["latest"] and st["latest"]["version"])
up.set_prefs({"beta": False}); up.check()
try:
    up.install(); check("install refused for a source copy", False)
except updater.UpdateError:
    check("install refused for a source copy", True)
rel = up.state["latest"]
dl = os.path.join(TMP, "dl")
asset = updater.pick_asset(rel, "windows-installer")
path = updater.download(rel, asset, dl)
check("download verified by checksum", open(path, "rb").read() == PAYLOAD and asset["name"] == "Dial-in-Setup-2.1.0.exe")
check("linux asset picked", updater.pick_asset(rel, "linux-installed")["name"] == "Dial-in-2.1.0-linux-x86_64.tar.gz")
GH["sums_ok"] = False
try:
    updater.download(rel, asset, dl); check("bad checksum refused", False)
except updater.UpdateError:
    check("bad checksum refused", not os.path.exists(os.path.join(dl, asset["name"] + ".part")))
try:
    updater.download(dict(rel, assets=[a for a in rel["assets"] if a["name"] != "SHA256SUMS.txt"]), asset, dl); check("missing checksums refused", False)
except updater.UpdateError:
    check("missing checksums refused", True)
try:
    updater.download(rel, dict(asset, url="https://evil.example/x.exe"), dl); check("foreign download host refused", False)
except updater.UpdateError:
    check("foreign download host refused", True)
del os.environ["DIALIN_UPDATE_REPO"]
check("no repo, no checks", not app.updater.check()["enabled"])
del os.environ["DIALIN_UPDATE_API"]
gh.shutdown()

# window lifetime: a hidden, throttled or sleeping window keeps the server; closing it stops it
class FakeBrowser:
    def __init__(self, code=None):
        self.code = code

    def poll(self):
        return self.code


wl = server.App(os.path.join(TMP, "wl"), test=True)
now = time.time()
wl.window, wl.window_started, wl.last_ping = FakeBrowser(), now - 600, now - 5 * 3600
check("window hidden for hours, its browser still running: server stays", not wl.window_closed(now))
wl.window.code = 0
check("window's browser exited: server quits", wl.window_closed(now))
wl.last_ping = now - 5
check("browser exited but a page pinged just now: waits", not wl.window_closed(now))
wl.window, wl.window_started, wl.last_ping = FakeBrowser(0), now - 3, now - 600
check("launch handed the window to another browser: falls back to pings", not wl.window_closed(now) and wl.window is None)
check("nothing to watch: ten quiet minutes is not enough", not wl.window_closed(now))
wl.last_ping = now - 3 * 3600
check("nothing to watch: hours of silence quits", wl.window_closed(now))
wl.window, wl.last_ping = FakeBrowser(), now - 30
wl.closing = now - 25
check("window said it's closing and went quiet: quits", wl.window_closed(now))
wl.closing = now - 10
check("...but not before the grace period", not wl.window_closed(now))
wl.closing = now - 25
wl.seen("/api/bootstrap")
check("page reloaded after saying it's closing: stays", wl.closing is None and not wl.window_closed(now))
srv = ThreadingHTTPServer(("127.0.0.1", 0), server.make_handler(wl))
threading.Thread(target=srv.serve_forever, daemon=True).start()
import urllib.request  # noqa: E402
base = "http://127.0.0.1:%d" % srv.server_address[1]
urllib.request.urlopen(urllib.request.Request(base + "/api/bye", data=b"", method="POST",
                                              headers={"Origin": base}), timeout=5).read()
check("/api/bye marks the window as closing", wl.closing is not None and wl.window_closed(time.time() + 60))
urllib.request.urlopen(base + "/api/ping", timeout=5).read()
check("a ping after /api/bye cancels it", not wl.window_closed(time.time() + 60))
srv.shutdown()

# data folder: never inside the install, env var wins
os.environ["DIALIN_DATA_DIR"] = os.path.join(TMP, "envdata")
check("DIALIN_DATA_DIR is honoured", server.default_data_dir() == os.environ["DIALIN_DATA_DIR"])
del os.environ["DIALIN_DATA_DIR"]

shutil.rmtree(TMP, ignore_errors=True)
print("\n%d failures" % len(fails), fails)
sys.exit(1 if fails else 0)
