const CATEGORIES = {
  math: 'Mathematiques',
  ar:   'Arabe',
  fr:   'Français',
  svt:  'Eveil Scientifique',
  ei:   'Education Islamique',
  eng: 'Anglais',
  info: 'Informatique',
  ss: 'Sciences sociales'
};

let books = [];
window.BOOKS = books; 

const grid = document.getElementById('books');
const selMatiere = document.getElementById('matiere');
const inpRecherche = document.getElementById('recherche');

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
}

async function loadBooks() {
  try {
    if (APIS.API_BOOKS) {
      console.log(APIS.API_BOOKS);
      
      const r = await fetch(APIS.API_BOOKS + '?type=livres', {
        method: "GET",
        credentials: 'include'
      });
      console.log(r);
      
      books = await r.json();
    } else {
    }
  } catch (e) {
    console.error(e);
  }
  window.BOOKS = books;
  render();
}

function makeCard(b) {
    const card = el('article', 'book');  
    card.dataset.m = b.categorie; 

    const pic = el('div', 'pic');
    const img = document.createElement('img');
    img.alt = '';
    img.src = b.image || 'images/matieres/' + b.categorie + '.jpg';
    img.onerror = () => img.remove();     
    pic.append(img);
    if (b.quantite == 0) pic.append(el('span', 'badge', 'Épuisé'));

    const info = el('div', 'info');
    info.append(el('h3', '', b.titre), el('span', 'mat', CATEGORIES[b.categorie] || b.categorie), el('span', 'price', b.prix + ' DH'));

    card.append(pic, info);
    return card;
}

function render() {
  const seq = ++searchSeq;
  const m = selMatiere.value;
  const q = inpRecherche.value.trim().toLowerCase();
  const list = books.filter(b => (!CATEGORIES[m] || b.categorie === CATEGORIES[m]) && (!q || b.titre.toLowerCase().includes(q)));

  grid.replaceChildren();
  console.log(list);
  
  if (!list.length) {
    grid.append(el('p', 'empty', 'Aucun livre ne correspond. Essayez une autre matière ou un autre titre.'));
    console.log(q.length);
    
    if (q.length >= 3) suggest(q, m, seq);
    return;
  }

  list.forEach(b => grid.append(makeCard(b)));
}


let searchSeq = 0; 
async function suggest(q, m, seq) {
  await new Promise(r => setTimeout(r, 300));
  if (seq !== searchSeq) return;
  const filters = { type: 'livre' };
  if (m) filters.matiere = m;
  const found = await smartSearch(q, filters);
  if (seq !== searchSeq || !found.length) return;
  grid.append(el('p', 'empty', 'Vouliez-vous dire :'));
  found.forEach(b => grid.append(makeCard(b)));
}

selMatiere.addEventListener('change', render);
inpRecherche.addEventListener('input', render);

loadBooks();
