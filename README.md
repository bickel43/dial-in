<div align="center">

<img src="packaging/dial-in.png" width="96" alt="Dial-in logo">

# Dial-in

**Fix your prints, tune your slicer, and keep an eye on your printers, all in one app.**

[![Windows](https://img.shields.io/badge/Windows-10%20%7C%2011-0078D6?logo=windows&logoColor=white)](../../releases/latest)
[![Linux](https://img.shields.io/badge/Linux-x86__64-FCC624?logo=linux&logoColor=black)](../../releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-2ea44f)](LICENSE)

[**Download**](../../releases/latest) · [Getting started](docs/getting-started.md) · [Safety](docs/safety.md) · [Docs](#documentation)

<br>

<img src="docs/images/overview.png" alt="Dial-in showing a printer mid-print" width="900">

</div>

<br>

## Why Dial-in

🩺 **Diagnose.** Pick what's wrong with the print (stringing, sagging bridges, elephant's foot and 19 more) and get specific setting changes, each with the reason behind it.

🎛️ **Tune without fear.** Every change is backed up and saved as a checkpoint. Print a test, rate it, and undo anything that didn't help.

🖨️ **Watch your printers.** Live status, temperatures, time left, recent prints, Klipper updates and a config editor that shows a diff before saving.

📟 **Design the LCD.** Drag and drop the status screens of Klipper's 128×64 displays, then deploy with an automatic backup.

⬆️ **Stay up to date.** Dial-in checks GitHub for new versions and updates itself in one click. Checksums are verified first. You can snooze or skip a version, or turn checks off.

## Install

<table>
<tr>
<th width="50%">Windows 10 / 11</th>
<th width="50%">Linux (x86_64)</th>
</tr>
<tr valign="top">
<td>

1. Download **`Dial-in-Setup-x.y.z.exe`** from [Releases](../../releases/latest).
2. Run it. No admin rights needed.
3. Open **Dial-in** from the Start menu.

<sub>SmartScreen warning? The installer isn't code-signed. Choose <b>More info → Run anyway</b>. There's also a portable <code>.zip</code>.</sub>

</td>
<td>

1. Download **`Dial-in-x.y.z-linux-x86_64.tar.gz`** from [Releases](../../releases/latest).
2. Unpack it and run the installer:

```sh
tar xzf Dial-in-*-linux-x86_64.tar.gz
./Dial-in-*-linux/install.sh
```

3. Open **Dial-in** from your app menu, or run `dial-in`.

<sub>Installs to <code>~/.local</code> for your user only. No sudo needed.</sub>

</td>
</tr>
</table>

## First steps

1. **Add a printer.** Dial-in has already found your slicers; pick the one you use.
2. **Connect it (optional).** Paste the address you use for Mainsail, Fluidd or OctoPrint and press **Test connection**.
3. **Fix something.** Open **Diagnose**, pick the problem, tick the suggestions, close your slicer and press **Apply**.

That's all the setup there is. Slicer installed somewhere unusual? Point Dial-in at it in **Settings → Slicers**.

## Works with

|  |  |
|---|---|
| **Slicers** | OrcaSlicer · Bambu Studio · PrusaSlicer · SuperSlicer · UltiMaker Cura |
| **Print servers** | Klipper + Moonraker (Mainsail, Fluidd) with full support · OctoPrint, read only · on your network or hosted |
| **Screens** | ST7920 (Ender 3 stock) · UC1701 · SSD1306 · SH1106 |

## A closer look

| Diagnose | Suggested fixes | Screen designer |
|:---:|:---:|:---:|
| <img src="docs/images/diagnose.png" alt="Diagnose page"> | <img src="docs/images/topic.png" alt="Suggested changes"> | <img src="docs/images/display.png" alt="Screen designer"> |

Five themes are built in: OLED, Swiss, Paper, Terminal and Bauhaus.

## Safe by design

- Slicer changes go only into **your own presets**, only while the slicer is **closed**, and only **after a backup**.
- On the printer, nothing changes **while it's printing**. Config saves and screen deploys back up first and **roll back automatically** if Klipper doesn't restart cleanly.
- It never heats, moves or starts a print.
- It runs **only on your computer**. There's no account, no cloud and no telemetry. The only outside request is the update check, and you can turn it off.

[Full details →](docs/safety.md)

## Documentation

| | |
|---|---|
| [Getting started](docs/getting-started.md) | Install, add printers, your first fix |
| [Printers and print servers](docs/printers.md) | Moonraker, OctoPrint, API keys, hosted servers |
| [Slicers](docs/slicers.md) | Where presets are read from, and how changes are written and undone |
| [Display designer](docs/display-designer.md) | Klipper LCD screens |
| [Updates](docs/updates.md) | Update checks, one-click updates, snoozing and skipping |
| [Safety](docs/safety.md) | Exactly what Dial-in will and won't touch |
| [Troubleshooting](docs/troubleshooting.md) | Common problems and fixes |
| [Development](docs/development.md) | Run from source, demo mode, tests, building |

## Contributing

Ideas, bug reports and new diagnosis tips are welcome. Try the whole app with no printer at all:

```sh
python tests/demo.py
```

See [CONTRIBUTING.md](CONTRIBUTING.md) to get started.

## License

[MIT](LICENSE). Third-party components are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).
