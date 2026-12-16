# Slicers

## Where Dial-in looks

By default, Dial-in reads each slicer's settings folder for your user account:

| Slicer | Windows | Linux |
|---|---|---|
| OrcaSlicer | `%APPDATA%\OrcaSlicer` | `~/.config/OrcaSlicer`, or the Flatpak's `~/.var/app/…/config/OrcaSlicer` |
| Bambu Studio | `%APPDATA%\BambuStudio` | `~/.config/BambuStudio`, or Flatpak |
| PrusaSlicer | `%APPDATA%\PrusaSlicer` | `~/.config/PrusaSlicer`, `~/.PrusaSlicer`, or Flatpak |
| SuperSlicer | `%APPDATA%\SuperSlicer` | `~/.config/SuperSlicer` or `~/.SuperSlicer` |
| UltiMaker Cura | `%APPDATA%\cura\<newest version>` | profiles in `~/.local/share/cura/<version>`, `cura.cfg` in `~/.config/cura/<version>` |

How each slicer stores its presets:

- **Orca and Bambu:** JSON presets in `user/<id>/{machine,process,filament}`, with system profiles in `system/`.
- **Prusa and SuperSlicer:** INI presets in `print/`, `filament/` and `printer/`, with vendor bundles in `vendor/`.
- **Cura:** `.inst.cfg` containers, plus the definitions in Cura's install folder. On Linux these come from `/usr/share/cura` or the Flatpak; with the AppImage, some default values may show as missing.

AppImages use the same `~/.config` folders as a normal install.

**Portable install or another location?** Go to **Settings → Slicers**, press **Folder** next to the slicer, and paste the folder that contains its settings (the one with `OrcaSlicer.conf`, `PrusaSlicer.ini` or `cura.cfg` in it; for Cura on Linux, pick the `~/.local/share/cura/<version>` folder). **Use default** switches back.

Dial-in follows the presets you have selected in the slicer, including inherited values from base and vendor profiles. To look at a different combination, change the selection on the **Tune slicer** page.

## Setting names

Suggestions are worked out with OrcaSlicer's setting names, then translated to your slicer's own names and units. For example, Orca's `outer_wall_speed` is `external_perimeter_speed` in PrusaSlicer and `speed_wall_0` in Cura, and percentages become ratios where a slicer uses them. Settings your slicer doesn't have are shown as unavailable rather than guessed. **Tune slicer → All settings** lists every value with the preset it comes from, under your slicer's own name.

Cura formulas (like `=speed_print / 2`) are evaluated with a small safe evaluator, and any it can't work out are marked as such.

## How changes are written

- **Only while the slicer is closed.** Slicers keep presets in memory and write them back on exit, which would undo the change. Dial-in checks for the running slicer and refuses until it's closed. Your plan stays.
- **Only into your own presets.** Built-in and vendor presets are never edited. If the selected preset is a built-in one, save a copy in the slicer first ("Save as", or in Cura "Create profile from current settings"), select it, and reload.
- **Only the settings you picked.** Everything else in the file is left byte-for-byte as it was.
- **Backed up first.** The first time Dial-in changes a preset, it keeps a copy of the original in `backups\original\`. Every apply also keeps the file as it was just before.

## Undoing changes

- **Revert** on a checkpoint puts back the values that checkpoint changed. If you've since edited the same setting in the slicer, Dial-in asks before overwriting your edit.
- **Restore original** in **History → Drift from original** puts a preset back exactly as it was before Dial-in first touched it.
- **Copy list** in the change plan gives you a plain-text list, if you'd rather make the changes by hand.

## Projects

OrcaSlicer and Bambu Studio can store settings inside a `.3mf` project. Dial-in reads and writes the presets in your settings folder, not settings saved inside a project. If a project overrides a setting, the project's value wins when you open it in the slicer.
