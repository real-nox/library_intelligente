<?php
/* rates.php : validation des 5 tarifs d'impression (fonctions pures : ni base de données, ni session).
   Utilisé par admin.php et par data.php ; testable en terminal : php tests/test_rates.php */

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
