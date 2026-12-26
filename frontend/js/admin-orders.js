
(function () {
  // Noms des champs dans la réponse du serveur (le premier trouvé est utilisé)
  var F = {
    id: ['id', 'order_id', 'numero'],
    client: ['client', 'nom', 'customer', 'customer_name'],
    date: ['created_at', 'date'],
    total: ['total', 'montant'],
    status: ['statut', 'status']
  };

  var $ = function (s) { return document.querySelector(s); };
  var panel = $('#tab-commandes');
  var tbody = $('#ordersRows');
  var statusEl = $('#ordersStatus');
  if (!panel || !tbody) return;

  function pick(o, keys) {
    for (var i = 0; i < keys.length; i++) if (o[keys[i]] != null) return o[keys[i]];
    return '';
  }
  function esc(v) {
    return String(v).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }
  function fmtDate(v) {
    var d = new Date(v);
    return isNaN(d) ? esc(v) : d.toLocaleString('fr-FR', { dateStyle: 'short', timeStyle: 'short' });
  }
  function fmtTotal(v) {
    var n = Number(v);
    return isNaN(n) ? esc(v) : n.toLocaleString('fr-FR', { minimumFractionDigits: 2, maximumFractionDigits: 2 }) + ' DH';
  }
  function badge(s) {
    var key = String(s || '').toLowerCase().replace(/[^a-z]/g, '');
    return '<span class="order-badge order-' + esc(key) + '">' + esc(s || '–') + '</span>';
  }

  // Affiche une liste de commandes (peut aussi être appelée depuis admin.js)
  function renderOrders(list) {
    if (!list || !list.length) {
      tbody.innerHTML = '<tr class="dash-empty"><td colspan="6">Aucune commande à afficher pour le moment.</td></tr>';
      return;
    }
    tbody.innerHTML = list.map(function (o) {
      var id = pick(o, F.id);
      return '<tr>' +
        '<td>#' + esc(id) + '</td>' +
        '<td>' + esc(pick(o, F.client) || '–') + '</td>' +
        '<td>' + fmtDate(pick(o, F.date)) + '</td>' +
        '<td>' + fmtTotal(pick(o, F.total)) + '</td>' +
        '<td>' + badge(pick(o, F.status)) + '</td>' +
        '<td><button class="abtn order-detail" type="button" data-id="' + esc(id) + '">Détails</button></td>' +
        '</tr>';
    }).join('');
  }
  window.renderOrders = renderOrders;

  // Utilise call() de admin.js : même serveur, même session, action « list_orders »
  function load() {
    statusEl.textContent = 'Chargement des commandes…';
    return call('list_orders')
      .then(function (data) {
        var list = Array.isArray(data) ? data : (data.orders || data.items || []);
        renderOrders(list);
        statusEl.textContent = list.length + ' commande' + (list.length > 1 ? 's' : '');
      })
      .catch(function (e) {
        statusEl.textContent = 'Impossible de charger les commandes : ' + e.message;
      });
  }

  var refresh = $('#ordersRefresh');
  if (refresh) refresh.addEventListener('click', load);

  // Chargement automatique la première fois que l'onglet devient visible
  var loaded = false;
  function maybeLoad() { if (!panel.hidden && !loaded) { loaded = true; load(); } }
  new MutationObserver(maybeLoad).observe(panel, { attributes: true, attributeFilter: ['hidden'] });
  maybeLoad();
})();