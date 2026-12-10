<?php

require __DIR__ . '/config.php';
require_once __DIR__ . '/data.php';
require_once __DIR__ . '/algorithmes.php';

if (session_status() !== PHP_SESSION_ACTIVE) {
    session_start();
}

const HISTORY_SIZE = 6;   // 3 questions + 3 réponses

function groq(array $messages, bool $json = false): ?string {
    $payload = ['model' => 'openai/gpt-oss-120b', 'messages' => $messages, 'reasoning_effort' => 'low'];
    if ($json) $payload['response_format'] = ['type' => 'json_object'];

    $ch = curl_init('https://api.groq.com/openai/v1/chat/completions');
    curl_setopt_array($ch, [
        CURLOPT_RETURNTRANSFER => true,
        CURLOPT_POST => true,
        CURLOPT_TIMEOUT => 20,
        CURLOPT_HTTPHEADER => ['Content-Type: application/json', 'Authorization: Bearer ' . GROQ_API_KEY],
        CURLOPT_POSTFIELDS => json_encode($payload),
    ]);
    $res = json_decode((string)curl_exec($ch), true);
    if (!isset($res['choices'][0]['message']['content'])) {
        error_log('Groq: ' . ($res['error']['message'] ?? curl_error($ch) ?: 'réponse illisible'));
        return null;
    }
    return $res['choices'][0]['message']['content'];
}

/* Mémorise l'échange puis répond */
function finish(string $user, string $reply): void {
    $history = $_SESSION['history'] ?? [];
    $history[] = ['role' => 'user', 'content' => $user];
    $history[] = ['role' => 'assistant', 'content' => $reply];
    $_SESSION['history'] = array_slice($history, -HISTORY_SIZE);
    out(['reply' => $reply]);
}

function write_reply(string $user, string $data, string $fallback): void {
    $system = "Tu es l'assistant chaleureux d'une librairie-papeterie. Réponds dans la langue du dernier message du client "
        . "(français, arabe, darija ou anglais), de façon courte. Pas de Markdown ni de tableau.\n"
        . "Pour les produits, prix, stocks, totaux et tarifs, utilise UNIQUEMENT les DONNÉES ci-dessous : "
        . "ne recalcule rien et n'invente rien (ni horaires, ni adresse, ni livraison, ni remise). "
        . "Si l'information manque, propose de demander en magasin.\n"
        . "Pour une liste, mets une ligne par produit et garde les numéros.\n\nDONNÉES :\n" . $data;
    $messages = array_merge(
        [['role' => 'system', 'content' => $system]],
        $_SESSION['history'] ?? [],
        [['role' => 'user', 'content' => $user]]
    );
    finish($user, groq($messages) ?? $fallback);
}

/* minuscules sans accents */
function normalize(string $s): string {
    return strtr(mb_strtolower($s), [
        'à'=>'a','â'=>'a','ä'=>'a','é'=>'e','è'=>'e','ê'=>'e','ë'=>'e','î'=>'i','ï'=>'i',
        'ô'=>'o','ö'=>'o','ù'=>'u','û'=>'u','ü'=>'u','ç'=>'c','’'=>"'",
    ]);
}

/* Mots utiles, au singulier */
function keywords(array $words): array {
    $stop = ['les','des','une','pour','avec','est','que','qui','avez','vous','cherche','veux','voudrais',
             'prix','combien','livre','article','produit','disponible','bonjour','svp','merci'];
    $out = [];
    foreach ($words as $w) {
        foreach (preg_split('/[^\p{L}\p{N}]+/u', normalize((string)$w)) as $p) {
            if (mb_strlen($p) > 3) $p = preg_replace('/[sx]$/u', '', $p);
            if (mb_strlen($p) >= 2 && !in_array($p, $stop, true)
                && !in_array($p, ['le','la','de','du','un','et','en','je','il','dh'], true)) {
                $out[] = $p;
            }
        }
    }
    return array_values(array_unique($out));
}

/* Secours si Groq ne répond pas */
function basic_analysis(string $msg): array {
    $t = normalize($msg);
    $a = ['intent' => 'search', 'keywords' => [$t]];
    $num = '(\d+(?:[.,]\d+)?)';
    $f = fn($v) => (float)str_replace(',', '.', $v);

    if (preg_match('/\b(premier|1er|deuxieme|second|troisieme|quatrieme|cinquieme|dernier|[1-5] ?(?:e|eme))\b/u', $t, $m)) {
        $map = ['premier'=>1,'1er'=>1,'deuxieme'=>2,'second'=>2,'troisieme'=>3,'quatrieme'=>4,'cinquieme'=>5,'dernier'=>-1];
        return ['intent' => 'followup', 'positions' => [$map[$m[1]] ?? (int)$m[1]]];
    }
    if (preg_match('/\btop\b|meilleur|populaire|recommand/u', $t)) return ['intent' => 'top'];
    if (preg_match("/entre $num\D+?$num/u", $t, $m)) {
        return ['intent' => 'search', 'min_price' => min($f($m[1]), $f($m[2])), 'max_price' => max($f($m[1]), $f($m[2]))];
    }
    if (preg_match("/(?:moins de|budget|maximum|max)\D*?$num/u", $t, $m)) return ['intent' => 'search', 'max_price' => $f($m[1])];
    if (preg_match("/(?:plus de|a partir de|minimum)\D*?$num/u", $t, $m)) return ['intent' => 'search', 'min_price' => $f($m[1])];
    if (preg_match("/$num ?(?:dh|dirham|mad)/u", $t, $m)) return ['intent' => 'search', 'target_price' => $f($m[1])];
    if (str_contains($t, 'moins cher')) return ['intent' => 'search', 'sort' => 'price_asc'];
    if (str_contains($t, 'plus cher')) return ['intent' => 'search', 'sort' => 'price_desc'];
    return $a;
}

function analyze(string $msg, array $shown): array {
    $list = '';
    foreach ($shown as $n => $p) $list .= ($n + 1) . '. ' . $p['titre'] . "\n";

    $system = "Analyse le dernier message d'un client d'une librairie-papeterie. Réponds uniquement par un objet JSON :\n"
        . '{"intent":"search|top|followup|print|chat","keywords":[],"min_price":null,"max_price":null,'
        . '"target_price":null,"sort":null,"positions":[],"quantity":null,"print_question":null}' . "\n"
        . "- search : produit, titre ou budget. keywords = mots du produit EN FRANÇAIS, au singulier, fautes corrigées.\n"
        . "- top : recommandations ou meilleurs produits.\n"
        . "- followup : parle des produits déjà affichés. positions = leurs numéros (-1 = dernier, [] = tous).\n"
        . "- print : impression ou photocopie. print_question = question complète en français, avec le contexte précédent.\n"
        . "- chat : salutation, remerciement ou autre.\n"
        . "sort = price_asc, price_desc ou null. quantity = nombre d'exemplaires voulus.\n\n"
        . "Produits affichés :\n" . ($list ?: "aucun\n");

    $raw = groq(array_merge(
        [['role' => 'system', 'content' => $system]],
        $_SESSION['history'] ?? [],
        [['role' => 'user', 'content' => $msg]]
    ), true);
    $a = $raw ? json_decode($raw, true) : null;
    return is_array($a) && isset($a['intent']) ? $a : basic_analysis($msg);
}

$msg = mb_substr(trim((string)(body()['message'] ?? '')), 0, 500);
if ($msg === '') {
    out(['reply' => "Écrivez un produit, « top 5 », un budget ou « tarifs d'impression »."]);
}

$catalog = array_values(get_products());
$byId = array_column($catalog, null, 'id');

$shown = []; 
foreach ($_SESSION['last_ids'] ?? [] as $id) {
    if (isset($byId[$id])) $shown[] = $byId[$id];
}

/* ---------- Algorithmes (sans Groq) ---------- */
$t = normalize($msg);
if (preg_match('/k[- ]?means|segment|cluster/u', $t)) {
    finish($msg, kmeans_reply($catalog, find_product($msg, $catalog)));
}
$linear = (bool)preg_match('/regression/u', $t);
$forest = (bool)preg_match('/random ?forest|foret aleatoire/u', $t);
$neural = (bool)preg_match('/neurone|neural|\bmlp\b|\breseau/u', $t);
if ($linear || $forest || $neural || preg_match('/\bestim/u', $t)) {
    if (!$linear && !$forest && !$neural) $linear = $forest = $neural = true;
    $description = trim(preg_replace(
        '/\b(estim\w*|regression|lineaire|random ?forest|foret aleatoire|reseaux?|neurones?|neural\w*|mlp|prix|avec|pour|d\'un|de|des|du|le|la|un|une)\b/u',
        ' ', $t));
    $description = preg_replace('/\s+/', ' ', $description);
    if ($description === '') finish($msg, "Précisez le produit, par exemple « estime prix cahier 200p ».");
    finish($msg, price_reply($description, $catalog, $linear, $forest, $neural));
}
if (preg_match('/similaire|semblable|alternative/u', $t)) {
    $p = find_product($msg, $catalog) ?? ($shown[0] ?? null);
    if (!$p) finish($msg, "Similaire à quel produit ?");
    $found = similar_products($p, $catalog);
    if (!$found) finish($msg, "Aucun produit similaire à « {$p['titre']} » en stock.");
    $lines = ["Produits similaires à {$p['titre']} :"];
    foreach ($found as $n => $f) {
        $lines[] = ($n + 1) . ". {$f['product']['titre']} : " . number_format((float)$f['product']['prix'], 2, ',', ' ')
            . ' DH (similarité ' . round($f['score'] * 100) . ' %)';
    }
    $_SESSION['last_ids'] = array_map(fn($f) => $f['product']['id'], $found);
    finish($msg, implode("\n", $lines));
}

$a = analyze($msg, $shown);
$intent = $a['intent'];
$number = fn($k) => is_numeric($a[$k] ?? null) ? (float)$a[$k] : null;
$money = fn(float $v): string => number_format($v, 2, ',', ' ') . ' DH';

/* ---------- Impression / photocopie ---------- */
$printText = mb_strtolower((string)($a['print_question'] ?? ''));
$printIntent = detect_print_intent(mb_strtolower($msg));
if (!$printIntent && $intent === 'print' && $printText !== '') {
    $printIntent = detect_print_intent($printText);
}
if ($printIntent) {
    $rates = get_rates();
    if (!$rates) finish($msg, "Les tarifs d'impression ne sont pas disponibles pour le moment.");
    unset($_SESSION['last_ids']);
    $plain = describe_print_answer($rates, $printIntent);
    write_reply($msg, "Tarifs d'impression :\n" . $plain, $plain);
}

/* ---------- Conversation ---------- */
if ($intent === 'chat' || $intent === 'print') {
    write_reply(
        $msg,
        "Tu peux : chercher un produit, filtrer par budget, proposer un top 5, calculer un total, donner les tarifs d'impression.",
        "Bonjour ! Cherchez un produit, demandez le « top 5 », un budget ou les tarifs d'impression."
    );
}

/* ---------- Sélection des produits ---------- */
$sort = $a['sort'] ?? null;
$byPrice = fn($x, $y) => (float)$x['prix'] <=> (float)$y['prix'];
$items = [];

if ($intent === 'followup') {
    if (!$shown) finish($msg, "De quel produit parlez-vous ? Donnez son nom ou demandez le « top 5 ».");

    $positions = array_filter((array)($a['positions'] ?? []), 'is_numeric');
    if (!$positions) $positions = range(1, count($shown));
    foreach ($positions as $pos) {
        $pos = (int)$pos === -1 ? count($shown) : (int)$pos;
        if (isset($shown[$pos - 1])) $items[$pos] = $shown[$pos - 1];
    }
    if (!$items) finish($msg, "La liste contient " . count($shown) . " produit(s). Lequel voulez-vous ?");
    if ($sort === 'price_asc' || $sort === 'price_desc') {
        uasort($items, $byPrice);
        if ($sort === 'price_desc') $items = array_reverse($items, true);
        $items = array_slice($items, 0, 1, true);
    }
} else {
    $min = $number('min_price');
    $max = $number('max_price');
    $target = $number('target_price');
    $words = correct_words(keywords((array)($a['keywords'] ?? [])), $catalog);

    $pool = array_filter($catalog, fn($p) =>
        ($min === null || (float)$p['prix'] >= $min) && ($max === null || (float)$p['prix'] <= $max));
    if (!$words) $pool = array_filter($pool, fn($p) => (int)$p['quantite'] > 0);

    if ($words) {
        $scores = [];
        foreach ($pool as $k => $p) {
            $text = normalize($p['titre'] . ' ' . ($p['categorie'] ?? ''));
            $score = 0;
            foreach ($words as $w) {
                if (preg_match('/(?<![\p{L}\p{N}])' . preg_quote($w, '/') . '/u', $text)) $score++;
            }
            if ($score) $scores[$k] = $score;
        }
        arsort($scores);
        if ($scores && $sort) $scores = array_filter($scores, fn($s) => $s === max($scores));
        $pool = array_map(fn($k) => $pool[$k], array_keys($scores));
    }

    $pool = array_values($pool);
    if ($sort === 'price_asc')       usort($pool, $byPrice);
    elseif ($sort === 'price_desc')  usort($pool, fn($x, $y) => $byPrice($y, $x));
    elseif ($target !== null)        usort($pool, fn($x, $y) => abs($x['prix'] - $target) <=> abs($y['prix'] - $target));
    elseif ($intent === 'top')       usort($pool, fn($x, $y) => (int)$y['quantite'] <=> (int)$x['quantite']);
    elseif (!$words && $max !== null) usort($pool, fn($x, $y) => $byPrice($y, $x));
    elseif (!$words)                 usort($pool, $byPrice);

    foreach (array_slice($pool, 0, 5) as $n => $p) $items[$n + 1] = $p;

    if (!$items) finish($msg, "Je n'ai rien trouvé. Essayez un autre nom ou un autre budget.");
    $_SESSION['last_ids'] = array_column($items, 'id');   // un suivi ne change pas la liste
}

/* ---------- Lignes et total (calculés par PHP) ---------- */
$qty = max(1, min(1000, (int)($number('quantity') ?? 1)));
$lines = [];
$total = 0;
$orderable = true;
foreach ($items as $n => $p) {
    $stock = (int)$p['quantite'];
    $line = "$n. {$p['titre']} : " . $money((float)$p['prix']) . ', ' . ($stock > 0 ? 'disponible' : 'épuisé');
    if ($qty > 1) {
        $line .= " | $qty exemplaires = " . $money($qty * (float)$p['prix']);
        if ($stock < $qty) { $line .= ' (stock insuffisant)'; $orderable = false; }
    }
    $total += $qty * (float)$p['prix'];
    $lines[] = $line;
}
if ($intent === 'followup' && count($items) > 1) {
    $lines[] = 'Total de ces produits (x' . $qty . ') : ' . $money($total) . ($orderable ? '' : ' (stock insuffisant)');
}
$plain = implode("\n", $lines);

write_reply($msg, "Produits :\n" . $plain, $plain);