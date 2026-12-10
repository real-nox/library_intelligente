<?php

function build_vocab(array $catalog, int $size = 15): array {
    $count = [];
    foreach ($catalog as $p) {
        foreach (keywords([$p['titre']]) as $w) {
            if (!preg_match('/\d/', $w)) $count[$w] = ($count[$w] ?? 0) + 1;
        }
    }
    $count = array_filter($count, fn($c) => $c >= 2);   // un mot vu une fois n'apprend rien
    arsort($count);
    return array_map('strval', array_slice(array_keys($count), 0, $size));
}

/* [pages, éléments d'un pack, pack ?, nombre de mots, mot 1 ?, mot 2 ?, ...] */
function features(string $title, array $vocab): array {
    $t = normalize($title);
    $words = keywords([$title]);
    $pages = preg_match('/(\d+)\s*(?:p\b|pages?)/u', $t, $m) ? (int)$m[1] : 0;
    $x = [$pages / 100, substr_count($t, '+'), str_contains($t, 'pack') ? 1 : 0, count($words)];
    foreach ($vocab as $v) $x[] = in_array($v, $words, true) ? 1 : 0;
    return $x;
}

/* ---------- 1. Régression linéaire multiple : prix = b0 + b1*x1 + ... ---------- */
function linear_train(array $X, array $y): array {
    $n = count($X[0]) + 1;
    $A = array_fill(0, $n, array_fill(0, $n + 1, 0.0));
    foreach ($X as $k => $row) {
        $r = array_merge([1], $row);
        for ($i = 0; $i < $n; $i++) {
            for ($j = 0; $j < $n; $j++) $A[$i][$j] += $r[$i] * $r[$j];
            $A[$i][$n] += $r[$i] * $y[$k];
        }
    }
    for ($i = 1; $i < $n; $i++) $A[$i][$i] += 0.1;
    for ($c = 0; $c < $n; $c++) {
        for ($r = 0; $r < $n; $r++) {
            if ($r === $c) continue;
            $f = $A[$r][$c] / $A[$c][$c];
            for ($j = $c; $j <= $n; $j++) $A[$r][$j] -= $f * $A[$c][$j];
        }
    }
    $w = [];
    for ($i = 0; $i < $n; $i++) $w[] = $A[$i][$n] / $A[$i][$i];
    return $w;
}

function linear_predict(array $w, array $x): float {
    $s = $w[0];
    foreach ($x as $i => $v) $s += $w[$i + 1] * $v;
    return max(0, $s);
}

/* ---------- 2. Random forest : moyenne de plusieurs arbres de décision ---------- */
function build_tree(array $X, array $y, array $idx, int $depth) {
    $values = array_map(fn($i) => $y[$i], $idx);
    $mean = array_sum($values) / count($values);
    if ($depth >= 6 || count($idx) < 4) return $mean;

    $all = range(0, count($X[0]) - 1);
    shuffle($all);                                   // variables tirées au hasard
    $best = null;
    $bestError = INF;
    foreach (array_slice($all, 0, max(2, (int)ceil(count($all) / 3))) as $f) {
        $levels = array_values(array_unique(array_map(fn($i) => $X[$i][$f], $idx)));
        sort($levels);
        array_pop($levels);
        foreach ($levels as $t) {
            $left = $right = [];
            foreach ($idx as $i) {
                if ($X[$i][$f] <= $t) $left[] = $i; else $right[] = $i;
            }
            $error = 0;
            foreach ([$left, $right] as $side) {
                $m = array_sum(array_map(fn($i) => $y[$i], $side)) / count($side);
                foreach ($side as $i) $error += ($y[$i] - $m) ** 2;
            }
            if ($error < $bestError) { $bestError = $error; $best = [$f, $t, $left, $right]; }
        }
    }
    if (!$best) return $mean;
    [$f, $t, $left, $right] = $best;
    return [$f, $t, build_tree($X, $y, $left, $depth + 1), build_tree($X, $y, $right, $depth + 1)];
}

function forest_train(array $X, array $y, int $trees = 40): array {
    mt_srand(42);                                    // mêmes résultats à chaque fois
    $forest = [];
    for ($k = 0; $k < $trees; $k++) {
        $sample = [];                                // tirage avec remise (bagging)
        for ($i = 0; $i < count($X); $i++) $sample[] = mt_rand(0, count($X) - 1);
        $forest[] = build_tree($X, $y, $sample, 0);
    }
    mt_srand();
    return $forest;
}

function forest_predict(array $forest, array $x): float {
    $sum = 0;
    foreach ($forest as $node) {
        while (is_array($node)) $node = $x[$node[0]] <= $node[1] ? $node[2] : $node[3];
        $sum += $node;
    }
    return $sum / count($forest);
}

/* ---------- 3. Réseau de neurones (perceptron multicouche) ----------
   Entrée -> 1 couche cachée (tanh) -> 1 sortie linéaire (le prix).
   Entraîné par descente de gradient stochastique (rétropropagation), erreur quadratique. */
function mlp_train(array $X, array $y, int $hidden = 6, int $epochs = 100, float $lr = 0.05): array {
    $n = count($X);
    $d = count($X[0]);

    // centrer-réduire chaque variable et le prix (le réseau apprend mal sur des échelles différentes)
    $mean = $sd = [];
    for ($j = 0; $j < $d; $j++) {
        $col = array_column($X, $j);
        $mean[$j] = array_sum($col) / $n;
        $sd[$j] = sqrt(array_sum(array_map(fn($v) => ($v - $mean[$j]) ** 2, $col)) / $n) ?: 1;
    }
    $ym = array_sum($y) / $n;
    $ys = sqrt(array_sum(array_map(fn($v) => ($v - $ym) ** 2, $y)) / $n) ?: 1;

    $Z = $T = [];
    foreach ($X as $i => $row) {
        foreach ($row as $j => $v) $Z[$i][$j] = ($v - $mean[$j]) / $sd[$j];
        $T[$i] = ($y[$i] - $ym) / $ys;
    }

    // poids initiaux aléatoires mais reproductibles
    mt_srand(42);
    $rand = fn() => (mt_rand() / mt_getrandmax() - 0.5) * 2 / sqrt($d);
    $W1 = $b1 = $W2 = [];
    for ($h = 0; $h < $hidden; $h++) {
        for ($j = 0; $j < $d; $j++) $W1[$h][$j] = $rand();
        $b1[$h] = 0.0;
        $W2[$h] = $rand();
    }
    $b2 = 0.0;

    for ($e = 0; $e < $epochs; $e++) {
        $rate = $lr * (1 - 0.9 * $e / $epochs);          // le pas diminue au fil des époques
        $order = range(0, $n - 1);
        shuffle($order);
        foreach ($order as $i) {
            $z = $Z[$i];
            // propagation avant
            $a = [];
            $out = $b2;
            for ($h = 0; $h < $hidden; $h++) {
                $s = $b1[$h];
                for ($j = 0; $j < $d; $j++) $s += $W1[$h][$j] * $z[$j];
                $a[$h] = tanh($s);
                $out += $W2[$h] * $a[$h];
            }
            // rétropropagation
            $err = $out - $T[$i];
            for ($h = 0; $h < $hidden; $h++) {
                $delta = $err * $W2[$h] * (1 - $a[$h] ** 2);
                $W2[$h] -= $rate * $err * $a[$h];
                $b1[$h] -= $rate * $delta;
                for ($j = 0; $j < $d; $j++) $W1[$h][$j] -= $rate * $delta * $z[$j];
            }
            $b2 -= $rate * $err;
        }
    }
    mt_srand();
    return compact('W1', 'b1', 'W2', 'b2', 'mean', 'sd', 'ym', 'ys');
}

function mlp_predict(array $m, array $x): float {
    $out = $m['b2'];
    foreach ($m['W1'] as $h => $weights) {
        $s = $m['b1'][$h];
        foreach ($weights as $j => $w) $s += $w * (($x[$j] - $m['mean'][$j]) / $m['sd'][$j]);
        $out += $m['W2'][$h] * tanh($s);
    }
    return max(0, $out * $m['ys'] + $m['ym']);
}

/* Erreur moyenne en DH par validation croisée (5 parties) */
function cross_error(array $X, array $y, callable $train, callable $predict): float {
    $total = 0;
    for ($fold = 0; $fold < 5; $fold++) {
        $tx = $ty = $test = [];
        foreach ($X as $i => $row) {
            if ($i % 5 === $fold) $test[] = $i;
            else { $tx[] = $row; $ty[] = $y[$i]; }
        }
        $model = $train($tx, $ty);
        foreach ($test as $i) $total += abs($predict($model, $X[$i]) - $y[$i]);
    }
    return $total / count($X);
}

function price_reply(string $description, array $catalog, bool $linear, bool $forest, bool $neural = false): string {
    if (count($catalog) < 10) return "Il faut au moins 10 produits pour estimer un prix.";
    mt_srand(1);
    shuffle($catalog);
    mt_srand();
    $catalog = array_slice($catalog, 0, 500);        // limite le temps de calcul

    $vocab = build_vocab($catalog);
    if (!array_intersect(keywords([$description]), $vocab)) {
        return "Je n'ai pas assez de produits comparables. Exemple : « estime prix cahier 200p ».";
    }
    $X = array_map(fn($p) => features($p['titre'], $vocab), $catalog);
    $y = array_map(fn($p) => (float)$p['prix'], $catalog);
    $x = features($description, $vocab);
    $dh = fn(float $v) => number_format($v, 2, ',', ' ') . ' DH';

    $lines = ["Estimation pour « $description » (" . count($catalog) . " produits appris)"];
    foreach ([
        [$linear, 'Régression linéaire', 'linear_train', 'linear_predict'],
        [$forest, 'Random forest', 'forest_train', 'forest_predict'],
        [$neural, 'Réseau de neurones (MLP)', 'mlp_train', 'mlp_predict'],
    ] as [$wanted, $name, $train, $predict]) {
        if (!$wanted) continue;
        $lines[] = "$name : " . $dh($predict($train($X, $y), $x))
            . " (erreur moyenne " . $dh(cross_error($X, $y, $train, $predict)) . ")";
    }
    $lines[] = "Estimation statistique, pas un prix de vente.";
    return implode("\n", $lines);
}

/* ---------- K-means : groupes selon le prix et le stock ---------- */
function kmeans(array $points, int $k = 3): array {
    $order = array_keys($points);
    usort($order, fn($a, $b) => $points[$a] <=> $points[$b]);
    $centers = [];                                   // départ : prix bas, moyen, haut
    for ($c = 0; $c < $k; $c++) $centers[] = $points[$order[(int)((count($order) - 1) * $c / ($k - 1))]];

    $labels = [];
    for ($iter = 0; $iter < 50; $iter++) {
        $new = [];
        foreach ($points as $i => $p) {
            $dist = array_map(fn($c) => ($p[0] - $c[0]) ** 2 + ($p[1] - $c[1]) ** 2, $centers);
            $new[$i] = array_search(min($dist), $dist);
        }
        if ($new === $labels) break;
        $labels = $new;
        for ($c = 0; $c < $k; $c++) {
            $members = array_intersect_key($points, array_filter($labels, fn($l) => $l === $c));
            if ($members) {
                $centers[$c] = [array_sum(array_column($members, 0)) / count($members),
                                array_sum(array_column($members, 1)) / count($members)];
            }
        }
    }
    return $labels;
}

function kmeans_reply(array $catalog, ?array $product): string {
    if (count($catalog) < 3) return "Il faut au moins 3 produits.";
    $scale = function (array $v): array {            // centrer-réduire
        $m = array_sum($v) / count($v);
        $sd = sqrt(array_sum(array_map(fn($x) => ($x - $m) ** 2, $v)) / count($v)) ?: 1;
        return array_map(fn($x) => ($x - $m) / $sd, $v);
    };
    $price = $scale(array_map(fn($p) => log(1 + (float)$p['prix']), $catalog));
    $stock = $scale(array_map(fn($p) => log(1 + max(0, (int)$p['quantite'])), $catalog));
    $labels = kmeans(array_map(null, $price, $stock));

    $groups = [];
    foreach ($labels as $i => $l) $groups[$l][] = $catalog[$i];
    $avg = fn(array $g, string $key) => array_sum(array_column($g, $key)) / count($g);
    usort($groups, fn($a, $b) => $avg($a, 'prix') <=> $avg($b, 'prix'));

    $lines = ["K-means : " . count($groups) . " groupes (prix et stock)"];
    foreach ($groups as $n => $g) {
        if ($product && !in_array($product['id'], array_column($g, 'id'))) continue;
        if ($product) $lines[] = "{$product['titre']} appartient au groupe " . ($n + 1) . ".";
        $lines[] = "Groupe " . ($n + 1) . " : " . count($g) . " produit(s), prix moyen "
            . number_format($avg($g, 'prix'), 2, ',', ' ') . " DH, stock moyen " . round($avg($g, 'quantite'))
            . "\n  ex : " . implode(', ', array_slice(array_column($g, 'titre'), 0, 3));
    }
    return implode("\n", $lines);
}

/* ---------- 2. TF-IDF + similarité cosinus ---------- */
function similar_products(array $ref, array $catalog, int $limit = 3): array {
    $docs = [];
    $df = [];
    foreach ($catalog as $p) {
        $words = keywords([$p['titre'] . ' ' . ($p['categorie'] ?? '')]);
        $docs[$p['id']] = $words;
        foreach ($words as $w) $df[$w] = ($df[$w] ?? 0) + 1;
    }
    $vector = function (array $words) use ($df, $docs): array {
        $v = [];
        foreach ($words as $w) $v[$w] = log((1 + count($docs)) / (1 + $df[$w])) + 1;
        return $v;
    };
    $norm = fn(array $v) => sqrt(array_sum(array_map(fn($x) => $x * $x, $v)));

    $a = $vector($docs[$ref['id']]);
    $scored = [];
    foreach ($catalog as $p) {
        if ($p['id'] == $ref['id'] || (int)$p['quantite'] <= 0) continue;
        $b = $vector($docs[$p['id']]);
        $dot = 0;
        foreach ($a as $w => $x) $dot += $x * ($b[$w] ?? 0);
        if ($dot > 0) $scored[] = ['product' => $p, 'score' => $dot / ($norm($a) * $norm($b))];
    }
    usort($scored, fn($x, $y) => $y['score'] <=> $x['score']);
    return array_slice($scored, 0, $limit);
}

/* ---------- 3. Correction des fautes (distance de Levenshtein) ---------- */
function correct_words(array $words, array $catalog): array {
    $vocab = keywords(array_map(fn($p) => $p['titre'] . ' ' . ($p['categorie'] ?? ''), $catalog));
    return array_map(function ($w) use ($vocab) {
        if (!preg_match('/^[a-z]{4,}$/', $w) || in_array($w, $vocab, true)) return $w;
        $best = $w;
        $bestDist = (strlen($w) >= 7 ? 2 : 1) + 1;
        foreach ($vocab as $v) {
            $d = levenshtein($w, $v);
            if ($d < $bestDist) { $best = $v; $bestDist = $d; }
        }
        return $best;
    }, $words);
}

/* Produit dont le titre contient le plus de mots du message */
function find_product(string $msg, array $catalog): ?array {
    $words = correct_words(keywords([$msg]), $catalog);
    $best = null;
    $max = 0;
    foreach ($catalog as $p) {
        $score = count(array_intersect($words, keywords([$p['titre']])));
        if ($score > $max) { $best = $p; $max = $score; }
    }
    return $best;
}