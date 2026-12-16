<script>
  import { app, go, env, loadSlicer, toast, fail } from '../lib/state.svelte.js';
  import { api } from '../lib/api.js';
  import { TOPICS, SETTINGS, first } from '../lib/engine.js';
  import { RefreshCw, ChevronRight, Link2, Unlink2, Search, LoaderCircle } from '@lucide/svelte';

  let { view } = $props();
  const S = $derived(app.slicer);
  const e = $derived(env());
  const features = TOPICS.filter(t => t.kind === 'feature');
  let mode = $state('mine');
  let filter = $state(app.settingsQuery || '');
  $effect(() => { if (app.settingsQuery) { filter = app.settingsQuery; mode = 'all'; app.settingsQuery = ''; } });

  async function select(slot, name) {
    const sel = { follow: false, ...Object.fromEntries(Object.keys(S.slicer.slots).map(k => [k, S.selected[k]])), [slot]: name };
    const r = await api('/api/slicer/select', { printer: app.active, selection: sel });
    if (r.ok) { app.slicer = r.data; app.plan = []; } else fail(r);
  }
  async function follow(on) {
    const r = await api('/api/slicer/select', { printer: app.active, selection: on ? { follow: true } : { follow: false, ...S.selected } });
    if (r.ok) { app.slicer = r.data; app.plan = []; } else fail(r);
  }
  async function reload() { await loadSlicer(true); toast(`Presets reloaded from ${e.slicerName}.`); }

  const humanize = (key) => { const t = String(key).replace(/_/g, ' ').trim(); return t.charAt(0).toUpperCase() + t.slice(1); };
  const rows = $derived.by(() => {
    if (!S?.config) return [];
    const f = filter.toLowerCase().trim();
    return Object.keys(S.config).sort().filter(k => {
      const src = S.sources[k] || {};
      if (mode === 'mine' && !src.user) return false;
      if (mode === 'known' && !SETTINGS[k]) return false;
      if (!f) return true;
      return `${k} ${SETTINGS[k]?.label || ''} ${S.native?.[k] || ''} ${JSON.stringify(S.config[k])}`.toLowerCase().includes(f);
    });
  });
  const show = v => { const s = Array.isArray(v) ? v.join(', ') : String(v ?? ''); return s.length > 90 ? s.slice(0, 88) + '…' : s; };
</script>

<div class="page">
  <div class="page-head">
    <div class="grow">
      <div class="eyebrow">Tune slicer</div>
      <h1>{S?.slicer?.name || 'Slicer'}</h1>
      <div class="sub">Guides for each feature, and every setting in effect. Changes go into a plan you apply with a backup.</div>
    </div>
    <div class="seg" role="tablist">
      <button aria-pressed={view !== 'settings'} onclick={() => go('tune')}>Guides</button>
      <button aria-pressed={view === 'settings'} onclick={() => go('tune', 'settings')}>All settings</button>
    </div>
    <button class="btn" onclick={reload} disabled={app.slicerLoading}>{#if app.slicerLoading}<LoaderCircle size={15} class="spin" />{:else}<RefreshCw size={15} />{/if} Reload</button>
  </div>

  {#if !S}
    <div class="card pad faint">Reading slicer settings…</div>
  {:else if !S.found}
    <div class="note warn">{S.error || `${S.slicer?.name} wasn't found on this computer. Open it once so it creates its settings folder, or pick another slicer for this printer in Settings.`}</div>
  {:else}
    <div class="card presets">
      {#each Object.entries(S.slicer.slots) as [slot, label]}
        <label class="field">
          <span>{label}{#if S.presets?.[slot] && !S.presets[slot].user}<span class="badge">built-in</span>{/if}</span>
          <select class="select" value={S.selected[slot]} onchange={(ev) => select(slot, ev.currentTarget.value)} disabled={S.follow}>
            {#if ![...S.names[slot].user, ...S.names[slot].system].includes(S.selected[slot])}<option value={S.selected[slot]}>{S.selected[slot] || '—'}</option>{/if}
            {#if S.names[slot].user.length}<optgroup label="Your presets">{#each S.names[slot].user as n}<option value={n}>{n}</option>{/each}</optgroup>{/if}
            {#if S.names[slot].system.length}<optgroup label="Built-in">{#each S.names[slot].system as n}<option value={n}>{n}</option>{/each}</optgroup>{/if}
          </select>
        </label>
      {/each}
      <button class="btn follow" class:on={S.follow} onclick={() => follow(!S.follow)} title="Use whatever is selected in the slicer">
        {#if S.follow}<Link2 size={15} /> Following {S.slicer.name}{:else}<Unlink2 size={15} /> Follow {S.slicer.name}{/if}
      </button>
    </div>
    {#if S.errors?.length}<div class="note warn" style="margin-top:12px">{S.errors.join(' · ')}</div>{/if}
    {#if S.running}<div class="note warn" style="margin-top:12px">{S.slicer.name} is open. You can plan changes now; close it before applying.</div>{/if}

    {#if view !== 'settings'}
      <div class="section-h"><h2>Dial in a feature</h2></div>
      <div class="feats">
        {#each features as t (t.id)}
          <button class="feat" onclick={() => go('tune', t.id)}>
            <span class="ft">{t.title}</span><span class="fs">{t.summary}</span><ChevronRight size={15} />
          </button>
        {/each}
      </div>
    {:else}
      <div class="filters">
        <div class="search"><Search size={15} /><input bind:value={filter} placeholder="Filter by name, key or value" aria-label="Filter settings" /></div>
        <div class="seg">
          {#each [['mine', 'Changed in your presets'], ['known', 'Common'], ['all', 'Everything']] as [m, l]}<button aria-pressed={mode === m} onclick={() => (mode = m)}>{l}</button>{/each}
        </div>
        <span class="faint small">{rows.length} of {Object.keys(S.config).length}</span>
      </div>
      <div class="card tbl">
        <table class="table">
          <thead><tr><th>Setting</th><th>Key</th><th>Value</th><th>From</th></tr></thead>
          <tbody>
            {#each rows.slice(0, 600) as k (k)}
              <tr><td>{SETTINGS[k]?.label || humanize(S.native?.[k] || k)}</td><td class="val faint">{S.native?.[k] || k}</td><td class="val">{show(S.config[k])}</td>
                <td class="faint small">{S.sources[k]?.default ? `${S.slicer.name} default` : S.sources[k]?.preset || ''}</td></tr>
            {:else}<tr><td colspan="4" class="faint">Nothing matches.</td></tr>{/each}
          </tbody>
        </table>
      </div>
      {#if rows.length > 600}<p class="faint small" style="margin-top:8px">Showing the first 600. Filter to narrow it down.</p>{/if}
    {/if}
  {/if}
</div>

<style>
  .presets { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)) auto; gap: 14px; align-items: end; padding: 16px 18px; }
  .presets .field > span:first-child { display: flex; gap: 8px; align-items: center; }
  .follow.on { background: var(--accent-soft); color: var(--accent-ink); border-color: var(--accent); }
  .feats { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 10px; }
  .feat { position: relative; display: grid; gap: 4px; text-align: left; padding: 16px 36px 16px 16px; border-radius: var(--r); border: var(--bw) solid var(--line); background: var(--surface); color: var(--fg); cursor: pointer; font: inherit; box-shadow: var(--shadow-card); transition: background var(--t), border-color var(--t); }
  .feat:hover { background: var(--hover); border-color: var(--line-2); }
  .feat :global(svg) { position: absolute; right: 13px; top: 18px; color: var(--fg-3); }
  .ft { font-weight: 650; font-size: 14px; }
  .fs { font-size: 12.5px; color: var(--fg-3); }
  .filters { display: flex; align-items: center; gap: 12px; margin: 22px 0 12px; flex-wrap: wrap; }
  .search { flex: 1; min-width: 240px; display: flex; align-items: center; gap: 8px; height: 36px; padding: 0 12px; border-radius: var(--r-sm); border: var(--bw) solid var(--line-2); background: var(--surface); color: var(--fg-3); }
  .search:focus-within { border-color: var(--accent); }
  .search input { flex: 1; border: 0; background: none; outline: none; color: var(--fg); font: 13.5px var(--font); }
  .tbl { max-height: 64vh; overflow: auto; }
  @media (max-width: 1000px) { .presets { grid-template-columns: 1fr; } }
</style>
