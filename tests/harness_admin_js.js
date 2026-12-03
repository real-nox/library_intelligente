// Simulation (faux DOM + faux serveur) de js/admin.js : node tests/harness_admin_js.js
// Vérifie le chargement et l'enregistrement des tarifs côté navigateur. NE teste PAS le PHP.
const fs = require('fs'), vm = require('vm'), path = require('path');
const src = fs.readFileSync(path.join(__dirname, '../src/js/admin.js'), 'utf8');

class El {
  set value(v) { this._v = String(v); } get value() { return this._v ?? ''; }   // comme un vrai <input> : toujours du texte
  constructor(tag) { this.tag = tag; this._v = ''; this.textContent = ''; this.className = ''; this.hidden = false; this.children = []; this.attrs = {}; }
  append(...n) { this.children.push(...n); } replaceChildren(...n) { this.children = n; }
  setAttribute(k, v) { this.attrs[k] = v; }
  get lastChild() { return this.children[this.children.length - 1] || new El('x'); }
}
const ids = {};
const doc = { getElementById: id => ids[id] || (ids[id] = new El('div')), createElement: t => new El(t) };

let rates = { print_bw: 0.5, print_color: 2.5, copy_bw: 0.5, copy_color: 2.5, duplex_discount_pct: 10 };
const calls = [];
async function fetch(url, opt) {
  const action = new URL(url, 'http://x/').searchParams.get('action'); const body = JSON.parse(opt.body || '{}');
  calls.push({ action, body });
  const J = (s, o) => ({ status: s, ok: s < 400, json: async () => o });
  if (action === 'check') return J(200, { ok: true });
  if (action === 'list') return J(200, []);
  if (action === 'get_rates') return J(200, { ok: true, rates });
  if (action === 'save_rates') {
    const r = body.rates, bad = Object.values(r).some(v => !(v >= 0));
    if (bad) return J(422, { error: 'Tarifs invalides' });
    rates = r; return J(200, { ok: true, rates: r });
  }
  return J(400, { error: 'inconnu' });
}
const ctx = { document: doc, fetch, console, URL, Number, JSON };
vm.createContext(ctx);
let fail = 0; const ck = (n, c) => { console.log((c ? 'OK     ' : 'ECHEC  ') + n); if (!c) fail++; };

(async () => {
  vm.runInContext(src, ctx);
  await new Promise(r => setTimeout(r, 50));
  const f = k => ids['rate_' + k];
  ck('get_rates appelé au chargement', calls.some(c => c.action === 'get_rates'));
  ck('5 champs remplis (N&B = 0.5, remise = 10)', +f('print_bw').value === 0.5 && +f('duplex_discount_pct').value === 10 && +f('copy_color').value === 2.5);

  f('print_bw').value = '0,60';                      // virgule décimale
  await ids.saveRates.onclick(); await new Promise(r => setTimeout(r, 20));
  const sv = calls.filter(c => c.action === 'save_rates').pop();
  ck('save_rates envoyé avec N&B = 0.6', sv && sv.body.rates.print_bw === 0.6);
  ck('message de succès affiché', ids.ratesStatus.textContent === 'Tarifs enregistrés.' && ids.ratesStatus.className === '');

  const n = calls.length;
  for (const [k, v] of [['print_bw', '-1'], ['print_color', 'abc'], ['copy_bw', ''], ['duplex_discount_pct', '101']]) {
    const keep = f(k).value; f(k).value = v;
    await ids.saveRates.onclick();
    ck(`valeur invalide refusée côté navigateur (${k} = "${v}")`, calls.length === n && ids.ratesStatus.className === 'bad');
    f(k).value = keep;
  }
  f('duplex_discount_pct').value = '0'; await ids.saveRates.onclick();
  ck('remise 0 acceptée', calls.filter(c => c.action === 'save_rates').pop().body.rates.duplex_discount_pct === 0);
  console.log(fail ? `\n${fail} ECHEC(S)` : '\nTOUS LES TESTS PASSENT'); process.exit(fail ? 1 : 0);
})();
