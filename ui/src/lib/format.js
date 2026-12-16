export function dur(sec) {
  if (sec === null || sec === undefined || !isFinite(sec)) return '—';
  sec = Math.max(0, Math.round(sec));
  const h = Math.floor(sec / 3600), m = Math.floor(sec / 60) % 60;
  return h ? `${h}h ${String(m).padStart(2, '0')}m` : `${m}m`;
}
export const temp = v => (v === null || v === undefined ? '—' : Math.round(v) + '°');
export const pct = v => (v === null || v === undefined ? '—' : Math.round(v * 100) + '%');
export function ago(ts) {
  if (!ts) return '';
  const s = Date.now() / 1000 - ts;
  if (s < 90) return 'just now';
  if (s < 3600) return `${Math.round(s / 60)} min ago`;
  if (s < 86400) return `${Math.round(s / 3600)} h ago`;
  if (s < 86400 * 14) return `${Math.round(s / 86400)} d ago`;
  return new Date(ts * 1000).toLocaleDateString();
}
export const fileName = f => (f || '').split('/').pop().replace(/\.gcode$/i, '');
export const cap = s => (s ? s[0].toUpperCase() + s.slice(1) : '');
export const FIRMWARE_LABEL = { klipper: 'Klipper', marlin: 'Marlin', reprap: 'RepRapFirmware', prusa: 'Prusa firmware', bambu: 'Bambu Lab', unknown: 'Firmware not set' };
