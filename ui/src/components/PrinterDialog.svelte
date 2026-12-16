<script>
  import { app, reloadPrinters, switchPrinter, confirm, toast, loadSlicer, pollLive } from '../lib/state.svelte.js';
  import { api, errorText } from '../lib/api.js';
  import { X, PlugZap, CircleCheck, CircleAlert, LoaderCircle } from '@lucide/svelte';
  import { fade, scale } from 'svelte/transition';

  const editing = app.printerEdit?.id ? app.printers.find(p => p.id === app.printerEdit.id) : null;
  const detected = app.slicers.filter(s => s.found);
  let f = $state({
    id: editing?.id,
    name: editing?.name || '',
    model: editing?.model || '',
    firmware: editing?.firmware || 'unknown',
    board: editing?.board || '',
    extruder: editing?.extruder || '',
    display: editing?.display || 'auto',
    server: { type: editing?.server?.type || 'none', url: editing?.server?.url || '', api_key: editing?.server?.api_key || '', web_url: editing?.server?.web_url || '' },
    slicer: { id: editing?.slicer?.id || detected[0]?.id || 'orca' },
    notes: editing?.notes || '',
  });
  let test = $state(null);
  let testing = $state(false);
  let saving = $state(false);

  const FIRMWARE = [['klipper', 'Klipper'], ['marlin', 'Marlin'], ['reprap', 'RepRapFirmware'], ['prusa', 'Prusa firmware'], ['bambu', 'Bambu Lab'], ['unknown', 'Not sure']];
  const DISPLAYS = [['auto', 'Detect from Klipper'], ['none', 'No screen'], ['st7920', 'ST7920 128x64 (Ender 3 stock)'], ['emulated_st7920', 'Emulated ST7920'], ['uc1701', 'UC1701 128x64'], ['ssd1306', 'SSD1306 OLED'], ['sh1106', 'SH1106 OLED'], ['hd44780', 'HD44780 20x4 character'], ['touch', 'Touchscreen (KlipperScreen etc.)']];

  async function runTest() {
    testing = true; test = null;
    const r = await api('/api/printers/test', { id: f.id, server: f.server });
    testing = false;
    test = r.ok ? r.data : { ok: false, error: errorText(r.data) };
    if (test.ok) {
      if (test.url) f.server.url = test.url;
      if (test.info?.klipper && (f.firmware === 'unknown' || !f.firmware)) f.firmware = 'klipper';
      if (!f.model && test.info?.hostname) f.model = '';
    }
  }

  async function save() {
    saving = true;
    const r = await api('/api/printers/save', f);
    if (!r.ok) { saving = false; return confirm({ title: "Couldn't save", body: errorText(r.data), cancel: null }); }
    const saved = r.data;
    if (f.server.type !== 'none' && f.server.url) await api('/api/printers/refresh', { printer: saved.id });
    await reloadPrinters();
    saving = false;
    app.printerEdit = null;
    if (!editing) await switchPrinter(saved.id); else if (saved.id === app.active) { loadSlicer(false); pollLive(true); }
    toast(editing ? 'Printer saved.' : `${saved.name} added.`, 'good');
  }

  async function remove() {
    const ok = await confirm({ title: `Remove ${editing.name}?`, body: 'This removes the printer from Dial-in only. Nothing on the printer or in your slicer is touched, and checkpoints stay in History.', ok: 'Remove', danger: true });
    if (!ok) return;
    await api('/api/printers/delete', { id: editing.id });
    app.printerEdit = null;
    await reloadPrinters();
    if (app.active) { await loadSlicer(); } else { app.slicer = null; }
  }
  function key(e) { if (e.key === 'Escape' && !app.dialog) app.printerEdit = null; }
</script>

<svelte:window onkeydown={key} />

<div class="bg" transition:fade={{ duration: 120 }}>
  <form class="dlg" transition:scale={{ start: 0.98, duration: 140 }} onsubmit={(e) => { e.preventDefault(); save(); }} aria-labelledby="pd-t">
    <header>
      <div><div class="eyebrow">{editing ? 'Edit printer' : 'New printer'}</div><h2 id="pd-t">{editing ? editing.name : 'Add a printer'}</h2></div>
      <button type="button" class="btn icon ghost" onclick={() => (app.printerEdit = null)} aria-label="Close"><X size={18} /></button>
    </header>

    <div class="body">
      <section>
        <div class="grid g2">
          <label class="field"><span>Name</span><input class="input" bind:value={f.name} placeholder="Ender 3" required /></label>
          <label class="field"><span>Model</span><input class="input" bind:value={f.model} placeholder="Creality Ender-3, Voron 2.4…" /></label>
          <label class="field"><span>Firmware</span>
            <select class="select" bind:value={f.firmware}>{#each FIRMWARE as [v, l]}<option value={v}>{l}</option>{/each}</select></label>
          <label class="field"><span>Mainboard</span><input class="input" bind:value={f.board} placeholder="Creality 4.2.2, BTT SKR Mini E3…" /></label>
          <label class="field"><span>Extruder</span>
            <select class="select" bind:value={f.extruder}><option value="">Not sure (guess from retraction)</option><option value="bowden">Bowden</option><option value="direct">Direct drive</option></select>
            <span class="hint">Retraction advice depends on it.</span></label>
          <label class="field"><span>Screen</span>
            <select class="select" bind:value={f.display}>{#each DISPLAYS as [v, l]}<option value={v}>{l}</option>{/each}</select>
            <span class="hint">128x64 Klipper screens unlock the Display designer.</span></label>
        </div>
      </section>

      <section>
        <h3>Print server</h3>
        <p class="faint small">Local or hosted. Dial-in reads status, logs and config, and only changes things when the printer is idle and you confirm.</p>
        <div class="seg" role="group" aria-label="Print server">
          {#each [['none', 'None'], ['moonraker', 'Klipper (Moonraker)'], ['octoprint', 'OctoPrint']] as [v, l]}
            <button type="button" aria-pressed={f.server.type === v} onclick={() => { f.server.type = v; test = null; }}>{l}</button>
          {/each}
        </div>
        {#if f.server.type !== 'none'}
          <div class="grid g2" style="margin-top:12px">
            <label class="field"><span>Address</span><input class="input mono" bind:value={f.server.url} placeholder="192.168.1.50, mainsail.local or https://…" required /></label>
            <label class="field"><span>API key {f.server.type === 'moonraker' ? '(only if login is on)' : ''}</span><input class="input mono" type="password" autocomplete="off" bind:value={f.server.api_key} placeholder={f.server.type === 'octoprint' ? 'Settings > Application keys' : 'optional'} /></label>
            <label class="field" style="grid-column:1/-1"><span>Web page to open (optional)</span><input class="input mono" bind:value={f.server.web_url} placeholder="Defaults to the address above" /></label>
          </div>
          <div class="row" style="margin-top:12px">
            <button type="button" class="btn sm" onclick={runTest} disabled={!f.server.url || testing}>
              {#if testing}<LoaderCircle size={14} class="spin" />{:else}<PlugZap size={14} />{/if} Test connection</button>
            {#if test?.ok}
              <span class="ok"><CircleCheck size={15} /> {test.info.kind === 'octoprint' ? `OctoPrint ${test.info.octoprint}` : `Klipper ${test.info.klipper || ''} · Moonraker ${test.info.moonraker || ''}`}{test.facts?.display ? ` · screen ${test.facts.display}` : ''}</span>
            {:else if test}
              <span class="err"><CircleAlert size={15} /> {test.error}</span>
            {/if}
          </div>
        {/if}
      </section>

      <section>
        <h3>Slicer</h3>
        <div class="slicers">
          {#each app.slicers as s}
            <label class="sl" class:on={f.slicer.id === s.id} class:off={!s.found}>
              <input type="radio" name="slicer" value={s.id} bind:group={f.slicer.id} disabled={!s.found} />
              <span>{s.name}</span><span class="faint tiny">{s.found ? 'found' : 'not found'}</span>
            </label>
          {/each}
        </div>
        {#if app.slicers.some(s => !s.found)}<p class="faint tiny" style="margin-top:8px">Slicer installed somewhere else, or portable? Set its folder in Settings → Slicers.</p>{/if}
      </section>
    </div>

    <footer>
      {#if editing}<button type="button" class="btn ghost danger" onclick={remove}>Remove printer</button>{/if}
      <span class="grow"></span>
      <button type="button" class="btn ghost" onclick={() => (app.printerEdit = null)}>Cancel</button>
      <button class="btn primary" disabled={saving || !f.name}>{saving ? 'Saving…' : editing ? 'Save' : 'Add printer'}</button>
    </footer>
  </form>
</div>

<style>
  .bg { position: fixed; inset: 0; z-index: 70; background: rgb(0 0 0 / .45); display: grid; place-items: center; padding: 20px; }
  .dlg { width: min(720px, 100%); max-height: 92vh; display: flex; flex-direction: column; background: var(--surface); border: var(--bw) solid var(--line-2); border-radius: var(--r-lg); box-shadow: var(--shadow-pop); }
  header { display: flex; justify-content: space-between; align-items: flex-start; padding: 20px 22px 14px; border-bottom: 1px solid var(--line); }
  header h2 { font-size: 19px; margin-top: 4px; }
  .body { overflow: auto; padding: 4px 22px 10px; }
  section { padding: 18px 0; border-top: 1px solid var(--line); }
  section:first-child { border-top: 0; }
  section h3 { margin-bottom: 4px; }
  .ok { display: inline-flex; gap: 6px; align-items: center; color: var(--good); font-size: 12.5px; font-weight: 550; }
  .err { display: inline-flex; gap: 6px; align-items: center; color: var(--bad); font-size: 12.5px; }
  .slicers { display: grid; grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 8px; margin-top: 10px; }
  .sl { display: grid; grid-template-columns: auto 1fr; column-gap: 8px; align-items: center; padding: 10px 12px; border-radius: var(--r); border: var(--bw) solid var(--line-2); cursor: pointer; font-size: 13px; font-weight: 550; }
  .sl .faint { grid-column: 2; font-weight: 400; }
  .sl.on { border-color: var(--accent); background: var(--accent-soft); }
  .sl.off { opacity: .5; cursor: not-allowed; }
  footer { display: flex; gap: 8px; padding: 14px 22px; border-top: 1px solid var(--line); }
</style>
