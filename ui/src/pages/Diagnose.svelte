<script>
  import { untrack } from 'svelte';
  import { app, go, env, printer, pendingCheckpoints } from '../lib/state.svelte.js';
  import { api, q, errorText } from '../lib/api.js';
  import { TOPICS, findings as allFindings } from '../lib/engine.js';
  import HealthList from '../components/HealthList.svelte';
  import CheckpointBanner from '../components/CheckpointBanner.svelte';
  import { Search, ScrollText, RotateCw, LoaderCircle, ChevronRight, CircleCheck } from '@lucide/svelte';

  const p = $derived(printer());
  let filter = $state('');
  const problems = $derived(TOPICS.filter(t => t.kind === 'problem'));
  const groups = $derived.by(() => {
    const f = filter.toLowerCase().trim();
    const out = {};
    for (const t of problems) if (!f || `${t.title} ${t.summary} ${t.look || ''} ${t.group}`.toLowerCase().includes(f)) (out[t.group] ||= []).push(t);
    return Object.entries(out);
  });
  const findings = $derived(allFindings(env(), !!app.slicer?.found));
  const isMoon = $derived(p?.server?.type === 'moonraker' && p?.server?.url);
  const warnings = $derived(p?.facts?.warnings || []);
  const pendingFor = id => pendingCheckpoints().some(c => c.topic === id);

  let logs = $state(null);
  let logErr = $state('');
  let loading = $state(false);
  async function loadLogs() {
    loading = true; logErr = '';
    const r = await api(q('/api/printer/logs', { printer: app.active }));
    loading = false;
    if (r.ok) logs = r.data; else logErr = errorText(r.data);
  }
  $effect(() => { app.active; untrack(() => { if (isMoon) loadLogs(); }); });
</script>

<div class="page">
  <div class="page-head">
    <div class="grow">
      <div class="eyebrow">Diagnose</div>
      <h1>What's going wrong?</h1>
      <div class="sub">Pick what you see on the print. Suggestions come from your current {app.slicer?.slicer?.name || 'slicer'} settings{isMoon ? ', and the printer itself is checked below' : ''}.</div>
    </div>
  </div>

  {#each pendingCheckpoints().slice(0, 1) as cp (cp.id)}<CheckpointBanner {cp} />{/each}

  <div class="search">
    <Search size={16} />
    <input bind:value={filter} placeholder="Describe it: stringing, gaps in walls, warping, layer shift…" aria-label="Search problems" />
  </div>

  <div class="groups">
    {#each groups as [g, ts]}
      <section>
        <div class="label">{g}</div>
        <div class="tiles">
          {#each ts as t (t.id)}
            <button class="prob" onclick={() => go('diagnose', t.id)}>
              <span class="pt">{t.title}{#if pendingFor(t.id)}<span class="dot accent" title="Waiting for your test result"></span>{/if}</span>
              <span class="pl">{t.look || t.summary}</span>
              <ChevronRight size={15} />
            </button>
          {/each}
        </div>
      </section>
    {:else}
      <div class="empty card">No problem matches "{filter}". Try a different word, or check the guides under Tune slicer.</div>
    {/each}
  </div>

  {#if isMoon}
    <div class="section-h"><h2>From the printer</h2><span class="faint small">klippy.log and config warnings</span><span class="grow"></span>
      <button class="btn sm ghost" onclick={loadLogs} disabled={loading}>{#if loading}<LoaderCircle size={14} class="spin" />{:else}<RotateCw size={14} />{/if} Scan again</button></div>
    <div class="card">
      <div class="list">
        {#if logErr}<div class="li"><span class="badge bad">Error</span><span>{logErr}</span></div>
        {:else if !logs}<div class="li faint"><LoaderCircle size={14} class="spin" /> Reading the end of klippy.log…</div>
        {:else}
          {#each warnings as w}<div class="li"><span class="badge warn">Config</span><span>{w.message || JSON.stringify(w)}</span></div>{/each}
          {#each logs.issues as i}
            <div class="li issue">
              <span class="badge bad">{i.count}×</span>
              <div class="grow"><div>{i.message}</div><div class="ex mono faint">{i.example}</div></div>
            </div>
          {/each}
          {#if !logs.issues.length && !warnings.length}
            <div class="li"><CircleCheck size={16} class="okc" /><span>No known errors in the last {Math.round(logs.bytes / 1000)} KB of klippy.log.</span><span class="faint tiny">{logs.restarts} restart{logs.restarts === 1 ? '' : 's'} logged</span></div>
          {/if}
        {/if}
      </div>
    </div>
  {/if}

  <div class="section-h"><h2>Settings health check</h2><span class="faint small">Things in your slicer and on your printer that probably aren't what you meant</span></div>
  {#if app.slicer?.found || findings.length}<HealthList {findings} />{:else}<div class="card pad faint">{app.slicer ? 'Slicer settings not found.' : 'Loading…'}</div>{/if}
  <p class="faint small" style="margin-top:14px"><ScrollText size={13} /> Logs are read only. Nothing on the printer changes from this page.</p>
</div>

<style>
  .search { display: flex; align-items: center; gap: 10px; height: 46px; padding: 0 16px; border-radius: var(--r-lg); background: var(--surface); border: var(--bw) solid var(--line-2); color: var(--fg-3); box-shadow: var(--shadow-card); }
  .search:focus-within { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
  .search input { flex: 1; height: 100%; border: 0; background: transparent; outline: none; color: var(--fg); font: 14.5px var(--font); }
  .groups { display: grid; gap: 22px; margin-top: 22px; }
  section .label { margin-bottom: 8px; }
  .tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 10px; }
  .prob { position: relative; display: grid; align-content: start; gap: 3px; text-align: left; padding: 13px 34px 13px 15px; border-radius: var(--r); border: var(--bw) solid var(--line); background: var(--surface); color: var(--fg); cursor: pointer; font: inherit; box-shadow: var(--shadow-card); transition: border-color var(--t), transform var(--t), background var(--t); }
  .prob:hover { border-color: var(--line-2); background: var(--hover); }
  .prob :global(svg) { position: absolute; right: 12px; top: 15px; color: var(--fg-3); }
  .pt { font-weight: 600; font-size: 13.5px; display: flex; align-items: center; gap: 7px; }
  .pl { font-size: 12.5px; line-height: 1.45; max-height: 2.9em; color: var(--fg-3); display: -webkit-box; -webkit-line-clamp: 2; line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
  .issue { align-items: flex-start; }
  .ex { font-size: 11.5px; margin-top: 2px; word-break: break-all; }
  .li :global(.okc) { color: var(--good); }
</style>
