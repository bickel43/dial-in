<script>
  import { app, boot, printer } from './lib/state.svelte.js';
  import Rail from './components/Rail.svelte';
  import CommandPalette from './components/CommandPalette.svelte';
  import PlanSheet from './components/PlanSheet.svelte';
  import Toasts from './components/Toasts.svelte';
  import Dialog from './components/Dialog.svelte';
  import PrinterDialog from './components/PrinterDialog.svelte';
  import Overview from './pages/Overview.svelte';
  import Diagnose from './pages/Diagnose.svelte';
  import Tune from './pages/Tune.svelte';
  import Topic from './pages/Topic.svelte';
  import Firmware from './pages/Firmware.svelte';
  import Display from './pages/Display.svelte';
  import History from './pages/History.svelte';
  import Settings from './pages/Settings.svelte';
  import Welcome from './pages/Welcome.svelte';
  import { WifiOff } from '@lucide/svelte';

  boot();

  const p = $derived(printer());
  const page = $derived(app.route.page);
  const id = $derived(app.route.id);
  let mainEl = $state();
  // each page opens at the top
  $effect(() => { page; id; if (mainEl) { mainEl.style.scrollBehavior = 'auto'; mainEl.scrollTop = 0; mainEl.style.scrollBehavior = ''; } });

  function onkey(e) {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') { e.preventDefault(); app.palette = !app.palette; }
  }
</script>

<svelte:window onkeydown={onkey} />

{#if !app.ready}
  <div class="splash"><div class="mark"></div></div>
{:else}
  <div class="shell">
    <Rail />
    <main bind:this={mainEl}>
      {#if app.offline}
        <div class="offline"><WifiOff size={15} /> Lost the connection to the Dial-in server. If you closed it, start Dial-in again.</div>
      {/if}
      {#key app.active + page + (id || '')}
        <div class="fade-in">
          {#if page === 'settings'}<Settings section={id} />
          {:else if !p}<Welcome />
          {:else if page === 'overview'}<Overview />
          {:else if page === 'diagnose' && id}<Topic {id} back="diagnose" />
          {:else if page === 'diagnose'}<Diagnose />
          {:else if page === 'tune' && id && id !== 'settings'}<Topic {id} back="tune" />
          {:else if page === 'tune'}<Tune view={id} />
          {:else if page === 'firmware'}<Firmware />
          {:else if page === 'display'}<Display />
          {:else if page === 'history'}<History />
          {:else}<Overview />{/if}
        </div>
      {/key}
    </main>
  </div>
  {#if app.updating}
    <div class="updating" role="status">
      <div class="u-card">
        <div class="mark"></div>
        <h2>Updating Dial-in</h2>
        <p class="muted">{app.update?.downloading ? `Downloading… ${Math.round((app.update.progress || 0) * 100)}%` : 'Installing. The new version opens in its own window in a moment, and this one closes.'}</p>
      </div>
    </div>
  {/if}
  <PlanSheet />
  <CommandPalette />
  <Toasts />
  <Dialog />
  {#if app.printerEdit}<PrinterDialog />{/if}
{/if}

<style>
  .shell { display: grid; grid-template-columns: var(--rail-w) minmax(0, 1fr); height: 100vh; }
  main { overflow: auto; position: relative; scroll-behavior: smooth; }
  .splash { height: 100vh; display: grid; place-items: center; }
  .splash .mark { width: 28px; height: 28px; border-radius: 8px; background: var(--accent); animation: pulse 1.4s infinite; color: var(--accent); }
  .offline { position: sticky; top: 0; z-index: 5; display: flex; align-items: center; gap: 8px; padding: 9px var(--pad); background: var(--bad-soft); color: var(--bad); font-size: 13px; font-weight: 550; border-bottom: 1px solid var(--line); backdrop-filter: blur(8px); }
  .updating { position: fixed; inset: 0; z-index: 100; display: grid; place-items: center; background: color-mix(in srgb, var(--bg) 88%, transparent); backdrop-filter: blur(6px); }
  .u-card { max-width: 380px; text-align: center; padding: 28px; }
  .u-card h2 { margin: 16px 0 6px; }
  .u-card .mark { width: 28px; height: 28px; margin: 0 auto; border-radius: 8px; background: var(--accent); animation: pulse 1.4s infinite; }
</style>
