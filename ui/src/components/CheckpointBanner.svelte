<script>
  import { setOutcome, revert } from '../lib/state.svelte.js';
  import { first } from '../lib/engine.js';
  import { ago } from '../lib/format.js';
  import { FlaskConical, ArrowRight } from '@lucide/svelte';
  let { cp } = $props();
  const OUT = [['better', 'Better'], ['same', 'No change'], ['worse', 'Worse'], ['fixed', 'Fixed it']];
</script>

<div class="banner">
  <div class="ic"><FlaskConical size={18} /></div>
  <div class="main">
    <div class="t"><b>How did the test print go?</b> <span class="faint small">{cp.title} · applied {ago(cp.time)}</span></div>
    <div class="chg">
      {#each cp.changes as ch}
        <span class="c">{ch.label} <span class="val faint">{ch.shown_before ?? first(ch.before) ?? 'inherited'}</span><ArrowRight size={11} /><span class="val">{ch.shown_after ?? first(ch.after)}</span></span>
      {/each}
    </div>
  </div>
  <div class="acts">
    {#each OUT as [o, l]}<button class="btn sm" onclick={() => setOutcome(cp, o)}>{l}</button>{/each}
    <button class="btn sm ghost danger" onclick={() => revert(cp)}>Revert</button>
  </div>
</div>

<style>
  .banner { display: grid; grid-template-columns: auto 1fr; gap: 6px 14px; align-items: start; padding: 14px 16px; border-radius: var(--r-lg); background: var(--accent-soft); border: var(--bw) solid color-mix(in srgb, var(--accent) 35%, transparent); margin-bottom: 14px; }
  .ic { width: 34px; height: 34px; display: grid; place-items: center; border-radius: var(--r); background: var(--accent); color: var(--accent-fg); }
  .t { font-size: 13.5px; }
  .chg { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 4px; font-size: 12.5px; color: var(--fg-2); }
  .c { display: inline-flex; align-items: center; gap: 5px; }
  .acts { grid-column: 2; display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
</style>
