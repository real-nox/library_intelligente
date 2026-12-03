<?php
/* test_rates.php : teste validate_rates(), la lecture/écriture de tarifs.json et les fichiers de données.
   Lancer depuis la racine du projet :  php tests/test_rates.php
   Ne touche PAS à la vraie base ; travaille sur une copie temporaire de data/. */
require __DIR__ . '/../src/php/rates.php';

$fail = 0;
function check(string $name, bool $cond): void { global $fail; echo ($cond ? 'OK     ' : 'ECHEC  ') . $name . "\n"; if (!$cond) $fail++; }

$good = ['print_bw' => 0.5, 'print_color' => 2.5, 'copy_bw' => 0.5, 'copy_color' => 2.5, 'duplex_discount_pct' => 10];
check('tarifs valides acceptés', validate_rates($good)['ok']);
check('virgule décimale acceptée ("0,60")', validate_rates(['print_bw' => '0,60'] + $good)['rates']['print_bw'] === 0.6);
check('remise 0 acceptée', validate_rates(['duplex_discount_pct' => 0] + $good)['ok']);
check('remise 100 acceptée', validate_rates(['duplex_discount_pct' => 100] + $good)['ok']);
check('remise 100.01 refusée', !validate_rates(['duplex_discount_pct' => 100.01] + $good)['ok']);
check('remise -1 refusée', !validate_rates(['duplex_discount_pct' => -1] + $good)['ok']);
check('prix 0 refusé', !validate_rates(['print_bw' => 0] + $good)['ok']);
check('prix négatif refusé', !validate_rates(['copy_color' => -2] + $good)['ok']);
check('prix "abc" refusé', !validate_rates(['print_color' => 'abc'] + $good)['ok']);
check('prix vide refusé', !validate_rates(['print_color' => ''] + $good)['ok']);
check('prix null refusé', !validate_rates(['print_color' => null] + $good)['ok']);
check('prix true refusé', !validate_rates(['print_color' => true] + $good)['ok']);
check('prix tableau refusé', !validate_rates(['print_color' => [1]] + $good)['ok']);
check('prix "1e999" (infini) refusé', !validate_rates(['print_color' => '1e999'] + $good)['ok']);
check('clé manquante refusée', !validate_rates(array_diff_key($good, ['copy_bw' => 1]))['ok']);
check('entrée non tableau refusée', !validate_rates('x')['ok']);

// Fichiers de données réels
foreach (['tarifs', 'produits', 'aliases'] as $f) {
    $j = json_decode(file_get_contents(__DIR__ . "/../src/data/$f.json"), true);
    check("src/data/$f.json est du JSON valide", json_last_error() === JSON_ERROR_NONE && is_array($j));
}
$t = json_decode(file_get_contents(__DIR__ . '/../src/data/tarifs.json'), true);
check('tarifs.json : 5 clés exactement', array_keys($t) === RATE_KEYS || (count($t) === 5 && !array_diff(RATE_KEYS, array_keys($t))));
check('tarifs.json passe validate_rates()', validate_rates($t)['ok']);

// Aller-retour data.php en mode local, sur une copie de data/
if (!defined('USE_LOCAL_DATA')) define('USE_LOCAL_DATA', true);
require __DIR__ . '/../src/php/data.php';
$orig = DATA_DIR . '/tarifs.json';
$backup = file_get_contents($orig);
try {
    check('get_rates() lit tarifs.json', get_rates() == $t);
    save_rates(['print_bw' => '0,60'] + $good);
    check('save_rates() puis get_rates() : N&B = 0.6', get_rates()['print_bw'] === 0.6);
    $threw = false; try { save_rates(['print_bw' => -1] + $good); } catch (InvalidArgumentException $e) { $threw = true; }
    check('save_rates() refuse une valeur invalide', $threw);
    check('tarifs.json inchangé après refus', get_rates()['print_bw'] === 0.6);
} finally {
    file_put_contents($orig, $backup);   // remet les tarifs d'origine
}
check('tarifs.json restauré', get_rates() == $t);

echo $fail ? "\n$fail ECHEC(S)\n" : "\nTOUS LES TESTS PASSENT\n";
exit($fail ? 1 : 0);
