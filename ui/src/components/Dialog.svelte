<script>
  import { app, closeDialog } from '../lib/state.svelte.js';
  import { ArrowRight } from '@lucide/svelte';
  import { fade, scale } from 'svelte/transition';

  const d = $derived(app.dialog);
  let okBtn = $state();
  $effect(() => { if (d && okBtn) okBtn.focus(); });
  function key(e) { if (d && e.key === 'Escape') closeDialog(d.cancel === null ? true : false); }
</script>

<svelte:window onkeydown={key} />

{#if d}
  <div class="bg" transition:fade={{ duration: 120 }}>
    <div class="dlg" role="alertdialog" aria-modal="true" aria-labelledby="dlg-t" transition:scale={{ start: 0.97, duration: 140 }}>
      <h2 id="dlg-t">{d.title}</h2>
      {#if d.body}<p class="muted">{d.body}</p>{/if}
      {#if d.items?.length}
        <div class="items">
          {#each d.items as it}
            <div class="it">
              <div class="l"><span>{it.label}</span>{#if it.sub}<span class="faint tiny truncate">{it.sub}</span>{/if}</div>
              <span class="val from">{it.from}</span><ArrowRight size={13} /><span class="val to">{it.to}</span>
            </div>
          {/each}
        </div>
      {/if}
      {#if d.log}<pre class="log">{d.log}</pre>{/if}
      <div class="acts">
        {#if d.cancel !== null}<button class="btn ghost" onclick={() => closeDialog(false)}>{d.cancel || 'Cancel'}</button>{/if}
        <button class="btn {d.danger ? 'danger solid' : 'primary'}" bind:this={okBtn} onclick={() => closeDialog(true)}>{d.ok || 'OK'}</button>
      </div>
    </div>
  </div>
{/if}

<style>
  .bg { position: fixed; inset: 0; z-index: 80; background: rgb(0 0 0 / .45); display: grid; place-items: center; padding: 20px; backdrop-filter: blur(2px); }
  .dlg { width: min(520px, 100%); max-height: 86vh; overflow: auto; background: var(--surface); border: var(--bw) solid var(--line-2); border-radius: var(--r-lg); box-shadow: var(--shadow-pop); padding: 22px 24px 18px; }
  h2 { font-size: 18px; margin-bottom: 8px; }
  .items { margin: 12px 0 4px; border: var(--bw) solid var(--line); border-radius: var(--r); overflow: hidden; }
  .it { display: grid; grid-template-columns: 1fr auto auto auto; align-items: center; gap: 8px; padding: 9px 12px; border-top: 1px solid var(--line); font-size: 13px; color: var(--fg-3); }
  .it:first-child { border-top: 0; }
  .l { display: grid; min-width: 0; color: var(--fg); }
  .from { color: var(--fg-2); }
  .to { color: var(--fg); font-weight: 600; }
  .log { font: 12px/1.6 var(--font-mono); background: var(--surface-2); border-radius: var(--r-sm); padding: 10px 12px; white-space: pre-wrap; max-height: 260px; overflow: auto; }
  .acts { display: flex; justify-content: flex-end; gap: 8px; margin-top: 18px; }
</style>
