(function () {
  const $ = id => document.getElementById(id);

  // « Demander un prix » : ouvre l'assistant et lui pose la question sur les tarifs réels.
  const ask = $('askBot');
  if (ask) ask.onclick = () => {
    const chat = document.querySelector('.chat');
    if (!chat) return;
    if (!chat.classList.contains('open')) document.querySelector('.sun-btn').click();
    chat.querySelector('input').value = "Quels sont les tarifs d'impression ?";
    chat.querySelector('form').requestSubmit();
  };

  const modal = $('printModal');
  if (!modal) return;
  const PDFJS = 'https://cdn.jsdelivr.net/npm/pdfjs-dist@4.10.38/build/';
  const MAX = 20 * 1024 * 1024;
  const STATES = {
    pending: 'en attente de validation', released: 'acceptée, en attente d\'impression', printing: 'en cours d\'impression',
    done: 'envoyée à l\'imprimante', failed: 'échec, adressez-vous à la librairie', rejected: 'refusée', expired: 'expirée'
  };
  let file = null, total = null, config = null, sending = false, pick = 0;

  const say = (text, bad) => { $('printResult').textContent = text; $('printResult').className = 'pm-msg' + (bad ? ' bad' : ''); };
  const money = v => v.toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' DH';

  // Nombre de pages choisies, ou null si la plage est invalide
  function selected() {
    const text = $('printPages').value.replace(/\s+/g, '');
    if (!text) return total;
    if (!/^\d{1,3}(-\d{1,3})?(,\d{1,3}(-\d{1,3})?)*$/.test(text)) return null;
    const set = new Set();
    for (const part of text.split(',')) {
      const [a, b = a] = part.split('-').map(Number);
      if (a < 1 || a > b || b > (total || 200)) return null;
      for (let n = a; n <= b; n++) set.add(n);
    }
    return set.size;
  }

  function check() {
    const copies = Number($('printCopies').value);
    if (!file) return 'Choisissez un fichier PDF.';
    if (!Number.isInteger(copies) || copies < 1 || copies > 20) return 'Le nombre de copies doit être entre 1 et 20.';
    if ($('printPages').value.trim() && selected() === null) return 'Plage de pages invalide (exemple : 1-3,5).';
    return '';
  }

  function summary() {
    const box = $('pmSummary');
    if (!file) { box.textContent = ''; return; }
    const pages = selected(), copies = Number($('printCopies').value), duplex = $('printDuplex').checked;
    const lines = [file.name, 'Pages du document : ' + (total || 'calculé à l\'envoi'),
    'Pages à imprimer : ' + (pages || (total ? 'plage invalide' : $('printPages').value || 'toutes')),
    copies + ' copie(s), ' + ($('printColor').value === 'true' ? 'couleur' : 'noir et blanc') + (duplex ? ', recto-verso' : '')];
    if (config && pages && !check()) {
      let price = pages * copies * ($('printColor').value === 'true' ? config.color : config.bw);
      if (duplex && pages > 1) price *= 1 - config.discount / 100;
      lines.push('Prix estimé : ' + money(price));
    }
    box.textContent = lines.join('\n');
  }

  function clearFile() {
    pick++;
    file = total = null;
    $('printFile').value = '';
    $('pmFile').hidden = $('pmCanvas').hidden = true;
    $('pmEmpty').hidden = false;
    $('pmPick').textContent = 'Choisir un fichier';
    summary();
  }

  $('printFile').onchange = async () => {
    const f = $('printFile').files[0];
    if (!f) return;
    clearFile();
    const turn = pick;
    say('');
    const head = await f.slice(0, 5).text();
    if (turn !== pick) return;
    if (head !== '%PDF-') return say('Ce fichier n\'est pas un PDF.', true);
    if (f.size > MAX) return say('Le fichier dépasse 20 Mo.', true);
    file = f;
    $('pmName').textContent = f.name + ' (' + (f.size < 1048576 ? Math.ceil(f.size / 1024) + ' Ko' : (f.size / 1048576).toFixed(1) + ' Mo') + ')';
    $('pmFile').hidden = false;
    $('pmPick').textContent = 'Remplacer le fichier';
    summary();
    try {
      const pdfjs = await import(PDFJS + 'pdf.min.mjs');
      pdfjs.GlobalWorkerOptions.workerSrc = PDFJS + 'pdf.worker.min.mjs';
      const doc = await pdfjs.getDocument({ data: await f.arrayBuffer() }).promise;
      if (turn !== pick) return;
      if (doc.numPages > 200) { clearFile(); return say('Le document dépasse 200 pages.', true); }
      total = doc.numPages;
      const page = await doc.getPage(1);
      const view = page.getViewport({ scale: 1 });
      const scaled = page.getViewport({ scale: 440 / view.width });
      const canvas = $('pmCanvas');
      canvas.width = scaled.width; canvas.height = scaled.height;
      await page.render({ canvasContext: canvas.getContext('2d'), viewport: scaled }).promise;
      if (turn !== pick) return;
      canvas.hidden = false; $('pmEmpty').hidden = true;
      summary();
    } catch (e) {
      if (turn === pick) say('Aperçu indisponible. Le fichier sera vérifié à l\'envoi.', true);
    }
  };

  $('openPrint').onclick = async () => {
    modal.showModal();
    say('');
    try {
      const r = await fetch(APIS.API_PRINT_CONFIG, {

        credentials: 'include'
      });
      if (!r.ok) throw new Error();
      config = await r.json();
    } catch (e) { config = null; }
    $('pmDuplexRow').hidden = !(config && config.duplex);
    if ($('pmDuplexRow').hidden) $('printDuplex').checked = false;
    summary();
  };
  $('pmCancel').onclick = () => modal.close();
  $('pmRemove').onclick = () => { clearFile(); say(''); };
  ['printCopies', 'printPages', 'printColor', 'printDuplex'].forEach(id => { $(id).oninput = () => { say(''); summary(); }; });

  $('printForm').onsubmit = async e => {
    e.preventDefault();
    if (sending) return;
    const problem = check();
    if (problem) return say(problem, true);
    const data = new FormData();
    data.append('file', file);
    data.append('copies', $('printCopies').value);
    data.append('pages', $('printPages').value);
    data.append('color', $('printColor').value);
    data.append('duplex', $('printDuplex').checked);
    sending = true; $('pmSend').disabled = true;
    say('Envoi en cours…');
    try {
      const r = await fetch(APIS.API_PRINT_UPLOAD, {
        method: 'POST', body: data,
        credentials: 'include'
      });
      const j = await r.json().catch(() => ({}));
      if (!r.ok || !j.code) throw new Error(j.error || 'Envoi refusé par le serveur (' + r.status + ').');
      clearFile();
      $('trackCode').value = j.code;
      say('Demande enregistrée. Code : ' + j.code + '. Prix : ' + money(j.price) + '. Statut : en attente de validation. Valable 24 h.');
    } catch (err) {
      say(err instanceof TypeError ? 'Serveur injoignable. Votre demande n\'est pas confirmée.' : err.message, true);
    } finally { sending = false; $('pmSend').disabled = false; }
  };

  $('trackBtn').onclick = async () => {
    const out = $('trackResult'), code = $('trackCode').value.trim().toUpperCase();
    if (code.length !== 6) { out.textContent = 'Le code contient 6 caractères.'; return; }
    try {
      const r = await fetch(APIS.API_PRINT + '/' + encodeURIComponent(code), {
        credentials: 'include'
      });
      const j = await r.json();
      out.textContent = r.ok ? 'Demande ' + j.code + ' : ' + (STATES[j.status] || j.status) + '.' : j.error;
    } catch (e) { out.textContent = 'Serveur injoignable.'; }
  };
})();
