'use strict';
/* ================= Banc du dossier 145 : le robot qui écrase (js/75-robot-choc.js) ================= */
// node outils/mesure-robot-choc.js [adresse] [graines] [styles]
//   adresse : où le jeu est servi (défaut http://localhost:8765/) ; graines : 1,2,3 ; styles : normal,brute
// Pour chaque style du robot-joueur moyen (outils/sim-bot-robot.js : 'normal' tire et avance, 'brute' fonce sans jamais tirer),
// profil neuf, une course par graine, chocs coupés (RC_REGL.on = false, le jeu d'avant) puis branchés. Rend : rues traversées,
// zombies abattus, écrasés, autos, caisses, barils, blindage perdu par les chocs (par sorte), tirs sur les autos.
const { chromium } = require('playwright');
const { nouvellePage } = require('./sim-page.js');
const BASE = (process.argv[2] || 'http://localhost:8765/').replace(/\/?$/, '/');
const GRAINES = (process.argv[3] || '1,2,3').split(',').map(Number);
const STYLES = (process.argv[4] || 'normal,brute').split(',');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  for (const style of STYLES) for (const on of [false, true]) {
    const lignes = [];
    for (const g of GRAINES){
      const p = await nouvellePage(b, BASE, ['sim-bot.js', 'sim-bot-robot.js']);
      const r = await p.evaluate(async o => {
        SIM.preparer(); await SIM.robot.prechauffer(); SIM.robot.profil();
        __rc.RC_REGL.on = o.on;
        const s0 = JSON.parse(JSON.stringify(__rc.RCH.stats));
        const c = await SIM.robot.course({ joueur: 'moyen', graine: o.g, maxMin: 25, style: o.style });
        const s = __rc.RCH.stats, d = k => Math.round((s[k] || 0) - (s0[k] || 0));
        const pq = {}; Object.keys(s.parQuoi).forEach(k => { pq[k] = Math.round(s.parQuoi[k] - (s0.parQuoi[k] || 0)); });
        return { rues: c.rues, tues: c.tues, deg: c.degTotal, ecrases: d('ecrases'), lourds: d('lourds'), autos: d('autos'), caisses: d('caisses'), barils: d('barils'), tirsAutos: d('tirsAutos'), autosDetruites: d('autosDetruites'), cout: d('cout'), parQuoi: pq };
      }, { g, on, style });
      await p.close();
      lignes.push(r);
      console.log(style + (on ? ' (chocs)' : ' (sans chocs)') + ', graine ' + g + ' : ' + JSON.stringify(r));
    }
    const m = lignes.reduce((a, r) => a + r.rues, 0) / lignes.length;
    console.log('  => ' + style + (on ? ' avec chocs' : ' sans chocs') + ' : ' + m.toFixed(2) + ' rues en moyenne');
  }
  await b.close();
})();
