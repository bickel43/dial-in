<script>
  import { untrack } from 'svelte';
  import { app, go, printer, env, pendingCheckpoints, hasServer, refreshFacts } from '../lib/state.svelte.js';
  import { api, q } from '../lib/api.js';
  import { findings as allFindings } from '../lib/engine.js';
  import { dur, temp, ago, fileName, cap, FIRMWARE_LABEL } from '../lib/format.js';
  import NozzleHeight from '../components/NozzleHeight.svelte';
  import CheckpointBanner from '../components/CheckpointBanner.svelte';
  import { ExternalLink, Pencil, Thermometer, Flame, Timer, Activity, ArrowUpRight, PlugZap, RefreshCw, Layers, Fan, Gauge, CircleCheck } from '@lucide/svelte';

  const p = $derived(printer());
  const live = $derived(app.live);
  const st = $derived(live?.status);
  const facts = $derived(p?.facts || {});
  const printing = $derived(['printing', 'paused'].includes(st?.state));
  const findings = $derived(allFindings(env(), !!app.slicer?.found));
  const web = $derived(p?.server?.web_url || p?.server?.url);
  const isMoon = $derived(p?.server?.type === 'moonraker');

  let updates = $state(null);
  let jobs = $state(null);
  $effect(() => {
    const id = app.active;
    untrack(() => {
      if (!hasServer()) return;
      api(q('/api/printer/history', { printer: id, limit: 6 })).then(r => { if (id === app.active) jobs = r.ok ? r.data.jobs : []; });
      if (isMoon) api(q('/api/printer/updates', { printer: id })).then(r => { if (id === app.active) updates = r.ok ? r.data : null; });
      if (!p.facts) refreshFacts(true);
    });
  });
  const nUpdates = $derived(updates?.components?.filter(c => c.updates && c.name !== 'system').length || 0);
  const sysPkgs = $derived(updates?.components?.find(c => c.name === 'system')?.updates || 0);

  const heat = h => h ? (h.target ? `${temp(h.temp)} / ${temp(h.target)}` : temp(h.temp)) : '—';
  const stateLabel = $derived(!live?.connected ? (live?.configured ? 'Offline' : 'Not connected') : st?.klippy && st.klippy !== 'ready' ? `Klipper ${st.klippy}` : cap(st?.state === 'standby' ? 'idle' : st?.state || 'idle'));
  const jobTone = s => s === 'completed' ? 'good' : s === 'in_progress' ? 'accent' : s === 'cancelled' ? '' : 'bad';
</script>

<div class="page">
  <div class="page-head">
    <div class="grow">
      <div class="eyebrow">{[p.model, FIRMWARE_LABEL[p.firmware] || p.firmware, p.board].filter(Boolean).join(' · ') || 'Printer'}</div>
      <h1>{p.name}</h1>
    </div>
    {#if web}<a class="btn" href={web.startsWith('http') ? web : 'http://' + web} target="_blank" rel="noreferrer"><ExternalLink size={15} /> Open {p.server.type === 'octoprint' ? 'OctoPrint' : 'web UI'}</a>{/if}
    <button class="btn" onclick={() => (app.printerEdit = { id: p.id })}><Pencil size={15} /> Edit</button>
  </div>

  {#each pendingCheckpoints().slice(0, 1) as cp (cp.id)}<CheckpointBanner {cp} />{/each}

  {#if !hasServer()}
    <div class="card connect">
      <div class="ic"><PlugZap size={20} /></div>
      <div class="grow"><h3>Connect a print server</h3><p class="faint small">Add your Moonraker (Mainsail, Fluidd) or OctoPrint address to see live temperatures, progress, firmware versions and Klipper log problems here.</p></div>
      <button class="btn primary" onclick={() => (app.printerEdit = { id: p.id })}>Connect</button>
    </div>
  {:else}
    <div class="tiles">
      <div class="tile main" class:live={printing}>
        <div class="label"><Activity size={13} /> Status</div>
        <div class="big">{printing ? Math.round((st.progress || 0) * 100) + '%' : stateLabel}</div>
        <div class="sub truncate">{printing ? fileName(st.file) : live?.connected ? (st?.message || 'Ready') : (live?.error || 'Waiting for the printer…')}</div>
        {#if printing}<div class="bar"><i style="width:{(st.progress || 0) * 100}%"></i></div>{/if}
      </div>
      <div class="tile"><div class="label"><Flame size={13} /> Nozzle</div><div class="big">{heat(st?.heaters?.extruder)}</div><div class="sub">{st?.heaters?.extruder?.power != null ? `heater ${Math.round(st.heaters.extruder.power * 100)}%` : ''}</div></div>
      <div class="tile"><div class="label"><Thermometer size={13} /> Bed</div><div class="big">{heat(st?.heaters?.heater_bed)}</div><div class="sub">{st?.mesh?.profile ? `mesh ${st.mesh.profile}` : ''}</div></div>
      <div class="tile"><div class="label"><Timer size={13} /> {printing ? 'Time left' : 'Last print'}</div>
        <div class="big">{printing ? dur(st.time_left) : jobs?.[0] && jobs[0].status !== 'in_progress' ? dur(jobs[0].duration) : '—'}</div>
        <div class="sub truncate">{printing ? (st.layer ? `layer ${st.layer}${st.layers ? ' of ' + st.layers : ''}` : `${dur(st.print_duration)} elapsed`) : jobs?.[0] ? `${fileName(jobs[0].file)} · ${ago(jobs[0].start)}` : ''}</div></div>
    </div>
  {/if}

  <div class="cols">
    <div class="card">
      <div class="card-h"><h3>Health</h3><span class="grow"></span><button class="btn sm ghost" onclick={() => go('diagnose')}>Diagnose <ArrowUpRight size={14} /></button></div>
      {#if !app.slicer && !findings.length}<div class="card-b faint">Reading slicer settings…</div>
      {:else if !findings.length}<div class="card-b ok"><CircleCheck size={16} /> Nothing looks off in your {app.slicer?.slicer?.name} settings{p.facts ? ' or against your printer limits' : ''}.</div>
      {:else}
        <div class="list">
          {#each findings.slice(0, 4) as f}
            <button class="li click" onclick={() => go('diagnose')}>
              <span class="badge {f.level}">{f.level === 'warn' ? 'Check' : 'Note'}</span><span class="truncate">{f.title}</span>
              {#if f.source === 'printer'}<span class="faint tiny">vs printer</span>{:else if f.source === 'z'}<span class="faint tiny">on the printer</span>{/if}
            </button>
          {/each}
        </div>
        {#if findings.length > 4}<div class="more faint small">and {findings.length - 4} more</div>{/if}
      {/if}
    </div>

    <div class="card">
      <div class="card-h"><h3>Slicer</h3><span class="badge {app.slicer?.running ? 'warn' : 'good'}">{app.slicer?.running ? 'open' : 'closed'}</span><span class="grow"></span><button class="btn sm ghost" onclick={() => go('tune')}>Tune <ArrowUpRight size={14} /></button></div>
      {#if app.slicer?.found}
        <div class="list">
          {#each Object.entries(app.slicer.slicer.slots) as [slot, label]}
            <div class="li"><span class="k">{label}</span><span class="truncate">{app.slicer.presets?.[slot]?.name || '—'}</span>{#if app.slicer.presets?.[slot] && !app.slicer.presets[slot].user}<span class="badge">built-in</span>{/if}</div>
          {/each}
        </div>
      {:else}<div class="card-b faint">{app.slicer?.error || (app.slicer ? `${app.slicer.slicer?.name} wasn't found on this computer.` : 'Loading…')}</div>{/if}
    </div>

    <div class="card">
      <div class="card-h"><h3>Firmware</h3>{#if nUpdates}<span class="badge accent">{nUpdates} update{nUpdates > 1 ? 's' : ''}</span>{/if}<span class="grow"></span>
        {#if hasServer()}<button class="btn sm ghost icon" title="Refresh from the printer" onclick={() => refreshFacts()}><RefreshCw size={14} /></button>{/if}
        <button class="btn sm ghost" onclick={() => go('firmware')}>Manage <ArrowUpRight size={14} /></button></div>
      <div class="list">
        {#if facts.server?.klipper}<div class="li"><span class="k">Klipper</span><span class="val">{facts.server.klipper}</span></div>{/if}
        {#if facts.server?.moonraker}<div class="li"><span class="k">Moonraker</span><span class="val">{facts.server.moonraker}</span></div>{/if}
        {#if facts.server?.octoprint}<div class="li"><span class="k">OctoPrint</span><span class="val">{facts.server.octoprint}</span></div>{/if}
        {#if st?.mcu?.chip}<div class="li"><span class="k">MCU</span><span class="val">{st.mcu.chip}</span><span class="faint tiny">{st.mcu.version}</span></div>{/if}
        {#if sysPkgs}<div class="li"><span class="k">System</span><span>{sysPkgs} OS packages can be updated</span></div>{/if}
        {#if !facts.server}<div class="li faint">{hasServer() ? 'Not read yet.' : `${FIRMWARE_LABEL[p.firmware] || 'Firmware'}. Connect a print server for versions and updates.`}</div>{/if}
      </div>
    </div>

    <div class="card">
      <div class="card-h"><h3>Machine</h3></div>
      <div class="list">
        <div class="li"><span class="k">Extruder</span><span>{p.extruder ? cap(p.extruder === 'direct' ? 'direct drive' : p.extruder) : 'Not set'}</span>{#if !p.extruder}<button class="btn sm ghost" onclick={() => (app.printerEdit = { id: p.id })}>Set</button>{/if}</div>
        {#if facts.kinematics}<div class="li"><span class="k">Kinematics</span><span>{cap(facts.kinematics)}</span></div>{/if}
        {#if facts.max_accel}<div class="li"><span class="k"><Gauge size={13} /> Limits</span><span class="val">{facts.max_velocity} mm/s · {facts.max_accel} mm/s²</span></div>{/if}
        {#if facts.probe}<div class="li"><span class="k">Probe</span><span>{facts.probe === 'bltouch' ? 'BLTouch / CR Touch' : facts.probe}</span>{#if st?.mesh?.range != null}<span class="faint tiny">mesh range {st.mesh.range.toFixed(3)} mm</span>{/if}</div>{/if}
        {#if facts.pressure_advance != null}<div class="li"><span class="k">Pressure advance</span><span class="val">{facts.pressure_advance}</span></div>{/if}
        {#if p.display_resolved}<div class="li"><span class="k">Screen</span><span>{p.display_label}</span>{#if p.display_supported}<button class="btn sm ghost" onclick={() => go('display')}>Design</button>{/if}</div>{/if}
      </div>
    </div>

    {#if isMoon && live?.connected}<NozzleHeight />{/if}

    {#if printing}
      <div class="card">
        <div class="card-h"><h3>This print</h3></div>
        <div class="list">
          <div class="li"><span class="k"><Layers size={13} /> Layer</span><span class="val">{st.layer ?? '—'}{st.layers ? ` / ${st.layers}` : ''}</span></div>
          <div class="li"><span class="k">Speed</span><span class="val">{st.speed_factor != null ? Math.round(st.speed_factor * 100) + '%' : '—'}</span></div>
          <div class="li"><span class="k"><Fan size={13} /> Part fan</span><span class="val">{st.fan != null ? Math.round(st.fan * 100) + '%' : '—'}</span></div>
          <div class="li"><span class="k">Elapsed</span><span class="val">{dur(st.print_duration)}</span></div>
        </div>
      </div>
    {/if}

    {#if jobs?.length}
      <div class="card">
        <div class="card-h"><h3>Recent prints</h3></div>
        <div class="list">
          {#each jobs.slice(0, 5) as j}
            <div class="li"><span class="dot {jobTone(j.status)}"></span><span class="truncate grow">{fileName(j.file)}</span><span class="faint tiny">{j.status === 'in_progress' ? 'now' : ago(j.start)}</span></div>
          {/each}
        </div>
      </div>
    {/if}
  </div>
</div>

<style>
  .connect { display: flex; align-items: center; gap: 16px; padding: 18px 20px; }
  .connect .ic, .tile .label :global(svg) { color: var(--accent-ink); }
  .connect .ic { width: 42px; height: 42px; border-radius: var(--r); background: var(--accent-soft); display: grid; place-items: center; }
  .tiles { display: grid; grid-template-columns: 1.5fr 1fr 1fr 1fr; gap: 14px; }
  .tile { background: var(--surface); border: var(--bw) solid var(--line); border-radius: var(--r-lg); padding: 16px 18px; display: grid; gap: 4px; box-shadow: var(--shadow-card); min-width: 0; }
  .tile .label { display: flex; align-items: center; gap: 6px; }
  .big { font: 600 28px/1.15 var(--font-display); letter-spacing: -0.02em; font-variant-numeric: tabular-nums; }
  .tile.live .big { color: var(--accent-ink); }
  .sub { font-size: 12.5px; color: var(--fg-3); min-height: 18px; }
  .tile .bar { margin-top: 6px; }
  .cols { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(340px, 100%), 1fr)); gap: 14px; margin-top: 14px; }
  .li { font-size: 13px; }
  button.li { width: 100%; border: 0; background: transparent; color: var(--fg); font: inherit; text-align: left; }
  .k { width: 120px; flex: none; color: var(--fg-3); font-size: 12.5px; display: inline-flex; gap: 5px; align-items: center; }
  .li .btn { margin-left: auto; }
  .ok { display: flex; gap: 8px; align-items: center; color: var(--fg-2); }
  .ok :global(svg) { color: var(--good); }
  .more { padding: 8px 18px 12px; }
  @media (max-width: 1000px) { .tiles { grid-template-columns: 1fr 1fr; } }
</style>
