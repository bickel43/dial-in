<script>
  // Z offset and mesh from the printer. On a topic page (`lines` given) it also suggests a move.
  import { app, printer, hasServer, loadFirstLayer, markFirstLayer, firstLayer, toast } from '../lib/state.svelte.js';
  import { drift, heightAdvice, moveCommand, saveCommands, mm, signed } from '../lib/firstlayer.js';
  import { ago } from '../lib/format.js';
  import { Copy, RefreshCw, CircleCheck, MoveVertical } from '@lucide/svelte';
  let { lines = null, sev = 1 } = $props();

  const p = $derived(printer());
  const fl = $derived(firstLayer());
  const good = $derived(p?.first_layer_good || null);
  const d = $derived(drift(fl, good));
  const isMoon = $derived(p?.server?.type === 'moonraker' && !!p?.server?.url);
  const firmware = $derived(isMoon ? 'klipper' : p?.firmware);
  const advice = $derived(lines ? heightAdvice(fl, good, lines, sev) : null);
  const move = $derived(advice?.move ? moveCommand(advice.move, firmware, fl?.homed ?? true) : null);
  const save = $derived(isMoon ? saveCommands(fl) : firmware === 'klipper' ? ['Z_OFFSET_APPLY_PROBE', 'SAVE_CONFIG'] : null);
  $effect(() => { app.active; if (isMoon) loadFirstLayer(); });

  async function copy(text) {
    try { await navigator.clipboard.writeText(text); toast('Copied. Paste it into your printer\'s console.', 'good'); } catch { toast(text); }
  }
</script>

<div class="card">
  <div class="card-h"><MoveVertical size={15} /><h3>Nozzle height</h3><span class="grow"></span>
    {#if isMoon}<button class="btn sm ghost icon" title="Read again from the printer" aria-label="Read again from the printer" onclick={() => loadFirstLayer()}><RefreshCw size={14} /></button>{/if}</div>

  {#if isMoon && fl?.supported}
    <div class="list">
      {#if fl.saved != null}<div class="li"><span class="k">Saved Z offset</span><span class="val">{mm(fl.saved)} mm</span><span class="faint tiny">{fl.source === 'probe' ? `[${fl.section}] z_offset` : 'position_endstop'}</span></div>{/if}
      <div class="li"><span class="k">Live offset</span><span class="val">{signed(fl.live)} mm</span><span class="faint tiny">{Math.abs(fl.live ?? 0) >= 0.005 ? 'not saved' : 'none'}</span></div>
      {#if fl.mesh?.configured}<div class="li"><span class="k">Bed mesh</span><span>{fl.mesh.loaded ? fl.mesh.profile || 'loaded' : 'not loaded'}</span>{#if fl.mesh.range != null}<span class="faint tiny">varies by {mm(fl.mesh.range)} mm</span>{/if}</div>{/if}
      <div class="li"><span class="k">Last good</span>
        {#if good}<span>{d === null ? 'different probe setup' : Math.abs(d) < 0.005 ? 'same height now' : `now ${mm(Math.abs(d))} mm ${d > 0 ? 'farther' : 'closer'}`}</span><span class="faint tiny">{ago(good.at)}</span>
        {:else}<span class="faint">not marked yet</span>{/if}</div>
    </div>
    <div class="mark"><button class="btn sm" onclick={markFirstLayer}><CircleCheck size={14} /> First layer is good</button>
      <span class="hint">Press it during or right after a print whose first layer came out well. Dial-in warns you if the height changes.</span></div>
  {:else if isMoon}
    <div class="card-b faint">{app.firstLayerError || 'Reading the Z offset…'}</div>
  {:else}
    <div class="card-b faint small">{hasServer() ? 'OctoPrint doesn\'t report the Z offset, so Dial-in can\'t read or track it. You can still use the steps here.' : 'Connect a Moonraker print server and Dial-in reads the Z offset for you.'}</div>
  {/if}

  {#if advice}
    <div class="advice">
      <p>{advice.text}</p>
      {#if advice.move}
        <div class="row"><b>{advice.move < 0 ? 'Lower' : 'Raise'} the nozzle by {mm(Math.abs(advice.move))} mm</b>{#if Math.abs(advice.back) > Math.abs(advice.move)}<span class="faint small">then check, and repeat. Your last good height is {mm(Math.abs(advice.back))} mm away in total.</span>{/if}</div>
        {#if move}<button class="cmd mono" onclick={() => copy(move)} title="Copy"><span>{move}</span><Copy size={14} /></button>{/if}
        <p class="faint small">Do this while the first layer is printing, one step at a time, and watch the lines. {isMoon ? 'Mainsail and Fluidd have Z-offset buttons that do the same.' : ''} {advice.move < 0 ? 'Stop if the nozzle touches the bed.' : ''}</p>
        {#if save}<p class="faint small">Looks right? When the print is finished, run {#each save as s, i}{i ? ', then ' : ''}<code>{s}</code>{/each}. Saving restarts Klipper.</p>
        {:else if firmware === 'marlin'}<p class="faint small">Looks right? Add the same amount to your probe offset (<code>M851</code> shows it), then store it with <code>M500</code>.</p>{/if}
      {/if}
      <p class="faint small">Dial-in only suggests this. It never moves the printer.</p>
    </div>
  {/if}
</div>

<style>
  .li { font-size: 13px; }
  .k { width: 120px; flex: none; color: var(--fg-3); font-size: 12.5px; }
  .mark { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 12px; padding: 12px 18px 14px; border-top: 1px solid var(--line); }
  .hint { flex: 1 1 220px; font-size: 12px; color: var(--fg-3); }
  .advice { border-top: 1px solid var(--line); padding: 14px 18px; display: grid; gap: 8px; font-size: 13px; }
  .advice p { margin: 0; max-width: 80ch; }
  .advice .row { display: flex; gap: 10px; align-items: baseline; flex-wrap: wrap; }
  .cmd { justify-self: start; display: inline-flex; gap: 12px; align-items: center; padding: 8px 12px; border: var(--bw) solid var(--line-2); border-radius: var(--r); background: var(--surface-2); color: var(--fg); cursor: pointer; font-size: 12.5px; }
  .cmd:hover { background: var(--hover); }
  code { font-family: var(--font-mono); font-size: 12px; color: var(--fg); }
</style>
