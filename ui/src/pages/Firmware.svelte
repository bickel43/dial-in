<script>
  import { untrack } from 'svelte';
  import { app, printer, hasServer, confirm, toast, refreshFacts } from '../lib/state.svelte.js';
  import { api, q, errorText } from '../lib/api.js';
  import { lineDiff } from '../lib/diff.js';
  import { ago, FIRMWARE_LABEL } from '../lib/format.js';
  import { RefreshCw, Download, Power, Zap, FileCode2, Save, Undo2, LoaderCircle, ShieldCheck, Lock, CircleCheck, CircleAlert, Search } from '@lucide/svelte';

  const p = $derived(printer());
  const st = $derived(app.live?.status);
  const kind = $derived(p?.server?.type);
  const busy = $derived(['printing', 'paused'].includes(st?.state));

  let updates = $state(null), updErr = $state('');
  let files = $state(null), filesErr = $state('');
  let showBak = $state(false), fileFilter = $state('');
  let cur = $state(null);          // {path, text (as loaded)}
  let draft = $state('');
  let loadingFile = $state(false);
  let working = $state('');

  async function loadUpdates() { updErr = ''; const r = await api(q('/api/printer/updates', { printer: app.active })); if (r.ok) updates = r.data; else updErr = errorText(r.data); }
  async function loadFiles() { filesErr = ''; const r = await api(q('/api/printer/files', { printer: app.active })); if (r.ok) files = r.data.files; else filesErr = errorText(r.data); }
  $effect(() => { app.active; untrack(() => { if (kind === 'moonraker' && hasServer()) { loadUpdates(); loadFiles(); } }); });

  const isBak = f => /_bak_\d|-\d{8}_\d{6}\.cfg$|\.bkp$/.test(f.path);
  const shownFiles = $derived((files || []).filter(f => (showBak || !isBak(f)) && (!fileFilter || f.path.toLowerCase().includes(fileFilter.toLowerCase()))));
  const nBak = $derived((files || []).filter(isBak).length);
  const dirty = $derived(cur && draft !== cur.text);

  async function open(path) {
    if (dirty && !(await confirm({ title: 'Discard your edits?', body: `You have unsaved changes to ${cur.path}.`, ok: 'Discard', danger: true }))) return;
    loadingFile = true;
    const r = await api(q('/api/printer/file', { printer: app.active, path }));
    loadingFile = false;
    if (!r.ok) return toast(errorText(r.data), 'warn');
    cur = { path, text: r.data.text }; draft = r.data.text;
  }

  async function save() {
    const d = lineDiff(cur.text, draft);
    const ok = await confirm({
      title: `Save ${cur.path} and restart Klipper?`,
      body: `${d.added} line${d.added === 1 ? '' : 's'} added, ${d.removed} removed. The current file is backed up on the printer first. If Klipper doesn't come back ready, the backup is put back automatically. Klipper turns the heaters off while it restarts.`,
      log: d.lines.join('\n'), ok: 'Save and restart',
    });
    if (!ok) return;
    working = 'save';
    const r = await api('/api/printer/write_config', { printer: app.active, path: cur.path, text: draft, restart: true, expect_old: cur.text });
    working = '';
    if (!r.ok) return confirm({ title: "Couldn't save", body: errorText(r.data), cancel: null });
    await confirm({ title: r.data.ok ? 'Saved. Klipper is ready.' : 'Klipper rejected the change, so it was rolled back', body: r.data.ok ? `Backup kept on the printer as ${r.data.backup || '(new file)'}.` : 'Your edit is still here in the editor. Fix it and try again.', log: r.data.log.join('\n'), cancel: null });
    if (r.data.ok) { cur = { path: cur.path, text: draft }; loadFiles(); refreshFacts(true); }
  }

  async function update(c) {
    const label = c.name === 'system' ? `${c.updates} system packages` : `${c.label} ${c.version} → ${c.remote}`;
    const ok = await confirm({ title: `Update ${c.name === 'system' ? 'system packages' : c.label}?`, body: `${label}. The update runs on the printer's host and takes a few minutes. It is refused while a print is running.${c.name === 'klipper' ? ' After a Klipper update, the board firmware may also need rebuilding if Klipper says so.' : ''}`, ok: 'Start update' });
    if (!ok) return;
    working = c.name;
    const r = await api('/api/printer/update', { printer: app.active, name: c.name });
    working = '';
    if (!r.ok) return confirm({ title: "Couldn't start the update", body: errorText(r.data), cancel: null });
    toast(`Updating ${c.name}. Check back in a few minutes.`, 'good', 5000);
    setTimeout(loadUpdates, 20000);
  }

  async function restart(firmware) {
    const ok = await confirm({ title: firmware ? 'Firmware restart?' : 'Restart Klipper?', body: firmware ? 'Resets the printer board and reloads the config. Heaters turn off and the printer loses its homed position.' : 'Reloads printer.cfg. Heaters turn off and the printer loses its homed position.', ok: 'Restart' });
    if (!ok) return;
    working = firmware ? 'fw' : 'rs';
    const r = await api('/api/printer/restart', { printer: app.active, firmware });
    working = '';
    if (!r.ok) return confirm({ title: "Couldn't restart", body: errorText(r.data), cancel: null });
    toast(r.data.ok ? 'Klipper is ready.' : `Klipper is ${r.data.state}: ${r.data.message}`, r.data.ok ? 'good' : 'warn', 5000);
  }
  function tab(e) {
    if (e.key === 'Tab') { e.preventDefault(); const t = e.currentTarget, s = t.selectionStart; draft = draft.slice(0, s) + '  ' + draft.slice(t.selectionEnd); queueMicrotask(() => t.setSelectionRange(s + 2, s + 2)); }
    if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); if (dirty) save(); }
  }
</script>

<div class="page">
  <div class="page-head">
    <div class="grow">
      <div class="eyebrow">Firmware</div>
      <h1>{FIRMWARE_LABEL[p.firmware] || 'Firmware'}{p.board ? ` on ${p.board}` : ''}</h1>
      <div class="sub">Versions, updates and config for this printer. Changes only run while the printer is idle, with a backup first.</div>
    </div>
    {#if kind === 'moonraker'}<button class="btn" onclick={() => { loadUpdates(); loadFiles(); refreshFacts(true); }}><RefreshCw size={15} /> Refresh</button>{/if}
  </div>

  {#if busy}<div class="note warn" style="margin-bottom:14px"><Lock size={15} /> The printer is {st.state}. Updates, restarts and config saves are locked until it's done.</div>{/if}

  {#if !hasServer()}
    <div class="card pad">
      <h3>No print server connected</h3>
      <p class="faint small" style="margin-top:6px">{p.firmware === 'marlin' ? "Marlin is flashed from an SD card or over USB, so there's nothing to update from here. Connect a Klipper or OctoPrint server to see versions and logs." : 'Connect Klipper (Moonraker) to manage updates, restarts and printer.cfg from here.'}</p>
      <button class="btn primary" style="margin-top:8px" onclick={() => (app.printerEdit = { id: p.id })}>Connect a print server</button>
    </div>
  {:else if kind === 'octoprint'}
    <div class="card">
      <div class="card-h"><h3>OctoPrint</h3><span class="badge">read-only</span></div>
      <div class="list">
        <div class="li"><span class="k">Version</span><span class="val">{p.facts?.server?.octoprint || '—'}</span></div>
        <div class="li"><span class="k">Connection</span><span>{p.facts?.server?.connection || '—'}</span></div>
        <div class="li faint small">OctoPrint printers usually run Marlin, which is flashed separately. Dial-in reads OctoPrint and never sends commands to it.</div>
      </div>
    </div>
  {:else}
    <div class="grid fw">
      <div class="card">
        <div class="card-h"><h3>Software</h3>{#if updates?.busy}<span class="badge accent"><LoaderCircle size={12} class="spin" /> updating</span>{/if}</div>
        {#if updErr}<div class="card-b"><span class="bad">{updErr}</span></div>
        {:else if !updates}<div class="card-b faint">Checking versions…</div>
        {:else}
          <div class="list">
            {#each updates.components as c (c.name)}
              <div class="li">
                <span class="k">{c.name === 'system' ? 'System' : c.label}</span>
                {#if c.name === 'system'}
                  <span class="grow faint">{c.updates ? `${c.updates} package${c.updates === 1 ? '' : 's'} can be updated` : 'Up to date'}</span>
                {:else}
                  <span class="val grow">{c.version || '—'}{#if c.updates}<span class="faint"> → {c.remote}</span>{/if}</span>
                  {#if c.dirty}<span class="badge warn" title="Local changes in the repository">modified</span>{/if}
                {/if}
                {#if c.updates}
                  <button class="btn sm" disabled={busy || !!working || updates.busy} onclick={() => update(c)}>{#if working === c.name}<LoaderCircle size={13} class="spin" />{:else}<Download size={13} />{/if} Update</button>
                {:else}<span class="okc"><CircleCheck size={15} /></span>{/if}
              </div>
            {/each}
          </div>
        {/if}
      </div>

      <div class="card">
        <div class="card-h"><h3>Board</h3><span class="badge {st?.klippy === 'ready' ? 'good' : 'warn'}">Klipper {st?.klippy || '—'}</span></div>
        <div class="list">
          <div class="li"><span class="k">MCU</span><span class="val">{st?.mcu?.chip || '—'}</span></div>
          <div class="li"><span class="k">MCU firmware</span><span class="val">{st?.mcu?.version || '—'}</span>
            {#if st?.mcu?.version && p.facts?.server?.klipper && !p.facts.server.klipper.startsWith(st.mcu.version.split('-').slice(0, 2).join('-'))}<span class="badge warn">differs from host</span>{/if}</div>
          <div class="li"><span class="k">Serial</span><span class="val truncate">{p.facts?.serial || '—'}</span></div>
          <div class="li"><span class="k">Host load</span><span class="val">{st?.host?.load ?? '—'}{st?.host?.cpu_temp ? ` · ${Math.round(st.host.cpu_temp)}°C` : ''}</span></div>
          <div class="li acts">
            <button class="btn sm" disabled={busy || !!working} onclick={() => restart(false)}>{#if working === 'rs'}<LoaderCircle size={13} class="spin" />{:else}<Power size={13} />{/if} Restart Klipper</button>
            <button class="btn sm" disabled={busy || !!working} onclick={() => restart(true)}>{#if working === 'fw'}<LoaderCircle size={13} class="spin" />{:else}<Zap size={13} />{/if} Firmware restart</button>
          </div>
        </div>
      </div>
    </div>

    <div class="section-h"><h2>Config files</h2><span class="faint small">Edit printer.cfg and friends. Saving backs up, uploads, restarts and rolls back on error.</span></div>
    <div class="card editor">
      <div class="files">
        <div class="fsearch"><Search size={14} /><input bind:value={fileFilter} placeholder="Filter" aria-label="Filter files" /></div>
        <div class="flist">
          {#if filesErr}<div class="pad bad small">{filesErr}</div>
          {:else if !files}<div class="pad faint small">Loading…</div>
          {:else}
            {#each shownFiles as f (f.path)}
              <button class="file" class:on={cur?.path === f.path} onclick={() => open(f.path)} title={f.path}>
                <FileCode2 size={14} /><span class="truncate">{f.path}</span><span class="tiny faint">{ago(f.modified)}</span>
              </button>
            {/each}
          {/if}
        </div>
        {#if nBak}<label class="check bak"><input type="checkbox" bind:checked={showBak} /> Show {nBak} backups</label>{/if}
      </div>
      <div class="edit">
        {#if loadingFile}<div class="pad faint"><LoaderCircle size={14} class="spin" /> Opening…</div>
        {:else if !cur}<div class="empty"><FileCode2 size={22} /><div>Pick a file to view or edit it.</div></div>
        {:else}
          <div class="ebar">
            <span class="val">{cur.path}</span>{#if dirty}<span class="badge accent">edited</span>{/if}
            <span class="grow"></span>
            <button class="btn sm ghost" disabled={!dirty} onclick={() => (draft = cur.text)}><Undo2 size={13} /> Undo edits</button>
            <button class="btn sm primary" disabled={!dirty || busy || working === 'save'} onclick={save}>{#if working === 'save'}<LoaderCircle size={13} class="spin" />{:else}<Save size={13} />{/if} Save and restart</button>
          </div>
          <textarea class="code" bind:value={draft} onkeydown={tab} spellcheck="false" aria-label="Contents of {cur.path}"></textarea>
        {/if}
      </div>
    </div>
    <p class="faint small foot"><ShieldCheck size={13} /> Backups are written next to the file on the printer as name_bak_date.cfg.</p>
  {/if}
</div>

<style>
  .fw { grid-template-columns: 1.3fr 1fr; }
  .k { width: 120px; flex: none; color: var(--fg-3); font-size: 12.5px; }
  .li { font-size: 13px; }
  .acts { gap: 8px; }
  .okc { color: var(--good); display: inline-flex; }
  .bad { color: var(--bad); }
  .editor { display: grid; grid-template-columns: 260px 1fr; height: 62vh; min-height: 420px; overflow: hidden; }
  .files { border-right: 1px solid var(--line); display: flex; flex-direction: column; min-height: 0; background: var(--surface-2); }
  .fsearch { display: flex; align-items: center; gap: 6px; padding: 10px 12px; border-bottom: 1px solid var(--line); color: var(--fg-3); }
  .fsearch input { flex: 1; border: 0; background: none; outline: none; color: var(--fg); font: 13px var(--font); }
  .flist { flex: 1; overflow: auto; padding: 4px; }
  .file { width: 100%; display: grid; grid-template-columns: auto 1fr auto; gap: 8px; align-items: center; padding: 7px 8px; border: 0; border-radius: var(--r-sm); background: none; color: var(--fg-2); font: 12.5px var(--font-mono); text-align: left; cursor: pointer; }
  .file:hover { background: var(--hover); color: var(--fg); }
  .file.on { background: var(--surface); color: var(--fg); box-shadow: 0 0 0 1px var(--line-2); }
  .bak { padding: 10px 12px; border-top: 1px solid var(--line); font-size: 12px; }
  .edit { display: flex; flex-direction: column; min-width: 0; min-height: 0; }
  .ebar { display: flex; align-items: center; gap: 8px; padding: 8px 10px 8px 14px; border-bottom: 1px solid var(--line); }
  .code { flex: 1; resize: none; border: 0; outline: none; padding: 14px 16px; background: var(--surface); color: var(--fg); font: 12.5px/1.65 var(--font-mono); tab-size: 2; white-space: pre; overflow: auto; }
  .empty { margin: auto; display: grid; justify-items: center; gap: 8px; }
  .pad { padding: 14px; }
  .foot { margin-top: 10px; display: flex; gap: 6px; align-items: center; }
  @media (max-width: 1000px) { .fw { grid-template-columns: 1fr; } }
</style>
