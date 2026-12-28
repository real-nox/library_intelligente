// Page historique : liste les avis donnés depuis ce navigateur
(async function () {
    const id = localStorage.getItem('li_visiteur');
    const section = document.createElement('section');
    section.className = 'avis-liste';
    function ajouter(tag, texte, parent = section) {
        const e = document.createElement(tag);
        e.textContent = texte;
        parent.append(e);
        return e;
    }
    ajouter('h2', 'Mes avis sur les réponses');
    (document.querySelector('main') || document.body).append(section);
    try {
        let avis = [];
        if (id) {
            const r = await fetch('/api/feedback/' + id);
            if (!r.ok) throw new Error(r.status);
            avis = await r.json();
        }
        if (!avis.length) return ajouter('p', "Vous n'avez pas encore donné d'avis.");
        avis.sort((a, b) => b.modifie_le.localeCompare(a.modifie_le));
        for (const a of avis) {
            const bloc = ajouter('article', '');
            ajouter('strong', a.question, bloc);
            ajouter('p', a.reponse, bloc);
            ajouter('p', (a.utile ? '👍 Réponse utile' : '👎 Réponse non utile') + ', le ' + new Date(a.modifie_le).toLocaleString('fr-FR'), bloc);
            if (a.commentaire) ajouter('p', 'Commentaire : ' + a.commentaire, bloc);
        }
    } catch {
        ajouter('p', 'Impossible de charger vos avis. Rechargez la page.');
    }
})();
