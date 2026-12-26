const MATS = {
  math: 'Mathématiques', ar: 'Arabe', fr: 'Français', svt: 'Sciences (SVT)', ei: 'Éducation islamique', eng: 'Anglais', info: 'Informatique', ss: 'Sciences sociales',
  cahiers: 'Cahiers', stylos: 'Stylos', geo: 'Géométrie', papier: 'Papier', protege: 'Protège-cahiers', des: 'Dessin et loisirs', fournitures: 'Fournitures'
};
const NIVEAUX = { 1: '1ere AEP', 2: '2eme AEP', 3: '3eme AEP', 4: '4eme AEP', 5: '5eme AEP', 6: '6eme AEP' };
const LIVRES = ['math', 'ar', 'fr', 'svt', 'ei', 'eng', 'info', 'ss'];
const PAPS = ['cahiers', 'stylos', 'geo', 'papier', 'protege', 'des', 'fournitures'];

const $ = id => document.getElementById(id);

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}
const td = (...nodes) => { const c = el('td'); c.append(...nodes); return c; };
function btn(text, cls, fn) { const b = el('button', 'abtn ' + cls, text); b.type = 'button'; b.onclick = fn; return b; }
function field(label, value, type = 'text') {
  const i = el('input'); i.type = type; i.value = value ?? ''; i.placeholder = label; i.setAttribute('aria-label', label);
  if (type === 'number') { i.min = 0; i.step = 'any'; }
  return i;
}
function select(label, map) {
  const s = el('select'); s.setAttribute('aria-label', label);
  Object.entries(map).forEach(([v, t]) => { const o = el('option', '', t); o.value = v; s.append(o); });
  return s;
}

// ---------- Appel au serveur ----------
async function call(action, data) {
  const r = await fetch(APIS.API_ADMIN + '?action=' + action, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data || {}),
    credentials: 'include'
  });
  const j = await r.json().catch(() => ({ error: 'Réponse invalide du serveur' }));
  if (r.status === 401 && action !== 'login') showLogin();
  if (!r.ok) throw new Error(j.error || 'Erreur');
  return j;
}

function say(text, bad) { const s = $('status'); s.textContent = text; s.className = bad ? 'bad' : ''; }

// Champs d'un article. Le serveur attend : type, niveau, matiere, titre, description, prix, quantite.
// (niveau = classe 1 à 6, seulement pour les livres ; matiere = code de la matière ou de la catégorie)
function editor(it = {}) {
  const type = select('Type', { livre: 'livre', papeterie: 'papeterie' });
  const niveau = select('Niveau', NIVEAUX);
  const mat = select('Matière ou catégorie', {});
  const titre = field('Titre', it.titre), prix = field('Prix (DH)', it.prix, 'number'), qte = field('Quantité', it.quantite, 'number');
  const desc = el('textarea'); desc.rows = 2; desc.maxLength = 1000; desc.placeholder = 'Description'; desc.setAttribute('aria-label', 'Description'); desc.value = it.description ?? '';
  type.value = it.type || 'livre'; niveau.value = it.niveau || 1;

  const refresh = () => {
    const keys = type.value === 'livre' ? LIVRES : PAPS;
    mat.replaceChildren(...keys.map(k => { const o = el('option', '', MATS[k]); o.value = k; return o; }));
    if (keys.includes(it.categorie)) mat.value = it.categorie;   // la colonne "categorie" contient le code de la matière
    niveau.disabled = type.value !== 'livre';
  };
  type.onchange = refresh; refresh();

  return {
    // même ordre que les colonnes du tableau : type, niveau, matière, titre, description, prix, quantité
    els: [type, niveau, mat, titre, desc, prix, qte],
    get: () => ({
      type: type.value,
      niveau: type.value === 'livre' ? Number(niveau.value) : null,
      matiere: mat.value,
      titre: titre.value.trim(),
      description: desc.value.trim(),
      prix: prix.value,
      quantite: qte.value
    }),
    clear: () => { titre.value = desc.value = prix.value = qte.value = ''; }
  };
}

async function run(action, data) {
  try {
    await call(action, data); await load(); say('Enregistré dans la base de données.');
    LI.popup({ add: 'Produit ajouté', update: 'Produit modifié', delete: 'Produit supprimé' }[action] || 'Enregistré');
    return true;
  }
  catch (e) { say(e.message, true); return false; }
}

function row(it) {
  const tr = el('tr');

  const draw = () => {
    tr.className = '';
    // 9 colonnes, comme la ligne en cours de modification : id, type, niveau, matière, titre, description, prix, quantité, actions
    const d = el('span', 'desc-cell', it.description || '—');
    if (it.description) d.title = it.description;
    tr.replaceChildren(td(it.id), td(it.type),
      td(it.type === 'livre' ? (NIVEAUX[it.niveau] ?? it.niveau ?? '') : '—'),
      td(MATS[it.categorie] ?? it.categorie),
      td(it.titre), td(d), td(it.prix + ' DH'), td(it.quantite),
      td(btn('Modifier', '', edit), btn('Supprimer', 'danger', ask)));
  };
  const edit = () => {
    const ed = editor(it);
    tr.className = 'editing';
    tr.replaceChildren(td(it.id), ...ed.els.map(e => td(e)),
      td(btn('Confirmer', 'ok', () => run('update', { id: it.id, ...ed.get() })), btn('Annuler', '', draw)));
  };
  const ask = () => {
    tr.className = 'deleting';
    tr.lastChild.replaceChildren(el('strong', '', 'Supprimer ? '),
      btn('Confirmer', 'danger', () => run('delete', { id: it.id })), btn('Annuler', '', draw));
  };

  draw();
  return tr;
}

// ---------- Chargement du tableau ----------
async function load() {
  const items = await call('list');
  $('rows').replaceChildren(...items.map(row));
  if (!items.length) { const tr = el('tr', 'dash-empty'), c = td('Aucun article pour le moment.'); c.colSpan = 9; tr.append(c); $('rows').append(tr); }
}

// ---------- Tarifs impression et photocopie ----------
const RATE_KEYS = ['print_bw', 'print_color', 'copy_bw', 'copy_color', 'duplex_discount_pct'];
const rateInput = k => $('rate_' + k);

function sayRates(text, bad) { const s = $('ratesStatus'); s.textContent = text; s.className = bad ? 'bad' : ''; }

// Affiche les 5 valeurs reçues du serveur dans les champs
function fillRates(rates) { RATE_KEYS.forEach(k => { rateInput(k).value = rates[k] ?? ''; }); }

async function loadRates() {
  try { const r = await call('get_rates'); fillRates(r.rates || {}); sayRates(''); }
  catch (e) { sayRates(e.message, true); }
}

// Vérification rapide côté navigateur (le serveur revérifie toujours)
function readRates() {
  const rates = {}, bad = [];
  RATE_KEYS.forEach(k => {
    const raw = rateInput(k).value.trim().replace(',', '.');
    const v = raw === '' ? NaN : Number(raw);
    const ok = Number.isFinite(v) && (k === 'duplex_discount_pct' ? v >= 0 && v <= 100 : v > 0);
    if (!ok) bad.push(k);
    rates[k] = v;
  });
  return { rates, bad };
}

async function saveRates() {
  const { rates, bad } = readRates();
  if (bad.length) {
    sayRates('Valeurs invalides : les prix doivent être des nombres positifs et la remise doit être entre 0 et 100.', true);
    return;
  }
  try {
    const r = await call('save_rates', { rates });
    fillRates(r.rates || rates);
    sayRates('Tarifs enregistrés.');
  } catch (e) { sayRates(e.message, true); }
}
$('saveRates').onclick = saveRates;

// ---------- Écrans : connexion / administration ----------
// Le bouton de déconnexion est masqué dans le HTML : visible seulement si connecté
function showLogin() { $('app').hidden = true; $('login').hidden = false; $('logout').hidden = true; }
async function showApp() {
  $('login').hidden = true; $('app').hidden = false; $('logout').hidden = false;
  try { await load(); } catch (e) { say(e.message, true); }
  loadRates();
}

// Formulaire d'ajout
const addEd = editor();
$('addFields').append(...addEd.els);
$('addBtn').onclick = async () => {
  $('addBtn').disabled = true;   // Évite d'ajouter deux fois le même article par double clic
  if (await run('add', addEd.get())) addEd.clear();
  $('addBtn').disabled = false;
};

// Connexion
$('loginForm').onsubmit = async e => {
  e.preventDefault();
  try {
    await call('login', { identifiant: $('user').value, mot_de_passe: $('pass').value });
    $('pass').value = ''; $('loginErr').textContent = ''; showApp();
  } catch (err) { $('loginErr').textContent = err.message; }
};

// Déconnexion
$('logout').onclick = async () => { await call('logout').catch(() => { }); showLogin(); };

// Au chargement : déjà connecté ?
call('check').then(r => r.ok ? showApp() : showLogin()).catch(() => { showLogin(); $('loginErr').textContent = 'Serveur injoignable.'; });