<script>
  import { app, go, env, planAdd, planRemove, planHas, planGet, pendingCheckpoints, toast } from '../lib/state.svelte.js';
  import { TOPICS, recommendations, topicNotes, makeCtx, display, srcLabel, meta, parse, fmtNum, available } from '../lib/engine.js';
  import NozzleHeight from '../components/NozzleHeight.svelte';
  import CheckpointBanner from '../components/CheckpointBanner.svelte';
  import { ArrowLeft, Lightbulb, Wrench, FlaskConical, Plus, TrendingUp, TrendingDown, History as HistIcon } from '@lucide/svelte';

  let { id, back } = $props();
  const t = $derived(TOPICS.find(x => x.id === id));
  const e = $derived(env());
  const ready = $derived(!!app.slicer?.found);
  const rows = $derived(ready && t ? recommendations(e, t, app.answers) : []);
  const notes = $derived(ready && t ? topicNotes(e, t, app.answers) : []);
  const c = $derived(ready && t ? makeCtx(e, t.id, app.answers) : null);
  const inp = $derived(t?.input && c ? t.input(c) : null);
  const pending = $derived(pendingCheckpoints().filter(cp => cp.topic === id));
  let edits = $state({});
  let calc = $state('');

  function answer(qid, v) {
    (app.answers[t.id] ||= {})[qid] = v;
    const keep = new Set(recommendations(env(), t, app.answers).filter(r => r.changed).map(r => r.key));
    app.plan = app.plan.filter(p => p.topic !== t.id || keep.has(p.key));
  }
  const valueFor = r => edits[r.key] ?? planGet(r.key)?.value ?? r.sugg;
  function toggle(r, on) { if (on) planAdd(r, valueFor(r)); else planRemove(r.key); }
  function edit(r, v) { edits[r.key] = v; if (planHas(r.key)) planAdd(r, v); }
  function addAll() { rows.filter(r => r.changed).forEach(r => planAdd(r, valueFor(r))); toast(`Added ${rows.filter(r => r.changed).length} changes to the plan.`); }
  function addCalc() {
    const x = parseFloat(calc);
    if (isNaN(x)) return toast('Enter a number first.', 'warn');
    const cur = parse(e.config[inp.key]).num ?? 0;
    const v = String(inp.calc(cur, x));
    planAdd({ key: inp.key, m: meta(e, inp.key), sugg: v, topic: t.id }, v);
    if (inp.key === 'pressure_advance' && !c.b('enable_pressure_advance')) planAdd({ key: 'enable_pressure_advance', m: meta(e, 'enable_pressure_advance'), sugg: '1', topic: t.id }, '1');
    toast('Added to the plan.');
  }
  const dir = r => { const v = parse(valueFor(r)).num; return r.cur.num === null || v === null ? null : v > r.cur.num ? 'up' : v < r.cur.num ? 'down' : null; };
  const lim = $derived(c?.has('filament_max_volumetric_speed') ? c.n('filament_max_volumetric_speed') : 0);
</script>

{#if !t}
  <div class="page"><div class="empty">Not found. <button class="btn sm" onclick={() => go(back)}>Back</button></div></div>
{:else}
<div class="page">
  <button class="back" onclick={() => go(back)}><ArrowLeft size={15} /> {back === 'tune' ? 'Tune slicer' : 'Diagnose'}</button>
  <div class="page-head">
    <div class="grow">
      <div class="eyebrow">{t.kind === 'feature' ? 'Dial in' : t.group}</div>
      <h1>{t.title}</h1>
      <div class="sub">{t.summary}</div>
      {#if t.look}<div class="look"><b>Looks like</b> {t.look}</div>{/if}
    </div>
  </div>

  {#each pending as cp (cp.id)}<CheckpointBanner {cp} />{/each}

  {#if t.questions?.length}
    <div class="qs">
      {#each t.questions as qq}
        <div class="q">
          <span class="ql">{qq.label}</span>
          <div class="seg" role="group" aria-label={qq.label}>
            {#each qq.options as [oid, l]}<button aria-pressed={(app.answers[t.id]?.[qq.id] ?? qq.def) === oid} onclick={() => answer(qq.id, oid)}>{l}</button>{/each}
          </div>
        </div>
      {/each}
    </div>
  {/if}

  {#if t.nozzleHeight}
    <div style="margin-top:14px"><NozzleHeight lines={t.nozzleHeight === true ? app.answers[t.id]?.lines || 'unsure' : t.nozzleHeight} sev={{ slight: 0.5, moderate: 1, severe: 1.6 }[app.answers[t.id]?.sev] || 1} /></div>
  {/if}

  {#if !ready}
    <div class="card pad faint">{app.slicer ? 'Slicer settings not found. Check Settings > Printers.' : 'Reading your slicer settings…'}</div>
  {:else}
    {#if inp}
      <div class="card calc">
        <FlaskConical size={18} />
        <label class="grow" for="calc-in">{inp.label}</label>
        <input id="calc-in" class="input mono" type="number" step="any" bind:value={calc} style="width:120px" />
        <button class="btn" onclick={addCalc}><Plus size={14} /> Add to plan</button>
      </div>
    {/if}

    {#if t.actions?.length}
      <div class="section-h"><h2>Suggested changes</h2><span class="faint small">from {app.slicer.slicer.name}: {Object.values(app.slicer.presets || {}).map(x => x?.name).filter(Boolean).join(' · ')}</span><span class="grow"></span>
        {#if rows.some(r => r.changed)}<button class="btn sm" onclick={addAll}><Plus size={14} /> Add all</button>{/if}</div>
      {#if rows.length}
        <div class="card recs">
          {#each rows as r (r.key)}
            <div class="rec" class:in={planHas(r.key)} class:off={!r.changed}>
              <div class="chk">{#if r.changed}<input type="checkbox" checked={planHas(r.key)} onchange={(ev) => toggle(r, ev.currentTarget.checked)} aria-label="Add {r.m.label} to the plan" />{/if}</div>
              <div class="set"><div class="sl">{r.m.label}</div><div class="where">{r.m.where}</div></div>
              <div class="cur"><span class="val">{r.unavailable ? '—' : display(e, r.key, r.curRaw)}</span><span class="src">{srcLabel(e, r.key)}</span></div>
              <div class="sugg">
                {#if !r.changed}<span class="faint small">{r.alt || 'Already right'}</span>
                {:else if r.m.unit === 'bool'}
                  <select class="select" value={valueFor(r)} onchange={(ev) => edit(r, ev.currentTarget.value)}><option value="1">On</option><option value="0">Off</option></select>
                {:else if r.m.opts}
                  <select class="select" value={valueFor(r)} onchange={(ev) => edit(r, ev.currentTarget.value)}>{#each [...new Set([...r.m.opts, r.sugg])] as o}<option value={o}>{o.replace(/_/g, ' ')}</option>{/each}</select>
                {:else}
                  <div class="numin">
                    {#if dir(r) === 'up'}<TrendingUp size={14} class="up" />{:else if dir(r) === 'down'}<TrendingDown size={14} class="down" />{/if}
                    <input class="input mono" value={valueFor(r)} onchange={(ev) => edit(r, ev.currentTarget.value.trim())} aria-label="Suggested value for {r.m.label}" />
                    {#if r.m.unit && r.m.unit !== '%' && r.m.unit !== 'bool'}<span class="faint tiny">{r.m.unit}</span>{/if}
                  </div>
                {/if}
              </div>
              <div class="why">{r.why}{#if r.tried}<span class="tried"><HistIcon size={12} /> Tried before ({r.tried.before} → {r.tried.after}): {r.tried.outcome === 'worse' ? 'made it worse' : 'no change'}</span>{/if}</div>
            </div>
          {/each}
        </div>
        <p class="faint small tip">Change one or two things, print a test, then rate it. Small steps make it obvious what helped.</p>
      {:else}
        <div class="card pad faint">Nothing to change in the slicer for these answers. Your settings already match. Check the hardware list below.</div>
      {/if}
    {/if}

    {#if notes.length}<div class="stack" style="margin-top:14px">{#each notes as n}<div class="note info"><Lightbulb size={15} /><span>{n}</span></div>{/each}</div>{/if}

    {#if t.kind === 'feature' && t.keys}
      <div class="section-h"><h2>Current {t.title.toLowerCase()} settings</h2></div>
      <div class="card"><table class="table">
        <thead><tr><th>Setting</th><th>Value</th><th>From</th><th>Where</th></tr></thead>
        <tbody>{#each t.keys.map(k => c.rk(k)) as key}
          <tr><td>{meta(e, key).label}</td><td class="val">{available(e, key) ? display(e, key, e.config[key]) : '—'}</td><td class="faint small">{available(e, key) ? srcLabel(e, key) : `not in ${e.slicerName}`}</td><td class="faint small">{meta(e, key).where}</td></tr>
        {/each}</tbody>
      </table></div>
    {/if}

    {#if t.flowTable && lim}
      <div class="section-h"><h2>Hotend flow per feature</h2><span class="faint small">speed × line width × layer height, against the filament's {lim} mm³/s limit</span></div>
      <div class="card"><table class="table">
        <thead><tr><th>Feature</th><th>Speed</th><th>Line width</th><th>Flow</th><th style="width:28%">Of limit</th><th>Max useful speed</th></tr></thead>
        <tbody>{#each c.flows() as f}{@const pc = f.flow / lim * 100}
          <tr><td>{f.label}</td><td class="val">{fmtNum(f.speed)} mm/s</td><td class="val">{f.width.toFixed(2)} mm</td><td class="val">{f.flow.toFixed(1)} mm³/s</td>
            <td><div class="row"><div class="bar grow" class:over={pc > 100}><i style="width:{Math.min(100, pc)}%"></i></div><span class="tiny {pc > 100 ? 'bad' : 'faint'}">{pc.toFixed(0)}%</span></div></td>
            <td class="val">{Math.floor(c.speedCap(f.lwKey))} mm/s</td></tr>
        {/each}</tbody>
      </table></div>
    {/if}
  {/if}

  {#if t.mech?.length || t.calib?.length}
    <div class="grid g2" style="margin-top:22px">
      {#if t.mech?.length}<div class="card"><div class="card-h"><Wrench size={15} /><h3>Not in the slicer</h3></div><ul>{#each t.mech as m}<li>{m}</li>{/each}</ul></div>{/if}
      {#if t.calib?.length}<div class="card"><div class="card-h"><FlaskConical size={15} /><h3>Test prints to run</h3></div><ul>{#each t.calib as m}<li>{m}</li>{/each}</ul></div>{/if}
    </div>
  {/if}
</div>
{/if}

<style>
  .back { display: inline-flex; align-items: center; gap: 6px; border: 0; background: none; color: var(--fg-3); font: 550 13px var(--font); cursor: pointer; padding: 0; margin-bottom: 14px; }
  .back:hover { color: var(--fg); }
  .look { margin-top: 10px; font-size: 13px; color: var(--fg-2); max-width: 80ch; }
  .look b { color: var(--fg); font-weight: 600; margin-right: 4px; }
  .qs { display: grid; gap: 10px; margin-bottom: 8px; }
  .q { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
  .ql { min-width: 170px; font-size: 13px; font-weight: 550; color: var(--fg-2); }
  .calc { display: flex; align-items: center; gap: 12px; padding: 14px 16px; margin-top: 14px; }
  .calc :global(svg) { color: var(--accent-ink); }
  .recs { overflow: hidden; }
  .rec { display: grid; grid-template-columns: 36px minmax(160px, 1.1fr) minmax(110px, .7fr) minmax(150px, .8fr) minmax(200px, 1.6fr); gap: 14px; align-items: start; padding: 14px 16px; border-top: 1px solid var(--line); transition: background var(--t); }
  .rec:first-child { border-top: 0; }
  .rec.in { background: var(--accent-soft); }
  .rec.off .sl, .rec.off .val { color: var(--fg-3); }
  .chk { padding-top: 3px; }
  .sl { font-weight: 600; font-size: 13.5px; }
  .where { font-size: 12px; color: var(--fg-3); margin-top: 2px; }
  .cur { display: grid; gap: 2px; padding-top: 1px; }
  .cur .val { font-size: 13px; }
  .src { font-size: 11.5px; color: var(--fg-3); }
  .numin { display: flex; align-items: center; gap: 6px; }
  .numin .input { height: 30px; width: 100px; }
  .sugg .select { height: 30px; }
  .numin :global(.up) { color: var(--good); }
  .numin :global(.down) { color: var(--info); }
  .why { font-size: 13px; color: var(--fg-2); }
  .tried { display: flex; align-items: center; gap: 5px; margin-top: 4px; font-size: 12px; color: var(--warn); }
  .tip { margin-top: 10px; }
  ul { margin: 0; padding: 14px 18px 14px 34px; display: grid; gap: 6px; font-size: 13px; color: var(--fg-2); }
  .bad { color: var(--bad); }
  @media (max-width: 1000px) { .rec { grid-template-columns: 30px 1fr 1fr; } .why { grid-column: 2 / -1; } }
</style>
