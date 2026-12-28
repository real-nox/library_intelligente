(function () {
    const AVEC_COMMENTAIRE = true;   // false : seulement les deux icônes
    const MERCI = "Parfait. N'hésitez pas si vous avez besoin d'autre chose.";
    const POURCE = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M7 10v12M15 5.9 14 10h5.8a2 2 0 0 1 1.9 2.6l-2.3 8a2 2 0 0 1-1.9 1.4H4a2 2 0 0 1-2-2v-8a2 2 0 0 1 2-2h2.8a2 2 0 0 0 1.8-1.1L12 2a3.1 3.1 0 0 1 3 3.9Z"/></svg>';

    function visiteur() {
        let id = localStorage.getItem('li_visiteur');
        if (!id) {
            id = '10000000-1000-4000-8000-100000000000'.replace(/[018]/g, c =>
                (c ^ crypto.getRandomValues(new Uint8Array(1))[0] & 15 >> c / 4).toString(16));
            localStorage.setItem('li_visiteur', id);
        }
        return id;
    }

    // Identifiant d'une réponse : le même dans le chat et dans l'historique
    function cle(question, reponse) {
        const texte = (question + '|' + reponse).replace(/\s+/g, ' ').trim();
        let h = 0xcbf29ce484222325n;
        for (const c of texte) h = BigInt.asUintN(64, (h ^ BigInt(c.codePointAt(0))) * 0x100000001b3n);
        return h.toString(16);
    }

    function conversation() {
        let id = sessionStorage.getItem('li_conversation');
        if (!id) {
            id = Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
            sessionStorage.setItem('li_conversation', id);
        }
        return id;
    }

    let liste;
    function charger() {
        if (!liste) {
            liste = fetch(APIS.API_FEEDBACK + '/' + visiteur()).then(r => r.ok ? r.json() : Promise.reject());
            liste.catch(() => { liste = null; });
        }
        return liste;
    }

    function el(tag, classe, texte) {
        const e = document.createElement(tag);
        if (classe) e.className = classe;
        if (texte) e.textContent = texte;
        return e;
    }

    function bouton(utile) {
        const b = el('button', 'avis-btn' + (utile ? '' : ' avis-btn--non'));
        const nom = utile ? 'Réponse utile' : 'Réponse non utile';
        b.type = 'button';
        b.innerHTML = POURCE;
        b.dataset.info = nom;
        b.setAttribute('aria-label', nom);
        b.setAttribute('aria-pressed', 'false');
        return b;
    }

    async function envoyer(question, reponse, utile, commentaire, conversationId) {
        const r = await fetch(APIS.API_FEEDBACK, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                visiteur_id: visiteur(), cle: cle(question, reponse),
                question, reponse, utile, commentaire,
                conversation_id: conversationId || conversation()
            })
        });
        if (!r.ok) throw new Error(r.status);
        liste = null;
    }

    // Chat : à appeler après l'affichage de chaque réponse du bot
    window.ajouterAvis = function (apres, question, reponse, conversationId) {
        if (apres.nextElementSibling && apres.nextElementSibling.classList.contains('avis')) return;
        const bloc = el('div', 'avis');
        const oui = bouton(true), non = bouton(false);
        const choix = el('div', 'avis-choix');
        choix.append(oui, non);

        const form = el('form', 'avis-form');
        form.hidden = true;
        const label = el('label', '', "Qu'est-ce qui manquait ou ne correspondait pas à votre demande ?");
        const champ = el('textarea');
        champ.maxLength = 500;
        champ.rows = 2;
        champ.required = true;
        label.append(champ);
        const valider = el('button', 'avis-envoyer', 'Envoyer mon commentaire');
        form.append(label, valider);

        const etat = el('p', 'avis-etat');
        etat.setAttribute('role', 'status');
        bloc.append(choix, form, etat);
        apres.after(bloc);

        let actuel = null, occupe = false;
        function montrer(utile) {
            actuel = utile;
            oui.setAttribute('aria-pressed', String(utile === true));
            non.setAttribute('aria-pressed', String(utile === false));
            form.hidden = !AVEC_COMMENTAIRE || utile !== false;
        }
        async function sauver(utile, commentaire, message) {
            const avant = actuel;
            occupe = true;
            oui.disabled = non.disabled = valider.disabled = true;
            etat.textContent = '';
            montrer(utile);
            try {
                await envoyer(question, reponse, utile, commentaire, conversationId);
                etat.textContent = message;
            } catch {
                montrer(avant);
                etat.textContent = "Votre avis n'a pas été enregistré. Réessayez.";
            }
            oui.disabled = non.disabled = valider.disabled = false;
            occupe = false;
        }
        const choisir = utile => {
            if (occupe || actuel === utile) return;
            sauver(utile, null, utile ? MERCI : 'Avis enregistré.');
        };
        oui.onclick = () => choisir(true);
        non.onclick = () => choisir(false);
        form.onsubmit = e => {
            e.preventDefault();
            const texte = champ.value.trim();
            if (texte && !occupe) sauver(false, texte, 'Merci, votre commentaire est enregistré.');
        };

        // Après un rechargement, réaffiche le choix déjà fait
        charger().then(tous => {
            const deja = tous.find(x => x.cle === cle(question, reponse));
            if (!deja || actuel !== null || occupe) return;
            montrer(deja.utile);
            champ.value = deja.commentaire || '';
        }).catch(() => { });
    };

    // Historique : affiche l'icône choisie sous chaque réponse
    window.afficherAvis = async function (apres, question, reponse) {
        const bloc = el('div', 'avis');
        apres.after(bloc);
        try {
            const a = (await charger()).find(x => x.cle === cle(question, reponse));
            if (!a) return bloc.remove();
            const marque = el('span', 'avis-btn');
            marque.innerHTML = POURCE;
            if (!a.utile) marque.classList.add('avis-btn--non');
            marque.setAttribute('aria-pressed', 'true');
            marque.append(a.utile ? 'Utile' : 'Pas utile');
            if (a.modifie_le) marque.title = new Date(a.modifie_le).toLocaleString('fr-FR');
            bloc.append(marque);
            if (a.commentaire) bloc.append(el('p', 'avis-etat', a.commentaire));
        } catch {
            bloc.remove();
        }
    };
})();
