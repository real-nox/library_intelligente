<?php
/* export_produits.php : exporte la table « produits » de Supabase vers src/data/produits.json.
   À lancer UNE FOIS par quelqu'un qui a secrets.php rempli (la base n'était pas accessible à Kenza) :
     php tools/export_produits.php
   Lecture seule : ne modifie pas la base. Écrase src/data/produits.json. */
if (PHP_SAPI !== 'cli') { http_response_code(403); exit('Interdit.'); }
require __DIR__ . '/../src/php/config.php';

$rows = db()->query('SELECT id, type, niveau, titre, categorie, prix, quantite FROM produits ORDER BY id')->fetchAll();
foreach ($rows as &$r) {
    $r['id'] = (int)$r['id'];
    $r['niveau'] = $r['niveau'] === null ? null : (int)$r['niveau'];
    $r['prix'] = (float)$r['prix'];
    $r['quantite'] = (int)$r['quantite'];
}
unset($r);

$n = count($rows);
if ($n < 20 || $n > 30) fwrite(STDERR, "Attention : $n articles exportés (le guide demande 20 à 30).\n");
$json = json_encode($rows, JSON_UNESCAPED_UNICODE | JSON_PRETTY_PRINT);
file_put_contents(__DIR__ . '/../src/data/produits.json', $json . "\n");
echo "$n articles écrits dans src/data/produits.json\n";
