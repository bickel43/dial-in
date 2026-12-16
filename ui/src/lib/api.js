// Tiny client for the local Dial-in server. Never throws: returns {ok, status, data}.
export async function api(path, body, opts = {}) {
  const init = body === undefined ? {} : {
    method: 'POST',
    body: opts.raw ? body : JSON.stringify(body),
    headers: opts.raw ? { 'X-Filename': opts.filename || 'file' } : { 'Content-Type': 'application/json' },
  };
  try {
    const r = await fetch(path, init);
    let data = {};
    try { data = await r.json(); } catch { /* empty body */ }
    return { ok: r.ok, status: r.status, data };
  } catch (e) {
    return { ok: false, status: 0, data: { error: 'offline', detail: String(e) } };
  }
}

export const q = (path, params) => {
  const s = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== ''));
  return s.toString() ? `${path}?${s}` : path;
};

// Human text for server error codes
export function errorText(data, slicerName = 'the slicer') {
  const e = data?.error;
  const map = {
    offline: "Can't reach the Dial-in server. Close this window and start Dial-in again.",
    slicer_running: `${data?.slicer || slicerName} is open. Close it first, or it will overwrite these changes when it closes.`,
    system_preset: `"${data?.name}" is a built-in preset and can't be edited. Save your own copy in ${data?.slicer || slicerName} first ("Save as"), select it, then reload.`,
    no_custom_profile: `"${data?.name}" isn't a custom profile. In Cura, choose Profile > Create profile from current settings, select it, then reload.`,
    unsupported_setting: `Dial-in can't write ${data?.key} in ${data?.slicer || slicerName}.`,
    no_server: 'This printer has no print server set up. Add one in Settings > Printers.',
    read_only_server: 'OctoPrint is connected read-only. Config edits need Klipper with Moonraker.',
    server: data?.detail || 'The print server returned an error.',
    no_printer: 'Add a printer first.',
    missing_file: `The preset file is gone: ${data?.file}`,
    already_reverted: 'Already reverted.',
    empty_config: 'Nothing to deploy yet.',
    bad_3mf: "That file doesn't look like a project with settings in it.",
    name_required: 'Give the printer a name.',
  };
  return map[e] || `${e || 'Error'}${data?.detail ? ': ' + data.detail : ''}`;
}
