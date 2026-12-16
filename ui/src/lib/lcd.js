// Klipper 128x64 LCD designer: widgets, layout model, checks, renderer and config generator.
// The generated display_custom.cfg keeps Klipper's stock screen sections and adds your own.
export const COLS = 16, ROWS = 4, MAIN_GROUP = '__stock_plus';
export const uid = () => Math.random().toString(36).slice(2, 8);
export const isPrint = s => s === 'printing' || s === 'paused';
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));

const padL = (s, w) => String(s).padStart(w), padR = (s, w) => String(s).padEnd(w);
const r0 = v => Math.round(v);
const pct = (p, w, center) => { const s = r0(p * 100) + '%'; if (!center) return padL(s, w); const l = Math.max(0, Math.floor((w - s.length) / 2)); return ' '.repeat(l) + s + ' '.repeat(Math.max(0, w - s.length - l)); };
const hm = sec => { sec = Math.floor(sec); return Math.floor(sec / 3600) + ':' + String(Math.floor(sec / 60) % 60).padStart(2, '0'); };
const baseName = P => (P.print_stats.filename || '').split('/').pop().replace('.gcode', '');
const q = s => JSON.stringify(String(s).replace(/[{}~]/g, '').replace(/[^\x20-\x7e]/g, '?'));

const heaterPrev = (P, name) => {
  const hh = P[name]; let s;
  if (name === 'heater_bed') s = hh.target ? '~bed_heat' + ((Math.floor(P.toolhead.estimated_print_time) % 2) + 1) + '~' : '~bed~'; else s = '~extruder~';
  s += padL(r0(hh.temperature), 3);
  if (hh.target && Math.abs(hh.temperature - hh.target) > 2) s += '~right_arrow~' + r0(hh.target);
  return s + '~degrees~';
};
const heatTpl = name => ['{ render("_heater_temperature", param_heater_name="' + name + '") }'];

export const WID = {
  ext: { cat: 'Temperatures', label: 'Extruder (icon)', w: 10, tip: 'Stock extruder icon, temperature and target', tpl: () => heatTpl('extruder'), prev: P => heaterPrev(P, 'extruder') },
  bed: { cat: 'Temperatures', label: 'Bed (icon)', w: 10, tip: 'Stock bed icon, temperature and target', tpl: () => heatTpl('heater_bed'), prev: P => heaterPrev(P, 'heater_bed') },
  exttxt: { cat: 'Temperatures', label: 'Extruder (text)', w: 8, tip: 'E205/200',
    tpl: () => ['{ "E%3.0f/%-3.0f" % (printer.extruder.temperature, printer.extruder.target) }'],
    prev: P => 'E' + padL(r0(P.extruder.temperature), 3) + '/' + padR(r0(P.extruder.target), 3) },
  bedtxt: { cat: 'Temperatures', label: 'Bed (text)', w: 8, tip: 'B 65/65',
    tpl: () => ['{ "B%3.0f/%-3.0f" % (printer.heater_bed.temperature, printer.heater_bed.target) }'],
    prev: P => 'B' + padL(r0(P.heater_bed.temperature), 3) + '/' + padR(r0(P.heater_bed.target), 3) },
  temps: { cat: 'Temperatures', label: 'Both temps (text)', w: 16, tip: 'E205/200 B 65/65 on one line',
    tpl: () => ['{ "E%3.0f/%-3.0f B%2.0f/%-3.0f" % (printer.extruder.temperature, printer.extruder.target, printer.heater_bed.temperature, printer.heater_bed.target) }'],
    prev: P => 'E' + padL(r0(P.extruder.temperature), 3) + '/' + padR(r0(P.extruder.target), 3) + ' B' + padL(r0(P.heater_bed.temperature), 2) + '/' + padR(r0(P.heater_bed.target), 3) },
  heatstat: { cat: 'Temperatures', label: 'Heat status', w: 8, tip: 'Heating, At temp, Cooling or Cold (extruder)',
    tpl: () => ['{% set e = printer.extruder %}', '{% if e.target and (e.target - e.temperature)|abs > 2 %}', 'Heating', '{% elif e.target %}', 'At temp', '{% elif e.temperature > 50 %}', 'Cooling', '{% else %}', 'Cold', '{% endif %}'],
    prev: P => { const e = P.extruder; return e.target && Math.abs(e.target - e.temperature) > 2 ? 'Heating' : e.target ? 'At temp' : e.temperature > 50 ? 'Cooling' : 'Cold'; } },

  pbar: { cat: 'Print progress', label: 'Progress bar', w: 10, resizable: true, min: 3, max: 16, bar: true, pctOpt: true, tip: 'Graphical bar, with the percent printed over it like the stock screen',
    sections: (pg, row, col) => { const N = wOf(pg), out = [];
      if (pg.pct) out.push({ off: 0, lines: ['{ "{:^' + N + '.0%}".format(printer.display_status.progress) }'] });
      out.push({ off: pg.pct ? 1 : 0, lines: ['{ draw_progress_bar(' + row + ', ' + col + ', ' + N + ', printer.display_status.progress) }'] }); return out; },
    prev: () => '' },
  pcttxt: { cat: 'Print progress', label: 'Percent (text)', w: 4, resizable: true, min: 4, max: 16, tip: '43%',
    tpl: pg => ['{ "{:^' + wOf(pg) + '.0%}".format(printer.display_status.progress) }'], prev: (P, pg) => pct(P.display_status.progress, wOf(pg), true) },
  elapsed: { cat: 'Print progress', label: 'Time printing', w: 6, tip: 'Stock HH:MM printing time',
    tpl: () => ['{ "%6s" % (render("_printing_time").strip(),) }'],
    prev: P => { const t = P.idle_timeout.printing_time; return padL(String(Math.floor(t / 3600)).padStart(2, '0') + ':' + String(Math.floor(t / 60) % 60).padStart(2, '0'), 6); } },
  left: { cat: 'Print progress', label: 'Time left', w: 10, tip: 'Left 1:12, estimated from progress, so it needs a few percent printed first',
    tpl: () => ['{% set st = printer.print_stats %}', '{% set prog = printer.display_status.progress %}', '{% if st.state in ("printing", "paused") and prog > 0.02 %}', '{% set left = (st.print_duration * (1 - prog) / prog)|int %}', '{ "Left %d:%02d" % (left // 3600, (left // 60) % 60) }', '{% else %}', 'Left --:--', '{% endif %}'],
    prev: P => { const st = P.print_stats, p = P.display_status.progress; return isPrint(st.state) && p > 0.02 ? 'Left ' + hm(Math.floor(st.print_duration * (1 - p) / p)) : 'Left --:--'; } },
  layer: { cat: 'Print progress', label: 'Layer', w: 9, tip: 'L87/172. Needs SET_PRINT_STATS_INFO in the slicer G-code, otherwise shows L --/--',
    tpl: () => ['{% set i = printer.print_stats.info %}', '{% if i.current_layer %}', '{ "L%d/%d" % (i.current_layer, i.total_layer) }', '{% else %}', 'L --/--', '{% endif %}'],
    prev: P => { const i = P.print_stats.info || {}; return i.current_layer ? 'L' + i.current_layer + '/' + i.total_layer : 'L --/--'; } },
  fil: { cat: 'Print progress', label: 'Filament used', w: 10, tip: 'Fil 12.3m',
    tpl: () => ['{ "Fil %.1fm" % (printer.print_stats.filament_used / 1000,) }'], prev: P => 'Fil ' + (P.print_stats.filament_used / 1000).toFixed(1) + 'm' },
  filz: { cat: 'Print progress', label: 'Filament + Z', w: 16, tip: 'Fil 12.3m Z17.40',
    tpl: () => ['{ "Fil %.1fm Z%5.2f" % (printer.print_stats.filament_used / 1000, printer.toolhead.position.z) }'],
    prev: P => 'Fil ' + (P.print_stats.filament_used / 1000).toFixed(1) + 'm Z' + padL(P.toolhead.position.z.toFixed(2), 5) },
  filename: { cat: 'Print progress', label: 'File name', w: 16, resizable: true, min: 4, max: 16, tip: 'Current file without folder or .gcode',
    tpl: pg => ['{% if printer.print_stats.filename %}', '{ (printer.print_stats.filename.split("/")[-1]|replace(".gcode",""))[:' + wOf(pg) + '] }', '{% else %}', '(no file)', '{% endif %}'],
    prev: (P, pg) => P.print_stats.filename ? baseName(P).slice(0, wOf(pg)) : '(no file)' },
  scrollname: { cat: 'Print progress', label: 'File name (scrolling)', w: 16, resizable: true, min: 4, max: 16, speedOpt: true, tip: 'Long names scroll across the width like a marquee; short names stay still',
    tpl: pg => { const N = wOf(pg), sp = clamp(pg.speed || 2, 1, 4); return ['{% if printer.print_stats.filename %}', '{% set name = printer.print_stats.filename.split("/")[-1]|replace(".gcode","") %}', '{% if name|length <= ' + N + ' %}', '{ name }', '{% else %}', '{% set pad = name + "   " %}', '{% set off = (printer.toolhead.estimated_print_time * ' + sp + ')|int % (pad|length) %}', '{ (pad + pad)[off:off + ' + N + '] }', '{% endif %}', '{% else %}', '(no file)', '{% endif %}']; },
    prev: (P, pg) => { if (!P.print_stats.filename) return '(no file)'; const N = wOf(pg), sp = clamp(pg.speed || 2, 1, 4), name = baseName(P); if (name.length <= N) return name; const pad = name + '   ', off = Math.floor(P.toolhead.estimated_print_time * sp) % pad.length; return (pad + pad).slice(off, off + N); } },
  status: { cat: 'Print progress', label: 'Status text', w: 16, resizable: true, min: 4, max: 16, msgOpt: true, tip: 'The last M117 message (like Print finished), otherwise the print state',
    tpl: pg => { const N = wOf(pg), st = '{ (printer.print_stats.state|capitalize)[:' + N + '] }';
      return pg.msg === false ? [st] : ['{% if printer.display_status.message %}', '{ printer.display_status.message[:' + N + '] }', '{% else %}', st, '{% endif %}']; },
    prev: (P, pg) => { const N = wOf(pg), m = P.display_status.message; return (pg.msg !== false && m) ? m.slice(0, N) : (P.print_stats.state[0].toUpperCase() + P.print_stats.state.slice(1)).slice(0, N); } },

  speed: { cat: 'Fan and speed', label: 'Speed factor', w: 6, tip: 'Stock icon and speed percent',
    tpl: () => ['~feedrate~', '{ "{:>4.0%}".format(printer.gcode_move.speed_factor) }'], prev: P => '~feedrate~' + pct(P.gcode_move.speed_factor, 4) },
  fan: { cat: 'Fan and speed', label: 'Fan', w: 6, tip: 'Stock fan icon and speed', tpl: () => ['{ render("_fan_speed") }'],
    prev: P => { const s = P.fan.speed; return '~fan' + (s ? (Math.floor(P.toolhead.estimated_print_time) % 2) + 1 : 1) + '~' + pct(s, 4); } },

  z: { cat: 'Motion', label: 'Z height', w: 8, tip: 'Z 17.400', tpl: () => ['{ "Z%7.3f" % (printer.toolhead.position.z,) }'], prev: P => 'Z' + padL(P.toolhead.position.z.toFixed(3), 7) },
  xy: { cat: 'Motion', label: 'X and Y', w: 15, tip: 'X 104.3 Y  88.2',
    tpl: () => ['{ "X%6.1f Y%6.1f" % (printer.toolhead.position.x, printer.toolhead.position.y) }'],
    prev: P => 'X' + padL(P.toolhead.position.x.toFixed(1), 6) + ' Y' + padL(P.toolhead.position.y.toFixed(1), 6) },
  xyz: { cat: 'Motion', label: 'X Y Z (stock)', w: 16, tip: 'Stock position line',
    tpl: () => ['{% set pos = printer.toolhead.position %}', '{ "X%-4.0fY%-4.0fZ%-5.2f" % (pos.x, pos.y, pos.z) }'],
    prev: P => { const p = P.toolhead.position; return 'X' + padR(r0(p.x), 4) + 'Y' + padR(r0(p.y), 4) + 'Z' + padR(p.z.toFixed(2), 5); } },

  probe: { cat: 'System', label: 'Probe state', w: 16, tip: 'Probe: TRIGGERED or Probe: open',
    tpl: () => ['{ "Probe: %s" % ("TRIGGERED" if printer.probe.last_query else "open") }'], prev: P => 'Probe: ' + (P.probe.last_query ? 'TRIGGERED' : 'open') },
  mesh: { cat: 'System', label: 'Mesh profile', w: 9, tip: 'Mesh:plat, the first 4 letters of the loaded profile',
    tpl: () => ['{ "Mesh:%-4s" % ((printer.bed_mesh.profile_name or "none")[:4],) }'], prev: P => 'Mesh:' + padR((P.bed_mesh.profile_name || 'none').slice(0, 4), 4) },
  mcu: { cat: 'System', label: 'MCU load', w: 6, tip: 'MCU 3%',
    tpl: () => ['{ "MCU%2.0f%%" % (printer.mcu.last_stats.mcu_awake * 100,) }'], prev: P => 'MCU' + padL(r0(P.mcu.last_stats.mcu_awake * 100), 2) + '%' },
  pi: { cat: 'System', label: 'Pi load', w: 6, tip: 'Pi0.42, the Raspberry Pi load average',
    tpl: () => ['{ "Pi%4.2f" % (printer.system_stats.sysload,) }'], prev: P => 'Pi' + P.system_stats.sysload.toFixed(2) },

  text: { cat: 'Text', label: 'Fixed text', w: 6, textual: true, tip: 'Any text you type',
    tpl: pg => ['{ ' + q(pg.text || '') + ' }'], prev: (P, pg) => (pg.text || '').replace(/[{}~]/g, '') },
};
export const CATS = ['Temperatures', 'Print progress', 'Fan and speed', 'Motion', 'System', 'Text'];
export function wOf(pg) { const d = WID[pg.type]; if (d.textual) return clamp((pg.text || '').length || 1, 1, COLS); return d.resizable ? clamp(pg.w || d.w, d.min, d.max) : d.w; }
export const itemW = it => Math.max(...it.pages.map(wOf));
export const itemName = it => it.pages.map(p => WID[p.type].label).join(' / ');
export function defaultPage(type) { const d = WID[type]; const p = { type }; if (d.resizable) p.w = d.w; if (d.pctOpt) p.pct = true; if (d.msgOpt) p.msg = true; if (d.textual) p.text = 'Text'; if (d.speedOpt) p.speed = 2; return p; }

// ------------------------------------------------------------------ sample data
export function sampleState(kind, live) {
  const t = Date.now() / 1000;
  const P = kind === 'idle' ? {
    extruder: { temperature: 24.1, target: 0 }, heater_bed: { temperature: 23.4, target: 0 }, fan: { speed: 0 }, gcode_move: { speed_factor: 1 },
    toolhead: { position: { x: 117.5, y: 117.5, z: 10 }, estimated_print_time: t }, idle_timeout: { printing_time: 0 }, probe: { last_query: false },
    bed_mesh: { profile_name: 'plate' }, mcu: { last_stats: { mcu_awake: 0.01 } }, system_stats: { sysload: 0.18 },
    display_status: { progress: 0, message: '' }, print_stats: { state: 'standby', filename: '', print_duration: 0, filament_used: 0, info: { current_layer: null, total_layer: null } },
  } : {
    extruder: { temperature: 200.4, target: 200 }, heater_bed: { temperature: 65, target: 65 }, fan: { speed: 1 }, gcode_move: { speed_factor: 1 },
    toolhead: { position: { x: 104.3, y: 88.2, z: 17.4 }, estimated_print_time: t }, idle_timeout: { printing_time: 3722 }, probe: { last_query: false },
    bed_mesh: { profile_name: 'plate' }, mcu: { last_stats: { mcu_awake: 0.03 } }, system_stats: { sysload: 0.42 },
    display_status: { progress: 0.43, message: '' }, print_stats: { state: 'printing', filename: 'benchy_0.2mm_PLA.gcode', print_duration: 3722, filament_used: 41234, info: { current_layer: 87, total_layer: 172 } },
  };
  if (kind === 'live' && live) {
    for (const k of Object.keys(live)) if (P[k] && live[k] && typeof live[k] === 'object') P[k] = Object.assign({}, P[k], live[k]);
    // Moonraker sends positions as [x, y, z, e]; Klipper's templates see them as x/y/z fields
    const pos = P.toolhead.position;
    if (Array.isArray(pos)) P.toolhead.position = { x: +pos[0] || 0, y: +pos[1] || 0, z: +pos[2] || 0 };
    P.print_stats = Object.assign({ filament_used: 0, print_duration: 0, filename: '' }, P.print_stats, { info: Object.assign({ current_layer: null, total_layer: null }, P.print_stats.info || {}) });
    P.toolhead.estimated_print_time = t;
  }
  return P;
}

// ------------------------------------------------------------------ layout
export const newItem = (type, row, col, extra = {}) => ({ id: uid(), row, col, when: 'always', period: 4, pages: [Object.assign({ type }, extra)] });
export function defaultLayout(extra) {
  const main = { id: 'main', label: 'Status', group: MAIN_GROUP, items: [
    newItem('ext', 0, 0), newItem('fan', 0, 10), newItem('bed', 1, 0), newItem('speed', 1, 10),
    newItem('pbar', 2, 0, { w: 10, pct: true }), newItem('elapsed', 2, 10)] };
  const rot = newItem('filename', 3, 0, { w: 16 }); rot.when = 'printing'; rot.pages.push({ type: 'left' }, { type: 'filz' }); rot.period = 4;
  main.items.push(rot, Object.assign(newItem('status', 3, 0, { w: 16, msg: true }), { when: 'idle' }));
  const pos = { id: 'pos', label: 'Position', group: '__pos_screen', items: [
    newItem('xy', 0, 0), newItem('z', 1, 0), newItem('probe', 2, 0), newItem('mesh', 3, 0), newItem('mcu', 3, 10)] };
  return { v: 1, screens: [main, pos], extra: extra || '' };
}
export const whenSet = w => w === 'printing' ? ['printing'] : w === 'idle' ? ['idle'] : ['printing', 'idle'];
export function overlaps(a, b) {
  if (a.row !== b.row) return false;
  if (!whenSet(a.when).some(x => whenSet(b.when).includes(x))) return false;
  return a.col < b.col + itemW(b) && b.col < a.col + itemW(a);
}
export function freeSpot(screen, w) {
  for (let r = 0; r < ROWS; r++) for (let c = 0; c + w <= COLS; c++) {
    const t = { row: r, col: c, when: 'always', pages: [{ type: 'text', text: 'x'.repeat(w) }] };
    if (!screen.items.some(o => overlaps(t, o))) return [r, c];
  }
  return [0, 0];
}
export const slug = s => '__' + (s.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '') || 'screen');

// ------------------------------------------------------------------ checks
export function check(L) {
  const issues = [];
  const add = (lvl, msg, si, id) => issues.push({ lvl, msg, si, id });
  L.screens.forEach((s, si) => {
    const tag = s.label + ': ';
    for (const it of s.items) {
      const w = itemW(it), name = itemName(it);
      if (it.row < 0 || it.row >= ROWS || it.col < 0 || it.col + w > COLS) add('err', tag + name + ' does not fit on the 16 by 4 screen', si, it.id);
      for (const pg of it.pages) {
        const d = WID[pg.type];
        for (const kind of ['printing', 'idle']) {
          if (!whenSet(it.when).includes(kind)) continue; const P = sampleState(kind);
          if (d.bar) continue; const n = cellsOf(d.prev(P, pg));
          if (n > w && !d.resizable) add('warn', tag + d.label + ' shows ' + n + ' columns in the ' + kind + ' sample but has ' + w + ', so it may run into the next widget', si, it.id);
        }
        if (d.textual && !(pg.text || '').trim()) add('warn', tag + 'a Fixed text widget is empty', si, it.id);
      }
      for (const o of s.items) if (o !== it && o.id > it.id && overlaps(it, o)) add('err', tag + name + ' overlaps ' + itemName(o), si, it.id);
      if (it.pages.some(p => p.type === 'layer')) add('warn', tag + 'Layer needs SET_PRINT_STATS_INFO in the slicer G-code, otherwise it shows L --/--', si, it.id);
    }
    if (s.label.length > 14) add('warn', tag + 'menu name is longer than 14 characters and may be cut off', si, null);
  });
  const groups = L.screens.map(s => s.group); if (new Set(groups).size !== groups.length) add('err', 'Two screens share the same group name. Rename one', 0, null);
  return issues;
}

// ------------------------------------------------------------------ generator
function sectionsFor(screen) {
  const out = [];
  screen.items.forEach((it, ii) => it.pages.forEach((pg, pi) => {
    const d = WID[pg.type];
    const guards = []; if (it.pages.length > 1) guards.push('page == ' + pi);
    if (it.when === 'printing') guards.push('printer.print_stats.state in ("printing", "paused")');
    if (it.when === 'idle') guards.push('printer.print_stats.state not in ("printing", "paused")');
    const secs = d.sections ? d.sections(pg, it.row, it.col) : [{ off: 0, lines: d.tpl(pg) }];
    secs.forEach((sc, si) => {
      const lines = [];
      if (it.pages.length > 1) lines.push('{% set page = (printer.toolhead.estimated_print_time|int // ' + it.period + ') % ' + it.pages.length + ' %}');
      if (guards.length) lines.push('{% if ' + guards.join(' and ') + ' %}');
      lines.push(...sc.lines); if (guards.length) lines.push('{% endif %}');
      out.push({ name: screen.group + ' i' + (ii + 1) + (it.pages.length > 1 ? 'p' + (pi + 1) : '') + '_' + pg.type + (secs.length > 1 ? '_' + (si ? 'bar' : 'txt') : ''), pos: it.row + ', ' + (it.col + sc.off), lines });
    });
  }));
  return out;
}
export function generate(L) {
  const o = [];
  o.push('# Generated by Dial-in (Display page). Edit screens in the designer, not by hand:', '# display_data sections and the Screens menu below are rewritten on every deploy.',
    "# Sections under 'Kept menus' are carried over unchanged.", '# printer.cfg [display] must contain: display_group: ' + MAIN_GROUP, '');
  for (const s of L.screens) {
    o.push('# ---- Screen: ' + s.label + ' (' + s.group + ') ----', '');
    for (const sec of sectionsFor(s)) { o.push('[display_data ' + sec.name + ']', 'position: ' + sec.pos, 'text:'); sec.lines.forEach(l => o.push('  ' + l)); o.push(''); }
  }
  o.push('# ---- Kept menus and other sections ----', '');
  if ((L.extra || '').trim()) o.push(L.extra.trim(), '');
  o.push('# ---- Screens menu (generated) ----', '', '[menu __main __screens]', 'type: list', 'name: Screens', 'index: 2', '');
  L.screens.forEach(s => o.push('[menu __main __screens __' + s.id + ']', 'type: command', 'name: ' + s.label.slice(0, 14), 'gcode: SET_DISPLAY_GROUP GROUP=' + s.group, ''));
  return o.join('\n').replace(/\n{3,}/g, '\n\n').trimEnd() + '\n';
}

// ------------------------------------------------------------------ renderer
function tokens(s) {
  const out = [];
  for (const part of s.split(/(~\w+~)/)) {
    const m = part.match(/^~(\w+)~$/);
    if (m) { const n = m[1]; if (n === 'degrees') out.push({ ch: '°' }); else if (n === 'right_arrow') out.push({ ch: '→' }); else out.push({ icon: n }); }
    else for (const ch of part) out.push({ ch });
  }
  return out;
}
export const cellsOf = s => tokens(s).reduce((a, t) => a + (t.icon ? 2 : 1), 0);

const FAM = '"JetBrains Mono Variable","Cascadia Mono",Consolas,monospace';
let FONT = '14px ' + FAM, charCache = {}, off = null, ox = null;
export function calcFont() {
  const c = document.createElement('canvas').getContext('2d'); c.font = '100px ' + FAM;
  const w = c.measureText('M').width || 55; FONT = (Math.round(800 / w * 10) / 10) + 'px ' + FAM; charCache = {};
}
function charBits(ch) {
  if (charCache[ch]) return charCache[ch];
  if (!off) { off = document.createElement('canvas'); off.width = 8; off.height = 16; ox = off.getContext('2d', { willReadFrequently: true }); }
  ox.clearRect(0, 0, 8, 16); ox.font = FONT; ox.textBaseline = 'alphabetic'; ox.fillStyle = '#000'; ox.fillText(ch, 0, 12.5);
  const d = ox.getImageData(0, 0, 8, 16).data, b = new Uint8Array(128); for (let i = 0; i < 128; i++) b[i] = d[i * 4 + 3] > 100 ? 1 : 0; return (charCache[ch] = b);
}
export const activeItems = (P, screen) => {
  const printing = isPrint(P.print_stats.state);
  return screen.items.filter(it => it.when === 'always' || (it.when === 'printing' && printing) || (it.when === 'idle' && !printing)).sort((a, b) => a.row - b.row || a.col - b.col);
};
const pageOf = (it, P) => it.pages[it.pages.length > 1 ? Math.floor(P.toolhead.estimated_print_time / Math.max(1, it.period)) % it.pages.length : 0];
export const LCD_COLORS = { blue: ['#f2f7ff', '#1f4fa8', 'rgba(6,22,70,.38)', 'rgba(255,255,255,.12)'], green: ['#18240a', '#a4bf45', 'rgba(40,60,10,.16)', 'rgba(0,0,0,.14)'], mono: ['#ebebeb', '#0c0c0d', 'rgba(255,255,255,.05)', 'rgba(255,255,255,.1)'] };
const hex = h => [parseInt(h.slice(1, 3), 16), parseInt(h.slice(3, 5), 16), parseInt(h.slice(5, 7), 16)];

export function paint(canvas, screen, P, glyphs, lcd = 'blue') {
  const BUF = new Uint8Array(128 * 64);
  const putBits = (bits, col, row, w, hgt, mode) => {
    for (let y = 0; y < hgt; y++) for (let x = 0; x < w; x++) {
      if (!bits[y * w + x]) continue;
      const X = col * 8 + x, Y = row * 16 + y; if (X < 0 || X >= 128 || Y < 0 || Y >= 64) continue;
      const i = Y * 128 + X; BUF[i] = mode === 'xor' ? BUF[i] ^ 1 : 1;
    }
  };
  const glyphBits = name => { const g = glyphs[name]; if (!g) return null; const b = new Uint8Array(256); g.forEach((r, y) => { for (let x = 0; x < 16; x++) b[y * 16 + x] = r[x] === '*' ? 1 : 0; }); return b; };
  const drawText = (s, row, col, mode) => {
    let c = col;
    for (const t of tokens(s)) {
      if (t.icon) { const b = glyphBits(t.icon); if (b) putBits(b, c, row, 16, 16, mode); c += 2; }
      else { if (t.ch !== ' ') putBits(charBits(t.ch), c, row, 8, 16, mode); c += 1; }
      if (c >= COLS) break;
    }
  };
  const drawBar = (row, col, w, p) => {
    const x0 = col * 8, x1 = (col + w) * 8 - 1, y0 = row * 16 + 1, y1 = row * 16 + 14;
    for (let x = x0; x <= x1; x++) for (let y = y0; y <= y1; y++) { const edge = x === x0 || x === x1 || y === y0 || y === y1; const fill = x - x0 <= (x1 - x0) * clamp(p, 0, 1); if (edge || fill) BUF[y * 128 + x] = 1; }
  };
  for (const it of activeItems(P, screen)) {
    const pg = pageOf(it, P), d = WID[pg.type];
    if (d.bar) { drawBar(it.row, it.col, wOf(pg), P.display_status.progress); if (pg.pct) drawText(pct(P.display_status.progress, wOf(pg), true), it.row, it.col, 'xor'); }
    else drawText(d.prev(P, pg), it.row, it.col, 'set');
  }
  const [on, offc] = (LCD_COLORS[lcd] || LCD_COLORS.blue).slice(0, 2).map(hex);
  const cx = canvas.getContext('2d'); const img = cx.createImageData(128, 64);
  for (let i = 0; i < 8192; i++) { const c = BUF[i] ? on : offc; img.data[i * 4] = c[0]; img.data[i * 4 + 1] = c[1]; img.data[i * 4 + 2] = c[2]; img.data[i * 4 + 3] = 255; }
  cx.putImageData(img, 0, 0);
}
