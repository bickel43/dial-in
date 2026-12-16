<script>
  import { app } from '../lib/state.svelte.js';
  import { CircleCheck, Info, TriangleAlert } from '@lucide/svelte';
  import { fly } from 'svelte/transition';
</script>

<div class="toasts" role="status" aria-live="polite">
  {#each app.toasts as t (t.id)}
    <div class="toast {t.kind}" transition:fly={{ y: 12, duration: 180 }}>
      {#if t.kind === 'good'}<CircleCheck size={16} />{:else if t.kind === 'warn'}<TriangleAlert size={16} />{:else}<Info size={16} />{/if}
      <span>{t.text}</span>
    </div>
  {/each}
</div>

<style>
  .toasts { position: fixed; z-index: 90; left: calc(var(--rail-w) + 50%); transform: translateX(calc(-50% - var(--rail-w) / 2)); bottom: 22px; display: grid; gap: 8px; justify-items: center; pointer-events: none; }
  .toast { display: flex; align-items: center; gap: 10px; max-width: 520px; padding: 11px 16px; border-radius: var(--r); background: var(--fg); color: var(--bg); font-size: 13px; font-weight: 500; box-shadow: var(--shadow-pop); }
  .toast.good :global(svg) { color: var(--good); }
  .toast.warn :global(svg) { color: var(--warn); }
  :global([data-theme='terminal']) .toast { background: var(--surface-2); color: var(--fg); border: 1px solid var(--line-2); }
</style>
