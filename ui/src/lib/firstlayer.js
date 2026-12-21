// Nozzle height on the first layer, from what the printer reports. Pure functions.
//
// `fl` is /api/printer/first_layer: { supported, source, section, saved, live, pending, pending_items, homed, state, mesh }
// `good` is the same kind of reading, saved when the user said "this first layer is good".
//
// Signs (Klipper): a bigger saved offset puts the nozzle closer to the bed; a bigger live offset
// puts it farther away. An offset means nothing by itself, since it depends on how the probe is
// mounted. Only the change from a known good first layer does.

const TOL = 0.03;      // mm; smaller changes are within what probing varies by
const MAX_STEP = 0.05; // mm; never suggest moving more than this at once

const r3 = x => Math.round(x * 1000) / 1000 || 0;
export const mm = x => (x === null || x === undefined ? '—' : r3(x).toFixed(3));
export const signed = x => (r3(x) > 0 ? '+' : '') + mm(x);
const busy = fl => ['printing', 'paused'].includes(fl?.state);

// How much farther from the bed the nozzle is than on the known good first layer (negative: closer).
export function drift(fl, good) {
  if (!fl?.supported || !good || fl.live == null || good.live == null) return null;
  if (fl.source !== good.source || fl.section !== good.section || (fl.saved == null) !== (good.saved == null)) return null;
  return r3((fl.live - (fl.saved ?? 0)) - (good.live - (good.saved ?? 0)));
}

// The good print had a live offset that was never saved, and it's gone now (Klipper restarted).
function lostLive(fl, good) {
  return Math.abs(good.live) >= 0.005 && Math.abs(fl.live) < 0.005 && Math.abs((fl.saved ?? 0) - (good.saved ?? 0)) < 0.005;
}

// Klipper commands that make the live offset permanent
export function saveCommands(fl) {
  if (fl?.source === 'probe') return ['Z_OFFSET_APPLY_PROBE', 'SAVE_CONFIG'];
  if (fl?.source === 'endstop') return ['Z_OFFSET_APPLY_ENDSTOP', 'SAVE_CONFIG'];
  return null;
}

export function printerFindings(fl, good) {
  if (!fl?.supported) return [];
  const out = [];
  const add = (level, title, detail, topic = 'first_layer_adhesion') => out.push({ level, title, detail, topic, source: 'z' });
  const d = drift(fl, good);
  if (d !== null && Math.abs(d) >= TOL) {
    if (lostLive(fl, good) && !busy(fl)) {
      add('info', 'Your good Z offset was never saved', `Your last good first layer used a live offset of ${signed(good.live)} mm, and it isn't active now. Unless your start G-code sets it, the next print starts ${mm(Math.abs(d))} mm too ${d > 0 ? 'high' : 'low'}.`);
    } else if (d > 0) {
      add('warn', 'Nozzle farther away than last good', `The Z offset puts it ${mm(d)} mm farther away than when you marked the first layer as good. Prints may not stick.`);
    } else {
      add('warn', 'Nozzle closer than last good', `The Z offset puts it ${mm(-d)} mm closer than when you marked the first layer as good. Watch for a rough first layer, elephant's foot, or the nozzle scraping the bed.`, 'elephant_foot');
    }
  }
  if (Math.abs(fl.live ?? 0) >= 0.005 && !out.length) {
    const save = saveCommands(fl);
    add('info', 'Z offset not saved', `A live Z offset of ${signed(fl.live)} mm is active. It's lost when Klipper restarts, unless your start G-code sets it.${save ? ` If the first layer looks good, run ${save.join(', then ')} once the print is finished.` : ''}`, 'g_first_layer');
  }
  if (fl.pending) {
    add('info', 'Klipper has changes waiting for SAVE_CONFIG', `${fl.pending_items?.length ? `Unsaved: ${fl.pending_items.join(', ')}. ` : ''}They're lost at the next restart. SAVE_CONFIG restarts Klipper, so run it only when no print is running.`, 'g_first_layer');
  }
  const m = fl.mesh || {};
  if (m.configured && !m.loaded && busy(fl)) {
    add('warn', 'Printing without a bed mesh', 'Your printer has a bed mesh set up, but none is loaded for this print, so high and low spots aren\'t corrected. Load one in your start G-code after homing (BED_MESH_PROFILE LOAD=name).');
  }
  if (m.at_home != null && Math.abs(m.at_home) >= 0.05) {
    add('warn', 'The bed mesh shifts your Z offset', `Where Z is homed, the mesh reads ${signed(m.at_home)} mm instead of about 0, so it moves the whole first layer ${m.at_home > 0 ? 'up' : 'down'} by that much. Run a new mesh, with zero_reference_position in [bed_mesh] set to the point the probe touches when homing.`);
  }
  if (m.range != null && m.range >= 0.3) {
    add(m.range >= 0.5 ? 'warn' : 'info', 'Uneven bed', `The mesh varies by ${mm(m.range)} mm from lowest to highest. The mesh corrects most of it, but if parts stick in some places and not others, level the bed (SCREWS_TILT_CALCULATE helps) and make a new mesh.`);
  }
  return out;
}

// What to do with the nozzle height, from what the first-layer lines look like.
// Returns { move: mm (negative = closer), text, back } where move is 0 when it should stay put.
export function heightAdvice(fl, good, lines, sev = 1) {
  const d = drift(fl, good);
  const off = d !== null && Math.abs(d) >= TOL ? d : 0;
  const step = Math.min(MAX_STEP, Math.max(0.01, Math.round(0.03 * sev * 100) / 100));
  if (lines === 'high') return { move: -step, back: off > 0 ? off : 0, text: 'Round lines with gaps mean the nozzle is too far from the bed. Lower it a little.' };
  if (lines === 'low') return { move: step, back: off < 0 ? off : 0, text: 'Rough, ridged or scraped lines mean the nozzle is too close. Raise it a little. Too close can also stop plastic sticking, because it has nowhere to go.' };
  if (lines === 'good') return { move: 0, back: 0, text: 'Flat, joined lines mean the height is right. Leave the Z offset alone, and look at a clean bed, temperature and speed.' };
  if (off) return { move: -Math.sign(off) * Math.min(MAX_STEP, Math.abs(off)), back: off, text: `The nozzle is ${mm(Math.abs(off))} mm ${off > 0 ? 'farther from' : 'closer to'} the bed than on your last good first layer. Move back toward it.` };
  return { move: 0, back: 0, text: 'Look at the first-layer lines, then answer the question above. Too high and too low can both stop a print sticking, and the fix is opposite.' };
}

export function moveCommand(move, firmware, homed = true) {
  if (!move || !['klipper', 'marlin'].includes(firmware)) return null;
  if (firmware === 'marlin') return `M290 Z${signed(move).replace(/0$/, '')}`;
  return `SET_GCODE_OFFSET Z_ADJUST=${signed(move).replace(/0$/, '')}${homed ? ' MOVE=1' : ''}`;
}
