// value de <option> => noms possibles dans la base
const NOMS = {
  cahiers: ["Cahiers"],
  stylos: ["Stylos", "Stylo", "Écriture"],
  geo: ["Géométrie"],
  papier: ["Papier"],
  fournitures: ["Fournitures"],
  protege: ["Protège-cahiers"],
  des: ["Dessin et loisirs"],
};

// Ignore les accents et la casse : « Éducation islamique » = « Education Islamique »
const norm = (s) =>
  String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
// La valeur de la base correspond-elle à l'option (code ou l'un des noms) ?
const memeCategorie = (valeur, code) =>
  [code, ...(NOMS[code] || [])].some((n) => norm(n) === norm(valeur));

let books = [];
const PAGE = document.body.dataset;
window.BOOKS = books;

const grid = document.getElementById("books");
const selMatiere = document.getElementById("matiere");
const inpRecherche = document.getElementById("recherche");

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

async function loadBooks() {
  try {
    if (APIS.API_BOOKS) {
      const r = await fetch(
        APIS.API_BOOKS +
          (PAGE.type ? "?type=" + PAGE.type : "?niveau=" + PAGE.niveau),
        {
          method: "GET",
          credentials: "include",
        },
      );
      // Une erreur du serveur n'est pas une liste de produits
      if (!r.ok) throw new Error("HTTP " + r.status);
      books = await r.json();
    }
  } catch (e) {
    console.error(e); // Ne pas masquer les erreurs
  }
  window.BOOKS = books;
  render();
}

// Carte commune (cart.js) ; le code de la catégorie sert aux couleurs
function makeCard(b) {
  return Cart.productCard(b, Object.keys(NOMS).find((c) => memeCategorie(b.categorie, c)));
}

function render() {
  const seq = ++searchSeq;
  const m = selMatiere.value;
  const q = inpRecherche.value.trim().toLowerCase();
  const list = books.filter(
    (b) =>
      (!m || memeCategorie(b.categorie, m)) &&
      (!q || b.titre.toLowerCase().includes(q)),
  );

  grid.replaceChildren();
  if (!list.length) {
    grid.append(
      el(
        "p",
        "empty",
        "Aucun produit ne correspond. Essayez une autre catégorie ou un autre titre.",
      ),
    );
    if (q.length >= 3) suggest(q, m, seq);
    return;
  }

  list.forEach((b) => grid.append(makeCard(b)));
}

let searchSeq = 0;
async function suggest(q, m, seq) {
  await new Promise((r) => setTimeout(r, 300));
  if (seq !== searchSeq) return;
  // La recherche n'accepte que "livre" ou "papeterie" (pas "livres")
  const filters = { type: PAGE.type === "papeterie" ? "papeterie" : "livre" };
  if (m) filters.matiere = m;
  const found = await smartSearch(q, filters);
  if (seq !== searchSeq || !found.length) return;
  grid.append(el("p", "empty", "Vouliez-vous dire :"));
  found.forEach((b) => grid.append(makeCard(b)));
}

selMatiere.addEventListener("change", render);
inpRecherche.addEventListener("input", render);

loadBooks();