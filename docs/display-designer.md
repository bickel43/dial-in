# Display designer

The **Display** page designs the status screens of Klipper's 128×64 monochrome LCDs:

- ST7920 (the Ender 3 stock screen, and many other Creality boards);
- UC1701 (MKS Mini 12864);
- SSD1306 and SH1106 OLEDs.

The page only appears for a printer whose screen is one of these. Dial-in detects the screen from Klipper's `[display]` section, or you can set it in the printer's settings.

![Screen designer](images/display.png)

## Designing

- The screen is a 16 × 4 grid of 8 × 16-pixel cells. Icons take two cells.
- Drag widgets from the palette onto the screen, or click one to add it at the first free spot. There are 26 widgets: temperatures, progress, time, layer, filament, position, speed factor, fan, probe, mesh, MCU and host load, and fixed text.
- Select a widget to edit it in the inspector: its position and when it's shown (always, only while printing, only when idle). A widget can also rotate through several **pages** on a timer, for example nozzle temperature, then bed, then fan.
- Arrow keys move the selected widget. Delete removes it, and Ctrl+Z / Ctrl+Y undo and redo.
- Add more screens with **+**. Extra screens are reachable from a **Screens** menu on the printer.
- **Preview** shows sample data for *Printing* or *Idle*, or **Live** values from the printer. Pick the LCD colour that matches yours.

**Checks** flags overlapping widgets and anything off the edge, so you can fix them before you deploy.

## What it writes

Deploying writes one file, `display_custom.cfg`, in the printer's config folder. It contains:

- `display_data` sections for each screen;
- a generated **Screens** menu;
- your other menu entries, unchanged (see **Menus kept as is**). **Reload from printer** pulls in the menus that are on the printer now.

**Config file** shows exactly what will be written, and you can copy it.

`printer.cfg` needs two lines, once:

```ini
[include display_custom.cfg]

[display]
# ...your existing display settings...
display_group: __stock_plus
```

## Deploying

**Deploy** is refused while the printer is printing or paused. When it runs, it:

1. backs up the current `display_custom.cfg` on the printer as `display_custom_bak_<date>.cfg`;
2. uploads the new file and restarts Klipper;
3. if Klipper doesn't come back **ready**, puts the backup back and restarts again.

The log of each step is shown as it happens.

Each printer keeps its own layout. New printers start from a default layout: temperatures, fan, progress, time, plus a position screen.
