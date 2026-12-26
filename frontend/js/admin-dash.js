(function () {
    var $ = function (s) { return document.querySelector(s); };
    var app = $('#app');
    var who = '';

    var form = $('#loginForm');
    if (form) form.addEventListener('submit', function () {
        who = ($('#user') || {}).value || '';
    }, true);

    // ---- Onglets ----
    var tabs = [].slice.call(document.querySelectorAll('button[data-tab]'));
    var panels = [].slice.call(document.querySelectorAll('.dash-panel'));

    function show(name) {
        if (!document.getElementById('tab-' + name)) name = 'articles';
        tabs.forEach(function (b) { b.setAttribute('aria-selected', String(b.dataset.tab === name)); });
        panels.forEach(function (p) { p.hidden = p.id !== 'tab-' + name; });
        if (history.replaceState) history.replaceState(null, '', '#' + name);
    }
    tabs.forEach(function (b) {
        b.addEventListener('click', function () { show(b.dataset.tab); });
    });
    show(location.hash.slice(1) || 'articles');

    // ---- Carte d'accueil ----
    function fillHero() {
        var name = who.trim() || 'administrateur';
        $('#dashUser').textContent = name;
        $('#dashAvatar').textContent = name.charAt(0).toUpperCase();
        var now = new Date();
        $('#dashDate').textContent = now.toLocaleDateString('fr-FR',
            { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
        $('#statSince').textContent = now.toLocaleTimeString('fr-FR',
            { hour: '2-digit', minute: '2-digit' });
    }

    // ---- Nombre d'articles (compté dans le tableau rempli par admin.js) ----
    var rows = $('#rows');
    function countArticles() {
        $('#statArticles').textContent = rows.querySelectorAll('tr').length;
    }
    if (rows) new MutationObserver(countArticles).observe(rows, { childList: true });

    // Remplit l'accueil dès que l'espace admin devient visible
    if (app) {
        var wasHidden = app.hidden;
        new MutationObserver(function () {
            if (wasHidden && !app.hidden) fillHero();
            wasHidden = app.hidden;
        }).observe(app, { attributes: true, attributeFilter: ['hidden'] });
        if (!app.hidden) fillHero();
    }
})();