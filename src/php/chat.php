<?php
/* chat.php : POST {"message": "..."} -> {"reply": "..."}
   Données via data.php (get_products / get_rates) : fonctionne en mode local (JSON) et Supabase. */
require __DIR__ . '/config.php';
require_once __DIR__ . '/data.php';   // charge aussi rates.php

$msg = trim(body()['message'] ?? '');
if ($msg === '') {
    out(['reply' => "Écrivez un titre, « top 5 », un prix (ex: livre à 100 DH) ou « tarifs d'impression »."]);
}

$lower = mb_strtolower($msg);
$toFloat = fn(string $v): float => (float)str_replace(',', '.', $v);

/* ---------- Appel LLM (Groq) ---------- */
function ask_llm(string $system, string $user, string $fallback): string {
    $ch = curl_init('https://api.groq.com/openai/v1/chat/completions');
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_POST => true,
        CURLOPT_TIMEOUT => 20,
        CURLOPT_HTTPHEADER => ['Content-Type: application/json', 'Authorization: Bearer ' . GROQ_API_KEY],
        CURLOPT_POSTFIELDS => json_encode([
            'model' => 'openai/gpt-oss-120b',
            'messages' => [
                ['role' => 'system', 'content' => $system],
                ['role' => 'user', 'content' => $user],
            ],
        ]),
    ]);
    $res = json_decode((string)curl_exec($ch), true);
    curl_close($ch);
    return $res['choices'][0]['message']['content'] ?? $fallback;
}

/* ---------- 0. TARIFS D'IMPRESSION / PHOTOCOPIE ---------- */
if ($intent = detect_print_intent($lower)) {
    $rates = get_rates();   // [] si données absentes ou invalides
    if (!$rates) {
        out(['reply' => "Les tarifs d'impression ne sont pas disponibles pour le moment."]);
    }
    $plain = describe_print_answer($rates, $intent);
    $system = "Tu es l'assistant d'une librairie. Réponds dans la langue du client (français, arabe ou anglais), en 1 à 3 phrases maximum.\n"
        . "Utilise UNIQUEMENT les tarifs ci-dessous. Ne recalcule rien, ne modifie aucun montant, n'invente aucun tarif ni service.\n"
        . "Si la question dépasse ces informations, dis-le poliment et propose de demander en magasin.\n"
        . "Écris les montants au format « 0,60 DH ».\n\nTarifs :\n" . $plain;
    out(['reply' => ask_llm($system, $msg, $plain)]);
}

/* ---------- Livres ---------- */
$catalog = array_values(get_products());
$inStock = array_values(array_filter($catalog, fn($p) => (int)$p['quantite'] > 0));

$sortBy = function (array $list, callable $cmp): array {
    usort($list, $cmp);
    return $list;
};
$byPriceAsc  = fn($a, $b) => (float)$a['prix'] <=> (float)$b['prix'];
$byPriceDesc = fn($a, $b) => (float)$b['prix'] <=> (float)$a['prix'];

$items = [];
$mode = 'search';
$contextNote = '';

/* 1. PRÉDICTION / RECHERCHE PAR PRIX */
if (preg_match('/entre\s+(\d+(?:[.,]\d+)?)\s*(?:dh|dhs|dirhams?|mad)?\s+et\s+(\d+(?:[.,]\d+)?)/iu', $lower, $m)) {
    // Fourchette : "entre 50 et 120 dh"
    $min = min($toFloat($m[1]), $toFloat($m[2]));
    $max = max($toFloat($m[1]), $toFloat($m[2]));
    $items = array_slice($sortBy(
        array_filter($inStock, fn($p) => (float)$p['prix'] >= $min && (float)$p['prix'] <= $max),
        $byPriceAsc
    ), 0, 5);
    $mode = 'price';
    $contextNote = "Livres disponibles entre {$min} DH et {$max} DH.";

} elseif (preg_match('/(?:moins\s+de|max(?:imum)?|jusqu[\'’]?[aà]|inf[ée]rieur\s+[aà]|budget(?:\s+de)?|under|<=?)\s*(\d+(?:[.,]\d+)?)/iu', $lower, $m)) {
    // Budget maximum : "moins de 100 dh", "budget 80"
    $max = $toFloat($m[1]);
    $items = array_slice($sortBy(
        array_filter($inStock, fn($p) => (float)$p['prix'] <= $max),
        $byPriceDesc
    ), 0, 5);
    $mode = 'price';
    $contextNote = "Meilleurs choix disponibles à {$max} DH ou moins.";

} elseif (preg_match('/(?:plus\s+de|min(?:imum)?|[aà]\s+partir\s+de|sup[ée]rieur\s+[aà]|over|>=?)\s*(\d+(?:[.,]\d+)?)/iu', $lower, $m)) {
    // Prix minimum : "plus de 150 dh"
    $min = $toFloat($m[1]);
    $items = array_slice($sortBy(
        array_filter($inStock, fn($p) => (float)$p['prix'] >= $min),
        $byPriceAsc
    ), 0, 5);
    $mode = 'price';
    $contextNote = "Livres disponibles à partir de {$min} DH.";

} elseif (
    preg_match('/(\d+(?:[.,]\d+)?)\s*(?:dh|dhs|dirhams?|mad)\b/iu', $lower, $m) ||
    preg_match('/(?:prix(?:\s+de)?|autour\s+de|environ|vers|pr[ée]diction(?:\s+de)?|[aà])\s*(\d+(?:[.,]\d+)?)\b/iu', $lower, $m) ||
    (preg_match('/^\d+(?:[.,]\d+)?$/', $lower, $m) && $toFloat($m[0]) < 1500)
) {
    // Prédiction par prix cible : "100 dh", "livre à 85", "prédiction prix 120"
    $target = $toFloat($m[1] ?? $m[0]);
    $items = array_slice($sortBy(
        $inStock,
        fn($a, $b) => abs((float)$a['prix'] - $target) <=> abs((float)$b['prix'] - $target)
    ), 0, 5);
    $mode = 'price';
    $contextNote = "Prédiction des livres les plus proches du prix cible de {$target} DH.";

} elseif (preg_match('/\b(pas\s+cher|moins\s+cher|petit\s+prix|[ée]conomique|abordable|cheapest)\b/iu', $lower)) {
    // Moins chers
    $items = array_slice($sortBy($inStock, $byPriceAsc), 0, 5);
    $mode = 'price';
    $contextNote = "Les 5 livres les moins chers en stock.";

} elseif (preg_match('/\b(plus\s+cher|haut\s+de\s+gamme|expensive)\b/iu', $lower)) {
    // Plus chers
    $items = array_slice($sortBy($inStock, $byPriceDesc), 0, 5);
    $mode = 'price';
    $contextNote = "Les 5 livres les plus chers en stock.";

/* 2. TOP 5 LIVRES */
} elseif (preg_match('/\b(top\s*5|top\s*cinq|top\s+livres?|meilleurs?\s+livres?|populaires?|best\s*sellers?|recommand\w*|أفضل)\b/iu', $lower)) {
    // Remplacez le tri par "ventes" ou "note" si vous avez ces colonnes
    $items = array_slice($sortBy(
        $inStock,
        fn($a, $b) => [(int)$b['quantite'], (int)$b['id']] <=> [(int)$a['quantite'], (int)$a['id']]
    ), 0, 5);
    $mode = 'top5';
    $contextNote = "Voici le Top 5 des livres disponibles en librairie.";

/* 3. RECHERCHE CLASSIQUE PAR TITRE */
} else {
    $words = array_values(array_filter(
        preg_split('/[^\p{L}\p{N}]+/u', $lower),
        fn($w) => mb_strlen($w) >= 3
    ));
    if (!$words) {
        out(['reply' => "Pouvez-vous préciser le titre, « top 5 » ou un budget en DH ?"]);
    }
    $found = array_filter($catalog, function ($p) use ($words) {
        foreach ($words as $w) {
            if (mb_stripos((string)$p['titre'], $w) !== false) return true;
        }
        return false;
    });
    $items = array_slice(array_values($found), 0, 5);
}

if (!$items) {
    $emptyMsg = $mode === 'price'
        ? "Aucun livre disponible ne correspond à ce prix."
        : "Je n'ai pas trouvé cet article. Essayez avec un titre, « top 5 » ou un prix en DH.";
    out(['reply' => $emptyMsg]);
}

$lines = [];
foreach ($items as $idx => $i) {
    $prefix = ($mode === 'top5') ? ($idx + 1) . '. ' : '- ';
    $lines[] = $prefix . $i['titre'] . ' : ' . (float)$i['prix'] . ' DH. '
        . ((int)$i['quantite'] > 0 ? 'Disponible.' : 'Actuellement épuisé.');
}
$plain = implode("\n", $lines);

$systemPrompt = "Tu es l'assistant d'une librairie. Réponds dans la langue du client, en 1 à 4 phrases maximum.\n"
    . $contextNote . "\n"
    . "Cite UNIQUEMENT les livres de la liste ci-dessous, avec leur prix exact en DH et leur disponibilité. N'invente aucun livre, auteur, prix ni résumé.\n"
    . "Garde l'ordre de la liste. Si le client cherche autre chose, invite-le à préciser un titre, « top 5 » ou un budget.\n\nLivres :\n" . $plain;

out(['reply' => ask_llm($systemPrompt, $msg, $plain)]);