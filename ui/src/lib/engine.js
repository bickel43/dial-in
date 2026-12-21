// Suggestion engine. Pure functions over an `env`:
//   { config, sources, key_types, native, slicerId, slicerName, checkpoints, extruder, firmware, facts }
// Keys are canonical (OrcaSlicer names); each slicer adapter maps them to its own.
import { SETTINGS, FILAMENT_OVERRIDES, TOPICS, HEALTH } from './kb.js';
import { printerFindings, signed } from './firstlayer.js';

export { SETTINGS, TOPICS };
export const PTYPE = { p: 'process', f: 'filament', m: 'machine' };
const SEV = { slight: 0.5, moderate: 1, severe: 1.6 };
const ORCA_LIKE = new Set(['orca', 'bambu']);

export const first = v => (Array.isArray(v) ? v[0] : v);

export function parse(v) {
  v = first(v);
  if (v === undefined || v === null || v === 'nil') return { num: null, pct: false, str: v ?? '' };
  const s = String(v);
  const m = s.match(/^\s*(-?\d+(?:\.\d+)?)\s*(%?)\s*$/);
  if (m) return { num: parseFloat(m[1]), pct: m[2] === '%', str: s };
  return { num: null, pct: false, str: s };
}
export function roundTo(x, step) {
  if (!step) step = Math.abs(x) >= 20 ? 1 : 0.01;
  const r = Math.round(x / step) * step;
  const dec = (String(step).split('.')[1] || '').length;
  return +r.toFixed(dec);
}
export const fmtNum = n => (Math.round(n * 1000) / 1000).toString();

export function available(env, key) {
  if (!env?.config || !(key in env.config)) return false;
  return ORCA_LIKE.has(env.slicerId) || !!env.native?.[key];
}

export function meta(env, key) {
  const m = SETTINGS[key];
  const t = env.sources?.[key]?.type || env.key_types?.[key];
  const base = m || { label: key, where: '', t: t === 'filament' ? 'f' : t === 'machine' ? 'm' : 'p', unit: '' };
  if (!ORCA_LIKE.has(env.slicerId)) {
    const nk = env.native?.[key];
    return { ...base, where: nk ? `${env.slicerName} setting: ${nk}` : env.slicerName };
  }
  return base;
}

export function display(env, key, v) {
  const m = meta(env, key);
  const s = first(v);
  if (s === undefined || s === null) return '—';
  if (s === 'nil') return 'not set';
  if (m.unit === 'bool') return s === '1' || s === 'True' || s === 'true' ? 'On' : 'Off';
  const p = parse(s);
  if (p.num !== null) return fmtNum(p.num) + (p.pct ? '%' : m.unit && m.unit !== '%' ? ' ' + m.unit : m.unit === '%' ? '%' : '');
  return String(s).replace(/_/g, ' ');
}

export function srcLabel(env, key) {
  const s = env.sources?.[key];
  if (!s) return '';
  if (s.default) return `${env.slicerName} default`;
  return s.user ? 'your preset' : 'base profile';
}

export function filamentKind(env) {
  const raw = String(first(env.config?.filament_type) || 'PLA').toUpperCase();
  return ['PLA', 'PETG', 'ABS', 'ASA', 'TPU', 'PA', 'PC'].find(k => raw.startsWith(k === 'PETG' ? 'PET' : k)) || raw;
}

// ------------------------------------------------------------------ rule context
export function makeCtx(env, topicId, answers = {}) {
  const C = env.config || {};
  const missing = new Set();
  const has = k => k in C;
  const n = k => { if (!has(k)) missing.add(k); return parse(C[k]).num ?? 0; };
  const s = k => { if (!has(k)) missing.add(k); const v = first(C[k]); return v === undefined ? '' : String(v); };
  const ft = filamentKind(env);
  const retrKey = FILAMENT_OVERRIDES.retraction_length;
  const retr = parse(C[retrKey] !== undefined && first(C[retrKey]) !== 'nil' ? C[retrKey] : C.retraction_length).num ?? 0;
  // Stock profiles often say "Direct Drive" even on Bowden printers, so unless you've said, guess from retraction.
  const extruder = env.extruder || (String(first(C.extruder_type) || '').toLowerCase().includes('bowden') || retr >= 3 ? 'bowden' : 'direct');
  const nozzle = parse(C.nozzle_diameter).num || 0.4;
  const lh = parse(C.layer_height).num || 0.2;
  const lw = k => {
    const p = parse(C[k]);
    if (!p.num) { const d = parse(C.line_width); if (!d.num) return nozzle * 1.125; return d.pct ? nozzle * d.num / 100 : d.num; }
    return p.pct ? nozzle * p.num / 100 : p.num;
  };
  const area = (w, h) => h * (w - h + Math.PI * h / 4);
  const ans = answers[topicId] || {};
  const ctx = {
    C, n, s, ft, nozzle, lw, has, missing,
    b: k => { const v = s(k).toLowerCase(); return v === '1' || v === 'true'; },
    list: k => (Array.isArray(C[k]) ? C[k] : [C[k]]),
    a: q => ans[q] ?? (TOPICS.find(t => t.id === topicId)?.questions || []).find(x => x.id === q)?.def,
    bowden: extruder === 'bowden',
    extruderKnown: !!env.extruder,
    klipper: String(first(C.gcode_flavor) || '') === 'klipper' || env.firmware === 'klipper',
    rk: base => { const f = FILAMENT_OVERRIDES[base]; return f && C[f] !== undefined && first(C[f]) !== 'nil' ? f : base; },
    maxAcc: () => Math.min(...['machine_max_acceleration_extruding', 'machine_max_acceleration_x', 'machine_max_acceleration_y'].map(k => parse(C[k]).num ?? 0).filter(v => v > 0)) || 0,
    maxTravelAcc: () => parse(C.machine_max_acceleration_travel).num ?? 0,
    bedKey: initial => {
      const map = { 'High Temp Plate': 'hot_plate_temp', 'Textured PEI Plate': 'textured_plate_temp', 'Cool Plate': 'cool_plate_temp', 'Engineering Plate': 'eng_plate_temp', 'Textured Cool Plate': 'textured_cool_plate_temp', 'Supertack Plate': 'supertack_plate_temp' };
      return (map[first(C.curr_bed_type)] || 'hot_plate_temp') + (initial ? '_initial_layer' : '');
    },
    coolingFor: () => ({ PLA: { min: 100, max: 100 }, PETG: { min: 30, max: 60 }, ABS: { min: 0, max: 30 }, ASA: { min: 0, max: 30 }, TPU: { min: 50, max: 100 }, PA: { min: 0, max: 30 }, PC: { min: 0, max: 30 } }[ft] || { min: 100, max: 100 }),
    speedCap: lwKey => n('filament_max_volumetric_speed') / area(lw(lwKey), lh),
    flows: () => [
      ['Outer wall', 'outer_wall_speed', 'outer_wall_line_width'], ['Inner wall', 'inner_wall_speed', 'inner_wall_line_width'],
      ['Sparse infill', 'sparse_infill_speed', 'sparse_infill_line_width'], ['Internal solid infill', 'internal_solid_infill_speed', 'internal_solid_infill_line_width'],
      ['Top surface', 'top_surface_speed', 'top_surface_line_width'], ['Gap infill', 'gap_infill_speed', 'line_width'],
    ].filter(([, sk]) => has(sk))
      .map(([label, sk, lk]) => ({ label, speedKey: sk, lwKey: lk, speed: n(sk), width: lw(lk), flow: n(sk) * area(lw(lk), lh) }))
      .concat(has('initial_layer_speed') ? [{ label: 'First layer', speedKey: 'initial_layer_speed', lwKey: 'initial_layer_line_width', speed: n('initial_layer_speed'), width: lw('initial_layer_line_width'), flow: n('initial_layer_speed') * area(lw('initial_layer_line_width'), parse(C.initial_layer_print_height).num || lh) }] : []),
  };
  ctx.topFlow = () => ctx.flows().reduce((a, b) => (b.flow > (a?.flow ?? -1) ? b : a), null);
  ctx.sev = SEV[ctx.a('sev')] ?? 1;
  return ctx;
}
const val = (x, c) => (typeof x === 'function' ? x(c) : x);

function triedFor(env, topicId) {
  const out = {};
  for (const cp of env.checkpoints || []) {
    if (cp.topic !== topicId || !['worse', 'same'].includes(cp.outcome)) continue;
    for (const ch of cp.changes) if (!out[ch.key]) out[ch.key] = { after: ch.shown_after ?? first(ch.after), before: ch.shown_before ?? first(ch.before), rawAfter: first(ch.after), outcome: cp.outcome };
  }
  return out;
}

export function recommendations(env, topic, answers) {
  const c = makeCtx(env, topic.id, answers);
  const rows = [];
  const seen = new Set();
  const tried = triedFor(env, topic.id);
  for (const a of topic.actions || []) {
    let key, cond;
    try { cond = a.when ? a.when(c) : true; key = val(a.k, c); } catch { continue; }
    if (!cond || !key || seen.has(key)) continue;
    const m = meta(env, key);
    if (!available(env, key)) {
      seen.add(key);
      rows.push({ key, m, curRaw: undefined, cur: parse(undefined), sugg: '', changed: false, unavailable: true, why: val(a.why, c), alt: `Not a setting Dial-in can change in ${env.slicerName}`, topic: topic.id });
      continue;
    }
    const curRaw = env.config[key];
    const cur = parse(curRaw);
    let sugg; let changed = true;
    try {
      const v = val(a.v, c);
      const scale = a.scale === false || !(topic.questions || []).some(q => q.id === 'sev') ? 1 : c.sev;
      if (a.op === 'set') {
        sugg = typeof v === 'number' ? { num: v, pct: cur.pct } : { str: String(v) };
      } else if (cur.num === null) {
        continue;
      } else {
        let x = a.op === 'mul' ? cur.num * (1 + (v - 1) * scale) : cur.num + v * scale;
        const lo = val(a.min, c) ?? m.min; const hi = val(a.max, c) ?? m.max;
        if (lo !== null && lo !== undefined && x < lo) x = Math.min(lo, cur.num < lo ? cur.num : lo);
        if (hi !== null && hi !== undefined && x > hi) x = Math.max(hi, cur.num > hi ? cur.num : hi);
        sugg = { num: x, pct: cur.pct };
      }
      if (sugg.num !== undefined) {
        sugg.num = roundTo(sugg.num, m.unit === '%' && cur.pct ? 1 : m.step);
        sugg.str = fmtNum(sugg.num) + (sugg.pct ? '%' : '');
        changed = cur.num === null || Math.abs(sugg.num - cur.num) > 1e-9;
      } else {
        changed = sugg.str !== cur.str;
      }
    } catch { continue; }
    seen.add(key);
    let alt = a.alt;
    const t = tried[key];
    if (t && changed) {
      // Don't re-suggest a change already tried in the same direction that didn't help
      const tb = parseFloat(t.before), ta = parseFloat(t.after);
      const sameDir = !isNaN(tb) && !isNaN(ta) && cur.num !== null && sugg.num !== undefined
        ? Math.sign(ta - tb) === Math.sign(sugg.num - cur.num)
        : String(t.rawAfter) === String(sugg.str);
      if (sameDir) { changed = false; alt = `Already tried (${t.before} → ${t.after}): ${t.outcome === 'worse' ? 'made it worse' : 'no change'}. Try the others.`; }
    }
    rows.push({ key, m, curRaw, cur, sugg: sugg.str, changed, why: val(a.why, c), alt, tried: changed ? t : null, topic: topic.id });
  }
  return rows;
}

export function topicNotes(env, topic, answers) {
  const c = makeCtx(env, topic.id, answers);
  try { return (topic.notes ? topic.notes(c) : []).filter(Boolean); } catch { return []; }
}

// ------------------------------------------------------------------ health
const ACCEL_KEYS = ['default_acceleration', 'outer_wall_acceleration', 'inner_wall_acceleration', 'top_surface_acceleration', 'sparse_infill_acceleration', 'internal_solid_infill_acceleration', 'initial_layer_acceleration', 'travel_acceleration'];

export function health(env) {
  const out = [];
  for (const h of HEALTH) {
    const c = makeCtx(env, 'health');
    let f = null;
    try { f = h(c); } catch { f = null; }
    // A check that relied on a setting this slicer doesn't have would be guessing: drop it.
    if (f && !c.missing.size) out.push(f);
  }
  const facts = env.facts || {};
  // On Klipper the slicer's machine limits only apply if the slicer writes them into the G-code
  if (facts.max_accel && String(first(env.config.emit_machine_limits_to_gcode)) === '0') {
    const slicerLimit = ['Accelerations above your printer limit', 'Travel acceleration above the machine limit', 'Travel speed above the machine limit'];
    for (let i = out.length - 1; i >= 0; i--) if (slicerLimit.includes(out[i].title)) out.splice(i, 1);
  }
  // Cross-check the slicer against what the printer's firmware actually allows
  if (facts.max_accel) {
    const over = ACCEL_KEYS.filter(k => available(env, k) && (parse(env.config[k]).num ?? 0) > facts.max_accel);
    if (over.length) out.unshift({
      level: 'warn', title: 'Slicer accelerations above the printer limit',
      detail: `${over.map(k => SETTINGS[k]?.label || k).join(', ')} ask for more than Klipper's max_accel (${facts.max_accel} mm/s²). Klipper caps them, so time estimates are off and the values do nothing.`,
      fix: over.map(k => ({ k, v: facts.max_accel })), topic: 'g_accel', source: 'printer',
    });
  }
  if (facts.pressure_advance) {
    const i = out.findIndex(f => f.title.startsWith('Pressure advance is off'));
    if (i >= 0) out.splice(i, 1);
  }
  if (facts.max_velocity && available(env, 'travel_speed') && (parse(env.config.travel_speed).num ?? 0) > facts.max_velocity) {
    out.unshift({ level: 'warn', title: 'Travel speed above the printer limit', detail: `Travel speed ${first(env.config.travel_speed)} mm/s is above Klipper's max_velocity (${facts.max_velocity}).`, fix: [{ k: 'travel_speed', v: facts.max_velocity }], topic: 'g_speed', source: 'printer' });
  }
  const extraZ = parse(env.config.z_offset).num;
  if (extraZ) out.push({ level: 'info', title: 'The slicer adds its own Z offset', detail: `The printer preset's Z offset is ${signed(extraZ)} mm, on top of the one saved on the printer. It's easier to keep track of in one place: set it to 0 here and tune it on the printer.`, topic: 'g_first_layer' });
  return byLevel(out);
}
const byLevel = list => list.sort((a, b) => (a.level === 'warn' ? 0 : 1) - (b.level === 'warn' ? 0 : 1));

// Slicer checks plus the printer's own: Z offset and bed mesh, which no slicer can see
export function findings(env, slicerFound) {
  return byLevel([...printerFindings(env.firstLayer, env.firstLayerGood), ...(slicerFound ? health(env) : [])]);
}
