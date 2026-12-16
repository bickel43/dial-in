# Getting started

## 1. Install

### Windows 10 / 11

Download **Dial-in-Setup-x.y.z.exe** from the [latest release](../../../releases/latest) and run it.

- It installs for your Windows user only, so no admin rights are needed. To install for everyone on the PC, choose **Install for all users** in the first step.
- It adds a Start menu entry and, optionally, a desktop icon.
- **SmartScreen warning?** The installer isn't code-signed, so Windows may say it's from an unknown publisher. Choose **More info → Run anyway**. You can also [build it yourself](development.md).

You can use the **portable zip** instead: unzip it anywhere and run `Dial-in.exe`. Either way, your data goes in `%LOCALAPPDATA%\Dial-in`.

### Linux (x86_64)

Download **Dial-in-x.y.z-linux-x86_64.tar.gz** from the [latest release](../../../releases/latest), then:

```sh
tar xzf Dial-in-*-linux-x86_64.tar.gz
./Dial-in-*-linux/install.sh
```

This installs for your user, with no sudo:

- the app goes in `~/.local/opt/dial-in`;
- the `dial-in` command goes in `~/.local/bin`;
- an entry is added to your app menu.

Your data goes in `~/.local/share/dial-in`. To remove it, run `~/.local/opt/dial-in/uninstall.sh`; add `--purge` to delete your data too.

The window opens in app mode if Chrome, Chromium, Edge, Brave or Vivaldi is installed, otherwise in a tab of your default browser.

Any recent 64-bit distro works (glibc 2.35 or newer: Ubuntu 22.04+, Debian 12+, Fedora 36+ and similar).

### Both

Dial-in opens in its own window. It stops by itself about a minute after you close the window, and opening it again reuses the copy that's already running.

## 2. Add a printer

On first run, Dial-in looks for the slicers installed for your user account. If it finds one with presets, it makes a first printer from the selected machine preset. Otherwise, press **Add a printer**.

For each printer:

| Field | What it's for |
|---|---|
| **Name, model** | Just labels. |
| **Firmware** | Klipper, Marlin, RepRapFirmware, Prusa, Bambu Lab or not sure. This changes some advice (for example, pressure advance vs linear advance), and **Test connection** sets it to Klipper for you. |
| **Extruder** | Direct drive or Bowden. Retraction advice depends on it. |
| **Screen** | *Detect from Klipper* is right for most. It decides whether the Display designer shows up. |
| **Print server** | Optional. See [Printers and print servers](printers.md). |
| **Slicer** | Which slicer's presets to read for this printer. |

Your slicer is greyed out as "not found"? It may be a portable install or live on another drive. Go to **Settings → Slicers**, press **Folder** next to it, and paste the folder that holds its settings (see [Slicers](slicers.md#where-dial-in-looks)).

## 3. Fix something

1. Open **Diagnose** and pick what you see on the print, or describe it in the search box.
2. Answer the question or two at the top. Suggestions update as you answer.
3. Tick the changes you want. They collect in the **Change plan**, which appears in the left nav as soon as it has something in it.
4. **Close the slicer**, then press **Apply**. Dial-in backs up the preset first and records a checkpoint.
5. Reopen the slicer, reslice, print a test, then rate it on the checkpoint banner:
   - **Better**: keep it.
   - **Fixed**: done.
   - **No change** or **Worse**: Dial-in offers to undo it, and won't suggest the same change again for that problem.

Everything you apply is listed in **History**, with **Revert** and **Restore original** for each preset.

## 4. Find your way around

- **Ctrl+K** searches everything: problems, settings, pages, printers and actions.
- **Overview** is the dashboard for the selected printer. The printer switcher is at the top of the left nav.
- **Settings → Appearance** has five themes and a compact density.
