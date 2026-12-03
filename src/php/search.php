<?php
/* search.php : recherche intelligente (n-grammes + TF-IDF + similarité cosinus)
   Appel : POST search.php  (corps JSON)
     {"query": "antigon", "maxPrice": 100, "type": "livre", "matiere": "fr", "niveau": 2, "onlyAvailable": false}
   Seul "query" est obligatoire. Réponse : {"query", "normalized", "threshold", "count", "results": [...]}

   Ce fichier sert aussi de bibliothèque : quand SEARCH_LIB est défini avant le require
   (test_search.php, chat.php), seules les fonctions sont chargées, sans exécuter l'API. */

const SEARCH_THRESHOLD = 0.2;   // score minimum (0,15 si trop strict, 0,3 si trop de résultats absurdes)
const SEARCH_LIMIT     = 3;     // nombre maximum de résultats
const SEARCH_RELATIVE  = 0.5;   // écarte les résultats sous 50 % du meilleur score (mettre 0 pour désactiver)
const SEARCH_ALIASES   = __DIR__ . '/../data/aliases.json';

// Codes de la colonne produits.categorie -> nom complet indexé (jamais de code brut dans le texte)
const MATIERE_INDEX = [
    'math' => 'mathématiques', 'ar' => 'arabe', 'fr' => 'français', 'svt' => 'sciences',
    'ei' => 'éducation islamique', 'cahiers' => 'cahiers', 'stylos' => 'stylos',
    'crayons' => 'crayons', 'fournitures' => 'fournitures',
];
// Noms affichés au visiteur (identiques à admin.js / catalogue.js)
const MATIERE_AFFICHEE = [
    'math' => 'Mathématiques', 'ar' => 'Arabe', 'fr' => 'Français', 'svt' => 'Sciences (SVT)',
    'ei' => 'Éducation islamique', 'cahiers' => 'Cahiers', 'stylos' => 'Stylos',
    'crayons' => 'Crayons', 'fournitures' => 'Fournitures',
];

/* ---------- Étape 1 : normalize() ----------
   "Mathématiques Niveau 2" -> "mathematiques niveau 2" */
function normalize(string $s): string {
    $s = mb_strtolower($s, 'UTF-8');
    $s = strtr($s, [
        'à' => 'a', 'â' => 'a', 'ä' => 'a', 'á' => 'a', 'ã' => 'a', 'å' => 'a',
        'ç' => 'c',
        'é' => 'e', 'è' => 'e', 'ê' => 'e', 'ë' => 'e',
        'î' => 'i', 'ï' => 'i', 'í' => 'i', 'ì' => 'i',
        'ô' => 'o', 'ö' => 'o', 'ò' => 'o', 'ó' => 'o', 'õ' => 'o',
        'ù' => 'u', 'û' => 'u', 'ü' => 'u', 'ú' => 'u',
        'ÿ' => 'y', 'ý' => 'y', 'ñ' => 'n', 'œ' => 'oe', 'æ' => 'ae', 'ß' => 'ss',
        'أ' => 'ا', 'إ' => 'ا', 'آ' => 'ا', 'ى' => 'ي', 'ة' => 'ه',   // variantes de l'arabe
    ]);
    $s = preg_replace('/\p{Mn}+/u', '', $s) ?? '';           // accents combinés, voyelles brèves arabes
    $s = preg_replace('/[^\p{L}\p{N}]+/u', ' ', $s) ?? '';   // ne garde que lettres et chiffres
    return trim($s);                                          // (les espaces multiples sont déjà fusionnés)
}

/* ---------- Étape 2 : alias ---------- */
// Charge data/aliases.json (une seule fois). Format : {"mot_officiel": ["synonyme", ...], "_stopwords": [...]}
function load_aliases(): array {
    static $cache;
    if ($cache !== null) return $cache;
    $cache = ['map' => [], 'max' => 1, 'stop' => []];
    $raw = is_file(SEARCH_ALIASES) ? json_decode((string)file_get_contents(SEARCH_ALIASES), true) : null;
    if (!is_array($raw)) return $cache;   // fichier absent ou invalide : le moteur marche sans synonymes

    foreach ($raw as $canon => $variants) {
        if ($canon === '_stopwords') {
            foreach ((array)$variants as $w) $cache['stop'][normalize((string)$w)] = true;
            continue;
        }
        $c = normalize((string)$canon);
        if ($c === '') continue;
        $cache['map'][$c] = $c;   // le mot officiel se remplace lui-même (évite qu'un alias plus court le casse)
        foreach ((array)$variants as $v) {
            $v = normalize((string)$v);
            if ($v !== '') $cache['map'][$v] = $c;
        }
    }
    foreach (array_keys($cache['map']) as $k) {
        $cache['max'] = max($cache['max'], substr_count($k, ' ') + 1);
    }
    return $cache;
}

// Remplace chaque mot ou expression par son équivalent officiel (une seule passe, expression la plus longue d'abord)
function apply_aliases(string $text): string {
    $al = load_aliases();
    $tokens = $text === '' ? [] : explode(' ', $text);
    $out = [];
    for ($i = 0, $n = count($tokens); $i < $n; ) {
        $done = false;
        for ($len = min($al['max'], $n - $i); $len >= 1; $len--) {
            $key = implode(' ', array_slice($tokens, $i, $len));
            if (isset($al['map'][$key])) {
                $out[] = $al['map'][$key];
                $i += $len;
                $done = true;
                break;
            }
        }
        if (!$done) $out[] = $tokens[$i++];
    }
    return implode(' ', $out);
}

// Retire les mots vides (de, la, des...) qui ne servent à rien dans la recherche
function remove_stopwords(string $text): string {
    $stop = load_aliases()['stop'];
    $keep = array_filter($text === '' ? [] : explode(' ', $text), fn($w) => !isset($stop[$w]));
    return implode(' ', $keep);
}

// Chaîne complète appliquée à la question ET aux articles (même traitement = comparaison équitable)
function prepare(string $text): string {
    return remove_stopwords(apply_aliases(normalize($text)));
}

/* ---------- Étape 3 : ngrams() ----------
   "livre" -> mot entouré d'espaces " livre " puis morceaux de 2, 3 et 4 caractères.
   Retourne [morceau => nombre d'occurrences]. */
function ngrams(string $text, array $sizes = [2, 3, 4]): array {
    $out = [];
    foreach (preg_split('/\s+/u', trim($text), -1, PREG_SPLIT_NO_EMPTY) as $word) {
        $w = ' ' . $word . ' ';
        $len = mb_strlen($w, 'UTF-8');
        foreach ($sizes as $n) {
            for ($i = 0; $i + $n <= $len; $i++) {
                $g = mb_substr($w, $i, $n, 'UTF-8');
                $out[$g] = ($out[$g] ?? 0) + 1;
            }
        }
    }
    return $out;
}

/* ---------- Étape 4 : texte indexé d'un article ---------- */
function type_code($type): string {
    $t = normalize((string)$type);
    return str_starts_with($t, 'livre') ? 'livre' : ($t === '' ? '' : 'papeterie');   // 'livre' et 'livres' acceptés
}

function item_text(array $it): string {
    $cat = (string)($it['categorie'] ?? '');
    $type = type_code($it['type'] ?? '');
    $parts = [(string)($it['titre'] ?? ''), MATIERE_INDEX[$cat] ?? ''];
    if ($type === 'livre' && in_array((int)($it['niveau'] ?? 0), [1, 2], true)) {
        $parts[] = 'niveau ' . (int)$it['niveau'];
    }
    $parts[] = $type;
    return implode(' ', array_filter($parts, fn($p) => $p !== ''));
}

/* ---------- Étapes 5 et 6 : TF-IDF + cosinus ---------- */
// idf = log((N + 1) / (df + 1)) + 1
function idf_value(int $N, int $df): float {
    return log(($N + 1) / ($df + 1)) + 1;
}

// Construit l'index : un vecteur TF-IDF par article (poids = occurrences x idf) et sa longueur
function build_index(array $items): array {
    $items = array_values($items);
    $docs = [];
    $df = [];
    foreach ($items as $i => $it) {
        $docs[$i] = ngrams(prepare(item_text($it)));
        foreach ($docs[$i] as $g => $_) $df[$g] = ($df[$g] ?? 0) + 1;
    }
    $N = count($items);
    $idf = [];
    foreach ($df as $g => $d) $idf[$g] = idf_value($N, $d);

    $vecs = [];
    $norms = [];
    foreach ($docs as $i => $grams) {
        $sum = 0.0;
        foreach ($grams as $g => $count) {
            $w = $count * $idf[$g];
            $vecs[$i][$g] = $w;
            $sum += $w * $w;
        }
        $norms[$i] = sqrt($sum);
    }
    return ['items' => $items, 'N' => $N, 'idf' => $idf, 'vecs' => $vecs, 'norms' => $norms];
}

// Vecteur TF-IDF de la question (un morceau inconnu des articles a df = 0)
function query_vector(array $index, string $query): array {
    $vec = [];
    $sum = 0.0;
    foreach (ngrams(prepare($query)) as $g => $count) {
        $w = $count * ($index['idf'][$g] ?? idf_value($index['N'], 0));
        $vec[$g] = $w;
        $sum += $w * $w;
    }
    return [$vec, sqrt($sum)];
}

// similarité = produit scalaire / (longueur question x longueur article), toujours entre 0 et 1
function cosine(array $q, float $qn, array $d, float $dn): float {
    if ($qn <= 0 || $dn <= 0) return 0.0;
    $dot = 0.0;
    foreach ($q as $g => $w) {
        if (isset($d[$g])) $dot += $w * $d[$g];
    }
    return max(0.0, min(1.0, $dot / ($qn * $dn)));
}

/* ---------- Étape 7 : classement ----------
   $opts : maxPrice (float|null), threshold, limit, type ('livre'|'papeterie'), matiere (code),
           niveau (1|2), relative (0 = coupure relative désactivée), onlyAvailable (bool).
   Un niveau écrit dans la question ("niveau 2", "niveau deux") est détecté automatiquement et sert de filtre :
   les n-grammes seuls distinguent mal "niveau1" de "niveau2" (un seul caractère de différence). */
function search_index(array $index, string $query, array $opts = []): array {
    $threshold = (float)($opts['threshold'] ?? SEARCH_THRESHOLD);
    $limit     = (int)($opts['limit'] ?? SEARCH_LIMIT);
    $maxPrice  = $opts['maxPrice'] ?? null;
    $type      = !empty($opts['type']) ? type_code($opts['type']) : '';
    $matiere   = $opts['matiere'] ?? '';
    $niveau    = $opts['niveau'] ?? null;
    if ($niveau === null && preg_match('/\bniveau([12])\b/', prepare($query), $m)) $niveau = (int)$m[1];

    [$qv, $qn] = query_vector($index, $query);
    $hits = [];
    foreach ($index['items'] as $i => $it) {
        $score = cosine($qv, $qn, $index['vecs'][$i] ?? [], $index['norms'][$i] ?? 0.0);
        if ($score < $threshold) continue;

        $prix = (float)$it['prix'];
        $qte  = (int)$it['quantite'];
        if ($maxPrice !== null && $prix > $maxPrice) continue;
        if (!empty($opts['onlyAvailable']) && $qte <= 0) continue;
        if ($type !== '' && type_code($it['type'] ?? '') !== $type) continue;
        if ($matiere !== '' && ($it['categorie'] ?? '') !== $matiere) continue;
        if ($niveau !== null && (int)($it['niveau'] ?? 0) !== (int)$niveau) continue;

        $cat = (string)($it['categorie'] ?? '');
        $hits[] = [
            'id'          => (int)$it['id'],
            'titre'       => (string)$it['titre'],
            'type'        => type_code($it['type'] ?? ''),
            'matiere'     => $cat,                                  // code, comme attendu par catalogue.js
            'matiere_nom' => MATIERE_AFFICHEE[$cat] ?? $cat,
            'niveau'      => isset($it['niveau']) ? (int)$it['niveau'] : null,
            'prix'        => $prix,
            'quantite'    => $qte,
            'disponible'  => $qte > 0,
            'score'       => $score,
        ];
    }
    // Meilleur score d'abord ; à score égal : en stock, puis ordre alphabétique
    usort($hits, fn($a, $b) =>
        [round($b['score'], 6), $b['disponible'], $a['titre'], $a['id']]
        <=> [round($a['score'], 6), $a['disponible'], $b['titre'], $b['id']]);
    $relative = (float)($opts['relative'] ?? SEARCH_RELATIVE);
    if ($hits && $relative > 0) {   // coupure relative : un score très inférieur au meilleur est du bruit
        $min = $hits[0]['score'] * $relative;
        $hits = array_values(array_filter($hits, fn($h) => $h['score'] >= $min));
    }
    $hits = array_slice($hits, 0, $limit);
    foreach ($hits as &$h) $h['score'] = round($h['score'], 4);
    return $hits;
}

function search_products(array $items, string $query, array $opts = []): array {
    return search_index(build_index($items), $query, $opts);
}

// Lecture des articles (colonnes vérifiées dans books.php / admin.php)
function search_load_items(): array {
    return db()->query('SELECT id, type, niveau, titre, categorie, prix, quantite FROM produits ORDER BY id')->fetchAll();
}

/* ---------- Étape 8 : l'API (POST JSON) ---------- */
if (!defined('SEARCH_LIB')) {
    require __DIR__ . '/config.php';   // connexion PDO, out(), body() : rien n'est dupliqué

    if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !str_contains($_SERVER['CONTENT_TYPE'] ?? '', 'application/json')) {
        out(['error' => 'Requête invalide.'], 400);
    }
    $b = body();

    $query = $b['query'] ?? null;
    if (!is_string($query) || trim($query) === '') out(['error' => 'La question est vide ou le JSON est invalide.'], 422);
    if (mb_strlen($query) > 200) out(['error' => 'Question trop longue (200 caractères maximum).'], 422);

    $opts = [];
    $mp = $b['maxPrice'] ?? null;
    if ($mp !== null && $mp !== '') {
        $mp = is_string($mp) ? str_replace(',', '.', $mp) : $mp;
        if (!is_numeric($mp) || $mp < 0) out(['error' => 'maxPrice doit être un nombre positif.'], 422);
        $opts['maxPrice'] = (float)$mp;
    }
    if (!empty($b['type'])) {
        $t = type_code($b['type']);
        if (!in_array($t, ['livre', 'papeterie'], true)) out(['error' => 'type inconnu (livre ou papeterie).'], 422);
        $opts['type'] = $t;
    }
    if (!empty($b['matiere'])) {
        if (!is_string($b['matiere']) || !isset(MATIERE_INDEX[$b['matiere']])) out(['error' => 'matiere inconnue.'], 422);
        $opts['matiere'] = $b['matiere'];
    }
    if (!empty($b['niveau'])) {
        if (!in_array((int)$b['niveau'], [1, 2], true)) out(['error' => 'niveau inconnu (1 ou 2).'], 422);
        $opts['niveau'] = (int)$b['niveau'];
    }
    $opts['onlyAvailable'] = filter_var($b['onlyAvailable'] ?? false, FILTER_VALIDATE_BOOLEAN);

    try {
        $results = search_products(search_load_items(), $query, $opts);
    } catch (Throwable $e) {
        out(['error' => 'Erreur du serveur.'], 500);   // détails non affichés au visiteur
    }
    out([
        'query'      => $query,
        'normalized' => prepare($query),
        'threshold'  => SEARCH_THRESHOLD,
        'count'      => count($results),
        'results'    => $results,
    ]);
}
