// Isolé dans une fonction : admin.js déclare déjà $, call, say… au niveau global.
(function () {
  const $ = id => document.getElementById(id);
  const STATES = {
    pending: 'En attente', released: 'Autorisé', printing: 'Impression en cours', done: 'Envoyé à l\'imprimante',
    failed: 'Échec', rejected: 'Refusé', expired: 'Expiré'
  };
  let list = [], current = null, quoteTimer = null, rejecting = false, retrying = false, detected = [];

  const money = v => v.toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' DH';
  const say = (text, bad, id = 'printStatus') => { $(id).textContent = text; $(id).className = bad ? 'bad' : ''; };
  const url = (code, end = '') => APIS.API_ADMIN_PRINT + '/' + encodeURIComponent(code) + end;

  async function api(target, method = 'GET', data) {
    const r = await fetch(target, {
      method, credentials: 'include',
      headers: data ? { 'Content-Type': 'application/json' } : {},
      body: data ? JSON.stringify(data) : undefined,
      credentials: 'include'

    });
    const j = await r.json().catch(() => ({ error: 'Réponse invalide du serveur' }));
    if (r.status === 401 && window.showLogin) window.showLogin();
    if (!r.ok) throw new Error(j.error || 'Erreur');
    return j;
  }

  function cell(row, content) { const td = row.insertCell(); td.append(content); }

  function drawList() {
    const code = $('codeInput').value.trim().toUpperCase(), state = $('stateFilter').value;
    const rows = list.filter(j => j.code.includes(code) && (!state || j.status === state));
    $('printRows').replaceChildren();
    rows.forEach(j => {
      const tr = $('printRows').insertRow();
      const badge = document.createElement('span');
      badge.className = 'badge-st st-' + j.status;
      badge.textContent = STATES[j.status] || j.status;
      const open = document.createElement('button');
      open.type = 'button'; open.className = 'abtn'; open.textContent = 'Détails';
      open.onclick = () => { render(j); $('job').scrollIntoView({ behavior: 'smooth' }); };
      [j.code, j.file_name, new Date(j.created_at).toLocaleString('fr-FR'),
      j.page_range ? j.page_range + ' / ' + j.pages_total : String(j.pages_total), String(j.copies),
      j.color ? 'Couleur' : 'N&B', money(j.price), badge, open].forEach(v => cell(tr, v));
    });
    if (!rows.length) { const td = $('printRows').insertRow().insertCell(); td.colSpan = 9; td.textContent = 'Aucune demande.'; }
  }

  async function loadList() {
    try {
      list = (await api(APIS.API_ADMIN_PRINT)).jobs;
      say('');
      drawList();
      // Suit le statut de la demande ouverte, sans écraser une saisie en cours
      const fresh = current && list.find(j => j.code === current.code);
      if (fresh && fresh.status !== current.status) render(fresh);
    } catch (e) { say(e.message, true); }
  }

  function render(job) {
    current = job;
    rejecting = retrying = false;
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
    $('optDuplex').checked = job.duplex;
    ['optCopies', 'optPages', 'optColor', 'optDuplex'].forEach(id => { $(id).disabled = !pending; });
    $('jobPrice').textContent = money(job.price);
    $('printBtn').hidden = $('rejectBtn').hidden = !pending;
    $('rejectBtn').textContent = 'Refuser';
    $('retryBtn').textContent = 'Relancer';
    $('retryBtn').hidden = !(job.has_file && ['failed', 'printing'].includes(job.status));
    $('downloadLink').hidden = $('jobPreview').hidden = !job.has_file;
    $('downloadLink').href = url(job.code, '/file?download=1');
    if (!job.has_file) { $('jobPreview').removeAttribute('src'); $('jobPreview').dataset.code = ''; }
    else if ($('jobPreview').dataset.code !== job.code) { $('jobPreview').src = url(job.code, '/file'); $('jobPreview').dataset.code = job.code; }
  }

  const options = () => ({
    copies: Number($('optCopies').value), pages: $('optPages').value.trim(),
    color: $('optColor').value === 'true', duplex: $('optDuplex').checked
  });

  ['optCopies', 'optPages', 'optColor', 'optDuplex'].forEach(id => {
    $(id).oninput = () => {
      clearTimeout(quoteTimer);
      quoteTimer = setTimeout(async () => {
        try { $('jobPrice').textContent = money((await api(url(current.code, '/quote'), 'POST', options())).price); say(''); }
        catch (e) { say(e.message, true); }
      }, 300);
    };
  });

  async function act(end, data, message) {
    try { await api(url(current.code, end), 'POST', data); render(await api(url(current.code))); await loadList(); say(message); }
    catch (e) { say(e.message, true); }
  }
  $('printBtn').onclick = () => act('/release', options(), 'Impression autorisée.');
  $('rejectBtn').onclick = () => {
    if (!rejecting) { rejecting = true; $('rejectBtn').textContent = 'Confirmer le refus'; return; }
    act('/reject', {}, 'Demande refusée.');
  };
  $('retryBtn').onclick = () => {
    if (!retrying) { retrying = true; $('retryBtn').textContent = 'Rien n\'est sorti ? Confirmer'; return; }
    act('/retry', {}, 'Demande relancée.');
  };

  function showPrinter(p) {
    $('printerName').textContent = p.name ? p.name + (p.duplex ? ' (recto-verso)' : '') : 'aucune';
    $('agentState').textContent = p.agent_online ? 'Print Agent connecté.' : 'Print Agent hors ligne : lancez-le sur le PC de l\'imprimante.';
    detected = p.detected;
  }
  async function loadPrinter() {
    try { const p = await api(APIS.API_ADMIN_PRINT + '/printer'); showPrinter(p); return p; }
    catch (e) { say(e.message, true, 'printerStatus'); }
  }
  $('detectBtn').onclick = async () => {
    const p = await loadPrinter();
    if (!p) return;
    $('printerList').replaceChildren(new Option(detected.length ? 'Choisir…' : 'Aucune détectée', ''), ...detected.map(n => new Option(n, n)));
    $('printerInput').value = p.name || '';
    $('printerDuplex').checked = p.duplex;
    $('printerForm').hidden = false;
  };
  $('printerList').onchange = () => { if ($('printerList').value) $('printerInput').value = $('printerList').value; };
  $('printerSave').onclick = async () => {
    try {
      showPrinter(await api(APIS.API_ADMIN_PRINT + '/printer', 'PUT', { name: $('printerInput').value, duplex: $('printerDuplex').checked }));
      $('printerForm').hidden = true;
      say('Imprimante enregistrée.', false, 'printerStatus');
    } catch (e) { say(e.message, true, 'printerStatus'); }
  };

  $('codeForm').onsubmit = async e => {
    e.preventDefault();
    const code = $('codeInput').value.trim().toUpperCase();
    if (code.length !== 6) return drawList();
    try { render(await api(url(code))); drawList(); say(''); }
    catch (err) { $('job').hidden = true; current = null; say(err.message, true); }
  };
  $('codeInput').oninput = $('stateFilter').onchange = drawList;
  $('reloadBtn').onclick = () => { loadList(); loadPrinter(); };

  // Charge à l'ouverture de l'onglet puis actualise toutes les 5 s tant qu'il est visible
  const visible = () => !$('app').hidden && !$('tab-impressions').hidden;
  const start = () => { if (visible()) { loadList(); loadPrinter(); } };
  new MutationObserver(start).observe($('app'), { attributes: true, attributeFilter: ['hidden'] });
  new MutationObserver(start).observe($('tab-impressions'), { attributes: true, attributeFilter: ['hidden'] });
  setInterval(start, 5000);
  start();
})();
