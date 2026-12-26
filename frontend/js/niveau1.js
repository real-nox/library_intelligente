// value de <option> => noms possibles dans la base
const NOMS = {
  math: ["Mathématiques"],
  ar: ["Arabe"],
  fr: ["Français"],
  svt: ["Eveil Scientifique", "Sciences (SVT)", "Sciences"],
  ei: ["Éducation islamique"],
  eng: ["Anglais"],
  info: ["Informatique"],
  ss: ["Sciences sociales"],
};

// Ignore les accents et la casse : « Éducation islamique » = « Education Islamique »
const norm = (s) =>
  String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
// La valeur de la base correspond-elle à l'option (code ou l'un des noms) ?
const memeCategorie = (valeur, code) =>
  [code, ...(NOMS[code] || [])].some((n) => norm(n) === norm(valeur));

let books = [];
window.BOOKS = books;
const selNiveau = document.getElementById("niveau"); // Filtre par niveau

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
      const r = await fetch(APIS.API_BOOKS + "?type=livres", {
        method: "GET",
        credentials: "include",
      });
      if (!r.ok) throw new Error("HTTP " + r.status);
      books = await r.json();
    }
  } catch (e) {
    console.error(e);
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
  const niv = Number(selNiveau.value); // 0 = tous les niveaux
  const list = books.filter(
    (b) =>
      (!niv || parseInt(b.niveau, 10) === niv) && // "1ere AEP" donne 1
      (!m || memeCategorie(b.categorie, m)) &&
      (!q || b.titre.toLowerCase().includes(q)),
  );

  grid.replaceChildren();
  if (!list.length) {
    grid.append(
      el(
        "p",
        "empty",
        "Aucun livre ne correspond. Essayez une autre matière ou un autre titre.",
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
  const filters = { type: "livre" };
  if (m) filters.matiere = m;
  if (selNiveau.value) filters.niveau = Number(selNiveau.value); // Suggestions limitées au même niveau
  const found = await smartSearch(q, filters);
  if (seq !== searchSeq || !found.length) return;
  grid.append(el("p", "empty", "Vouliez-vous dire :"));
  found.forEach((b) => grid.append(makeCard(b)));
}

selNiveau.addEventListener("change", render);
selMatiere.addEventListener("change", render);
inpRecherche.addEventListener("input", render);

loadBooks();