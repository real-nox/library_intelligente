/* Fiche produit : image, informations, encadré d'achat, onglets, qualités, produits similaires */
(function () {
  const root = document.getElementById("prod");
  const id = new URLSearchParams(location.search).get("id");
  const { el } = LI;

  async function load() {
    const all = (
      await Promise.all(
        ["livres", "papeterie"].map((t) =>
          fetch(APIS.API_BOOKS + "?type=" + t, { credentials: "include" })
            .then((r) => (r.ok ? r.json() : []))
            .catch(() => []),
        ),
      )
    ).flat();
    return { all, p: all.find((x) => String(x.id) === id) };
  }

  const day = (n) => {
    const d = new Date();
    d.setDate(d.getDate() + n);
    return d.toLocaleDateString("fr-FR", { day: "numeric", month: "long" });
  };

  // Colonne de droite : prix total, livraison, quantité, bouton, modes de paiement
  function achat(p, stock) {
    let q = 1;
    const box = el("aside", "li-buy");
    const total = el("p", "li-buy-total", Cart.prix(Number(p.prix)));
    const livraison = el("div", "li-buy-liv");
    livraison.append(
      el("strong", "", "Livraison à domicile"),
      el("p", "", "Frais de livraison : " + Cart.prix(Cart.FRAIS)),
      el("p", "li-muted", "Entre le " + day(2) + " et le " + day(4)),
    );
    const add = el("button", "cta li-green w-100", stock ? "Ajouter au panier" : "Épuisé");
    add.type = "button";
    add.disabled = !stock;
    add.onclick = () => {
      const ajoute = Cart.add(p, q);
      LI.popup(ajoute ? "Produit ajouté" : "Quantité maximale déjà dans le panier", ajoute ? "ok" : "bad");
    };
    const modes = el("div", "li-buy-modes");
    modes.append(el("strong", "", "Modes de paiement"), el("p", "", "• À la livraison"), el("p", "", "• À la librairie"));
    box.append(total, livraison);
    if (stock)
      box.append(Cart.stepper(1, Math.min(stock, Cart.QTE_MAX), (v) => {
        q = v;
        total.textContent = Cart.prix(q * Number(p.prix));
      }));
    box.append(add, modes);
    return box;
  }

  // Onglets « Description » et « Fiche produit »
  function onglets(p, stock) {
    const tabs = el("section", "mt-5");
    tabs.innerHTML =
      '<h2 class="h4 fw-bold mb-3">À propos de cet article :</h2>' +
      '<ul class="nav nav-tabs" role="tablist"><li class="nav-item"><button class="nav-link active" data-bs-toggle="tab" data-bs-target="#tDesc" type="button" role="tab">Description</button></li>' +
      '<li class="nav-item"><button class="nav-link" data-bs-toggle="tab" data-bs-target="#tFiche" type="button" role="tab">Fiche produit</button></li></ul>' +
      '<div class="tab-content bg-white border border-top-0 p-3"><div class="tab-pane fade show active" id="tDesc"></div><div class="tab-pane fade" id="tFiche"></div></div>';
    tabs.querySelector("#tDesc").textContent = p.description || "Aucune description disponible pour le moment.";
    const t = el("table", "table table-bordered mb-0");
    t.style.minWidth = "0";
    [["Titre", p.titre], ["Catégorie", p.categorie], ["Niveau", p.niveau], ["Type", p.type],
      ["Référence", p.id], ["Disponibilité", stock ? stock + " en stock" : "Épuisé"]]
      .filter((r) => r[1])
      .forEach(([k, v]) => {
        const tr = el("tr");
        tr.append(el("th", "", k), el("td", "", v));
        t.append(tr);
      });
    tabs.querySelector("#tFiche").append(t);
    return tabs;
  }

  function show(p, all) {
    const stock = Number(p.quantite) || 0;
    document.title = p.titre + " | Librairie Intelligente";

    const haut = el("div", "li-product");
    const infos = el("div");
    infos.append(el("h1", "h3 fw-bold mb-3", p.titre), el("p", "li-muted", p.categorie || ""));
    if (p.niveau) infos.append(el("p", "li-muted", "Niveau : " + p.niveau));
    infos.append(el("p", stock ? "li-stock mt-3" : "li-stock out mt-3", stock ? "✓ En stock" : "Épuisé"));
    haut.append(Cart.photo(p, "li-product-pic"), infos, achat(p, stock));

    const qualites = el("div");
    root.replaceChildren(haut, onglets(p, stock), qualites);
    LI.qualites(qualites);

    // Produits similaires : même catégorie, sinon même niveau
    const sim = all
      .filter((x) => String(x.id) !== String(p.id) && Number(x.quantite) > 0 &&
        (x.categorie === p.categorie || (p.niveau && x.niveau === p.niveau)))
      .sort((a, b) => (b.categorie === p.categorie) - (a.categorie === p.categorie))
      .slice(0, 8);
    if (sim.length) {
      const rangee = el("div", "li-row");
      sim.forEach((b) => rangee.append(Cart.productCard(b)));
      const voir = el("a", "cta li-outline", "Voir d\u2019autres produits similaires");
      voir.href = p.type === "papeterie" ? "cahiers.html" : "niveau1.html";
      const pied = el("div", "text-center mt-3");
      pied.append(voir);
      root.append(el("h2", "h4 fw-bold mt-5 mb-3", "Produits similaires"), rangee, pied);
    }
  }

  load().then(({ all, p }) =>
    p ? show(p, all) : root.replaceChildren(el("p", "empty-cart", "Produit introuvable.")),
  );
})();
