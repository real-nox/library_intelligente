# Fichiers de données (src/data)

| Fichier | État | Remarque |
|---|---|---|
| `tarifs.json` | **valeurs de TEST** | 0,50 / 2,50 / 0,50 / 2,50 DH et 10 % = exemple du guide PDF. La gérante les modifie dans l'admin (carte « Tarifs impression et photocopie »). À confirmer par l'équipe. |
| `produits.json` | **vide (`[]`)** | Aucun vrai article n'a été fourni (pas d'export de la base). Lancer `php tools/export_produits.php` avec `secrets.php` rempli, ou coller l'export. Structure : `{id, type, niveau, titre, categorie, prix, quantite}` (type = `livre` ou `papeterie` ; categorie = `math, ar, fr, svt, ei, cahiers, stylos, crayons, fournitures`). |
| `aliases.json` | proposition | Format : `{ "mot ou expression": "remplacement" }`, tout en minuscules sans accent (même normalisation que `normalize()` de search.php). Appliquer d'abord les clés les plus longues. Aucune valeur n'est aussi une clé (pas de chaîne). Basé sur les catégories du projet ; **à compléter avec les vrais titres** une fois `produits.json` rempli. |
