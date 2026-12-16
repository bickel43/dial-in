// The five themes. Each one is a style from the ui-ux-pro-max catalog; the tokens are in app.css.
export const THEMES = [
  { id: 'oled', name: 'OLED', from: 'Dark Mode (OLED)', note: 'True black with one hot accent. Easy on the eyes next to a printer at night.',
    swatch: ['#000000', '#131315', '#ededef', '#ff7a3d'], dark: true },
  { id: 'swiss', name: 'Swiss', from: 'Minimalism & Swiss Style', note: 'White, black type and one blue. Hairline rules and a strict grid.',
    swatch: ['#fafafa', '#ffffff', '#0b0b0c', '#0038e0'] },
  { id: 'paper', name: 'Paper', from: 'E-Ink / Paper', note: 'Warm paper, ink and a serif face, with highlighter marks. No motion.',
    swatch: ['#f6f2e9', '#fcfaf5', '#1d1b17', '#fff0a0'] },
  { id: 'terminal', name: 'Terminal', from: 'Terminal CLI', note: 'Phosphor green, monospace everything, scanlines. Feels like the Klipper console.',
    swatch: ['#030503', '#0a120a', '#4dff7a', '#ffb000'], dark: true },
  { id: 'bauhaus', name: 'Bauhaus', from: 'Bauhaus', note: 'Primary colours, heavy frames and hard shadows. Loud on purpose.',
    swatch: ['#efede6', '#ffffff', '#121212', '#d62718'] },
];

export function applyTheme(id, density) {
  const root = document.documentElement;
  root.classList.add('no-anim');
  root.dataset.theme = id;
  if (density) root.dataset.density = density;
  requestAnimationFrame(() => requestAnimationFrame(() => root.classList.remove('no-anim')));
}
