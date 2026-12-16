<script>
  import { app, env, planRemove, planText, applyPlan, toast } from '../lib/state.svelte.js';
  import { display, TOPICS } from '../lib/engine.js';
  import { ArrowRight, X, Copy, ListChecks, Trash2 } from '@lucide/svelte';
  import { fly, fade } from 'svelte/transition';

  const e = $derived(env());
  const n = $derived(app.plan.length);
  const title = $derived(TOPICS.find(t => t.id === app.plan[0]?.topic)?.title || (app.plan[0]?.topic === 'health' ? 'Health check fixes' : 'Changes'));
  const presets = $derived(app.slicer?.presets || {});
  const groups = $derived(Object.entries(Object.groupBy ? Object.groupBy(app.plan, p => p.ptype) : app.plan.reduce((a, p) => ((a[p.ptype] ||= []).push(p), a), {})));
  const slotLabel = $derived(app.slicer?.slicer?.slots || {});

  async function copy() { await navigator.clipboard.writeText(planText()); toast('Copied. Paste it anywhere, or change these in the slicer by hand.'); }
  function key(ev) { if (app.planOpen && ev.key === 'Escape') app.planOpen = false; }
</script>

<svelte:window onkeydown={key} />

{#if n && !app.planOpen}
  <div class="dock" transition:fly={{ y: 20, duration: 200 }}>
    <span class="n">{n}</span>
    <span class="t">change{n > 1 ? 's' : ''} in your plan</span>
    <button class="btn sm ghost" onclick={() => (app.planOpen = true)}><ListChecks size={14} /> Review</button>
    <button class="btn sm primary" onclick={() => applyPlan(title)} disabled={app.slicer?.running} title={app.slicer?.running ? `Close ${e.slicerName} first` : ''}>Apply to {e.slicerName}</button>
  </div>
{/if}

{#if app.planOpen}
  <button class="scrim" aria-label="Close" onclick={() => (app.planOpen = false)} transition:fade={{ duration: 120 }}></button>
  <aside class="sheet" transition:fly={{ x: 40, duration: 200 }} aria-label="Change plan">
    <header>
      <div><div class="eyebrow">Change plan</div><h2>{title}</h2></div>
      <button class="btn icon ghost" onclick={() => (app.planOpen = false)} aria-label="Close"><X size={18} /></button>
    </header>
    <div class="body">
      {#if !n}<div class="empty">Nothing in the plan yet. Tick suggestions to add them.</div>{/if}
      {#each groups as [slot, items]}
        <div class="grp">
          <div class="label">{slotLabel[slot] || slot} · <span class="muted">{presets[slot]?.name || ''}</span></div>
          {#each items as p (p.key)}
            <div class="item">
              <div class="what"><span>{p.label}</span><span class="faint tiny">{p.where || p.key}</span></div>
              <div class="chg"><span class="val muted">{display(e, p.key, p.current)}</span><ArrowRight size={13} /><span class="val to">{display(e, p.key, p.value)}</span></div>
              <button class="btn icon sm ghost" onclick={() => planRemove(p.key)} aria-label="Remove {p.label}"><X size={14} /></button>
            </div>
          {/each}
        </div>
      {/each}
      {#if app.slicer?.running}<div class="note warn">{e.slicerName} is open. Close it before applying, or it will overwrite these changes when it closes.</div>{/if}
      <p class="faint small">A backup is taken before anything is written. Each apply becomes a checkpoint you can rate and revert in History.</p>
    </div>
    <footer>
      <button class="btn ghost sm" onclick={() => { app.plan = []; app.planOpen = false; }}><Trash2 size={14} /> Clear</button>
      <button class="btn sm" onclick={copy}><Copy size={14} /> Copy list</button>
      <span class="grow"></span>
      <button class="btn primary" disabled={!n || app.slicer?.running} onclick={() => applyPlan(title)}>Apply {n} to {e.slicerName}</button>
    </footer>
  </aside>
{/if}

<style>
  .dock { position: fixed; z-index: 40; bottom: 20px; left: calc(var(--rail-w) + (100vw - var(--rail-w)) / 2); transform: translateX(-50%); display: flex; align-items: center; gap: 10px; padding: 7px 7px 7px 10px; border-radius: calc(var(--r) + 6px); background: var(--surface); border: var(--bw) solid var(--line-2); box-shadow: var(--shadow-pop); }
  .n { min-width: 26px; height: 26px; padding: 0 7px; border-radius: 13px; background: var(--accent); color: var(--accent-fg); font: 700 13px/26px var(--font); text-align: center; }
  .t { font-size: 13px; font-weight: 550; margin-right: 6px; }
  .scrim { position: fixed; inset: 0; z-index: 60; background: rgb(0 0 0 / .3); border: 0; }
  .sheet { position: fixed; z-index: 61; top: 0; right: 0; bottom: 0; width: min(460px, 100vw); background: var(--surface); border-left: var(--bw) solid var(--line-2); box-shadow: var(--shadow-pop); display: flex; flex-direction: column; }
  header { display: flex; align-items: flex-start; justify-content: space-between; padding: 20px 20px 14px; border-bottom: 1px solid var(--line); }
  header h2 { font-size: 18px; margin-top: 4px; }
  .body { flex: 1; overflow: auto; padding: 16px 20px; display: grid; gap: 18px; align-content: start; }
  .grp { display: grid; gap: 6px; }
  .item { display: grid; grid-template-columns: 1fr auto auto; align-items: center; gap: 10px; padding: 10px 12px; border-radius: var(--r); background: var(--surface-2); border: var(--bw) solid var(--line); }
  .what { display: grid; min-width: 0; font-size: 13px; font-weight: 550; }
  .chg { display: flex; align-items: center; gap: 6px; color: var(--fg-3); }
  .to { color: var(--fg); font-weight: 650; }
  footer { display: flex; gap: 8px; align-items: center; padding: 14px 20px; border-top: 1px solid var(--line); }
</style>
