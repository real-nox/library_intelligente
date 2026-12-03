<?php
/* rates.php : validation des 5 tarifs d'impression (fonctions pures : ni base de données, ni session).
   Utilisé par admin.php, data.php et chat.php ; testable en terminal : php tests/test_rates.php */

const RATE_KEYS = ['print_bw', 'print_color', 'copy_bw', 'copy_color', 'duplex_discount_pct'];

const RATE_LABELS = [
    'print_bw' => 'Impression noir et blanc',
    'print_color' => 'Impression couleur',
    'copy_bw' => 'Photocopie noir et blanc',
    'copy_color' => 'Photocopie couleur',
    'duplex_discount_pct' => 'Remise recto-verso (%)',
];

/* Vérifie les 5 tarifs.
   Règles : chaque clé est présente ; valeur numérique et finie ;
            les 4 prix sont strictement positifs ; la remise est entre 0 et 100 (inclus).
   Les clés en trop sont ignorées. La virgule décimale est acceptée ("0,60").
   Retour : ['ok' => bool, 'rates' => [clé => float] (si ok), 'errors' => [clé => message]] */
function validate_rates($in): array {
    if (!is_array($in)) {
        return ['ok' => false, 'rates' => [], 'errors' => ['_' => 'Format des tarifs invalide.']];
    }
    $rates = [];
    $errors = [];
    foreach (RATE_KEYS as $k) {
        $label = RATE_LABELS[$k];
        if (!array_key_exists($k, $in)) { $errors[$k] = "$label : valeur manquante."; continue; }
        $v = $in[$k];
        if (is_string($v)) { $v = trim(str_replace(',', '.', $v)); }
        if ($v === null || $v === '' || is_bool($v) || is_array($v) || !is_numeric($v)) {
            $errors[$k] = "$label : un nombre est requis.";
            continue;
        }
        $f = (float)$v;
        if (!is_finite($f)) { $errors[$k] = "$label : nombre trop grand."; continue; }
        $f = round($f, 4);   // les comparaisons se font sur la valeur qui sera enregistrée
        if ($k === 'duplex_discount_pct') {
            if ($f < 0 || $f > 100) { $errors[$k] = "$label : doit être entre 0 et 100."; continue; }
        } elseif ($f <= 0) {
            $errors[$k] = "$label : doit être strictement positif.";
            continue;
        }
        $rates[$k] = $f;
    }
    return $errors ? ['ok' => false, 'rates' => [], 'errors' => $errors]
                   : ['ok' => true, 'rates' => $rates, 'errors' => []];
}

/* ---------- Compatibilité chat.php (toujours pur : pas de BDD) ---------- */

/* Détecte une question sur les tarifs d'impression/photocopie.
   Retour : null si ce n'est pas le sujet, sinon
   ['kind' => 'print'|'copy', 'color' => bool|null, 'pages' => int|null, 'duplex' => bool, 'overview' => bool] */
function detect_print_intent(string $lower): ?array {
    if (!preg_match('/imprim|photocop|\bcopies?\b|\bprint|\btarifs?\b|طباعة|نسخ/iu', $lower)) {
        return null;
    }
    $isCopy  = (bool)preg_match('/photocop|\bcopies?\b|نسخ/iu', $lower);
    $color   = preg_match('/couleur|color|ملون/iu', $lower) ? true
             : (preg_match('/noir|n&b|\bnb\b|black|\bbw\b/iu', $lower) ? false : null);
    $pages   = preg_match('/(\d+)\s*(?:pages?|feuilles?|copies|ex\b|pcs)/iu', $lower, $m) ? (int)$m[1] : null;
    $duplex  = (bool)preg_match('/recto[\s-]*verso|duplex|double[\s-]*face/iu', $lower);
    $overview = ($color === null && $pages === null);

    return ['kind' => $isCopy ? 'copy' : 'print', 'color' => $color,
            'pages' => $pages, 'duplex' => $duplex, 'overview' => $overview];
}

function fmt_dh(float $v): string {
    return rtrim(rtrim(number_format($v, 2, ',', ' '), '0'), ',') . ' DH';
}

/* Texte factuel (à injecter dans le prompt du LLM ou à afficher tel quel). $rates doit être validé. */
function describe_print_answer(array $rates, array $intent): string {
    $lines = [];
    if ($intent['overview']) {
        foreach (RATE_KEYS as $k) {
            $lines[] = '- ' . RATE_LABELS[$k] . ' : '
                     . ($k === 'duplex_discount_pct' ? $rates[$k] . ' %' : fmt_dh($rates[$k]) . ' / page');
        }
        return implode("\n", $lines);
    }

    $colors = $intent['color'] === null ? [false, true] : [$intent['color']];
    foreach ($colors as $c) {
        $key  = $intent['kind'] . ($c ? '_color' : '_bw');
        $unit = $rates[$key];
        $line = '- ' . RATE_LABELS[$key] . ' : ' . fmt_dh($unit) . ' / page';
        if ($intent['pages'] !== null) {
            $total = $unit * $intent['pages'];
            if ($intent['duplex']) {
                $total *= (1 - $rates['duplex_discount_pct'] / 100);
                $line .= " ; {$intent['pages']} pages recto-verso (remise {$rates['duplex_discount_pct']} %) = " . fmt_dh($total);
            } else {
                $line .= " ; {$intent['pages']} pages = " . fmt_dh($total);
            }
        } elseif ($intent['duplex']) {
            $line .= ' ; remise recto-verso : ' . $rates['duplex_discount_pct'] . ' %';
        }
        $lines[] = $line;
    }
    return implode("\n", $lines);
}