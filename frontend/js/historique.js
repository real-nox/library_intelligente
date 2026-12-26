let items = [], filter = 'all', term = '';
const $ = s => document.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

function fmt(text) {
    return String(text).split(/(https?:\/\/[^\s)]+)/g).map(part => {
        if (/^https?:\/\//.test(part)) return '<a href="' + esc(part) + '" target="_blank" rel="noopener">Voir le livre</a>';
        if (!term) return esc(part);
        // On découpe le texte brut sur le terme cherché, puis on échappe chaque morceau
        const re = new RegExp('(' + term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + ')', 'gi');
        return part.split(re).map((s, i) => i % 2 ? '<mark>' + esc(s) + '</mark>' : esc(s)).join('');
    }).join('');
}

function dayLabel(d) {
    const a = new Date(); a.setHours(0, 0, 0, 0);
    const b = new Date(d); b.setHours(0, 0, 0, 0);
    const diff = Math.round((a - b) / 864e5);
    if (diff === 0) return "Aujourd'hui";
    if (diff === 1) return 'Hier';
    return b.toLocaleDateString('fr-FR', { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
}

async function callDelete(id) {
    const r = await fetch(APIS.API_HISTORY+ '/' + id,
        {
            method: 'DELETE',
            headers: { 'Content-Type': 'application/json' },
            credentials: 'include'
        });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
}

async function call(action, body) {
    const r = await fetch(APIS.API_HISTORY + '?action=' + action, body
        ? {
            method: 'POST', 
            headers: { 'Content-Type': 'application/json' }, 
            body: JSON.stringify(body), 
            credentials: 'include'
        } : {
            credentials: 'include'
        });
    // 401 = le visiteur n'a pas encore utilisé le chatbot : historique vide, pas une erreur
    if (r.status === 401 && action === 'list') return { items: [] };
    if (!r.ok) throw new Error('HTTP ' + r.status);
    return r.json();
}

async function load() {
    try {
        const d = await call('list');
        items = d.items || [];
        $('#notice').textContent = d.admin
            ? 'Vue administrateur : toutes les conversations des visiteurs.'
            : 'Vous voyez uniquement vos propres conversations.';
        render();
    } catch (e) {
        $('#list').innerHTML = '<div class="empty">Impossible de charger l\'historique. Réessayez dans un instant.</div>';
    }
}
function render() {
    const t0 = new Date(); t0.setHours(0, 0, 0, 0);
    const q = term.toLowerCase();
    const shown = items.filter(i => {
        const d = new Date(i.created_at);
        if (filter === 'today' && d < t0) return false;
        if (filter === 'week' && d < t0.getTime() - 6 * 864e5) return false;
        return !q || (i.question + ' ' + i.reponse).toLowerCase().includes(q);
    });
    $('#count').textContent = shown.length + (shown.length > 1 ? ' échanges' : ' échange');
    if (!shown.length) {
        $('#list').innerHTML = '<div class="empty">' + (items.length
            ? 'Aucun échange ne correspond à votre recherche.'
            : 'Aucune conversation pour le moment. <a href="../index.html">Posez une question au chatbot</a> pour la voir apparaître ici.') + '</div>';
        return;
    }
    let html = '', last = '';
    shown.forEach(i => {
        const lab = dayLabel(i.created_at);
        if (lab !== last) { html += '<div class="day">' + esc(lab) + '</div>'; last = lab; }
        const h = new Date(i.created_at).toLocaleTimeString('fr-FR', { hour: '2-digit', minute: '2-digit' });
        html += '<article class="entry">' +
            '<div class="bubble me">' + fmt(i.question) + '</div>' +
            '<div class="bubble bot">' + fmt(i.reponse) + '</div>' +
            '<div class="meta"><span>' + h + '</span><button class="del" data-id="' + i.id + '">Supprimer</button></div>' +
            '</article>';
    });
    $('#list').innerHTML = html;
}

$('#search').addEventListener('input', e => { term = e.target.value.trim(); render(); });
$('#chips').addEventListener('click', e => {
    const b = e.target.closest('.chip'); if (!b) return;
    filter = b.dataset.f;
    document.querySelectorAll('.chip').forEach(c => c.classList.toggle('on', c === b));
    render();
});
$('#list').addEventListener('click', async e => {
    const b = e.target.closest('.del'); if (!b) return;
    if (!await LI.confirmer('Voulez-vous supprimer cet échange ?')) return;
    try { await callDelete(Number(b.dataset.id)); await load(); LI.popup('Échange supprimé'); } catch (err) { LI.popup('Suppression impossible.', 'bad'); }
});
$('#clear').addEventListener('click', async () => {
    if (!items.length || !await LI.confirmer("Voulez-vous effacer tout l'historique affiché ?")) return;
    try { await call('clear', {}); await load(); LI.popup('Historique effacé'); } catch (err) { LI.popup('Suppression impossible.', 'bad'); }
});
load();