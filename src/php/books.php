<?php
require __DIR__ . '/config.php';

$sql = "SELECT id, type, niveau, titre, categorie, categorie AS matiere, prix, quantite
        FROM produits";
$where = []; $params = [];
if (isset($_GET['type'])) { 
    if (in_array($_GET['type'], ['livre', 'livres'], true)) { $where[] = "type IN ('livre', 'livres')"; }
    else { $where[] = 'type = ?'; $params[] = $_GET['type']; }
}
if ($where) $sql .= ' WHERE ' . implode(' AND ', $where);

$st = db()->prepare($sql . ' ORDER BY titre');
$st->execute($params);

$rows = $st->fetchAll();
foreach ($rows as &$r) { $r['id'] = (int)$r['id']; $r['prix'] = (float)$r['prix']; $r['quantite'] = (int)$r['quantite']; }
out($rows);
