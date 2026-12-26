/* Module panier : à charger sur les pages publiques, après apiConfig.js et ui.js */
(function () {
  const KEY = "li_cart",
    FRAIS = 20; // frais de livraison (DH)
  // Quantité maximale par article : identique à QTE_MAX dans orders.py
  const QTE_MAX = 50;
  let items = [];
  try {
    items = JSON.parse(localStorage.getItem(KEY)) || [];
  } catch (e) {}
  if (!Array.isArray(items)) items = [];

  const { el } = LI;
  const inPages = location.pathname.includes("/pages/");
  const BASE = inPages ? "../" : "";
  const PANIER = inPages ? "panier.html" : "pages/panier.html";
  const num = (v) => Number(v) || 0;
  const prix = (n) => Math.round(n * 100) / 100 + " DH";

  // Image du produit, sinon image de sa catégorie
  const imageSrc = (p) =>
    p.image_url || p.image || BASE + "images/matieres/" + p.categorie + ".jpg";

  // Cadre d'image : l'image est toujours affichée en entier (voir cart.css)
  function photo(p, cls) {
    const box = el("div", cls);
    const img = document.createElement("img");
    img.alt = p.titre || "";
    img.src = imageSrc(p);
    img.onerror = () => img.remove();
    box.append(img);
    return box;
  }

  function save() {
    try {
      localStorage.setItem(KEY, JSON.stringify(items));
    } catch (e) {}
    const n = count();
    document.querySelectorAll(".cart-badge").forEach((b) => {
      b.textContent = n || "";
      b.dataset.n = n;
    });
    document.dispatchEvent(new Event("cart:change"));
  }

  // Renvoie le nombre d'exemplaires réellement ajoutés (0 si le maximum est atteint)
  function add(b, qty) {
    const stock = num(b.quantite),
      id = String(b.id);
    let it = items.find((i) => i.id === id);
    if (!it) {
      it = { id, qty: 0 };
      items.push(it);
    }
    Object.assign(it, {
      titre: b.titre,
      categorie: b.categorie,
      niveau: b.niveau || "",
      prix: num(b.prix),
      image: b.image_url || b.image || "",
      stock,
    });
    const avant = it.qty;
    it.qty = Math.min(it.qty + qty, stock || 1, QTE_MAX);
    save();
    return it.qty - avant;
  }
  function setQty(id, q) {
    const it = items.find((i) => i.id === id);
    if (it) {
      it.qty = Math.max(1, Math.min(q, it.stock || 1, QTE_MAX));
      save();
    }
  }
  function remove(id) {
    items = items.filter((i) => i.id !== id);
    save();
  }
  function clear() {
    items = [];
    save();
  }
  const count = () => items.reduce((s, i) => s + i.qty, 0);
  const total = () => items.reduce((s, i) => s + i.qty * i.prix, 0);

  // Rafraîchit prix et stock depuis l'API (le serveur recalcule toujours le total à la commande)
  async function sync() {
    const notes = [];
    if (!APIS.API_BOOKS || !items.length) return notes;
    try {
      const all = (
        await Promise.all(
          ["livres", "papeterie"].map((t) =>
            fetch(APIS.API_BOOKS + "?type=" + t, { credentials: "include" }).then((r) => {
              if (!r.ok) throw new Error("HTTP " + r.status);
              return r.json();
            }),
          ),
        )
      ).flat();
      const map = new Map(all.map((p) => [String(p.id), p]));
      items = items.filter((it) => {
        const p = map.get(it.id);
        if (!p) {
          notes.push(it.titre + " n\u2019est plus disponible : retiré du panier.");
          return false;
        }
        if (num(p.quantite) === 0) {
          notes.push(it.titre + " est épuisé : retiré du panier.");
          return false;
        }
        if (num(p.prix) !== it.prix)
          notes.push("Le prix de " + it.titre + " a changé : " + it.prix + " → " + num(p.prix) + " DH.");
        it.prix = num(p.prix);
        it.stock = num(p.quantite);
        it.niveau = p.niveau || "";
        const max = Math.min(it.stock, QTE_MAX);
        if (it.qty > max) {
          it.qty = max;
          notes.push("Quantité de " + it.titre + " limitée à " + max + ".");
        }
        return true;
      });
      save();
    } catch (e) {}
    return notes;
  }

  // Bouton « − quantité + » ; onChange reçoit la nouvelle valeur
  function stepper(valeur, max, onChange) {
    let q = valeur;
    const box = el("div", "qty"),
      moins = el("button", "", "\u2212"),
      n = el("span", "", q),
      plus = el("button", "", "+");
    moins.type = plus.type = "button";
    moins.setAttribute("aria-label", "Moins");
    plus.setAttribute("aria-label", "Plus");
    const peindre = () => {
      n.textContent = q;
      moins.disabled = q <= 1;
      plus.disabled = q >= max;
    };
    moins.onclick = () => { q--; peindre(); onChange(q); };
    plus.onclick = () => { q++; peindre(); onChange(q); };
    box.append(moins, n, plus);
    peindre();
    return box;
  }

  // Popup « Ajouter au panier » : image à gauche, informations et quantité à droite
  function openAdd(b) {
    const d = LI.dialog("li-add");
    let q = 1;
    const infos = el("div", "li-add-info");
    const ligne = el("div", "li-add-qte");
    ligne.append(el("strong", "", "Quantité"), stepper(1, Math.min(num(b.quantite) || 1, QTE_MAX), (v) => (q = v)));
    const actions = el("div", "li-pop-actions");
    const ok = el("button", "cta li-green", "Confirmer"), non = el("button", "cta li-outline", "Annuler");
    ok.type = non.type = "button";
    non.onclick = () => d.close();
    ok.onclick = async () => {
      const ajoute = add(b, q);
      d.close();
      // 1) confirmation au centre, 2) ouverture du panier sur le côté
      await LI.popup(ajoute ? "Produit ajouté" : "Quantité maximale déjà dans le panier", ajoute ? "ok" : "bad");
      openDrawer();
    };
    actions.append(ok, non);
    infos.append(
      el("h2", "", b.titre),
      el("p", "li-muted", [b.categorie, b.niveau].filter(Boolean).join(" • ")),
      el("p", "li-price", "Prix : " + prix(num(b.prix))),
      ligne,
      actions,
    );
    d.append(photo(b, "li-add-pic"), infos);
    d.showModal();
  }

  // Panier latéral : un clic sur la liste mène à la page panier complète
  function openDrawer() {
    if (document.querySelector(".li-drawer")) return;
    const d = LI.dialog("li-drawer");
    const tete = el("div", "li-drawer-top");
    const x = el("button", "li-x", "×");
    x.type = "button";
    x.setAttribute("aria-label", "Fermer");
    x.onclick = () => d.close();
    tete.append(el("h2", "", "Mon panier (" + count() + ")"), x);

    const liste = el("div", "li-drawer-list");
    items.forEach((it) => {
      const a = el("a", "li-drawer-item");
      a.href = PANIER;
      const t = el("div");
      t.append(el("strong", "", it.titre), el("div", "li-muted", it.qty + " × " + prix(it.prix)));
      a.append(photo(it, "li-thumb"), t);
      liste.append(a);
    });
    if (!items.length) liste.append(el("p", "li-muted", "Votre panier est vide."));

    const pied = el("div", "li-drawer-foot");
    const lien = el("a", "cta", "Voir le panier complet");
    lien.href = PANIER;
    pied.append(el("p", "li-price", "Total : " + prix(total())), lien);

    d.append(tete, liste, pied);
    // Un clic sur le fond sombre ferme le panneau
    d.addEventListener("click", (e) => e.target === d && d.close());
    d.showModal();
  }

  // Carte produit : image entière, titre, catégorie, niveau, stock, prix, bouton
  function productCard(b, code) {
    const card = el("article", "book li-card");
    if (code) card.dataset.m = code;
    const lien = (contenu) => {
      const a = el("a");
      a.href = (inPages ? "" : "pages/") + "produit.html?id=" + encodeURIComponent(b.id);
      a.append(contenu);
      return a;
    };
    const stock = num(b.quantite) > 0;
    const body = el("div", "li-body");
    const titre = el("h3");
    titre.append(lien(b.titre));
    const bas = el("div", "li-bottom");
    bas.append(el("span", stock ? "li-stock" : "li-stock out", stock ? "● En stock" : "● Épuisé"), el("span", "li-price", prix(num(b.prix))));
    body.append(titre, el("p", "li-muted", b.categorie || ""));
    if (b.niveau) body.append(el("p", "li-muted", "Niveau : " + b.niveau));
    body.append(bas, cardButton(b));
    card.append(lien(photo(b, "li-pic")), body);
    return card;
  }
  function cardButton(b) {
    const btn = el("button", "add-btn", num(b.quantite) > 0 ? "Ajouter au panier" : "Épuisé");
    btn.type = "button";
    btn.disabled = num(b.quantite) <= 0;
    btn.onclick = () => openAdd(b);
    return btn;
  }

  const ICONE = '<svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="9" cy="20" r="1.4"/><circle cx="18" cy="20" r="1.4"/><path d="M2 3h3l2.6 12.2a1 1 0 0 0 1 .8h8.8a1 1 0 0 0 1-.8L20 7H6"/></svg>';

  // Bouton flottant « Panier » à côté du chatbot (inutile sur la page panier)
  function fab() {
    if (document.querySelector(".cart-fab") || location.pathname.endsWith("panier.html")) return;
    const b = el("button", "cart-fab");
    b.type = "button";
    b.setAttribute("aria-label", "Mon panier");
    b.innerHTML = ICONE + '<span class="cart-badge"></span>';
    b.onclick = openDrawer;
    document.body.append(b);
  }
  fab();
  save();

  window.Cart = {
    items: () => items,
    count, total, FRAIS, QTE_MAX, add, setQty, remove, clear, sync,
    prix, photo, stepper, productCard, openDrawer,
  };
})();
