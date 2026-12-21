// App-wide state (Svelte 5 runes). Components read `app.*` and call the actions below.
import { api, q, errorText } from './api.js';
import { applyTheme } from './themes.js';
import { display, first, PTYPE, meta } from './engine.js';

export const app = $state({
  ready: false, offline: false,
  printers: [], active: null, slicers: [], prefs: {}, kinds: {}, displayTypes: {}, dataDir: '', version: '', update: null, updating: false,
  slicer: null, slicerLoading: false,
  live: null, firstLayer: null, firstLayerError: '',
  route: parseHash(),
  palette: false, planOpen: false,
  toasts: [], dialog: null, printerEdit: null,
  answers: {},
  plan: [],              // [{key, ptype, value, label, where, current, topic}]
  settingsQuery: '',
});

// ------------------------------------------------------------------ routing
function parseHash() {
  const h = (location.hash || '#/overview').slice(2).split('/');
  return { page: h[0] || 'overview', id: h[1] ? decodeURIComponent(h[1]) : null };
}
export function go(page, id = null) {
  const hash = '#/' + page + (id ? '/' + encodeURIComponent(id) : '');
  if (location.hash !== hash) history.pushState(null, '', hash);
  app.route = { page, id };
  document.querySelector('main')?.scrollTo({ top: 0 });
}
window.addEventListener('popstate', () => { app.route = parseHash(); });

// ------------------------------------------------------------------ selectors
export const printer = () => app.printers.find(p => p.id === app.active) || null;
export const slicerInfo = () => app.slicers.find(s => s.id === printer()?.slicer?.id) || null;
export function env() {
  const p = printer(); const S = app.slicer;
  return {
    config: S?.config || {}, sources: S?.sources || {}, key_types: S?.key_types || {}, native: S?.native || {},
    slicerId: S?.slicer?.id || p?.slicer?.id, slicerName: S?.slicer?.name || 'the slicer',
    checkpoints: S?.checkpoints || [], extruder: p?.extruder || '', firmware: p?.firmware, facts: p?.facts || {},
    firstLayer: firstLayer(), firstLayerGood: p?.first_layer_good || null,
  };
}
export const pendingCheckpoints = () => (app.slicer?.checkpoints || []).filter(c => c.status === 'applied' && !c.outcome);
export const hasServer = () => { const s = printer()?.server; return !!(s && s.type && s.type !== 'none' && s.url); };

// ------------------------------------------------------------------ toasts and dialogs
let toastId = 0;
export function toast(text, kind = 'info', ms = 3200) {
  const id = ++toastId;
  app.toasts.push({ id, text, kind });
  setTimeout(() => { app.toasts = app.toasts.filter(t => t.id !== id); }, ms);
}
// confirm({title, body, ok, cancel, danger, items}) -> Promise<boolean>
export function confirm(opts) {
  return new Promise(resolve => { app.dialog = { ...opts, resolve }; });
}
export function closeDialog(result) {
  const d = app.dialog; app.dialog = null; d?.resolve(result);
}
export async function fail(res, title = "That didn't work") {
  await confirm({ title, body: errorText(res.data, env().slicerName), ok: 'OK', cancel: null });
}

// ------------------------------------------------------------------ boot and loading
export async function boot() {
  const r = await api('/api/bootstrap');
  if (!r.ok) { app.offline = true; app.ready = true; return; }
  const d = r.data;
  Object.assign(app, { printers: d.printers, active: d.active, slicers: d.slicers, prefs: d.prefs, kinds: d.server_kinds, displayTypes: d.display_types, dataDir: d.data_dir, version: d.version, update: d.update });
  cachePrefs();
  applyTheme(app.prefs.theme, app.prefs.density);
  app.plan = loadPlan(app.active);
  app.ready = true;
  if (app.active) { loadSlicer(); pollLive(true); }
  // The server checks for updates in the background at startup; pick up the result.
  setTimeout(refreshUpdate, 6000);
}

// ------------------------------------------------------------------ updates
export async function refreshUpdate() {
  const r = await api('/api/update');
  if (r.ok) app.update = r.data;
}
export async function checkUpdate() {
  app.update = { ...(app.update || {}), checking: true };
  const r = await api('/api/update/check', {});
  if (r.ok) app.update = r.data; else { await refreshUpdate(); fail(r, "Couldn't check for updates"); }
  return app.update;
}
export async function setUpdatePrefs(body) {
  const r = await api('/api/update/prefs', body);
  if (r.ok) app.update = r.data; else fail(r);
}
export async function installUpdate() {
  const u = app.update;
  const ok = await confirm({ title: `Update to ${u.latest.version}?`, body: 'Dial-in downloads the update, checks it, installs it and reopens. Your printers, history and backups are kept. This takes under a minute.', ok: 'Update now' });
  if (!ok) return;
  app.updating = true;
  const poll = setInterval(refreshUpdate, 700);
  const r = await api('/api/update/install', {});
  clearInterval(poll);
  if (!r.ok) { app.updating = false; await refreshUpdate(); return fail(r, "Couldn't update"); }
  app.update = r.data;
  // This copy now exits; the new version opens its own window.
  setTimeout(() => { try { window.close(); } catch { /* not allowed */ } }, 4000);
}

export async function reloadPrinters() {
  const r = await api('/api/bootstrap');
  if (r.ok) Object.assign(app, { printers: r.data.printers, active: r.data.active, slicers: r.data.slicers });
}

export async function loadSlicer(reload = false) {
  if (!app.active) return;
  app.slicerLoading = true;
  const r = reload ? await api('/api/slicer/reload', { printer: app.active }) : await api(q('/api/slicer', { printer: app.active }));
  app.slicerLoading = false;
  if (r.ok) {
    app.slicer = r.data;
    for (const p of app.plan) p.current = r.data.config?.[p.key];
  } else app.slicer = { found: false, error: errorText(r.data) };
}

export async function switchPrinter(id) {
  if (id === app.active) return;
  await api('/api/printers/activate', { id });
  app.active = id; app.slicer = null; app.live = null; app.firstLayer = null; app.firstLayerError = ''; app.plan = loadPlan(id); app.answers = {};
  firstLayerAt = 0;
  loadSlicer(); pollLive(true);
}

// ------------------------------------------------------------------ first layer (Z offset, mesh)
let firstLayerAt = 0;
export async function loadFirstLayer() {
  const p = printer();
  if (p?.server?.type !== 'moonraker' || !p.server.url) { app.firstLayer = null; return; }
  firstLayerAt = Date.now();
  const r = await api(q('/api/printer/first_layer', { printer: p.id }));
  if (p.id !== app.active) return;
  app.firstLayer = r.ok ? r.data : null;
  app.firstLayerError = r.ok ? '' : errorText(r.data);
}
// The last full reading, with the live offset and state kept current by the status poll
export function firstLayer() {
  const f = app.firstLayer, s = app.live?.connected ? app.live.status : null;
  return f?.supported && s ? { ...f, live: s.z_offset ?? f.live, state: s.state } : f;
}
export async function markFirstLayer() {
  const r = await api('/api/printer/first_layer_good', { printer: app.active });
  if (!r.ok) return fail(r, "Couldn't read the Z offset");
  const i = app.printers.findIndex(p => p.id === r.data.id);
  if (i >= 0) app.printers[i] = r.data;
  await loadFirstLayer();
  toast('Saved as your good first layer.', 'good');
}

// ------------------------------------------------------------------ live status
let liveTimer = null;
export async function pollLive(now = false) {
  clearTimeout(liveTimer);
  if (now || !document.hidden) {
    const id = app.active;
    if (id) {
      const r = await api(q('/api/live', { printer: id }));
      if (id === app.active) app.live = r.ok ? r.data : { connected: false, configured: true, error: errorText(r.data) };
    }
  }
  const printing = ['printing', 'paused'].includes(app.live?.status?.state);
  if (app.live?.connected && Date.now() - firstLayerAt > 120000) loadFirstLayer();
  liveTimer = setTimeout(pollLive, app.live?.connected ? (printing ? 2500 : 5000) : 15000);
}

// keep the server alive (it quits soon after the window closes) and track whether the slicer is open
async function ping() {
  const r = await api(q('/api/ping', { printer: app.active }));
  if (r.ok && app.slicer && r.data.slicer_running !== undefined) app.slicer.running = r.data.slicer_running;
  app.offline = !r.ok;
}
setInterval(ping, 6000);
// Browsers slow down timers in minimized and hidden windows, so check in as soon as the window is back
document.addEventListener('visibilitychange', () => { if (!document.hidden) ping(); });
// Tell the server the window is closing (or reloading). It quits shortly after, unless the page comes back.
window.addEventListener('pagehide', () => { try { navigator.sendBeacon('/api/bye'); } catch { /* nothing to do */ } });

// reload presets when the window regains focus, e.g. after editing them in the slicer
let lastFocus = 0;
window.addEventListener('focus', () => {
  if (app.ready && app.active && !app.dialog && Date.now() - lastFocus > 4000) { lastFocus = Date.now(); loadSlicer(true); }
});

// ------------------------------------------------------------------ prefs
function cachePrefs() {
  try { localStorage.setItem('dialin-prefs', JSON.stringify({ theme: app.prefs.theme, density: app.prefs.density, lcd: app.prefs.lcd })); } catch { /* private mode */ }
}
export async function setPref(k, v) {
  app.prefs[k] = v;
  cachePrefs();
  if (k === 'theme' || k === 'density') applyTheme(app.prefs.theme, app.prefs.density);
  await api('/api/prefs', { [k]: v });
}

// ------------------------------------------------------------------ change plan
// The plan is kept per printer in the window's storage, so it survives a restart.
const planKey = id => 'dialin.plan.' + id;
function loadPlan(id) {
  try { return (id && JSON.parse(localStorage.getItem(planKey(id)) || '[]')) || []; } catch { return []; }
}
$effect.root(() => {
  $effect(() => {
    const id = app.active, json = JSON.stringify(app.plan);
    if (!id || !app.ready) return;
    try { app.plan.length ? localStorage.setItem(planKey(id), json) : localStorage.removeItem(planKey(id)); } catch { /* storage full or off */ }
  });
});
export function planAdd(row, value) {
  const e = env();
  const m = row.m || meta(e, row.key);
  const ptype = PTYPE[m.t] || e.sources[row.key]?.type || 'process';
  const item = { key: row.key, ptype, value: String(value ?? row.sugg), label: m.label, where: m.where, current: e.config[row.key], topic: row.topic };
  const i = app.plan.findIndex(p => p.key === row.key);
  if (i >= 0) app.plan[i] = item; else app.plan.push(item);
}
export const planRemove = key => { app.plan = app.plan.filter(p => p.key !== key); };
export const planHas = key => app.plan.some(p => p.key === key);
export const planGet = key => app.plan.find(p => p.key === key);

export function planText() {
  const e = env();
  return ['Dial-in changes', ...app.plan.map(p => `- ${p.label} (${p.where || p.key}): ${display(e, p.key, p.current)} → ${display(e, p.key, p.value)}`)].join('\n');
}

export async function applyPlan(title) {
  const e = env(); const S = app.slicer;
  if (S?.running) return confirm({ title: `Close ${e.slicerName} first`, body: `${e.slicerName} keeps presets in memory and would overwrite these changes when it closes. Close it, then apply. Your plan stays here.`, ok: 'OK', cancel: null });
  const items = [...app.plan];
  const topic = items[0]?.topic;
  const ok = await confirm({
    title: `Apply ${items.length} change${items.length > 1 ? 's' : ''} to ${e.slicerName}?`,
    body: 'A backup is saved first. You can revert this checkpoint any time from History.',
    items: items.map(i => ({ label: i.label, from: display(e, i.key, i.current), to: display(e, i.key, i.value), sub: `${S.presets?.[i.ptype]?.name || ''}` })),
    ok: 'Apply', cancel: 'Cancel',
  });
  if (!ok) return;
  const res = await api('/api/apply', {
    printer: app.active, title: title || 'Changes', topic, answers: app.answers[topic] || {},
    changes: items.map(i => ({ key: i.key, ptype: i.ptype, value: i.value, label: i.label, shown_before: display(e, i.key, i.current), shown_after: display(e, i.key, i.value) })),
  });
  if (!res.ok) return fail(res, "Couldn't apply");
  app.plan = []; app.planOpen = false;
  await loadSlicer(true);
  toast(`Applied. Reslice in ${e.slicerName} and print a test, then rate it.`, 'good', 5000);
}

// ------------------------------------------------------------------ checkpoints
export async function setOutcome(cp, outcome) {
  const r = await api('/api/outcome', { id: cp.id, outcome });
  if (!r.ok) return fail(r);
  await loadSlicer(false);
  if (outcome === 'worse' || outcome === 'same') {
    const go2 = await confirm({
      title: outcome === 'worse' ? 'Revert these changes?' : 'Revert, then try something else?',
      body: `${outcome === 'worse' ? 'This checkpoint made things worse.' : "This checkpoint didn't change anything."} Reverting puts the settings back exactly as they were. These changes are marked as tried, so they won't be suggested again for this problem.`,
      ok: 'Revert', cancel: 'Keep for now',
    });
    if (go2) await revert(cp);
  } else toast(outcome === 'fixed' ? 'Marked as fixed.' : 'Kept. Suggestions now start from the new values.', 'good', 4000);
}

export async function revert(cp, force = false) {
  const e = env();
  if (app.slicer?.running) return confirm({ title: `Close ${e.slicerName} first`, body: `Close ${e.slicerName}, then revert, so it doesn't overwrite the restored values.`, ok: 'OK', cancel: null });
  const r = await api('/api/revert', { id: cp.id, force });
  if (r.status === 409 && r.data.error === 'conflict') {
    const go2 = await confirm({
      title: 'Changed since this checkpoint', danger: true,
      body: 'These settings were edited after the checkpoint was applied (in the slicer or by a later checkpoint). Reverting overwrites them.',
      items: r.data.conflicts.map(x => ({ label: x.label || x.key, from: String(first(x.now) ?? 'inherited'), to: String(first(x.expected)) , sub: 'now → expected' })),
      ok: 'Revert anyway', cancel: 'Cancel',
    });
    if (go2) return revert(cp, true);
    return;
  }
  if (!r.ok) return fail(r, "Couldn't revert");
  await loadSlicer(true);
  toast(`Reverted. Reopen ${e.slicerName} to load the restored values.`, 'good', 4500);
}

// ------------------------------------------------------------------ printer facts
export async function refreshFacts(silent = false) {
  const r = await api('/api/printers/refresh', { printer: app.active });
  if (r.ok) {
    const i = app.printers.findIndex(p => p.id === r.data.id);
    if (i >= 0) app.printers[i] = r.data;
    if (!silent) toast('Printer details updated from the print server.', 'good');
  } else if (!silent) fail(r, "Couldn't read the printer");
}
