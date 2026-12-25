/* Page panier : liste, suppression avec confirmation et commande en 3 étapes */
(function () {
  const $ = (s) => document.querySelector(s);
  const { el } = LI;
  const list = $("#cartList"), row = $("#cartRow"), empty = $("#cartEmpty"), modal = $("#payModal");
  const ORDERS = "li_orders"; // commandes gardées sur cet appareil (page de suivi)
  let sending = false; // une commande est-elle en cours d'envoi ?

  const day = (n) => {
    const d = new Date();
    d.setDate(d.getDate() + n);
    return d.toLocaleDateString("fr-FR", { day: "numeric", month: "long" });
  };

  // Place le récapitulatif juste sous la barre de navigation
  const placer = () =>
    document.documentElement.style.setProperty("--nav-h", $(".site-nav").offsetHeight + "px");
  addEventListener("resize", placer);
  placer();

  const POUBELLE = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 6h18M8 6V4h8v2M6 6l1 15h10l1-15M10 10v7M14 10v7"/></svg>';

  function render() {
    const its = Cart.items();
    empty.hidden = its.length > 0;
    row.hidden = !its.length;
    list.replaceChildren();
    its.forEach((it) => {
      const card = el("article", "cart-item");
      const info = el("div");
      const ligne = el("div", "li-add-qte");
      ligne.append(
        el("span", "li-muted", "Quantité"),
        Cart.stepper(it.qty, Math.min(it.stock || 1, Cart.QTE_MAX), (q) => Cart.setQty(it.id, q)),
      );
      info.append(
        el("h3", "", it.titre),
        el("div", "mat", [it.categorie, it.niveau].filter(Boolean).join(" • ")),
        el("div", "unit", Cart.prix(it.prix)),
        ligne,
      );
      const side = el("div", "side");
      const trash = el("button", "trash");
      trash.type = "button";
      trash.innerHTML = POUBELLE;
      trash.setAttribute("aria-label", "Supprimer " + it.titre);
      trash.onclick = async () => {
        if (!(await LI.confirmer("Voulez-vous supprimer ce produit ?"))) return;
        Cart.remove(it.id);
        LI.popup("Produit supprimé");
      };
      side.append(trash, el("div", "line", Cart.prix(it.qty * it.prix)));
      card.append(Cart.photo(it, "pic"), info, side);
      list.append(card);
    });
    $("#sumCount").textContent = Cart.count();
    $("#sumTotal").textContent = Cart.prix(Cart.total());
    $("#sumDate").textContent = "Livraison entre le " + day(2) + " et le " + day(4) + ".";
  }

  // Affiche une seule étape ; la croix n'est utile qu'avant l'envoi de la commande
  const show = (id) => {
    ["st1", "stCode", "st2", "st3"].forEach((s) => ($("#" + s).hidden = s !== id));
    $("#payClose").hidden = id === "stCode";
  };
  // Après l'envoi, Échap ne doit pas cacher le code avant qu'il soit lu
  modal.addEventListener("cancel", (e) => !$("#stCode").hidden && e.preventDefault());
  $("#fraisTxt").textContent = Cart.prix(Cart.FRAIS);
  $("#validate").onclick = () => {
    $("#modeErr").textContent = "";
    show("st1");
    modal.showModal();
  };
  $("#payClose").onclick = $("#done").onclick = () => modal.close();
  $("#back").onclick = () => show("st1");
  $("#codeOk").onclick = () => show("st3");

  document.querySelectorAll(".pay-opt").forEach(
    (b) =>
      (b.onclick = () => {
        if (b.dataset.mode === "librairie") return submit("librairie", {});
        $("#fFrais").textContent = Cart.prix(Cart.FRAIS);
        $("#fTotal").textContent = Cart.prix(Cart.total() + Cart.FRAIS);
        $("#formErr").textContent = "";
        show("st2");
      }),
  );

  $("#clientForm").onsubmit = (e) => {
    e.preventDefault();
    const c = {
      nom: $("#fNom").value.trim(),
      email: $("#fMail").value.trim(),
      telephone: $("#fTel").value.replace(/[\s.-]/g, ""),
      adresse: $("#fAdr").value.trim(),
    };
    const err =
      c.nom.length < 3 ? "Entrez votre nom complet."
      : !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(c.email) ? "Entrez une adresse e-mail valide."
      : !/^(\+212|0)[5-7]\d{8}$/.test(c.telephone) ? "Entrez un numéro marocain valide (ex. 0612345678)."
      : c.adresse.length < 8 ? "Entrez une adresse complète."
      : "";
    $("#formErr").textContent = err;
    if (!err) submit("livraison", c);
  };

  // Garde le récapitulatif de la commande pour la page « Mes commandes »
  function memoriser(commande) {
    try {
      const liste = JSON.parse(localStorage.getItem(ORDERS)) || [];
      localStorage.setItem(ORDERS, JSON.stringify([commande, ...liste]));
    } catch (e) {}
  }

  async function submit(mode, client) {
    if (sending) return; // un double clic ne doit pas créer deux commandes
    sending = true;
    const articles = Cart.items().map((i) => ({ ...i }));
    let reponse;
    try {
      const r = await fetch(APIS.API_ORDERS, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode, client, items: articles.map((i) => ({ id: i.id, quantite: i.qty })) }),
        credentials: "include",
      });
      if (!r.ok) {
        const d = (await r.json().catch(() => ({}))).detail;
        throw new Error(typeof d === "string" ? d : Array.isArray(d) ? "Vérifiez les informations saisies." : "HTTP " + r.status);
      }
      reponse = await r.json();
    } catch (e) {
      $(mode === "livraison" ? "#formErr" : "#modeErr").textContent =
        "La commande n\u2019a pas pu être envoyée : " + e.message;
      sending = false;
      Cart.sync().then(showNotes); // le stock a peut-être changé
      return;
    }
    memoriser({
      code: reponse.code,
      total: reponse.total,
      frais: mode === "livraison" ? Cart.FRAIS : 0,
      date: new Date().toISOString(),
      mode, client, items: articles,
    });
    Cart.clear();
    sending = false;
    $("#codeBox").textContent = reponse.code;
    $("#doneMsg").textContent =
      mode === "librairie"
        ? "Code : " + reponse.code + ". Payez à la librairie en récupérant votre commande."
        : "Code : " + reponse.code + ". Nous vous contacterons pour la livraison.";
    show(mode === "librairie" ? "stCode" : "st3");
  }

  // Affiche les notes (prix modifié, produit épuisé...)
  function showNotes(notes) {
    const box = $("#cartNotes");
    box.hidden = !notes.length;
    box.replaceChildren(...notes.map((t) => el("div", "", t)));
  }

  document.addEventListener("cart:change", render);
  render();
  Cart.sync().then(showNotes);
})();
