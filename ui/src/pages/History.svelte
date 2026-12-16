<script>
  import { untrack } from 'svelte';
  import { app, setOutcome, revert, confirm, fail, loadSlicer, toast, env } from '../lib/state.svelte.js';
  import { api, q } from '../lib/api.js';
  import { first, SETTINGS } from '../lib/engine.js';
  import { ago } from '../lib/format.js';
  import { ArrowRight, Undo2, RotateCcw } from '@lucide/svelte';

  const cps = $derived(app.slicer?.checkpoints || []);
  const slots = $derived(app.slicer?.slicer?.slots || {});
  let drift = $state(null);
  async function loadDrift() { const r = await api(q('/api/drift', { printer: app.active })); drift = r.ok ? r.data.presets : []; }
  $effect(() => { app.slicer?.checkpoints?.length; app.active; untrack(loadDrift); });

  const OUT = [['better', 'Better'], ['same', 'No change'], ['worse', 'Worse'], ['fixed', 'Fixed']];
  const badge = c => c.status === 'reverted' ? ['', 'Reverted'] : c.outcome === 'fixed' ? ['good', 'Fixed'] : c.outcome === 'better' ? ['good', 'Better'] : c.outcome === 'worse' ? ['bad', 'Worse'] : c.outcome === 'same' ? ['', 'No change'] : ['warn', 'Waiting for a test print'];
  const shown = v => (v === null || v === undefined ? 'inherited' : String(first(v)));

  async function restore(p) {
    const e = env();
    const ok = await confirm({ title: 'Restore the original preset?', danger: true, body: `This puts "${p.name}" back to the copy saved before Dial-in first changed it. Later edits to it, including ones made in ${e.slicerName}, are replaced. A backup of the current version is kept.`, ok: 'Restore original' });
    if (!ok) return;
    if (app.slicer?.running) return confirm({ title: `Close ${e.slicerName} first`, body: 'Close it, then restore.', cancel: null });
    const r = await api('/api/restore_original', { printer: app.active, ptype: p.ptype, stem: p.stem });
    if (!r.ok) return fail(r);
    await loadSlicer(true);
    toast(`Restored. Reopen ${e.slicerName} to load it.`, 'good');
  }
</script>

<div class="page">
  <div class="page-head">
    <div class="grow">
      <div class="eyebrow">History</div>
      <h1>Checkpoints and revert</h1>
      <div class="sub">Every apply is a checkpoint with a backup. Rate it after a test print and revert anything that didn't help.</div>
    </div>
  </div>

  {#if !cps.length}
    <div class="card empty"><h3>No changes yet</h3>Changes you apply to {app.slicer?.slicer?.name || 'your slicer'} show up here.</div>
  {:else}
    <div class="timeline">
      {#each cps as c (c.id)}
        {@const [tone, text] = badge(c)}
        <div class="cp" class:rev={c.status === 'reverted'}>
          <div class="rail-dot"><span class="dot {tone || ''}"></span></div>
          <div class="card body">
            <div class="head"><span class="t">{c.title}</span><span class="badge {tone}">{text}</span><span class="grow"></span><span class="faint small">{ago(c.time)} · {new Date(c.time * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}</span></div>
            <div class="chs">
              {#each c.changes as ch}
                <div class="ch"><span class="l">{ch.label}</span><span class="faint tiny truncate">{slots[ch.ptype] || ch.ptype}: {ch.preset}</span>
                  <span class="val faint">{ch.shown_before ?? shown(ch.before)}</span><ArrowRight size={12} /><span class="val">{ch.shown_after ?? shown(ch.after)}</span></div>
              {/each}
            </div>
            {#if c.status === 'applied'}
              <div class="acts">
                {#each OUT as [o, l]}<button class="btn sm" class:primary={c.outcome === o} onclick={() => setOutcome(c, o)}>{l}</button>{/each}
                <span class="grow"></span>
                <button class="btn sm ghost danger" onclick={() => revert(c)}><Undo2 size={14} /> Revert</button>
              </div>
            {/if}
            {#if c.note}<div class="faint small">{c.note}</div>{/if}
          </div>
        </div>
      {/each}
    </div>
  {/if}

  <div class="section-h"><h2>Drift from original</h2><span class="faint small">Everything that differs from each preset's original copy, including edits made in the slicer</span></div>
  {#if drift === null}<div class="card pad faint">Loading…</div>
  {:else if !drift.length}<div class="card pad faint">Dial-in hasn't changed any preset yet.</div>
  {:else}
    <div class="grid">
      {#each drift as p}
        <div class="card">
          <div class="card-h"><h3>{slots[p.ptype] || p.ptype}: {p.name}</h3>{#if p.diffs.length}<span class="badge warn">{p.diffs.length} changed</span>{:else}<span class="badge good">Same as original</span>{/if}
            <span class="grow"></span>{#if p.diffs.length}<button class="btn sm ghost danger" onclick={() => restore(p)}><RotateCcw size={14} /> Restore original</button>{/if}</div>
          {#if p.diffs.length}
            <div class="list">
              {#each p.diffs as d}<div class="li"><span class="grow">{SETTINGS[d.key]?.label || d.key}</span><span class="val faint">{shown(d.original)}</span><ArrowRight size={12} /><span class="val">{shown(d.now)}</span></div>{/each}
            </div>
          {/if}
        </div>
      {/each}
    </div>
  {/if}
</div>

<style>
  .timeline { display: grid; gap: 12px; position: relative; }
  .timeline::before { content: ''; position: absolute; left: 7px; top: 14px; bottom: 14px; width: 1px; background: var(--line-2); }
  .cp { display: grid; grid-template-columns: 16px 1fr; gap: 16px; }
  .rail-dot { padding-top: 20px; display: flex; justify-content: center; position: relative; }
  .rail-dot .dot { box-shadow: 0 0 0 4px var(--bg); }
  .body { padding: 14px 18px; display: grid; gap: 10px; }
  .cp.rev .body { opacity: .7; }
  .head { display: flex; align-items: center; gap: 10px; }
  .t { font-weight: 650; }
  .chs { display: grid; gap: 4px; }
  .ch { display: grid; grid-template-columns: minmax(140px, auto) minmax(0, 1fr) auto auto auto; gap: 8px; align-items: center; font-size: 13px; }
  .ch :global(svg) { color: var(--fg-3); }
  .acts { display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
  .li :global(svg) { color: var(--fg-3); }
</style>
