<script>
  import { onMount, onDestroy } from 'svelte';
  import { app, printer, confirm, toast, setPref } from '../lib/state.svelte.js';
  import { api, q, errorText } from '../lib/api.js';
  import * as L from '../lib/lcd.js';
  import { Undo2, Redo2, Plus, Trash2, Copy, Upload, RefreshCw, CircleCheck, TriangleAlert, CircleX, Search, Grid3x3, LoaderCircle } from '@lucide/svelte';

  const p = $derived(printer());
  let layout = $state(null);
  let glyphs = $state({});
  let selScreen = $state(0);
  let selItem = $state(null);
  let mode = $state('printing');
  let liveData = $state(null);
  let liveErr = $state('');
  let guides = $state(true);
  let tick = $state(0);
  let S = $state(4);
  let tab = $state('issues');
  let palFilter = $state('');
  let canvas = $state();
  let stageWrap = $state();
  let deploying = $state(false);
  const lcd = $derived(app.prefs.lcd || 'blue');
  const [lcdOn, lcdOff, lcdGrid, lcdGuide] = $derived(L.LCD_COLORS[lcd] || L.LCD_COLORS.blue);

  // ------------------------------------------------ load
  let defaultExtra = '';
  onMount(async () => {
    L.calcFont();
    document.fonts?.ready.then(() => { L.calcFont(); tick++; });
    const [g, lay] = await Promise.all([api('/api/display/glyphs'), api(q('/api/display/layout', { printer: app.active }))]);
    glyphs = g.ok ? g.data : {};
    defaultExtra = lay.data?.default_extra || '';
    layout = lay.ok && lay.data.layout?.screens?.length ? lay.data.layout : L.defaultLayout(defaultExtra);
    snap();
  });
  const timer = setInterval(() => { if (!document.hidden) tick++; }, 500);
  let liveTimer = null;
  onDestroy(() => { clearInterval(timer); clearInterval(liveTimer); clearTimeout(saveTimer); });

  // ------------------------------------------------ history and saving
  let hist = $state([]), hp = $state(-1);
  let saveTimer = null;
  function snap() {
    const s = JSON.stringify($state.snapshot(layout));
    if (hist[hp] === s) return;
    hist = [...hist.slice(0, hp + 1), s].slice(-100); hp = hist.length - 1;
  }
  function queueSave() { clearTimeout(saveTimer); saveTimer = setTimeout(() => api('/api/display/layout', { printer: app.active, layout: $state.snapshot(layout) }), 500); }
  function changed() { snap(); queueSave(); }
  function goHist(i) { if (i < 0 || i >= hist.length) return; hp = i; layout = JSON.parse(hist[hp]); selScreen = L.clamp(selScreen, 0, layout.screens.length - 1); if (!scr()?.items.find(x => x.id === selItem)) selItem = null; queueSave(); }
  const undo = () => goHist(hp - 1), redo = () => goHist(hp + 1);

  // ------------------------------------------------ derived
  const scr = () => layout?.screens[selScreen];
  const item = $derived(layout && selItem ? layout.screens[selScreen]?.items.find(i => i.id === selItem) : null);
  const issues = $derived(layout ? L.check(layout) : []);
  const bad = $derived(new Set(issues.filter(i => i.lvl === 'err' && i.si === selScreen).map(i => i.id)));
  const nErr = $derived(issues.filter(i => i.lvl === 'err').length);
  const cfg = $derived(layout ? L.generate(layout) : '');
  const printing = $derived(['printing', 'paused'].includes(app.live?.status?.state));

  // repaint whenever anything that affects the picture changes
  $effect(() => {
    if (!canvas || !layout) return;
    JSON.stringify(layout.screens[selScreen]); tick; lcd; mode; liveData; glyphs;
    L.paint(canvas, layout.screens[selScreen], L.sampleState(mode, liveData), glyphs, lcd);
  });
  $effect(() => {
    if (!stageWrap) return;
    const ro = new ResizeObserver(() => { S = L.clamp(Math.floor((stageWrap.clientWidth - 96) / 128), 2, 7); });
    ro.observe(stageWrap); return () => ro.disconnect();
  });
  $effect(() => {
    clearInterval(liveTimer); liveErr = '';
    if (mode !== 'live') { liveData = null; return; }
    const poll = async () => { const r = await api(q('/api/display/live', { printer: app.active })); if (r.ok) { liveData = r.data.status; liveErr = ''; } else liveErr = errorText(r.data); };
    poll(); liveTimer = setInterval(poll, 5000);
  });

  // ------------------------------------------------ editing
  function addWidget(type) {
    const it = L.newItem(type, 0, 0); it.pages[0] = L.defaultPage(type);
    const [r, c] = L.freeSpot(scr(), L.itemW(it)); it.row = r; it.col = c;
    scr().items.push(it); selItem = it.id; changed();
  }
  function removeItem(it) { scr().items = scr().items.filter(o => o.id !== it.id); selItem = null; changed(); }
  function nudge(e, it) {
    const d = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [-1, 0], ArrowDown: [1, 0] }[e.key];
    if (d) { it.row = L.clamp(it.row + d[0], 0, L.ROWS - 1); it.col = L.clamp(it.col + d[1], 0, L.COLS - L.itemW(it)); changed(); e.preventDefault(); }
    else if (e.key === 'Delete' || e.key === 'Backspace') { removeItem(it); e.preventDefault(); }
  }
  let screenEl = $state();
  function drop(e) {
    e.preventDefault(); let d; try { d = JSON.parse(e.dataTransfer.getData('text/plain')); } catch { return; }
    const r = screenEl.getBoundingClientRect();
    const col = Math.floor((e.clientX - r.left) / (8 * S)), row = L.clamp(Math.floor((e.clientY - r.top) / (16 * S)), 0, L.ROWS - 1);
    if (d.kind === 'new') { const it = L.newItem(d.type, row, 0); it.pages[0] = L.defaultPage(d.type); it.col = L.clamp(col, 0, L.COLS - L.itemW(it)); scr().items.push(it); selItem = it.id; }
    else if (d.kind === 'move') { const it = scr().items.find(x => x.id === d.id); if (it) { it.row = row; it.col = L.clamp(col - (d.gc || 0), 0, L.COLS - L.itemW(it)); } }
    changed();
  }
  function addScreen() { const n = layout.screens.length, id = 's' + L.uid(); layout.screens.push({ id, label: 'Screen ' + (n + 1), group: '__screen_' + id, items: [] }); selScreen = n; selItem = null; changed(); }
  function renameScreen(v) { const s = scr(); s.label = v || s.label; if (s.id !== 'main') s.group = L.slug(s.label); changed(); }
  function deleteScreen() { layout.screens.splice(selScreen, 1); selScreen = 0; selItem = null; changed(); }
  const fixCol = it => { it.col = L.clamp(it.col, 0, L.COLS - L.itemW(it)); };

  function key(e) {
    if (/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName)) return;
    if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') { undo(); e.preventDefault(); }
    else if ((e.ctrlKey || e.metaKey) && (e.key.toLowerCase() === 'y' || (e.shiftKey && e.key.toLowerCase() === 'z'))) { redo(); e.preventDefault(); }
  }

  // ------------------------------------------------ printer actions
  async function reloadExtra() {
    const r = await api(q('/api/display/current', { printer: app.active }));
    if (!r.ok) return toast(errorText(r.data), 'warn');
    layout.extra = r.data.extra; changed(); toast("Loaded the printer's current menus.", 'good');
  }
  async function deploy() {
    if (nErr) return confirm({ title: 'Fix the errors first', body: `${nErr} problem${nErr > 1 ? 's' : ''} in Checks would make the screen look wrong.`, cancel: null });
    const ok = await confirm({ title: 'Deploy to the printer?', body: `Uploads display_custom.cfg (${cfg.split('\n').length} lines) and restarts Klipper, which turns the heaters off during the restart. The current file is backed up first and put back if Klipper doesn't come back ready.`, ok: 'Deploy and restart' });
    if (!ok) return;
    deploying = true;
    const r = await api('/api/display/deploy', { printer: app.active, cfg });
    deploying = false;
    if (!r.ok) return confirm({ title: "Couldn't deploy", body: errorText(r.data), cancel: null });
    confirm({ title: r.data.ok ? 'Deployed. The screen is live.' : 'Klipper rejected it, so the backup was restored', log: r.data.log.join('\n'), cancel: null });
  }
  async function copyCfg() { await navigator.clipboard.writeText(cfg); toast('Config copied.'); }

  const palette = $derived(L.CATS.map(cat => [cat, Object.entries(L.WID).filter(([, d]) => d.cat === cat && (!palFilter || `${d.label} ${d.tip} ${cat}`.toLowerCase().includes(palFilter.toLowerCase())))]).filter(([, r]) => r.length));
</script>

<svelte:window onkeydown={key} />

<div class="page wide">
  <div class="page-head">
    <div class="grow">
      <div class="eyebrow">Display{p.display_label ? ' · ' + p.display_label : ''}</div>
      <h1>Screen designer</h1>
      <div class="sub">Lay out the 16×4 status screens, preview them with sample or live data, and deploy to Klipper with an automatic backup.</div>
    </div>
  </div>

  {#if !layout}
    <div class="card pad faint"><LoaderCircle size={14} class="spin" /> Loading the layout…</div>
  {:else}
  <div class="toolbar card">
    <div class="tabs" role="tablist">
      {#each layout.screens as s, i (s.id)}
        <button role="tab" aria-selected={i === selScreen} onclick={() => { selScreen = i; selItem = null; }}>{s.label}</button>
      {/each}
      <button class="add" onclick={addScreen} title="Add a screen"><Plus size={14} /></button>
    </div>
    <span class="grow"></span>
    <div class="seg" aria-label="Preview data">
      {#each [['printing', 'Printing'], ['idle', 'Idle'], ['live', 'Live']] as [v, l]}<button aria-pressed={mode === v} onclick={() => (mode = v)}>{l}</button>{/each}
    </div>
    <select class="select lcdsel" value={lcd} onchange={(e) => setPref('lcd', e.currentTarget.value)} aria-label="LCD colour">
      <option value="blue">Blue LCD</option><option value="green">Green LCD</option><option value="mono">White on black</option>
    </select>
    <button class="btn icon sm ghost" class:on={guides} onclick={() => (guides = !guides)} title="Cell guides" aria-pressed={guides}><Grid3x3 size={15} /></button>
    <button class="btn icon sm ghost" onclick={undo} disabled={hp <= 0} title="Undo (Ctrl+Z)"><Undo2 size={15} /></button>
    <button class="btn icon sm ghost" onclick={redo} disabled={hp >= hist.length - 1} title="Redo (Ctrl+Y)"><Redo2 size={15} /></button>
  </div>
  {#if mode === 'live' && liveErr}<div class="note bad" style="margin-top:10px">{liveErr}</div>{/if}

  <div class="work">
    <aside class="card pal">
      <div class="psearch"><Search size={14} /><input bind:value={palFilter} placeholder="Widgets" aria-label="Filter widgets" /></div>
      <div class="plist">
        {#each palette as [cat, rows]}
          <div class="label cat">{cat}</div>
          {#each rows as [id, d]}
            <button class="w" draggable="true" title={d.tip} ondragstart={(e) => e.dataTransfer.setData('text/plain', JSON.stringify({ kind: 'new', type: id }))} onclick={() => addWidget(id)}>
              <span>{d.label}</span><span class="faint tiny">{d.textual ? 'text' : d.resizable ? `${d.min}–${d.max}` : d.w}</span>
            </button>
          {/each}
        {/each}
      </div>
      <p class="faint tiny hint">Drag onto the screen, or click to add.</p>
    </aside>

    <section class="stage-wrap" bind:this={stageWrap}>
      <div class="stage" style="--s:{S}">
        <div class="ruler cols">{#each Array(L.COLS) as _, i}<span class:on={item && i >= item.col && i < item.col + L.itemW(item)} style="width:{8 * S}px">{i + 1}</span>{/each}</div>
        <div class="ruler rows">{#each Array(L.ROWS) as _, i}<span class:on={item && i === item.row} style="height:{16 * S}px">{i + 1}</span>{/each}</div>
        <div class="bezel">
          <div class="screen" class:guides bind:this={screenEl} style="--lcd-off:{lcdOff};--lcd-grid:{lcdGrid};--lcd-guide:{lcdGuide}"
            ondragover={(e) => e.preventDefault()} ondrop={drop} onclick={() => (selItem = null)} role="presentation">
            <canvas bind:this={canvas} width="128" height="64"></canvas>
            <div class="pixgrid"></div><div class="cells"></div>
            {#each scr().items as it (it.id)}
              <div class="item" class:sel={it.id === selItem} class:bad={bad.has(it.id)} tabindex="0" draggable="true" role="button"
                aria-label="{L.itemName(it)}, row {it.row + 1}, column {it.col + 1}. Arrow keys move it, Delete removes it."
                title={L.itemName(it)} style="left:{it.col * 8 * S}px;top:{it.row * 16 * S}px;width:{L.itemW(it) * 8 * S}px;height:{16 * S}px"
                onclick={(e) => { selItem = it.id; e.stopPropagation(); }} onfocus={() => (selItem = it.id)} onkeydown={(e) => nudge(e, it)}
                ondragstart={(e) => { const r = e.currentTarget.getBoundingClientRect(); e.dataTransfer.setData('text/plain', JSON.stringify({ kind: 'move', id: it.id, gc: Math.floor((e.clientX - r.left) / (8 * S)) })); selItem = it.id; }}></div>
            {/each}
          </div>
        </div>
      </div>
      <div class="caption faint tiny">
        {#if item}<span class="val">{L.itemName(item)}</span> · row {item.row + 1} · columns {item.col + 1}–{item.col + L.itemW(item)}{item.when !== 'always' ? ` · ${item.when === 'printing' ? 'while printing' : 'when idle'}` : ''}
        {:else}16 columns × 4 rows · cells are 8×16 pixels · icons take 2 columns{/if}
      </div>
    </section>

    <aside class="card insp">
      <div class="sec">
        <div class="label">Screen</div>
        <div class="row" style="margin-top:8px">
          <input class="input" value={scr().label} maxlength="14" onchange={(e) => renameScreen(e.currentTarget.value)} aria-label="Screen name" />
          {#if scr().id !== 'main'}<button class="btn icon danger" onclick={deleteScreen} title="Delete screen"><Trash2 size={15} /></button>{/if}
        </div>
        <p class="faint tiny" style="margin-top:6px">{scr().id === 'main' ? `Status screen (${L.MAIN_GROUP}), shown by default` : `Group ${scr().group}, opened from the printer menu under Screens`}</p>
      </div>
      {#if !item}
        <div class="sec faint small">Select a widget on the screen to edit it, or add one from the left.</div>
      {:else}
        <div class="sec">
          <div class="label">Widget</div>
          <div class="grid g2" style="margin-top:8px">
            <label class="field"><span>Row</span><input class="input" type="number" min="1" max="4" value={item.row + 1} onchange={(e) => { item.row = L.clamp(+e.currentTarget.value - 1, 0, L.ROWS - 1); changed(); }} /></label>
            <label class="field"><span>Column</span><input class="input" type="number" min="1" max="16" value={item.col + 1} onchange={(e) => { item.col = L.clamp(+e.currentTarget.value - 1, 0, L.COLS - L.itemW(item)); changed(); }} /></label>
          </div>
          <label class="field" style="margin-top:10px"><span>Show when</span>
            <select class="select" value={item.when} onchange={(e) => { item.when = e.currentTarget.value; changed(); }}>
              <option value="always">Always</option><option value="printing">Printing or paused</option><option value="idle">Not printing</option>
            </select></label>
        </div>
        {#each item.pages as pg, pi}
          {@const d = L.WID[pg.type]}
          <div class="sec page-sec">
            <div class="row"><span class="label grow">{item.pages.length > 1 ? `Page ${pi + 1}` : 'Content'}</span>
              {#if item.pages.length > 1}<button class="btn sm ghost" onclick={() => { item.pages.splice(pi, 1); changed(); }}>Remove</button>{/if}</div>
            <select class="select" value={pg.type} onchange={(e) => { item.pages[pi] = L.defaultPage(e.currentTarget.value); fixCol(item); changed(); }} aria-label="Widget type">
              {#each L.CATS as c}<optgroup label={c}>{#each Object.entries(L.WID).filter(([, x]) => x.cat === c) as [wid, x]}<option value={wid}>{x.label}</option>{/each}</optgroup>{/each}
            </select>
            {#if d.resizable}<label class="field"><span>Width</span><input class="input" type="number" min={d.min} max={d.max} value={L.wOf(pg)} onchange={(e) => { pg.w = L.clamp(+e.currentTarget.value, d.min, d.max); fixCol(item); changed(); }} /></label>{/if}
            {#if d.pctOpt}<label class="check"><input type="checkbox" checked={!!pg.pct} onchange={(e) => { pg.pct = e.currentTarget.checked; changed(); }} /> Percent over the bar</label>{/if}
            {#if d.speedOpt}<label class="field"><span>Scroll speed (chars/s)</span><input class="input" type="number" min="1" max="4" value={pg.speed || 2} onchange={(e) => { pg.speed = L.clamp(+e.currentTarget.value || 2, 1, 4); changed(); }} /></label>{/if}
            {#if d.msgOpt}<label class="check"><input type="checkbox" checked={pg.msg !== false} onchange={(e) => { pg.msg = e.currentTarget.checked; changed(); }} /> Show M117 message</label>{/if}
            {#if d.textual}<label class="field"><span>Text</span><input class="input" maxlength="16" value={pg.text || ''} oninput={(e) => { pg.text = e.currentTarget.value; fixCol(item); queueSave(); }} onchange={changed} /></label>{/if}
            <p class="faint tiny">{d.tip}</p>
          </div>
        {/each}
        <div class="sec">
          <button class="btn sm" onclick={() => { item.pages.push(L.defaultPage('left')); changed(); }}><Plus size={13} /> Rotate another widget here</button>
          {#if item.pages.length > 1}<label class="field" style="margin-top:10px"><span>Switch every (seconds)</span><input class="input" type="number" min="1" max="60" value={item.period} onchange={(e) => { item.period = L.clamp(+e.currentTarget.value || 4, 1, 60); changed(); }} /></label>{/if}
          <div class="row" style="margin-top:12px"><button class="btn sm ghost danger" onclick={() => removeItem(item)}><Trash2 size={13} /> Remove widget</button><span class="grow"></span><span class="faint tiny"><kbd>←↑↓→</kbd> move</span></div>
        </div>
      {/if}
    </aside>
  </div>

  <div class="card out">
    <div class="otabs" role="tablist">
      <button role="tab" aria-selected={tab === 'issues'} onclick={() => (tab = 'issues')}>Checks {#if nErr}<span class="badge bad">{nErr}</span>{/if}</button>
      <button role="tab" aria-selected={tab === 'cfg'} onclick={() => (tab = 'cfg')}>Config file</button>
      <button role="tab" aria-selected={tab === 'extra'} onclick={() => (tab = 'extra')}>Menus kept as is</button>
      <button role="tab" aria-selected={tab === 'deploy'} onclick={() => (tab = 'deploy')}>Deploy</button>
    </div>
    <div class="obody">
      {#if tab === 'issues'}
        <ul class="issues">
          {#each issues as i}
            <li class={i.lvl}>{#if i.lvl === 'err'}<CircleX size={15} />{:else}<TriangleAlert size={15} />{/if}<span class="grow">{i.msg}</span>
              {#if i.id}<button class="btn sm ghost" onclick={() => { selScreen = i.si; selItem = i.id; }}>Show</button>{/if}</li>
          {:else}<li class="ok"><CircleCheck size={15} /> No problems found</li>{/each}
        </ul>
      {:else if tab === 'cfg'}
        <div class="row" style="margin-bottom:10px"><button class="btn sm" onclick={copyCfg}><Copy size={13} /> Copy</button><span class="faint small">{cfg.split('\n').length} lines · display_custom.cfg</span></div>
        <pre class="cfg">{cfg}</pre>
      {:else if tab === 'extra'}
        <p class="faint small">Your existing menus (Prepare, Leveling and so on) are kept exactly as written here and carried over on every deploy.</p>
        <textarea class="textarea" rows="12" spellcheck="false" bind:value={layout.extra} oninput={queueSave} onchange={changed} aria-label="Menus kept as is"></textarea>
        <div class="row" style="margin-top:10px"><button class="btn sm" onclick={reloadExtra}><RefreshCw size={13} /> Reload from printer</button></div>
      {:else}
        <p class="muted small" style="max-width:70ch">Deploy uploads <span class="val">display_custom.cfg</span> and restarts Klipper, which turns the heaters off during the restart. It's refused while a print is running. The current file is backed up first and restored if Klipper doesn't come back ready. printer.cfg needs <span class="val">[include display_custom.cfg]</span> and <span class="val">display_group: {L.MAIN_GROUP}</span>.</p>
        <div class="row">
          <button class="btn primary" disabled={deploying || printing} onclick={deploy}>{#if deploying}<LoaderCircle size={15} class="spin" /> Deploying…{:else}<Upload size={15} /> Deploy to {p.name}{/if}</button>
          {#if printing}<span class="faint small">Locked while printing.</span>{/if}
        </div>
      {/if}
    </div>
  </div>
  {/if}
</div>

<style>
  .page.wide { max-width: 1440px; }
  .toolbar { display: flex; align-items: center; gap: 8px; padding: 8px 10px; }
  .tabs { display: flex; gap: 2px; }
  .tabs button { height: 30px; padding: 0 12px; border: 0; border-radius: var(--r-sm); background: none; color: var(--fg-2); font: 550 13px var(--font); cursor: pointer; }
  .tabs button:hover { background: var(--hover); }
  .tabs button[aria-selected='true'] { background: var(--accent-soft); color: var(--accent-ink); }
  .tabs .add { width: 30px; padding: 0; display: grid; place-items: center; }
  .lcdsel { width: 150px; height: 30px; }
  .btn.on { color: var(--accent-ink); }
  .work { display: grid; grid-template-columns: 210px minmax(0, 1fr) 290px; gap: 14px; margin-top: 14px; align-items: start; }
  .pal { display: flex; flex-direction: column; max-height: 560px; }
  .psearch { display: flex; align-items: center; gap: 6px; padding: 10px 12px; border-bottom: 1px solid var(--line); color: var(--fg-3); }
  .psearch input { flex: 1; min-width: 0; border: 0; background: none; outline: none; color: var(--fg); font: 13px var(--font); }
  .plist { overflow: auto; padding: 6px; }
  .cat { padding: 10px 6px 4px; }
  .w { width: 100%; display: flex; justify-content: space-between; gap: 6px; padding: 6px 8px; border: 0; border-radius: var(--r-sm); background: none; color: var(--fg); font: 12.5px var(--font); text-align: left; cursor: grab; }
  .w:hover { background: var(--hover); }
  .hint { padding: 8px 12px; border-top: 1px solid var(--line); margin: 0; }

  .stage-wrap { min-width: 0; display: grid; justify-items: center; gap: 10px; padding: 8px 0; }
  .stage { display: grid; grid-template-columns: 24px max-content; grid-template-rows: 22px max-content; }
  .ruler { display: flex; font: 11px/14px var(--font-mono); color: var(--fg-3); user-select: none; }
  .ruler.cols { grid-column: 2; padding-left: 22px; align-items: flex-end; }
  .ruler.rows { grid-column: 1; grid-row: 2; flex-direction: column; padding-top: 22px; }
  .ruler span { display: flex; align-items: center; justify-content: center; }
  .ruler.rows span { width: 20px; }
  .ruler span.on { color: var(--accent-ink); font-weight: 700; }
  .bezel { grid-column: 2; grid-row: 2; padding: 22px; border-radius: 14px; background: linear-gradient(#2e2f33, #1b1c1f); box-shadow: 0 20px 40px -18px rgb(0 0 0 / .6), inset 0 1px 0 rgb(255 255 255 / .08); }
  .screen { position: relative; width: calc(128px * var(--s)); height: calc(64px * var(--s)); border-radius: 4px; background: var(--lcd-off); box-shadow: 0 0 0 1px #000, inset 0 2px 6px rgb(0 0 0 / .5); user-select: none; }
  .screen canvas { position: absolute; inset: 0; width: 100%; height: 100%; image-rendering: pixelated; border-radius: 4px; }
  .pixgrid { position: absolute; inset: 0; pointer-events: none; background-image: linear-gradient(to right, var(--lcd-grid) 1px, transparent 1px), linear-gradient(to bottom, var(--lcd-grid) 1px, transparent 1px); background-size: var(--s) var(--s); }
  .cells { position: absolute; inset: 0; pointer-events: none; display: none; background-image: linear-gradient(to right, var(--lcd-guide) 1px, transparent 1px), linear-gradient(to bottom, var(--lcd-guide) 1px, transparent 1px); background-size: calc(8px * var(--s)) calc(16px * var(--s)); }
  .screen.guides .cells { display: block; }
  .item { position: absolute; border: 1px dashed rgb(255 255 255 / .5); border-radius: 2px; cursor: grab; }
  .item:hover { background: rgb(255 255 255 / .12); border-color: #fff; }
  .item.sel { border: 2px solid var(--accent); outline: 1px solid #000; background: rgb(255 255 255 / .14); }
  .item.bad { border: 2px solid #ff5a4e; background: rgb(255 70 50 / .28); }
  .item:focus-visible { outline: 2px solid #fff; outline-offset: 1px; box-shadow: none; }
  .caption { text-align: center; }

  .insp { max-height: 560px; overflow: auto; }
  .sec { padding: 14px 16px; border-top: 1px solid var(--line); display: grid; gap: 8px; }
  .sec:first-child { border-top: 0; }
  .page-sec { background: var(--surface-2); }
  .out { margin-top: 14px; }
  .otabs { display: flex; gap: 2px; padding: 6px 8px 0; border-bottom: 1px solid var(--line); }
  .otabs button { height: 36px; padding: 0 12px; border: 0; border-bottom: 2px solid transparent; background: none; color: var(--fg-2); font: 550 13px var(--font); cursor: pointer; display: inline-flex; gap: 6px; align-items: center; }
  .otabs button[aria-selected='true'] { color: var(--fg); border-bottom-color: var(--accent); }
  .obody { padding: 16px 18px; }
  .issues { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  .issues li { display: flex; align-items: center; gap: 10px; font-size: 13px; padding: 8px 10px; border-radius: var(--r-sm); background: var(--surface-2); }
  .issues li.err :global(svg) { color: var(--bad); }
  .issues li.warn :global(svg) { color: var(--warn); }
  .issues li.ok :global(svg) { color: var(--good); }
  .cfg { margin: 0; max-height: 340px; overflow: auto; padding: 12px 14px; border-radius: var(--r-sm); background: var(--surface-2); font: 12px/1.6 var(--font-mono); white-space: pre; }
  @media (max-width: 1200px) { .work { grid-template-columns: 1fr; } .pal, .insp { max-height: none; } }
</style>
