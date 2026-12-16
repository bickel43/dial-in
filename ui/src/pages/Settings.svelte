<script>
  import { app, go, setPref, switchPrinter, loadSlicer, printer, fail, toast, checkUpdate, setUpdatePrefs, installUpdate } from '../lib/state.svelte.js';
  import { ago } from '../lib/format.js';
  import { api } from '../lib/api.js';
  import { THEMES } from '../lib/themes.js';
  import { FIRMWARE_LABEL } from '../lib/format.js';
  import { Palette, Printer, Layers, HardDrive, Plus, Pencil, Check, Circle, Download, RefreshCw, ExternalLink } from '@lucide/svelte';

  let { section } = $props();
  const sec = $derived(section || 'appearance');
  const SECTIONS = [['appearance', 'Appearance', Palette], ['printers', 'Printers', Printer], ['slicers', 'Slicers', Layers], ['updates', 'Updates', Download], ['data', 'Data and privacy', HardDrive]];
  const u = $derived(app.update || {});
  const up = $derived(u.prefs || {});
  const selfUpdating = $derived(['windows-installer', 'linux-installed'].includes(u.kind));
  const HOW = { 'windows-portable': 'This is the portable copy: download the new zip and replace this folder.', 'linux-portable': 'This copy runs from an unpacked folder: download the new tarball and run its install.sh.', source: 'Running from source: update with git pull, then rebuild the interface if it changed.', other: 'Download the new version from the release page.' };
  const kindLabel = k => app.kinds?.[k]?.label || 'No print server';

  // Slicer settings folders: detected by default, or picked here (portable installs, other drives).
  let editRoot = $state(null);   // slicer id being edited
  let rootText = $state('');
  async function saveRoot(id, path) {
    const r = await api('/api/slicers/root', { id, path });
    if (!r.ok) return fail(r, "Couldn't use that folder");
    app.slicers = r.data; editRoot = null;
    if (printer()?.slicer?.id === id) loadSlicer(true);
    const s = r.data.find(x => x.id === id);
    toast(s?.found ? `${s.name} presets will be read from that folder.` : `Saved, but no ${s?.name} settings were found there.`);
  }
</script>

<div class="page">
  <div class="page-head"><div class="grow"><div class="eyebrow">Settings</div><h1>Settings</h1></div></div>
  <div class="layout">
    <nav class="sub">
      {#each SECTIONS as [id, label, Icon]}
        <button class:on={sec === id} onclick={() => go('settings', id)}><Icon size={16} strokeWidth={1.75} /> {label}</button>
      {/each}
    </nav>

    <div class="content">
      {#if sec === 'appearance'}
        <section>
          <h2>Theme</h2>
          <p class="faint small">Five styles from the ui-ux-pro-max catalog. Switching is instant and remembered.</p>
          <div class="themes">
            {#each THEMES as t (t.id)}
              <button class="theme" class:on={app.prefs.theme === t.id} onclick={() => setPref('theme', t.id)} aria-pressed={app.prefs.theme === t.id}>
                <div class="preview" data-theme={t.id}>
                  <div class="pv-rail"><i></i><i class="on"></i><i></i><i></i></div>
                  <div class="pv-main">
                    <div class="pv-h">Overview</div>
                    <div class="pv-tiles"><div><b>64%</b><span></span></div><div><b>205°</b><span></span></div></div>
                    <div class="pv-row"><span class="pv-btn">Apply</span><span class="pv-chip">Bridges</span></div>
                  </div>
                </div>
                <div class="meta">
                  <div class="row"><span class="tn">{t.name}</span>{#if app.prefs.theme === t.id}<span class="badge accent"><Check size={12} /> In use</span>{/if}</div>
                  <div class="faint tiny">{t.from}</div>
                  <div class="faint small note-t">{t.note}</div>
                </div>
              </button>
            {/each}
          </div>
        </section>
        <section>
          <h2>Density</h2>
          <p class="faint small">Compact fits more on screen; comfortable is easier to scan.</p>
          <div class="seg">
            {#each [['comfortable', 'Comfortable'], ['compact', 'Compact']] as [v, l]}<button aria-pressed={(app.prefs.density || 'comfortable') === v} onclick={() => setPref('density', v)}>{l}</button>{/each}
          </div>
        </section>

      {:else if sec === 'printers'}
        <section>
          <div class="row"><h2 class="grow">Printers</h2><button class="btn primary" onclick={() => (app.printerEdit = { new: true })}><Plus size={15} /> Add printer</button></div>
          <div class="card" style="margin-top:14px">
            <div class="list">
              {#each app.printers as pr (pr.id)}
                <div class="li pr">
                  <button class="act" title={pr.id === app.active ? 'Active printer' : 'Make active'} onclick={() => switchPrinter(pr.id)}>{#if pr.id === app.active}<Check size={16} />{:else}<Circle size={16} />{/if}</button>
                  <div class="grow">
                    <div class="pn">{pr.name} <span class="faint small">{pr.model}</span></div>
                    <div class="faint small">{FIRMWARE_LABEL[pr.firmware] || pr.firmware} · {kindLabel(pr.server?.type)}{pr.server?.url ? ` at ${pr.server.url}` : ''} · {app.slicers.find(s => s.id === pr.slicer?.id)?.name || pr.slicer?.id}</div>
                  </div>
                  <button class="btn sm" onclick={() => (app.printerEdit = { id: pr.id })}><Pencil size={13} /> Edit</button>
                </div>
              {:else}
                <div class="li faint">No printers yet.</div>
              {/each}
            </div>
          </div>
          <p class="faint small" style="margin-top:12px">Each printer has its own print server, slicer and presets. API keys are stored in Dial-in's data folder on this computer and are never shown again after saving.</p>
        </section>

      {:else if sec === 'slicers'}
        <section>
          <h2>Slicers on this computer</h2>
          <p class="faint small">Dial-in reads presets straight from each slicer's settings folder and writes only to your own presets, with a backup. Using a portable slicer or a different drive? Point Dial-in at its folder with <b>Folder</b>.</p>
          <div class="card" style="margin-top:14px">
            <div class="list">
              {#each app.slicers as s (s.id)}
                <div class="li slicer-row">
                  <span class="dot {s.found ? (s.running ? 'warn' : 'good') : ''}"></span>
                  <div class="grow">
                    <div class="pn">{s.name}{#if s.custom}<span class="faint tiny">{' · custom folder'}</span>{/if}</div>
                    {#if editRoot === s.id}
                      <form class="root-edit" onsubmit={(e) => { e.preventDefault(); saveRoot(s.id, rootText); }}>
                        <input class="input mono sm" bind:value={rootText} placeholder="Folder that holds the slicer's settings" aria-label="{s.name} settings folder" />
                        <button class="btn sm primary" type="submit">Save</button>
                        {#if s.custom}<button class="btn sm ghost" type="button" onclick={() => saveRoot(s.id, '')}>Use default</button>{/if}
                        <button class="btn sm ghost" type="button" onclick={() => (editRoot = null)}>Cancel</button>
                      </form>
                    {:else}
                      <div class="faint tiny val truncate" title={s.root}>{s.root}</div>
                    {/if}
                  </div>
                  <span class="badge {s.found ? 'good' : ''}">{s.found ? (s.running ? 'open' : 'found') : 'not found'}</span>
                  {#if editRoot !== s.id && !s.locked}
                    <button class="btn sm ghost" onclick={() => { editRoot = s.id; rootText = s.root; }} title="Use a different settings folder"><Pencil size={13} /> Folder</button>
                  {/if}
                </div>
              {/each}
            </div>
          </div>
        </section>

      {:else if sec === 'updates'}
        <section>
          <h2>Updates</h2>
          <p class="faint small">New versions come from the project's GitHub releases.{#if u.repo}{' '}This copy follows <span class="mono">{u.repo}</span>.{/if}</p>
          <div class="card pad stack upd" style="margin-top:14px">
            <div class="row upd-head">
              <div class="grow">
                <div class="pn">Dial-in {u.current || app.version}</div>
                <div class="faint small">
                  {#if !u.enabled}Update checks aren't set up for this copy.
                  {:else if u.checking}Checking…
                  {:else if u.error}{u.error}
                  {:else if u.available}Version {u.latest.version}{u.latest.prerelease ? ' (beta)' : ''} is available{u.skipped ? ' · skipped' : u.deferred ? ' · reminder snoozed' : ''}.
                  {:else if u.checked}You're up to date · checked {ago(u.checked)}.
                  {:else}Not checked yet.{/if}
                </div>
              </div>
              {#if u.enabled}<button class="btn sm" onclick={checkUpdate} disabled={u.checking || u.downloading}><RefreshCw size={14} class={u.checking ? 'spin' : ''} /> Check now</button>{/if}
            </div>

            {#if u.available}
              <hr class="hr" />
              <div class="row wrap">
                {#if u.can_install}
                  <button class="btn primary" onclick={installUpdate} disabled={u.downloading || u.installing}><Download size={15} /> {u.downloading ? `Downloading… ${Math.round((u.progress || 0) * 100)}%` : u.installing ? 'Installing…' : `Install ${u.latest.version}`}</button>
                {:else}
                  <a class="btn primary" href={u.latest.url} target="_blank" rel="noreferrer"><ExternalLink size={15} /> Download {u.latest.version}</a>
                {/if}
                <button class="btn ghost sm" onclick={() => setUpdatePrefs({ remind_days: 1 })}>Remind me tomorrow</button>
                <button class="btn ghost sm" onclick={() => setUpdatePrefs({ remind_days: 7 })}>Next week</button>
                {#if u.skipped}<button class="btn ghost sm" onclick={() => setUpdatePrefs({ skip: null })}>Don't skip</button>
                {:else}<button class="btn ghost sm" onclick={() => setUpdatePrefs({ skip: u.latest.version })}>Skip this version</button>{/if}
              </div>
              {#if !u.can_install}<div class="faint small">{HOW[u.kind] || HOW.other}</div>{/if}
              {#if u.latest.notes}
                <details class="notes"><summary>What's new in {u.latest.version}</summary><pre>{u.latest.notes}</pre></details>
              {/if}
            {/if}
          </div>

          {#if u.enabled}
            <div class="card" style="margin-top:14px">
              <div class="list">
                <label class="li opt"><div class="grow"><div class="pn">Check for updates when Dial-in starts</div><div class="faint tiny">One quick request to GitHub per start. Nothing about you or your printers is sent.</div></div>
                  <input class="switch" type="checkbox" checked={up.check_on_start} onchange={(e) => setUpdatePrefs({ check_on_start: e.currentTarget.checked })} /></label>
                <label class="li opt" class:off={!selfUpdating}><div class="grow"><div class="pn">Install updates automatically</div><div class="faint tiny">{selfUpdating ? 'Installs a new version at startup and reopens. Skipped and snoozed versions are left alone.' : 'Available for installed copies only.'}</div></div>
                  <input class="switch" type="checkbox" disabled={!selfUpdating || !up.check_on_start} checked={up.auto_install && selfUpdating} onchange={(e) => setUpdatePrefs({ auto_install: e.currentTarget.checked })} /></label>
                <label class="li opt"><div class="grow"><div class="pn">Include beta versions</div><div class="faint tiny">Get pre-releases early. They may have rough edges.</div></div>
                  <input class="switch" type="checkbox" checked={up.beta} onchange={(e) => setUpdatePrefs({ beta: e.currentTarget.checked })} /></label>
              </div>
            </div>
            <p class="faint tiny" style="margin-top:10px">Updates never touch your printers, presets or history. Every download is checked against the release's SHA-256 checksums before it runs.</p>
          {:else}
            <p class="faint small" style="margin-top:12px">{HOW.source}</p>
          {/if}
        </section>

      {:else}
        <section>
          <h2>Data and privacy</h2>
          <div class="card pad stack" style="margin-top:12px">
            <div><div class="label">Data folder</div><div class="val" style="margin-top:4px;word-break:break-all">{app.dataDir}</div></div>
            <div class="faint small">Printers, checkpoints, preset backups and display layouts are kept here. Delete the folder to reset Dial-in. Your slicer presets stay where they are.</div>
            <hr class="hr" style="margin:4px 0" />
            <div class="faint small">Dial-in runs only on this computer (127.0.0.1). It talks to the print servers you add and, if update checks are on, to GitHub to look for new versions. Nothing about you or your printers is sent anywhere, and the fonts are bundled.</div>
            <hr class="hr" style="margin:4px 0" />
            <div class="faint small">Dial-in {app.version}</div>
          </div>
        </section>
      {/if}
    </div>
  </div>
</div>

<style>
  .layout { display: grid; grid-template-columns: 210px 1fr; gap: 32px; }
  .sub { display: grid; gap: 2px; align-content: start; position: sticky; top: 20px; }
  .sub button { display: flex; align-items: center; gap: 10px; height: 36px; padding: 0 10px; border: 0; border-radius: var(--r-sm); background: none; color: var(--fg-2); font: 550 13.5px var(--font); cursor: pointer; text-align: left; }
  .sub button:hover { background: var(--hover); color: var(--fg); }
  .sub button.on { background: var(--surface); color: var(--fg); box-shadow: 0 0 0 var(--bw) var(--line); }
  section { margin-bottom: 34px; }
  .slicer-row > .grow { min-width: 0; }
  .upd-head { align-items: center; gap: 12px; }
  .row.wrap { flex-wrap: wrap; gap: 8px; align-items: center; }
  .opt { cursor: pointer; align-items: center; gap: 14px; }
  .opt.off { opacity: .6; }
  .notes summary { cursor: pointer; font-size: 13px; color: var(--fg-2); }
  .notes pre { margin: 8px 0 0; max-height: 240px; overflow: auto; white-space: pre-wrap; font: 12.5px/1.5 var(--font); color: var(--fg-2); }
  .slicer-row > .badge, .slicer-row > .btn { flex: none; }
  .root-edit { display: flex; gap: 6px; align-items: center; margin-top: 6px; flex-wrap: wrap; }
  .root-edit .input { flex: 1 1 280px; min-width: 0; height: 30px; font-size: 12px; }
  section h2 { margin-bottom: 4px; }
  .themes { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 14px; margin-top: 14px; }
  .theme { padding: 0; border-radius: var(--r-lg); border: var(--bw) solid var(--line); background: var(--surface); cursor: pointer; text-align: left; overflow: hidden; color: var(--fg); font: inherit; transition: border-color var(--t), box-shadow var(--t); }
  .theme:hover { border-color: var(--line-2); }
  .theme.on { border-color: var(--accent); box-shadow: 0 0 0 3px var(--accent-soft); }
  .meta { padding: 12px 14px 14px; display: grid; gap: 2px; }
  .tn { font-weight: 650; }
  .note-t { margin-top: 4px; }
  /* mini preview: uses the previewed theme's own tokens */
  .preview { height: 128px; display: grid; grid-template-columns: 46px 1fr; background: var(--bg); color: var(--fg); font-family: var(--font); border-bottom: 1px solid var(--line); position: relative; overflow: hidden; }
  .preview::after { content: ''; position: absolute; inset: 0; background: var(--overlay); pointer-events: none; }
  .pv-rail { background: var(--rail); border-right: var(--bw) solid var(--line); display: grid; gap: 6px; align-content: start; padding: 14px 8px; }
  .pv-rail i { height: 7px; border-radius: 4px; background: var(--line-2); }
  .pv-rail i.on { background: var(--accent); }
  .pv-main { padding: 12px; display: grid; gap: 8px; align-content: start; }
  .pv-h { font: var(--display-weight) 13px var(--font-display); letter-spacing: var(--display-track); text-transform: var(--display-case); }
  .pv-tiles { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
  .pv-tiles div { background: var(--surface); border: var(--bw) solid var(--line); border-radius: var(--r-sm); padding: 6px 8px; display: grid; gap: 4px; box-shadow: var(--shadow-card); }
  .pv-tiles b { font: 600 14px var(--font-display); color: var(--fg); }
  .pv-tiles span { height: 4px; border-radius: 2px; background: var(--accent); width: 64%; }
  .pv-row { display: flex; gap: 6px; }
  .pv-btn { font-size: 10px; font-weight: 600; padding: 3px 9px; border-radius: var(--r-btn); background: var(--accent); color: var(--accent-fg); }
  .pv-chip { font-size: 10px; padding: 3px 9px; border-radius: var(--r-pill); border: var(--bw) solid var(--line-2); color: var(--fg-2); }
  .pr .act { border: 0; background: none; color: var(--accent-ink); cursor: pointer; display: inline-flex; padding: 4px; }
  .pn { font-weight: 600; }
  @media (max-width: 900px) { .layout { grid-template-columns: 1fr; } .sub { position: static; grid-auto-flow: column; overflow: auto; } }
</style>
