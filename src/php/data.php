<?php
/* data.php : accès aux données partagées (contrat d'équipe : get_products / get_rates / save_rates).
   VERSION MINIMALE écrite par Kenza (php/data.php de Rayane n'était pas dans le projet).
   Rayane peut la remplacer ou la compléter : admin.php n'a besoin que de ces 3 fonctions
   (la validation des tarifs est dans rates.php, indépendante).
   USE_LOCAL_DATA (config.php) : true = fichiers src/data/*.json, false = Supabase. */
require_once __DIR__ . '/rates.php';

const DATA_DIR = __DIR__ . '/../data';

// Lit un fichier JSON ; renvoie null s'il est absent ou invalide
function read_json_file(string $path) {
    if (!is_file($path)) return null;
    $raw = file_get_contents($path);
    if ($raw === false) return null;
    $j = json_decode($raw, true);
    return json_last_error() === JSON_ERROR_NONE ? $j : null;
}

// Liste des articles : [ {id, type, niveau, titre, categorie, prix, quantite}, ... ]
function get_products(): array {
    if (USE_LOCAL_DATA) {
        $p = read_json_file(DATA_DIR . '/produits.json');
        return is_array($p) ? $p : [];
    }
    $rows = db()->query('SELECT id, type, niveau, titre, categorie, prix, quantite FROM produits ORDER BY id')->fetchAll();
    foreach ($rows as &$r) { $r['id'] = (int)$r['id']; $r['prix'] = (float)$r['prix']; $r['quantite'] = (int)$r['quantite']; }
    return $rows;
}

// Les 5 tarifs : [ 'print_bw' => float, ... ] ; renvoie [] si les données sont absentes ou incomplètes
function get_rates(): array {
    if (USE_LOCAL_DATA) {
        $raw = read_json_file(DATA_DIR . '/tarifs.json');
    } else {
        $raw = [];
        foreach (db()->query('SELECT cle, valeur FROM tarifs_impression')->fetchAll() as $r) {
            $raw[$r['cle']] = $r['valeur'];   // NUMERIC arrive en texte : validate_rates() le convertit
        }
    }
    $v = validate_rates($raw);
    return $v['ok'] ? $v['rates'] : [];
}

// Enregistre les 5 tarifs (revalide ; lève InvalidArgumentException si invalide)
function save_rates(array $rates): void {
    $v = validate_rates($rates);
    if (!$v['ok']) throw new InvalidArgumentException(implode(' ', $v['errors']));
    $clean = [];
    foreach (RATE_KEYS as $k) $clean[$k] = $v['rates'][$k];   // ordre fixe

    if (USE_LOCAL_DATA) {
        $path = DATA_DIR . '/tarifs.json';
        $tmp = $path . '.tmp' . getmypid();
        $json = json_encode($clean, JSON_PRETTY_PRINT) . "\n";
        if (file_put_contents($tmp, $json, LOCK_EX) === false || !rename($tmp, $path)) {
            @unlink($tmp);
            throw new RuntimeException('Écriture de tarifs.json impossible (droits du dossier data ?).');
        }
        return;
    }
    $pdo = db();
    $pdo->beginTransaction();
    try {
        $st = $pdo->prepare('INSERT INTO tarifs_impression (cle, valeur) VALUES (?, ?)
                             ON CONFLICT (cle) DO UPDATE SET valeur = EXCLUDED.valeur');
        foreach ($clean as $k => $val) $st->execute([$k, $val]);
        $pdo->commit();
    } catch (Throwable $e) {
        $pdo->rollBack();
        throw $e;
    }
}
