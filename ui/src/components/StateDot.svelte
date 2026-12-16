<script>
  let { live } = $props();
  const s = $derived(live?.status?.state);
  const tone = $derived(
    !live || !live.configured ? '' : !live.connected ? 'bad'
    : s === 'printing' ? 'accent pulse' : s === 'paused' || s === 'error' || (live.status?.klippy && live.status.klippy !== 'ready') ? 'warn' : 'good');
</script>

<span class="dot {tone}"></span>
