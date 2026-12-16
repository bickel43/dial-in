"""Klipper 128x64 LCD designer support.

Klipper drives 128x64 monochrome displays (ST7920, UC1701, SSD1306, SH1106) as a
16x4 text grid with 16x16 glyphs, so one designer covers all of them. HD44780
character LCDs (20x4) and touchscreens are not supported.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
CFG_NAME = "display_custom.cfg"
LIVE_OBJECTS = ["extruder", "heater_bed", "fan", "gcode_move", "toolhead", "idle_timeout", "probe", "bed_mesh",
                "mcu", "system_stats", "display_status", "print_stats"]
SUPPORTED = {"st7920", "emulated_st7920", "uc1701", "ssd1306", "sh1106"}
LABELS = {"st7920": "ST7920 128x64 (Ender 3 stock screen)", "emulated_st7920": "Emulated ST7920 128x64",
          "uc1701": "UC1701 128x64", "ssd1306": "SSD1306 128x64 OLED", "sh1106": "SH1106 128x64 OLED",
          "hd44780": "HD44780 20x4 character LCD", "hd44780_spi": "HD44780 20x4 character LCD"}


def compatible(lcd_type):
    return (lcd_type or "").lower() in SUPPORTED


def glyphs():
    """First definition of each glyph in Klipper's display.cfg = the 16x16 set for the 16x4 LCD."""
    text = open(os.path.join(HERE, "display_default.cfg"), encoding="utf-8").read()
    out = {}
    for m in re.finditer(r"^\[display_glyph (\w+)\]\s*\ndata:\s*\n((?:[ \t]+[.*]+\s*\n)+)", text, re.M):
        rows = [r.strip() for r in m.group(2).splitlines() if r.strip()]
        if m.group(1) not in out and len(rows) == 16 and all(len(r) == 16 for r in rows):
            out[m.group(1)] = rows
    return out


def default_extra():
    return open(os.path.join(HERE, "default_menus.cfg"), encoding="utf-8").read()


def seed_layout():
    p = os.path.join(HERE, "default_layout.json")
    return open(p, encoding="utf-8").read() if os.path.exists(p) else None


def split_sections(text):
    parts, cur_name, cur = [], None, []
    for line in text.splitlines():
        m = re.match(r"^\[(.+?)\]\s*$", line)
        if m:
            parts.append((cur_name, "\n".join(cur)))
            cur_name, cur = m.group(1), [line]
        else:
            cur.append(line)
    parts.append((cur_name, "\n".join(cur)))
    return parts


def extract_extra(text):
    """Everything the designer does not own: not display_data, not the generated Screens menu."""
    keep = []
    for name, body in split_sections(text):
        if name is None or name.startswith("display_data ") or name.startswith("menu __main __screens"):
            continue
        keep.append(body.strip("\n"))
    return "\n\n".join(keep) + "\n"
