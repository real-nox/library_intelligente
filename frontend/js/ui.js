/* Outils communs : popups au centre de la page et section « qualités ».
   À charger avant cart.js sur toutes les pages. */
(function () {
  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }

  // Crée un <dialog> : le navigateur le centre, bloque le fond et gère la touche Échap
  function dialog(cls) {
    const d = el("dialog", cls);
    document.body.append(d);
    d.addEventListener("close", () => d.remove());
    return d;
  }

  // Message de succès (✓) ou d'erreur (!) qui se ferme tout seul
  function popup(message, type = "ok") {
    return new Promise((resolve) => {
      const d = dialog("li-pop");
      d.append(el("div", "li-pop-icon " + type, type === "ok" ? "✓" : "!"), el("p", "li-pop-text", message));
      const fermer = () => d.open && d.close();
      d.addEventListener("click", fermer);
      d.addEventListener("close", resolve);
      d.showModal();
      setTimeout(fermer, type === "ok" ? 1400 : 3500);
    });
  }

  // Question Oui / Non : la promesse vaut true si l'utilisateur confirme
  function confirmer(question, oui = "Oui", non = "Non") {
    return new Promise((resolve) => {
      const d = dialog("li-pop");
      const actions = el("div", "li-pop-actions");
      const a = el("button", "cta li-danger", oui), b = el("button", "cta li-outline", non);
      a.type = b.type = "button";
      a.onclick = () => d.close("oui");
      b.onclick = () => d.close("non");
      actions.append(a, b);
      d.append(el("p", "li-pop-text", question), actions);
      d.addEventListener("close", () => resolve(d.returnValue === "oui"));
      d.showModal();
      b.focus(); // « Non » par défaut : évite une suppression par erreur
    });
  }

  // Icônes (tracés SVG) et textes de la section « qualités »
  const QUALITES = [
    ['<path d="M4 14v-2a8 8 0 0 1 16 0v2"/><rect x="3" y="14" width="4" height="6" rx="1"/><rect x="17" y="14" width="4" height="6" rx="1"/>',
      "Conseil et suivi de commandes", "Suivez vos commandes avec votre code et posez vos questions à notre assistant."],
    ['<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="3"/>',
      "Paiement simple", "Payez à la librairie ou en espèces à la livraison."],
    ['<path d="M2 6h11v10H2zM13 9h4l4 4v3h-8"/><circle cx="6" cy="18" r="2"/><circle cx="17" cy="18" r="2"/>',
      "Livraison à domicile", "Livraison estimée entre 2 et 4 jours."],
    ['<circle cx="12" cy="9" r="6"/><path d="M9 14l-2 7 5-3 5 3-2-7"/>',
      "Produits authentiques", "Des livres et fournitures originaux."],
  ];

  function qualites(cible) {
    const section = el("section", "li-qualites");
    const grille = el("div", "wrap li-qualites-grid");
    QUALITES.forEach(([icone, titre, texte]) => {
      const item = el("div");
      item.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + icone + "</svg>";
      item.append(el("h3", "", titre), el("p", "", texte));
      grille.append(item);
    });
    section.append(grille);
    cible.replaceWith(section);
  }

  window.LI = { el, popup, confirmer, qualites, dialog };
  // Remplace chaque <div data-qualites></div> de la page par la section
  document.querySelectorAll("[data-qualites]").forEach(qualites);
})();
