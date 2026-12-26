const $ = id => document.getElementById(id);

const STATES = {
  pending: 'En attente de validation', released: 'Autorisé, en attente de l\'agent', printing: 'Impression en cours',
  done: 'Imprimé', failed: 'Échec de l\'impression', rejected: 'Refusé', expired: 'Expiré'
};

let current = null;
let timer = null;
let quoteTimer = null;
let rejecting = false;

const money = v => v.toLocaleString('fr-FR', { maximumFractionDigits: 2 }) + ' DH';

async function call(url, method = 'GET', data) {
  const r = await fetch(url, {
    method,
    headers: data ? { 'Content-Type': 'application/json' } : {},
    body: data ? JSON.stringify(data) : undefined,
    credentials: 'include'
  });
  const j = await r.json().catch(() => ({ error: 'Réponse invalide du serveur' }));
  if (r.status === 401) showLogin();
  if (!r.ok) throw new Error(j.error || 'Erreur');
  return j;
}

function say(text, bad) { const s = $('printStatus'); s.textContent = text; s.className = bad ? 'bad' : ''; }

function showLogin() { $('app').hidden = true; $('login').hidden = false; }

function options() {
  return { copies: Number($('optCopies').value), pages: $('optPages').value.trim(), color: $('optColor').value === 'true' };
}

function render(job) {
  current = job;
  const pending = job.status === 'pending';
  $('job').hidden = false;
  $('jobCode').textContent = job.code;
  $('jobFile').textContent = job.file_name;
  $('jobTotal').textContent = job.pages_total;
  $('jobState').textContent = STATES[job.status] || job.status;
  $('jobExpires').textContent = new Date(job.expires_at).toLocaleString('fr-FR');
  $('jobError').hidden = !job.error;
  $('jobError').textContent = job.error || '';
  $('optCopies').value = job.copies;
  $('optPages').value = job.page_range || '';
  $('optColor').value = String(job.color);
  ['optCopies', 'optPages', 'optColor'].forEach(id => { $(id).disabled = !pending; });
  $('jobPrice').textContent = money(job.price);
  $('jobPages').textContent = '';
  $('printBtn').hidden = !pending;
  $('rejectBtn').hidden = !pending;
  rejecting = false;
  $('rejectBtn').textContent = 'Refuser';
  const base = APIS.API_ADMIN_PRINT + '/' + encodeURIComponent(job.code) + '/file';
  $('downloadLink').hidden = !job.has_file;
  $('downloadLink').href = base + '?download=1';
  $('jobPreview').hidden = !job.has_file;
  if (job.has_file) {
    if ($('jobPreview').dataset.code !== job.code) { $('jobPreview').src = base; $('jobPreview').dataset.code = job.code; }
  } else {
    $('jobPreview').removeAttribute('src'); $('jobPreview').dataset.code = '';
  }
  clearInterval(timer);
  if (job.status === 'released' || job.status === 'printing') timer = setInterval(refresh, 3000);
}

async function refresh() {
  if (!current) return;
  try { render(await call(APIS.API_ADMIN_PRINT + '/' + encodeURIComponent(current.code))); }
  catch (e) { say(e.message, true); clearInterval(timer); }
}

async function load(code) {
  try { say(''); render(await call(APIS.API_ADMIN_PRINT + '/' + encodeURIComponent(code))); }
  catch (e) { current = null; $('job').hidden = true; clearInterval(timer); say(e.message, true); }
}

function requote() {
  clearTimeout(quoteTimer);
  quoteTimer = setTimeout(async () => {
    if (!current || current.status !== 'pending') return;
    try {
      const q = await call(APIS.API_ADMIN_PRINT + '/' + encodeURIComponent(current.code) + '/quote', 'POST', options());
      $('jobPrice').textContent = money(q.price);
      $('jobPages').textContent = '(' + q.pages + ' page' + (q.pages > 1 ? 's' : '') + ')';
      say('');
    } catch (e) { say(e.message, true); }
  }, 300);
}

['optCopies', 'optPages', 'optColor'].forEach(id => { $(id).oninput = requote; });

$('printBtn').onclick = async () => {
  try {
    render(await call(APIS.API_ADMIN_PRINT + '/' + encodeURIComponent(current.code) + '/release', 'POST', options()));
    say('Impression autorisée.');
  } catch (e) { say(e.message, true); }
};

$('rejectBtn').onclick = async () => {
  if (!rejecting) { rejecting = true; $('rejectBtn').textContent = 'Confirmer le refus'; return; }
  try {
    await call(APIS.API_ADMIN_PRINT + '/' + encodeURIComponent(current.code) + '/reject', 'POST', {});
    await refresh();
    say('Document refusé.');
  } catch (e) { say(e.message, true); }
};

$('codeForm').onsubmit = e => {
  e.preventDefault();
  $('codeInput').value = $('codeInput').value.trim().toUpperCase();
  load($('codeInput').value);
};

fetch(APIS.API_ADMIN + '?action=check', {
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}', credentials: 'include'
}).then(r => r.json()).then(r => {
  if (r.ok) { $('login').hidden = true; $('app').hidden = false; } else showLogin();
}).catch(() => { showLogin(); });
