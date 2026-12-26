(function () {
  const form = document.getElementById('printForm');
  if (!form) return;
  const result = document.getElementById('printResult');
  const MAX = 20 * 1024 * 1024;

  const say = (text, bad) => { result.replaceChildren(document.createTextNode(text)); result.className = bad ? 'bad' : ''; };

  form.onsubmit = async e => {
    e.preventDefault();
    const file = document.getElementById('printFile').files[0];
    if (!file) return say('Choisissez un fichier PDF.', true);
    if (file.size > MAX) return say('Le fichier dépasse 20 Mo.', true);
    const data = new FormData();
    data.append('file', file);
    data.append('copies', document.getElementById('printCopies').value);
    data.append('pages', document.getElementById('printPages').value);
    data.append('color', document.getElementById('printColor').value);
    say('Envoi en cours…');
    try {
      const r = await fetch(APIS.API_PRINT, { method: 'POST', body: data, credentials: 'include' });
      const j = await r.json().catch(() => ({ error: 'Réponse invalide du serveur' }));
      if (!r.ok) throw new Error(j.error || 'Erreur');
      const code = document.createElement('span');
      code.className = 'code';
      code.textContent = j.code;
      const price = j.price.toLocaleString('fr-FR', { maximumFractionDigits: 2 }) + ' DH';
      result.replaceChildren(document.createTextNode('Votre code : '), code,
        document.createTextNode(' — Prix : ' + price + ' (' + j.pages + ' page' + (j.pages > 1 ? 's' : '') + ' × ' + j.copies + ' copie' + (j.copies > 1 ? 's' : '') + '). Valable 24 h. Donnez ce code à la librairie.'));
      result.className = '';
      form.reset();
    } catch (err) {
      say(err.message === 'Failed to fetch' ? 'Serveur injoignable.' : err.message, true);
    }
  };
})();
