// Rules for the Z offset checks and advice:  node tests/test_firstlayer.mjs
import { drift, printerFindings, heightAdvice, moveCommand, saveCommands } from '../ui/src/lib/firstlayer.js';
import { findings } from '../ui/src/lib/engine.js';

let fails = 0;
const check = (name, ok, extra = '') => { console.log(ok ? 'PASS' : 'FAIL', name, ok ? '' : JSON.stringify(extra)); if (!ok) fails++; };
const fl = (o = {}) => ({ supported: true, source: 'probe', section: 'bltouch', saved: 1.85, live: 0, pending: false, homed: true, state: 'standby', mesh: { configured: true, loaded: true, range: 0.1, at_home: 0 }, ...o });
const good = { source: 'probe', section: 'bltouch', saved: 1.85, live: 0 };
const titles = (a, b) => printerFindings(a, b).map(f => f.title);

check('no change, no findings', !titles(fl(), good).length, titles(fl(), good));
check('no baseline: a saved offset alone is never judged', !titles(fl({ saved: 9 }), null).length);
check('bigger saved offset = closer', drift(fl({ saved: 1.95 }), good) === -0.1);
check('bigger live offset = farther', drift(fl({ live: 0.1 }), good) === 0.1);
check('saving a live offset keeps the height', drift(fl({ saved: 1.9, live: 0 }), { ...good, live: -0.05 }) === 0);
check('farther warns', titles(fl({ saved: 1.75 }), good)[0].startsWith('Nozzle farther'));
check('closer warns', titles(fl({ saved: 1.95 }), good)[0].startsWith('Nozzle closer'));
check('small change is ignored', !titles(fl({ saved: 1.84 }), good).length);
check('different probe: not compared', drift(fl({ section: 'probe' }), good) === null);
check('unsaved good offset lost after a restart', titles(fl(), { ...good, live: -0.1 })[0].includes('never saved'));
check('unsaved live offset noted', titles(fl({ live: -0.05 }), null)[0] === 'Z offset not saved');
check('no mesh matters only while printing', !titles(fl({ mesh: { configured: true, loaded: false } }), good).length && titles(fl({ state: 'printing', mesh: { configured: true, loaded: false } }), good).length === 1);
check('mesh that shifts Z', titles(fl({ mesh: { loaded: true, range: 0.1, at_home: 0.08 } }), good)[0].includes('shifts'));
check('uneven bed', titles(fl({ mesh: { loaded: true, range: 0.55 } }), good)[0] === 'Uneven bed');
check('OctoPrint and no printer: nothing', !printerFindings({ supported: false }, null).length && !printerFindings(null, null).length);

check('gaps: lower', heightAdvice(fl(), null, 'high').move === -0.03);
check('scraped: raise', heightAdvice(fl(), null, 'low').move === 0.03);
check('the lines win over the baseline', heightAdvice(fl({ live: 0.2 }), good, 'low').move > 0);
check('good lines: leave it', heightAdvice(fl(), good, 'good').move === 0);
check('not sure, no baseline: no guess', heightAdvice(fl(), null, 'unsure').move === 0);
const a = heightAdvice(fl({ live: 0.137 }), good, 'unsure');
check('not sure, moved: back toward good in capped steps', a.move === -0.05 && a.back === 0.137, a);
check('steps are always small', ['high', 'low'].every(l => [0.5, 1, 1.6, 9].every(s => Math.abs(heightAdvice(fl(), null, l, s).move) <= 0.05)));

check('klipper command', moveCommand(-0.03, 'klipper') === 'SET_GCODE_OFFSET Z_ADJUST=-0.03 MOVE=1', moveCommand(-0.03, 'klipper'));
check('not homed: no move', moveCommand(0.05, 'klipper', false) === 'SET_GCODE_OFFSET Z_ADJUST=+0.05');
check('marlin command', moveCommand(-0.03, 'marlin') === 'M290 Z-0.03');
check('unknown firmware: no command', moveCommand(-0.03, 'unknown') === null);
check('save commands', saveCommands(fl())[0] === 'Z_OFFSET_APPLY_PROBE' && saveCommands(fl({ source: 'endstop' }))[0] === 'Z_OFFSET_APPLY_ENDSTOP' && saveCommands(fl({ source: null })) === null);
const all = findings({ config: { z_offset: ['0.1'] }, slicerId: 'orca', firstLayer: fl({ saved: 1.75 }), firstLayerGood: good }, true);
check('printer and slicer findings together', all[0].source === 'z' && all.some(f => f.title.includes('own Z offset')), all.map(f => f.title));
check('printer findings work without a slicer', findings({ config: {}, firstLayer: fl({ saved: 1.75 }), firstLayerGood: good }, false).length === 1);
console.log(`\n${fails} failures`);
process.exit(fails ? 1 : 0);
