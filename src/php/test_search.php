<?php
/* test_search.php : tests de la recherche intelligente, en ligne de commande.
     php php/test_search.php                  articles de la base PostgreSQL (repli automatique sur les données de démo)
     php php/test_search.php --demo           données de démonstration intégrées (aucune base nécessaire)
     php php/test_search.php --threshold=0.15 change le seuil de similarité (0,2 par défaut)
   Code de sortie : 0 = tout est bon, 1 = au moins un test en échec. */
//if (PHP_SAPI !== 'cli') { http_response_code(403); exit('Interdit.'); }

define('SEARCH_LIB', true);   // charge uniquement les fonctions de search.php
require __DIR__ . '/search.php';

$args = array_slice($argv, 1);
$threshold = SEARCH_THRESHOLD;
foreach ($args as $a) {
    if (str_starts_with($a, '--threshold=')) $threshold = (float)str_replace(',', '.', substr($a, 12));
}

/* ---------- Données de démonstration (mêmes colonnes que la table produits) ---------- */
function demo_items(): array {
    $rows = [
        [1,  'livre', 1, 'Mathématiques Tome 1',            'math', 85, 12],
        [2,  'livre', 1, 'Mathématiques Tome 2',            'math', 90, 0],
        [3,  'livre', 2, 'Mathématiques Pour Réussir',      'math', 110, 8],
        [4,  'livre', 2, 'Maths Activités Géométrie',       'math', 95, 5],
        [5,  'livre', 1, 'Al Mouftah Langue Arabe',         'ar', 65, 9],
        [6,  'livre', 2, 'Al Wafi Grammaire Arabe',         'ar', 80, 4],
        [7,  'livre', 1, 'Mon Premier Livre de Lecture',    'fr', 60, 15],
        [8,  'livre', 2, 'Antigone',                        'fr', 55, 6],
        [9,  'livre', 2, 'Le Petit Prince',                 'fr', 48, 20],
        [10, 'livre', 1, 'Grammaire et Conjugaison',        'fr', 72, 7],
        [11, 'livre', 1, 'Sciences de la Vie',              'svt', 88, 11],
        [12, 'livre', 2, 'Atlas SVT Terre et Univers',      'svt', 120, 3],
        [13, 'livre', 1, 'Éducation Islamique Initiation',  'ei', 58, 14],
        [14, 'livre', 2, 'Le Coran et Hadith',              'ei', 66, 0],
        [15, 'papeterie', null, 'Cahier 96 pages grands carreaux', 'cahiers', 12, 120],
        [16, 'papeterie', null, 'Cahier 192 pages',                'cahiers', 22.5, 80],
        [17, 'papeterie', null, 'Cahier de brouillon spirale',     'cahiers', 15, 40],
        [18, 'papeterie', null, 'Stylo Bic Cristal bleu',          'stylos', 3.5, 300],
        [19, 'papeterie', null, 'Stylo bille rouge x10',           'stylos', 18, 60],
        [20, 'papeterie', null, 'Crayon HB Staedtler',             'crayons', 4, 150],
        [21, 'papeterie', null, 'Crayons de couleur 12 couleurs',  'crayons', 25, 70],
        [22, 'papeterie', null, 'Règle 30 cm',                     'fournitures', 5, 90],
        [23, 'papeterie', null, 'Trousse scolaire',                'fournitures', 30, 45],
        [24, 'papeterie', null, 'Gomme blanche',                   'fournitures', 2, 200],
    ];
    return array_map(fn($r) => array_combine(['id', 'type', 'niveau', 'titre', 'categorie', 'prix', 'quantite'], $r), $rows);
}

/* ---------- Choix de la source : base PostgreSQL ou démo ---------- */
$source = 'données de démonstration';
$items = null;
if (!in_array('--demo', $args, true)) {
    if (is_file(__DIR__ . '/secrets.php')) {
        ob_start();   // config.php démarre une session et envoie des en-têtes : on garde la sortie propre
        try {
            require __DIR__ . '/config.php';
            $items = search_load_items();
            $source = $items ? 'base PostgreSQL (' . count($items) . ' articles)' : $source;
        } catch (Throwable $e) {
            $items = null;
            fwrite(STDERR, "Base injoignable (" . $e->getMessage() . "), repli sur les données de démonstration.\n");
        }
        ob_end_clean();
    }
    if (!$items) $items = null;
}
$items ??= demo_items();
$index = build_index($items);

/* ---------- Petits outils d'affichage et de test ---------- */
$pass = $fail = $skip = 0;
function check(string $label, bool $ok): void {
    global $pass, $fail;
    echo ($ok ? '  [OK]    ' : '  [ÉCHEC] ') . $label . "\n";
    $ok ? $pass++ : $fail++;
}
const SEP = "------------------------------------------------------------\n";

echo "Source : $source\nSeuil de similarité : " . number_format($threshold, 2, ',', '') . "\n\n";

/* ---------- Tests unitaires des fonctions de base ---------- */
echo "=== Tests unitaires ===\n";
check('normalize("Mathématiques Niveau 2") = "mathematiques niveau 2"', normalize('Mathématiques Niveau 2') === 'mathematiques niveau 2');
check('normalize("  Éducation   Islamique !! ") = "education islamique"', normalize("  Éducation   Islamique !! ") === 'education islamique');
check('apply_aliases("bouquin maths") = "livre mathematiques"', apply_aliases('bouquin maths') === 'livre mathematiques');
check('apply_aliases("niveau deux") = "niveau2" (expression de 2 mots)', apply_aliases('niveau deux') === 'niveau2');
check('prepare("manuel de français") = "livre francais"', prepare('manuel de français') === 'livre francais');

$g = ngrams('livre');
check('ngrams("livre") : 6 bigrammes + 5 trigrammes + 4 quadrigrammes = 15 morceaux', array_sum($g) === 15);
check('ngrams("livre") contient " l", "re ", " liv", "ivre"', isset($g[' l'], $g['re '], $g[' liv'], $g['ivre']));

$tiny = build_index([
    ['id' => 1, 'type' => 'livre', 'niveau' => 1, 'titre' => 'Alpha', 'categorie' => 'fr', 'prix' => 10, 'quantite' => 1],
    ['id' => 2, 'type' => 'livre', 'niveau' => 1, 'titre' => 'Beta',  'categorie' => 'fr', 'prix' => 10, 'quantite' => 1],
]);
$df_ok = abs($tiny['idf'][' al'] - (log(3 / 2) + 1)) < 1e-12 && abs($tiny['idf'][' fr'] - (log(3 / 3) + 1)) < 1e-12;
check('TF-IDF : idf = log((N+1)/(df+1)) + 1 (N=2 ; df=1 -> 1,405465 ; df=2 -> 1)', $df_ok);
[$qv, $qn] = query_vector($tiny, 'alpha');
$v0 = $tiny['vecs'][0];
$n0 = $tiny['norms'][0];
$cosSelf = cosine($v0, $n0, $v0, $n0);
$cosAlpha = cosine($qv, $qn, $v0, $n0);
check('Cosinus : vecteur comparé à lui-même = 1 ; question « alpha » vs article Alpha entre 0 et 1 ; rien en commun = 0',
    abs($cosSelf - 1) < 1e-9 && $cosAlpha > 0 && $cosAlpha < 1 && cosine($qv, $qn, ['zz' => 1.0], 1.0) === 0.0);
echo "\n";

/* ---------- Tests de recherche ----------
   Chaque test dit quels articles sont "attendus" (fonction sur l'article) ; le test réussit si le
   1er résultat en fait partie. Si la base ne contient aucun article attendu, le test est ignoré. */
$tests = [
    ['antigon',                'faute de frappe',            fn($i) => str_contains(normalize($i['titre']), 'antigone')],
    ['livre maths niveau 2',   'matière + niveau',           fn($i) => $i['categorie'] === 'math' && (int)$i['niveau'] === 2 && type_code($i['type']) === 'livre', 'all'],
    ['stylo bic',              'alias bic',                  fn($i) => $i['categorie'] === 'stylos', 'all'],
    ['cahiers',                'catégorie papeterie',        fn($i) => $i['categorie'] === 'cahiers', 'all'],
    ['bouquin francais',       'synonyme + sans accent',     fn($i) => $i['categorie'] === 'fr' && type_code($i['type']) === 'livre', 'all'],
    ['livre arabe',            'type + matière',             fn($i) => $i['categorie'] === 'ar', 'all'],
    ['mathematique',           'sans accent, singulier',     fn($i) => $i['categorie'] === 'math', 'all'],
    ['livre svt',              'code matière svt',           fn($i) => $i['categorie'] === 'svt', 'all'],
    ['éducation islamique',    'accents',                    fn($i) => $i['categorie'] === 'ei', 'all'],
    ['livre niveau 1',         'niveau seul',                fn($i) => type_code($i['type']) === 'livre' && (int)$i['niveau'] === 1, 'all'],
    ['crayons',                'catégorie papeterie',        fn($i) => $i['categorie'] === 'crayons', 'all'],
    ['fournitures scolaires',  'mot vide "scolaires"',       fn($i) => $i['categorie'] === 'fournitures', 'all'],
    ['manuel de français',     'synonyme + mot vide',        fn($i) => $i['categorie'] === 'fr' && type_code($i['type']) === 'livre', 'all'],
    ['math niveau deux',       'niveau écrit en lettres',    fn($i) => $i['categorie'] === 'math' && (int)$i['niveau'] === 2, 'all'],
    ['livre de maths',         'synonyme + mot vide',        fn($i) => $i['categorie'] === 'math' && type_code($i['type']) === 'livre', 'all'],
    ['ANTIGONE !!',            'majuscules + symboles',      fn($i) => str_contains(normalize($i['titre']), 'antigone')],
    ['matematiks',             'forte faute de frappe',      fn($i) => $i['categorie'] === 'math'],
    ['livre mathematiques',    'avec prix maximum 90 DH',    fn($i) => $i['categorie'] === 'math', 'all', ['maxPrice' => 90.0]],
    ['xqzwv',                  'charabia : aucun résultat',  fn($i) => false, 'none'],
];

echo "=== Tests de recherche ===\n";
foreach ($tests as $n => $t) {
    [$q, $label, $truth] = $t;
    $mode = $t[3] ?? 'top1';
    $opts = ($t[4] ?? []) + ['threshold' => $threshold];

    $res = search_index($index, $q, $opts);
    $expected = array_map('intval', array_column(array_filter($items, $truth), 'id'));

    echo SEP . sprintf("Test %d : « %s »  (%s)\n", $n + 1, $q, $label);
    echo "  Question traitée : \"" . prepare($q) . "\"   Seuil : " . number_format($threshold, 2, ',', '')
        . (isset($opts['maxPrice']) ? "   Prix max : {$opts['maxPrice']} DH" : '') . "\n";
    if (!$res) echo "  (aucun article trouvé)\n";
    foreach ($res as $r) {
        printf("  %s %.4f  %-34s %7.2f DH  [%s%s]  stock: %d\n",
            in_array($r['id'], $expected, true) ? '+' : '-', $r['score'], $r['titre'], $r['prix'],
            $r['matiere'], $r['niveau'] ? ' niv.' . $r['niveau'] : '', $r['quantite']);
    }

    if ($mode === 'none') {
        check('aucun résultat attendu', !$res);
    } elseif (!$expected) {
        echo "  [IGNORÉ] aucun article correspondant dans cette base\n";
        $skip++;
    } elseif ($mode === 'all') {
        $ok = $res && count(array_diff(array_column($res, 'id'), $expected)) === 0;
        $okMax = !isset($opts['maxPrice']) || !array_filter($res, fn($r) => $r['prix'] > $opts['maxPrice']);
        check('tous les résultats sont pertinents' . (isset($opts['maxPrice']) ? ' et respectent le prix maximum' : ''), $ok && $okMax);
    } else {
        check('le 1er résultat est le bon article', $res && in_array($res[0]['id'], $expected, true));
    }
    foreach ($res as $r) {   // le score doit toujours rester entre 0 et 1
        if ($r['score'] < 0 || $r['score'] > 1) check('score hors de [0 ; 1] : ' . $r['score'], false);
    }
}

/* ---------- Classement et JSON ---------- */
echo SEP . "\n=== Contrôles de classement ===\n";
$res = search_index($index, 'livre', ['threshold' => 0.0, 'relative' => 0]);
$sorted = $res;
usort($sorted, fn($a, $b) => $b['score'] <=> $a['score']);
check('au plus 3 résultats', count($res) <= SEARCH_LIMIT);
check('résultats triés du meilleur score au plus faible', $res === $sorted);
$json = json_encode($res, JSON_UNESCAPED_UNICODE);
check('sortie JSON valide', $json !== false && is_array(json_decode($json, true)));
check('chaque résultat contient id, titre, matiere, niveau, prix, quantite, score',
    !array_filter($res, fn($r) => array_diff(['id', 'titre', 'matiere', 'niveau', 'prix', 'quantite', 'score'], array_keys($r))));

echo "\n" . SEP;
printf("Bilan : %d réussis, %d échecs, %d ignorés (seuil %s)\n", $pass, $fail, $skip, number_format($threshold, 2, ',', ''));
exit($fail ? 1 : 0);
