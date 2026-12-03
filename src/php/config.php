<?php
const USE_LOCAL_DATA = false;

if (is_file(__DIR__ . '/secrets.php')) {
    require __DIR__ . '/secrets.php';
}
// Valeurs vides par défaut si secrets.php est absent ou incomplet (aucun identifiant inventé)
defined('DB_HOST') || define('DB_HOST', '');
defined('DB_USER') || define('DB_USER', '');
defined('DB_PASS') || define('DB_PASS', '');
defined('GROQ_API_KEY') || define('GROQ_API_KEY', '');

// Aucune erreur PHP ne doit s'afficher avant/dans le JSON (détails dans le journal PHP)
ini_set('display_errors', '0');

session_set_cookie_params(['httponly' => true, 'samesite' => 'Strict']);
session_start();
header('Content-Type: application/json; charset=utf-8');

// Envoie une réponse JSON et arrête le script
function out($data, int $code = 200) {
    http_response_code($code);
    echo json_encode($data, JSON_UNESCAPED_UNICODE);
    exit;
}

// Lit le corps JSON envoyé par le JavaScript
function body(): array {
    return json_decode(file_get_contents('php://input'), true) ?: [];
}

// Connexion PDO (créée une seule fois)
function db(): PDO {
    static $pdo;
    if (!$pdo) {
        $pdo = new PDO('pgsql:host=' . DB_HOST . ';port=5432;dbname=postgres', DB_USER, DB_PASS,
            [PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION, PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC]);
    }
    return $pdo;
}

// Erreur inattendue : message simple pour le visiteur, détails dans le journal PHP uniquement
set_exception_handler(function ($e) {
    error_log('Librairie : ' . get_class($e) . ' : ' . $e->getMessage());
    out(['error' => 'Erreur du serveur.'], 500);
});
