"""Try Dial-in without a printer: made-up slicer profiles plus a pretend Klipper printer.

    python tests/demo.py            # opens the app window
    python tests/demo.py --idle     # the pretend printer is idle (deploy and updates are allowed)
    python tests/demo.py --no-window --port 8777

Everything lives in a temp folder that is deleted when you stop it. Your real slicer
folders and printers are never read or written.
"""
import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIX = os.path.join(ROOT, "tests", "fixtures")

PRINTER_CFG = """[include display_custom.cfg]

[mcu]
serial: /dev/serial/by-id/usb-demo-if00

[printer]
kinematics: cartesian
max_velocity: 300
max_accel: 3000
square_corner_velocity: 5.0

[extruder]
nozzle_diameter: 0.400
pressure_advance: 0.04

[heater_bed]
max_temp: 110

[stepper_z]
endstop_pin: probe:z_virtual_endstop

[bltouch]
sensor_pin: ^PB1
control_pin: PB0
z_offset: 1.850

[bed_mesh]
mesh_min: 15, 15
mesh_max: 205, 205

[display]
lcd_type: st7920
"""


class FakePrinter:
    def __init__(self, idle):
        self.state = "standby" if idle else "printing"
        self.started = time.time() - 2400
        self.files = {"printer.cfg": PRINTER_CFG.encode(), "display_custom.cfg": b"# empty\n", "moonraker.conf": b"[server]\nhost: 0.0.0.0\n"}

    def progress(self):
        return 0.0 if self.state != "printing" else min(0.99, 0.42 + (time.time() - self.started - 2400) / 20000)

    def status(self):
        t = time.time()
        printing = self.state == "printing"
        return {
            "print_stats": {"state": self.state, "filename": "benchy_0.2mm_PLA.gcode" if printing else "",
                            "print_duration": (t - self.started) if printing else 0, "filament_used": 3120.5,
                            "info": {"current_layer": 61 if printing else None, "total_layer": 240 if printing else None}},
            "virtual_sdcard": {"progress": self.progress()},
            "display_status": {"progress": self.progress(), "message": None},
            "webhooks": {"state": "ready", "state_message": "Printer is ready"},
            "extruder": {"temperature": 209.6 + math.sin(t / 3) * 0.4 if printing else 24.1, "target": 210 if printing else 0, "power": 0.42 if printing else 0},
            "heater_bed": {"temperature": 59.9 + math.sin(t / 5) * 0.2 if printing else 23.4, "target": 60 if printing else 0, "power": 0.31 if printing else 0},
            "fan": {"speed": 1.0 if printing else 0},
            "toolhead": {"position": [112.4, 98.1, 12.2, 1520.0], "homed_axes": "xyz"},
            "gcode_move": {"speed_factor": 1.0, "homing_origin": [0.0, 0.0, 0.06, 0.0]},
            "bed_mesh": {"profile_name": "default", "probed_matrix": [[0.02, -0.04, 0.05], [0.01, 0.0, -0.03], [0.06, 0.02, -0.01]]},
            "mcu": {"mcu_version": "v0.13.0-demo", "mcu_constants": {"MCU": "stm32f103xe"}, "last_stats": {"mcu_task_avg": 0.000021}},
            "system_stats": {"sysload": 0.31},
            "configfile": {"settings": {"printer": {"kinematics": "cartesian", "max_accel": 3000, "max_velocity": 300},
                                        "display": {"lcd_type": "st7920"}, "mcu": {"serial": "/dev/serial/by-id/usb-demo-if00"},
                                        "extruder": {"pressure_advance": 0.04}, "bed_mesh": {},
                                        "bltouch": {"z_offset": 1.85}, "stepper_z": {"endstop_pin": "probe:z_virtual_endstop"}},
                           "warnings": []},
        }


def make_handler(fp):
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def j(self, obj, code=200):
            b = json.dumps({"result": obj}).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def raw(self, b, code=200):
            self.send_response(code)
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            p = self.path
            if p.startswith("/server/info"):
                return self.j({"moonraker_version": "v0.9.3-demo", "klippy_state": "ready", "components": ["history", "update_manager"]})
            if p.startswith("/printer/info"):
                return self.j({"state": "ready", "state_message": "Printer is ready", "hostname": "demo-printer", "software_version": "v0.13.0-demo"})
            if p.startswith("/printer/objects/query"):
                st = fp.status()
                names = [n.split("=")[0] for n in p.split("?", 1)[1].split("&")] if "?" in p else list(st)
                return self.j({"status": {n: st[n] for n in names if n in st}})
            if p.startswith("/server/files/list"):
                return self.j([{"path": k, "size": len(v), "modified": time.time() - 86400} for k, v in fp.files.items()])
            if p.startswith("/server/files/config/"):
                name = p[len("/server/files/config/"):]
                return self.raw(fp.files[name]) if name in fp.files else self.raw(b"", 404)
            if p.startswith("/server/history/list"):
                now = time.time()
                jobs = [{"filename": f, "status": s, "start_time": now - d, "print_duration": dur, "filament_used": fil}
                        for f, s, d, dur, fil in [("calibration_cube.gcode", "completed", 90000, 1500, 1800),
                                                  ("bridge_test.gcode", "completed", 180000, 1100, 900),
                                                  ("phone_stand.gcode", "cancelled", 260000, 3000, 4100)]]
                return self.j({"jobs": jobs})
            if p.startswith("/machine/update/status"):
                return self.j({"busy": False, "version_info": {
                    "klipper": {"version": "v0.13.0-demo", "remote_version": "v0.13.0-12", "commits_behind": [{}] * 12, "is_valid": True, "channel": "dev"},
                    "moonraker": {"version": "v0.9.3-demo", "remote_version": "v0.9.3-demo", "commits_behind": [], "is_valid": True},
                    "mainsail": {"version": "v2.13.0", "remote_version": "v2.13.0", "configured_type": "web"},
                    "system": {"package_count": 4, "package_list": ["libc-bin", "openssl", "tzdata", "curl"]}}})
            return self.raw(b"", 404)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            body = self.rfile.read(n)
            if self.path.startswith("/server/files/upload"):
                m = re.search(rb'filename="([^"]+)"\r\nContent-Type: application/octet-stream\r\n\r\n(.*)\r\n--', body, re.S)
                if m:
                    fp.files[m.group(1).decode()] = m.group(2)
                return self.j({"ok": True})
            if self.path.startswith(("/printer/restart", "/printer/firmware_restart", "/machine/update/")):
                return self.j("ok")
            return self.raw(b"", 404)
    return H


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--idle", action="store_true", help="the pretend printer is idle instead of printing")
    ap.add_argument("--no-window", action="store_true")
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix="dialin-demo-")
    roots = []
    for sid in ("orca", "prusa", "cura"):
        shutil.copytree(os.path.join(FIX, sid), os.path.join(tmp, sid))
        roots += ["--slicer-root", "%s=%s" % (sid, os.path.join(tmp, sid))]

    fake = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(FakePrinter(args.idle)))
    threading.Thread(target=fake.serve_forever, daemon=True).start()
    addr = "127.0.0.1:%d" % fake.server_address[1]

    # A printer profile that points at the pretend printer.
    data = os.path.join(tmp, "data")
    os.makedirs(data)
    json.dump({"active": "demo", "printers": [{
        "id": "demo", "name": "Demo printer", "model": "Bed slinger, 220 mm", "firmware": "klipper", "board": "",
        "extruder": "direct", "display": "st7920", "notes": "",
        "server": {"type": "moonraker", "url": addr, "api_key": ""},
        "first_layer_good": {"source": "probe", "section": "bltouch", "saved": 1.85, "live": 0.0, "mesh": "default", "at": time.time() - 3 * 86400},
        "slicer": {"id": "orca", "selection": {"follow": True}}}]}, open(os.path.join(data, "printers.json"), "w"))
    json.dump({"theme": "oled", "onboarded": True}, open(os.path.join(data, "prefs.json"), "w"))

    cmd = [sys.executable, os.path.join(ROOT, "app", "server.py"), "--test", "--data-dir", data] + roots
    if args.no_window:
        cmd.append("--no-window")
    if args.port:
        cmd += ["--port", str(args.port)]
    print("Pretend printer at http://%s. Press Ctrl+C to stop." % addr, flush=True)
    try:
        subprocess.call(cmd)
    except KeyboardInterrupt:
        pass
    finally:
        fake.shutdown()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
