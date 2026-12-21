<script>
  import { go, planAdd, toast, env } from '../lib/state.svelte.js';
  import { meta, TOPICS } from '../lib/engine.js';
  import { Plus, ArrowUpRight } from '@lucide/svelte';
  let { findings } = $props();

  function addFix(f) {
    const e = env();
    f.fix.forEach(({ k, v }) => planAdd({ key: k, m: meta(e, k), sugg: String(v), topic: 'health' }, String(v)));
    toast('Added to the change plan.');
  }
</script>

<div class="card">
  <div class="list">
    {#each findings as f}
      <div class="li f">
        <span class="badge {f.level}">{f.level === 'warn' ? 'Check' : 'Note'}</span>
        <div class="grow">
          <div class="t">{f.title}{#if f.source === 'printer'}<span class="badge info src">vs printer</span>{:else if f.source === 'z'}<span class="badge info src">on the printer</span>{/if}</div>
          <div class="d">{f.detail}</div>
          {#if f.fix || f.topic}
            <div class="row" style="margin-top:8px">
              {#if f.fix}<button class="btn sm" onclick={() => addFix(f)}><Plus size={14} /> Add fix to plan</button>{/if}
              {#if f.topic}<button class="btn sm ghost" onclick={() => go(TOPICS.find(t => t.id === f.topic)?.kind === 'feature' ? 'tune' : 'diagnose', f.topic)}>{TOPICS.find(t => t.id === f.topic)?.title} <ArrowUpRight size={14} /></button>{/if}
            </div>
          {/if}
        </div>
      </div>
    {:else}
      <div class="li faint">Nothing obviously off.</div>
    {/each}
  </div>
</div>

<style>
  .f { align-items: flex-start; padding-top: 14px; padding-bottom: 14px; }
  .f .badge { margin-top: 1px; }
  .t { font-weight: 600; font-size: 13.5px; display: flex; gap: 8px; align-items: center; }
  .d { color: var(--fg-2); font-size: 13px; margin-top: 2px; max-width: 80ch; }
  .src { font-weight: 550; }
</style>
