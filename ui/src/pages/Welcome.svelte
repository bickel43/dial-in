<script>
  import { app } from '../lib/state.svelte.js';
  import { Plus, Layers, Stethoscope, Cpu } from '@lucide/svelte';
</script>

<div class="page">
  <div class="hero">
    <div class="eyebrow">Welcome</div>
    <h1>One place for your printers.</h1>
    <p class="muted">Add a printer to see its live status, diagnose print problems, tune your slicer with backups you can roll back, and manage Klipper firmware and config.</p>
    <button class="btn primary" onclick={() => (app.printerEdit = { new: true })}><Plus size={16} /> Add a printer</button>
  </div>
  <div class="grid g3">
    <div class="card pad"><Layers size={18} /><h3>Any slicer</h3><p class="faint small">OrcaSlicer, Bambu Studio, PrusaSlicer, SuperSlicer and Cura. Found: {app.slicers.filter(s => s.found).map(s => s.name).join(', ') || 'none yet'}.</p></div>
    <div class="card pad"><Cpu size={18} /><h3>Any print server</h3><p class="faint small">Klipper through Moonraker (Mainsail, Fluidd), or OctoPrint. On your network or hosted.</p></div>
    <div class="card pad"><Stethoscope size={18} /><h3>Fix, test, roll back</h3><p class="faint small">Describe what you see, apply small changes, rate the test print, revert anything that didn't help.</p></div>
  </div>
</div>

<style>
  .hero { padding: 40px 0 34px; max-width: 620px; }
  .hero h1 { font-size: 34px; margin: 8px 0 12px; }
  .hero p { font-size: 15px; margin-bottom: 20px; }
  .card h3 { margin: 12px 0 6px; }
  .card :global(svg) { color: var(--accent-ink); }
</style>
