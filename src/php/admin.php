<?php
/* admin.php : tout ce que la page admin peut faire (connexion obligatoire sauf login/check)
   Appel : POST admin.php?action=login|check|list|add|update|delete|get_rates|save_rates|logout  (corps JSON) */
require __DIR__ . '/config.php';
require __DIR__ . '/data.php';   // get_rates() / save_rates() ; charge aussi rates.php (validation des tarifs)

// Seules les requêtes JSON sont acceptées (protection contre les formulaires venus d'autres sites)
if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !str_contains($_SERVER['CONTENT_TYPE'] ?? '', 'application/json')) {
    out(['error' => 'Requête invalide.'], 400);
}
$b = body();
$action = $_GET['action'] ?? '';

// ----- Connexion -----
if ($action === 'login') {
    $st = db()->prepare('SELECT mot_de_passe FROM admins WHERE identifiant = ?');
    $st->execute([(string)($b['identifiant'] ?? '')]);
    $pwd = $st->fetchColumn();

    if ((string)($b['mot_de_passe'] ?? '') == $pwd) {
        session_regenerate_id(true);
        $_SESSION['admin'] = true;
        out(['ok' => true]);
    }
    usleep(600000); 
    out(['error' => 'Identifiant ou mot de passe incorrect.'], 401);
}
if ($action === 'check') {
    out(['ok' => !empty($_SESSION['admin'])]);
}

// ----- À partir d'ici : administrateur connecté obligatoire -----
if (empty($_SESSION['admin'])) out(['error' => 'Connexion requise.'], 401);

// Vérifie les champs d'un article et renvoie les valeurs dans l'ordre des requêtes SQL :
// [type, niveau, categorie, titre, prix, quantite]
function clean(array $b): array {
    $type = $b['type'] ?? '';
    $niveau = $type === 'livre' ? (int)($b['niveau'] ?? 0) : null;
    $titre = trim($b['titre'] ?? '');
    $matiere = $b['matiere'] ?? '';
    $prix = is_numeric($b['prix'] ?? '') ? (float)$b['prix'] : -1;
    $qte = is_numeric($b['quantite'] ?? '') ? (int)$b['quantite'] : -1;
    $matieres = ['math', 'ar', 'fr', 'svt', 'ei', 'cahiers', 'stylos', 'crayons', 'fournitures'];
    if ($titre === '' || mb_strlen($titre) > 200 || !in_array($type, ['livre', 'papeterie'], true)
        || !in_array($matiere, $matieres, true) || $prix < 0 || $qte < 0
        || ($type === 'livre' && !in_array($niveau, [1, 2], true))) {
        out(['error' => 'Champs invalides : vérifiez le titre, le prix et la quantité.'], 422);
    }
    return [$type, $niveau, $matiere, $titre, $prix, $qte];
}

switch ($action) {
    case 'list':
        // « categorie AS matiere » : admin.js lit it.matiere (le code de la matière)
        out(db()->query('SELECT id, type, niveau, categorie, categorie AS matiere, titre, prix, quantite FROM produits ORDER BY id')->fetchAll());
    case 'add':
        db()->prepare('INSERT INTO produits (type, niveau, categorie, titre, prix, quantite) VALUES (?,?,?,?,?,?)')->execute(clean($b));
        out(['ok' => true]);
    case 'update':
        $v = clean($b); $v[] = (int)($b['id'] ?? 0);
        db()->prepare('UPDATE produits SET type=?, niveau=?, categorie=?, titre=?, prix=?, quantite=? WHERE id=?')->execute($v);
        out(['ok' => true]);
    case 'delete':
        db()->prepare('DELETE FROM produits WHERE id = ?')->execute([(int)($b['id'] ?? 0)]);
        out(['ok' => true]);
    case 'get_rates':
        $rates = get_rates();
        if (!$rates) out(['error' => 'Tarifs introuvables ou incomplets (voir data/tarifs.json ou la table tarifs_impression).'], 500);
        out(['ok' => true, 'rates' => $rates]);
    case 'save_rates':
        $v = validate_rates($b['rates'] ?? $b);   // accepte {rates:{...}} ou les 5 clés directement
        if (!$v['ok']) {
            out(['error' => 'Tarifs invalides : ' . implode(' ', $v['errors']), 'fields' => $v['errors']], 422);
        }
        save_rates($v['rates']);
        out(['ok' => true, 'rates' => $v['rates']]);
    case 'logout':
        session_destroy();
        out(['ok' => true]);
    default:
        out(['error' => 'Action inconnue.'], 400);
}
