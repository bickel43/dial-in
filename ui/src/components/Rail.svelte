<script>
  import { app, go, printer, switchPrinter, pendingCheckpoints, env, hasServer } from '../lib/state.svelte.js';
  import { findings as allFindings } from '../lib/engine.js';
  import { Gauge, Stethoscope, SlidersHorizontal, Cpu, MonitorSmartphone, History, Settings, Search, ChevronsUpDown, Plus, Check, ListChecks, ArrowUpCircle } from '@lucide/svelte';
  import StateDot from './StateDot.svelte';

  const p = $derived(printer());
  const live = $derived(app.live);
  const st = $derived(live?.status);
  let switcher = $state(false);

  const findings = $derived(allFindings(env(), !!app.slicer?.found).filter(f => f.level === 'warn').length);
  const pend = $derived(pendingCheckpoints().length);

  const nav = $derived([
    { id: 'overview', label: 'Overview', icon: Gauge },
    { id: 'diagnose', label: 'Diagnose', icon: Stethoscope, count: findings || null, tone: 'warn' },
    { id: 'tune', label: 'Tune slicer', icon: SlidersHorizontal },
    ...(app.plan.length ? [{ id: 'plan', label: 'Change plan', icon: ListChecks, count: app.plan.length, tone: 'accent', open: () => (app.planOpen = true) }] : []),
    { id: 'firmware', label: 'Firmware', icon: Cpu, dim: !hasServer() },
    ...(p?.display_supported ? [{ id: 'display', label: 'Display', icon: MonitorSmartphone }] : []),
    { id: 'history', label: 'History', icon: History, count: pend || null, tone: 'accent' },
  ]);

  function pick(id) { switcher = false; switchPrinter(id); }
  function stateText() {
    if (!p) return 'No printer';
    if (!live) return 'Checking…';
    if (!live.configured) return 'No print server';
    if (!live.connected) return 'Offline';
    const s = st?.state;
    if (s === 'printing') return `Printing ${Math.round((st.progress || 0) * 100)}%`;
    if (s === 'paused') return 'Paused';
    if (st?.klippy && st.klippy !== 'ready') return `Klipper ${st.klippy}`;
    return s === 'complete' ? 'Finished' : s === 'error' ? 'Error' : s === 'cancelled' ? 'Cancelled' : 'Idle';
  }
</script>

<aside class="rail">
  <div class="brand">
    <svg class="logo" viewBox="0 0 32 32" aria-hidden="true"><rect width="32" height="32" rx="8" /><path d="M8 22h16M10 18h12M12 14h8" /><path class="n" d="M16 5v5" /><circle class="n" cx="16" cy="11" r="2" /></svg>
    <span class="name">Dial-in</span>
    <button class="search" onclick={() => (app.palette = true)} title="Search and commands (Ctrl+K)"><Search size={14} /><kbd>Ctrl K</kbd></button>
  </div>

  <div class="switch-wrap">
    <button class="switch" onclick={() => (switcher = !switcher)} aria-expanded={switcher} aria-haspopup="listbox">
      <StateDot {live} />
      <span class="sw-text">
        <span class="sw-name truncate">{p?.name || 'Add a printer'}</span>
        <span class="sw-state truncate">{stateText()}</span>
      </span>
      <ChevronsUpDown size={15} />
    </button>
    {#if st?.state === 'printing' || st?.state === 'paused'}
      <div class="mini"><i style="width:{(st.progress || 0) * 100}%"></i></div>
    {/if}
    {#if switcher}
      <div class="menu" role="listbox">
        {#each app.printers as pr (pr.id)}
          <button role="option" aria-selected={pr.id === app.active} onclick={() => pick(pr.id)}>
            <span class="truncate">{pr.name}</span><span class="faint tiny truncate">{pr.model || pr.firmware || ''}</span>
            {#if pr.id === app.active}<Check size={14} />{/if}
          </button>
        {/each}
        <hr />
        <button onclick={() => { switcher = false; app.printerEdit = { new: true }; }}><Plus size={14} /> Add printer</button>
      </div>
      <button class="scrim" aria-label="Close" onclick={() => (switcher = false)}></button>
    {/if}
  </div>

  <nav>
    {#each nav as n (n.id)}
      <button class="nav-i" class:on={n.open ? app.planOpen : app.route.page === n.id} class:plan={n.open} class:dim={n.dim}
              onclick={() => (n.open ? n.open() : go(n.id))} aria-current={!n.open && app.route.page === n.id ? 'page' : undefined}
              title={n.open ? 'Review and apply the changes you picked' : undefined}>
        <n.icon size={17} strokeWidth={1.75} />
        <span>{n.label}</span>
        {#if n.count}<span class="count {n.tone}">{n.count}</span>{/if}
      </button>
    {/each}
  </nav>

  <div class="foot">
    {#if app.update?.available && !app.update.skipped && !app.update.deferred}
      <button class="upd" onclick={() => go('settings', 'updates')} title="Release notes and install">
        <ArrowUpCircle size={15} /><span class="truncate">Update available</span><span class="v">{app.update.latest.version}</span>
      </button>
    {/if}
    {#if app.slicer?.slicer}
      <button class="status" onclick={() => go('tune')} title={app.slicer.running ? 'Close the slicer before applying changes' : 'Safe to apply changes'}>
        <span class="dot {app.slicer.running ? 'warn' : 'good'}"></span>
        <span class="truncate">{app.slicer.slicer.name}</span>
        <span class="faint">{app.slicer.running ? 'open' : 'closed'}</span>
      </button>
    {/if}
    <button class="nav-i" class:on={app.route.page === 'settings'} onclick={() => go('settings')}>
      <Settings size={17} strokeWidth={1.75} /><span>Settings</span>
    </button>
  </div>
</aside>

<style>
  .rail { display: flex; flex-direction: column; gap: 14px; padding: 14px 12px; background: var(--rail); border-right: var(--bw) solid var(--line); min-height: 0; overflow: auto; }
  .brand { display: flex; align-items: center; gap: 9px; padding: 2px 4px 0; }
  .logo { width: 24px; height: 24px; flex: none; }
  .logo rect { fill: var(--accent); }
  .logo path { stroke: var(--accent-fg); stroke-width: 2.6; stroke-linecap: round; fill: none; }
  .logo .n { stroke: var(--accent-fg); opacity: .65; }
  .logo circle.n { fill: var(--accent-fg); stroke: none; }
  .name { font: var(--display-weight) 15.5px var(--font-display); letter-spacing: var(--display-track); text-transform: var(--display-case); }
  .search { margin-left: auto; display: inline-flex; align-items: center; gap: 6px; height: 26px; padding: 0 6px 0 8px; border-radius: var(--r-sm); border: var(--bw) solid var(--line); background: var(--surface); color: var(--fg-3); cursor: pointer; }
  .search:hover { color: var(--fg); border-color: var(--line-2); }
  .search kbd { font-size: 10px; padding: 2px 4px; }

  .switch-wrap { position: relative; }
  .switch { width: 100%; display: flex; align-items: center; gap: 10px; padding: 10px 10px 10px 12px; border-radius: var(--r); border: var(--bw) solid var(--line); background: var(--surface); color: var(--fg-3); cursor: pointer; text-align: left; box-shadow: var(--shadow-card); }
  .switch:hover { border-color: var(--line-2); }
  .sw-text { display: grid; flex: 1; min-width: 0; }
  .sw-name { color: var(--fg); font-weight: 600; font-size: 13.5px; }
  .sw-state { font-size: 12px; color: var(--fg-2); }
  .mini { height: 3px; margin: 6px 4px 0; border-radius: 3px; background: var(--line); overflow: hidden; }
  .mini i { display: block; height: 100%; background: var(--accent); transition: width .6s var(--ease); }
  .menu { position: absolute; z-index: 30; top: calc(100% + 6px); left: 0; right: 0; padding: 5px; border-radius: var(--r); background: var(--surface); border: var(--bw) solid var(--line-2); box-shadow: var(--shadow-pop); display: grid; gap: 1px; }
  .menu button { display: grid; grid-template-columns: 1fr auto; align-items: center; gap: 2px 8px; text-align: left; padding: 8px 10px; border: 0; border-radius: var(--r-sm); background: transparent; color: var(--fg); font: 13px var(--font); cursor: pointer; }
  .menu button span.faint { grid-column: 1; }
  .menu button:hover { background: var(--hover); }
  .menu button:last-child { display: flex; gap: 8px; color: var(--fg-2); }
  .menu hr { border: 0; height: 1px; background: var(--line); margin: 4px 0; }
  .scrim { position: fixed; inset: 0; z-index: 20; background: transparent; border: 0; cursor: default; }

  nav { display: grid; gap: 2px; }
  .nav-i { display: flex; align-items: center; gap: 11px; height: 36px; padding: 0 10px; border: 0; border-radius: var(--r-sm); background: transparent; color: var(--fg-2); font: 550 13.5px var(--font); cursor: pointer; text-align: left; position: relative; transition: background var(--t), color var(--t); }
  .nav-i:hover { background: var(--hover); color: var(--fg); }
  .nav-i.on { background: var(--surface); color: var(--fg); box-shadow: 0 0 0 var(--bw) var(--line), var(--shadow-card); }
  .nav-i.on::before { content: ''; position: absolute; left: -12px; top: 9px; bottom: 9px; width: 3px; border-radius: 0 3px 3px 0; background: var(--accent); }
  .nav-i.dim { opacity: .6; }
  .nav-i.plan { color: var(--accent-ink); animation: plan-in .25s var(--ease); }
  @keyframes plan-in { from { opacity: 0; transform: translateX(-6px); } }
  @media (prefers-reduced-motion: reduce) { .nav-i.plan { animation: none; } }
  :global([data-theme='terminal']) .nav-i.on, :global([data-theme='bauhaus']) .nav-i.on { background: var(--accent); color: var(--accent-fg); }
  .count { margin-left: auto; min-width: 20px; height: 20px; padding: 0 6px; border-radius: 10px; font: 650 11px/20px var(--font); text-align: center; }
  .count.warn { background: var(--warn-soft); color: var(--warn); }
  .count.accent { background: var(--accent-soft); color: var(--accent-ink); }

  .foot { margin-top: auto; display: grid; gap: 6px; }
  .upd { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: var(--r-sm); border: var(--bw) solid var(--accent); background: var(--accent-soft); color: var(--accent-ink); font: 600 12.5px var(--font); cursor: pointer; text-align: left; }
  .upd:hover { filter: brightness(1.05); }
  .upd .v { margin-left: auto; font-weight: 500; opacity: .85; }
  .status { display: flex; align-items: center; gap: 8px; padding: 8px 10px; border-radius: var(--r-sm); border: var(--bw) dashed var(--line-2); background: transparent; color: var(--fg-2); font: 12.5px var(--font); cursor: pointer; text-align: left; }
  .status:hover { color: var(--fg); }
  .status .faint { margin-left: auto; }
</style>
