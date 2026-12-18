<?php
/* historique.php : lecture de l'historique du chatbot
   GET  historique.php?action=list   -> {"admin":bool,"items":[{id,question,reponse,date}]}
   POST historique.php?action=delete (corps JSON {"id":N}) ou action=clear
   Un visiteur voit uniquement SES conversations ; l'administrateur connecté voit toutes celles du site. */
require __DIR__ . '/config.php';
history_table();

$admin  = !empty($_SESSION['admin']);
$sid    = session_id();
$action = $_GET['action'] ?? 'list';

if ($action === 'list') {
    $sql = "SELECT id, question, reponse,
                   to_char(created_at AT TIME ZONE 'UTC', 'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"') AS date
            FROM historique_chat" . ($admin ? '' : ' WHERE session_id = ?') . "
            ORDER BY created_at DESC LIMIT 500";
    $st = db()->prepare($sql);
    $st->execute($admin ? [] : [$sid]);
    out(['admin' => $admin, 'items' => $st->fetchAll()]);
}

// Suppressions : requêtes JSON uniquement
if ($_SERVER['REQUEST_METHOD'] !== 'POST' || !str_contains($_SERVER['CONTENT_TYPE'] ?? '', 'application/json')) {
    out(['error' => 'Requête invalide.'], 400);
}
if ($action === 'delete') {
    $sql = 'DELETE FROM historique_chat WHERE id = ?' . ($admin ? '' : ' AND session_id = ?');
    db()->prepare($sql)->execute($admin ? [(int)(body()['id'] ?? 0)] : [(int)(body()['id'] ?? 0), $sid]);
    out(['ok' => true]);
}
if ($action === 'clear') {
    $admin ? db()->exec('DELETE FROM historique_chat')
           : db()->prepare('DELETE FROM historique_chat WHERE session_id = ?')->execute([$sid]);
    out(['ok' => true]);
}
out(['error' => 'Action inconnue.'], 400);