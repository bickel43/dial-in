<script>
  import { app, go, printer, switchPrinter, setPref, loadSlicer, refreshFacts, toast, hasServer } from '../lib/state.svelte.js';
  import { TOPICS, SETTINGS } from '../lib/engine.js';
  import { THEMES } from '../lib/themes.js';
  import { Search, CornerDownLeft } from '@lucide/svelte';
  import { fade } from 'svelte/transition';

  let text = $state('');
  let sel = $state(0);
  let input = $state();
  let listEl = $state();

  const p = $derived(printer());
  const all = $derived([
    ...[['overview', 'Overview'], ['diagnose', 'Diagnose'], ['tune', 'Tune slicer'], ['firmware', 'Firmware'], ...(p?.display_supported ? [['display', 'Display designer']] : []), ['history', 'History and revert'], ['settings', 'Settings']]
      .map(([id, label]) => ({ group: 'Go to', label, run: () => go(id) })),
    { group: 'Go to', label: 'Settings: Appearance and themes', run: () => go('settings', 'appearance') },
    { group: 'Go to', label: 'Settings: Printers and connections', run: () => go('settings', 'printers') },
    { group: 'Go to', label: 'All slicer settings', run: () => go('tune', 'settings') },
    { group: 'Go to', label: 'Health check', run: () => go('diagnose') },
    ...TOPICS.filter(t => t.kind === 'problem').map(t => ({ group: 'Fix a problem', label: t.title, hint: t.group, words: t.summary + ' ' + (t.look || ''), run: () => go('diagnose', t.id) })),
    ...TOPICS.filter(t => t.kind === 'feature').map(t => ({ group: 'Dial in', label: t.title, words: t.summary, run: () => go('tune', t.id) })),
    ...app.printers.filter(x => x.id !== app.active).map(x => ({ group: 'Switch printer', label: x.name, hint: x.model, run: () => switchPrinter(x.id) })),
    ...(app.plan.length ? [{ group: 'Actions', label: `Review the change plan (${app.plan.length})`, words: 'plan apply changes', run: () => (app.planOpen = true) }] : []),
    { group: 'Actions', label: 'Add a printer', run: () => (app.printerEdit = { new: true }) },
    { group: 'Actions', label: 'Reload presets from the slicer', run: async () => { await loadSlicer(true); toast('Presets reloaded.'); } },
    ...(hasServer() ? [{ group: 'Actions', label: 'Refresh printer details from the print server', run: () => refreshFacts() }] : []),
    ...THEMES.map(t => ({ group: 'Theme', label: `Use the ${t.name} theme`, hint: t.from, run: () => setPref('theme', t.id) })),
    ...Object.entries(SETTINGS).map(([k, m]) => ({ group: 'Slicer setting', label: m.label, hint: k, words: m.where, run: () => { app.settingsQuery = m.label; go('tune', 'settings'); } })),
  ]);

  const results = $derived.by(() => {
    const words = text.toLowerCase().split(/\s+/).filter(Boolean);
    const pool = words.length ? all.filter(i => { const h = `${i.label} ${i.hint || ''} ${i.words || ''} ${i.group}`.toLowerCase(); return words.every(w => h.includes(w)); })
      : all.filter(i => ['Go to', 'Actions', 'Switch printer'].includes(i.group));
    return pool.slice(0, 60);
  });

  $effect(() => { if (app.palette) { text = ''; sel = 0; queueMicrotask(() => input?.focus()); } });
  $effect(() => { text; sel = 0; });
  $effect(() => { listEl?.querySelector(`[data-i="${sel}"]`)?.scrollIntoView({ block: 'nearest' }); });

  function run(i) { app.palette = false; i?.run(); }
  function key(e) {
    if (e.key === 'ArrowDown') { sel = Math.min(sel + 1, results.length - 1); e.preventDefault(); }
    else if (e.key === 'ArrowUp') { sel = Math.max(sel - 1, 0); e.preventDefault(); }
    else if (e.key === 'Enter') { run(results[sel]); e.preventDefault(); }
    else if (e.key === 'Escape') { app.palette = false; }
  }
</script>

{#if app.palette}
  <div class="bg" transition:fade={{ duration: 100 }} onmousedown={(e) => { if (e.target === e.currentTarget) app.palette = false; }} role="presentation">
    <div class="pal" role="dialog" aria-modal="true" aria-label="Command palette">
      <div class="in">
        <Search size={17} />
        <input bind:this={input} bind:value={text} onkeydown={key} placeholder="Search problems, settings, pages and actions" aria-label="Search" />
        <kbd>Esc</kbd>
      </div>
      <div class="list" bind:this={listEl} role="listbox">
        {#each results as r, i}
          {#if i === 0 || results[i - 1].group !== r.group}<div class="g label">{r.group}</div>{/if}
          <button role="option" aria-selected={i === sel} data-i={i} class:on={i === sel} onmousemove={() => (sel = i)} onclick={() => run(r)}>
            <span class="truncate">{r.label}</span>
            {#if r.hint}<span class="hint truncate">{r.hint}</span>{/if}
            {#if i === sel}<CornerDownLeft size={14} />{/if}
          </button>
        {:else}
          <div class="none">Nothing matches "{text}"</div>
        {/each}
      </div>
    </div>
  </div>
{/if}

<style>
  .bg { position: fixed; inset: 0; z-index: 85; background: rgb(0 0 0 / .4); display: flex; justify-content: center; align-items: flex-start; padding-top: 14vh; }
  .pal { width: min(620px, 92vw); background: var(--surface); border: var(--bw) solid var(--line-2); border-radius: calc(var(--r-lg) + 2px); box-shadow: var(--shadow-pop); overflow: hidden; }
  .in { display: flex; align-items: center; gap: 10px; padding: 0 16px; height: 54px; border-bottom: 1px solid var(--line); color: var(--fg-3); }
  .in input { flex: 1; height: 100%; border: 0; background: transparent; color: var(--fg); font: 15px var(--font); outline: none; }
  .list { max-height: 52vh; overflow: auto; padding: 6px; }
  .g { padding: 10px 10px 4px; }
  button { width: 100%; display: flex; align-items: center; gap: 10px; padding: 9px 10px; border: 0; border-radius: var(--r-sm); background: transparent; color: var(--fg); font: 13.5px var(--font); text-align: left; cursor: pointer; }
  button.on { background: var(--hover); }
  .hint { margin-left: auto; color: var(--fg-3); font-size: 12px; max-width: 45%; }
  button.on .hint { margin-left: auto; }
  .none { padding: 28px; text-align: center; color: var(--fg-3); }
</style>
