# Printers and print servers

A print server is optional. Without one, you still get diagnosis and slicer tuning; with one, Dial-in adds live status, hardware facts, firmware and config management.

## Klipper with Moonraker (Mainsail, Fluidd, KlipperScreen)

**Address:** whatever you type into your browser to open Mainsail or Fluidd, for example:

- `192.168.1.50`
- `mainsailos.local`
- `http://printer.lan:7125`
- `https://printer.example.com` (hosted, or behind a reverse proxy)

Dial-in tries the address as given first, then port 7125, Moonraker's own port.

**API key:** only needed if Moonraker's `[authorization]` is on and your computer isn't in its `trusted_clients`. Moonraker makes one key for itself; while logged in, open `http://<printer>/access/api_key` to see it (see Moonraker's [authorization docs](https://moonraker.readthedocs.io/en/latest/web_api/#authorization)). The key is sent as the `X-Api-Key` header. For a printer on your home network, adding your network to `trusted_clients` is usually simpler.

**Test connection** reports the Klipper and Moonraker versions and reads the printer's hardware from its config:

- kinematics, speed and acceleration limits;
- probe, bed mesh and input shaper;
- screen type, MCU and board;
- pressure advance.

**What you get with Moonraker:**

| Area | Reads | Changes (only when idle) |
|---|---|---|
| Overview | Status, temperatures, progress, time left, layer, fan, bed mesh, recent prints | Nothing |
| Diagnose | klippy.log errors and config warnings; Z offset, bed mesh and unsaved calibration | Nothing |
| Firmware | Klipper, Moonraker, web UI and OS update status; MCU details; every config file | Updates, Klipper and firmware restarts, saving config files |
| Display | The current `display_custom.cfg`, live values for preview | Deploying a new `display_custom.cfg` |

See [Safety](safety.md) for the rules around those changes.

### Z offset and first layer

A Z offset on its own can't be judged right or wrong, because it depends on how your probe is mounted. What matters is whether it changed. So:

1. When a print's first layer comes out well, press **First layer is good** on the Overview, during or right after the print.
2. From then on, Dial-in warns you if the nozzle ends up 0.03 mm or more farther from or closer to the bed than that.

Changed the build plate, nozzle or probe? Get a good first layer again and press the button again.

Under **Diagnose → First layer not sticking**, say what the lines look like. Round lines with gaps mean the nozzle is too high; rough or scraped lines mean it's too low. Dial-in suggests a step of at most 0.05 mm and the command for it. You run it yourself: Dial-in never moves the printer.

## OctoPrint

Dial-in reads status, the current job, version and print history. It's **read only**: Dial-in never sends G-code or changes anything through OctoPrint. That also means it can't read the Z offset, which OctoPrint doesn't report; the first-layer advice still works.

OctoPrint needs an API key. In OctoPrint, open **Settings → Application Keys**, or use the global key under **Settings → API**.

## Hosted and remote servers

Any `https://` address works, including reverse proxies and tunnels (Tailscale, Cloudflare Tunnel and similar), as long as the Moonraker or OctoPrint API is reachable at that address. HTTPS certificates are checked, so a self-signed certificate is refused unless Windows trusts it. Over a VPN like Tailscale, plain `http://` to the printer's VPN address works too.

Requests time out after a few seconds, so a printer that's off or unreachable shows as **Offline** rather than hanging the app.

## Several printers

Add as many as you like. Each printer has its own:

- slicer;
- print server;
- change history;
- screen layout.

Switch between them with the switcher at the top of the left nav, or with Ctrl+K.

## Where printer settings are stored

In `printers.json` in your data folder (`%LOCALAPPDATA%\Dial-in` on Windows, `~/.local/share/dial-in` on Linux). API keys are stored there in plain text, protected by your user account like the rest of your files. The app never sends a key back to the window: the interface only sees that one is set.
