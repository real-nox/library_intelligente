/* Page « Mes commandes » : récapitulatif gardé sur cet appareil + statut lu sur le serveur.
   Le serveur ne renvoie aucune donnée personnelle : les coordonnées restent dans ce navigateur. */
(function () {
  const $ = (s) => document.querySelector(s);
  const { el } = LI;
  const KEY = "li_orders";

  const lire = () => {
    try {
      const l = JSON.parse(localStorage.getItem(KEY));
      return Array.isArray(l) ? l : [];
    } catch (e) {
      return [];
    }
  };

  // Statut actuel d'une commande (GET /api/orders/{code})
  async function statut(code) {
    const r = await fetch(APIS.API_ORDERS + "/" + encodeURIComponent(code), { credentials: "include" });
    if (r.status === 404) return null;
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }

  function carte(c) {
    const box = el("article", "li-commande");
    const tete = el("div", "li-commande-top");
    const etat = el("span", "li-statut", "Statut : …");
    tete.append(
      el("strong", "", "Commande du " + new Date(c.date).toLocaleDateString("fr-FR", { day: "numeric", month: "long", year: "numeric" })),
      etat,
    );
    statut(c.code)
      .then((s) => (etat.textContent = s ? "Statut : " + s.statut : "Introuvable sur le serveur"))
      .catch(() => (etat.textContent = "Statut indisponible"));
    box.append(tete);

    // Produits commandés
    c.items.forEach((it) => {
      const ligne = el("div", "li-drawer-item");
      const t = el("div");
      t.append(
        el("strong", "", it.titre),
        el("div", "li-muted", [it.categorie, it.niveau].filter(Boolean).join(" • ")),
        el("div", "", it.qty + " × " + Cart.prix(it.prix)),
      );
      ligne.append(Cart.photo(it, "li-thumb"), t);
      box.append(ligne);
    });
    if (c.frais) box.append(el("p", "li-muted", "Frais de livraison : " + Cart.prix(c.frais)));
    box.append(el("p", "li-price", "Total : " + Cart.prix(c.total)));

    // Selon le mode : code à montrer à la librairie, ou coordonnées saisies
    if (c.mode === "librairie") {
      box.append(el("p", "fw-bold mb-0", "Paiement à la librairie. Montrez ce code :"), el("div", "code-box", c.code));
    } else {
      const dl = el("dl", "li-infos");
      [["Code", c.code], ["Nom", c.client.nom], ["E-mail", c.client.email], ["Téléphone", c.client.telephone], ["Adresse", c.client.adresse]]
        .forEach(([k, v]) => dl.append(el("dt", "", k), el("dd", "", v || "")));
      box.append(el("p", "fw-bold mb-1", "Paiement à la livraison"), dl);
    }

    const retirer = el("button", "trash", "Retirer de cet appareil");
    retirer.type = "button";
    retirer.onclick = async () => {
      if (!(await LI.confirmer("Retirer ce récapitulatif de cet appareil ? La commande n\u2019est pas annulée."))) return;
      try {
        localStorage.setItem(KEY, JSON.stringify(lire().filter((x) => x.code !== c.code)));
      } catch (e) {}
      render();
      LI.popup("Récapitulatif retiré");
    };
    box.append(retirer);
    return box;
  }

  function render() {
    const l = lire();
    $("#orders").replaceChildren(...(l.length ? l.map(carte) : [el("p", "empty-cart", "Aucune commande enregistrée sur cet appareil.")]));
  }

  $("#findForm").onsubmit = async (e) => {
    e.preventDefault();
    const code = $("#findCode").value.trim().toUpperCase();
    const out = $("#findResult");
    if (!code) return;
    out.textContent = "Recherche…";
    try {
      const s = await statut(code);
      out.textContent = s
        ? "Commande " + s.code + " : " + s.statut + " • " + Cart.prix(s.total) + " • " + (s.mode === "librairie" ? "à la librairie" : "en livraison")
        : "Commande introuvable.";
    } catch (err) {
      out.textContent = "Serveur injoignable. Réessayez.";
    }
  };
  render();
})();
