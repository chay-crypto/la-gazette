# Dictionnaire de données

Ce document décrit les données produites par la collecte (TD 3). Il sera complété au fil des TD (données nettoyées, thèmes, édition).

## 1. Articles bruts : `articles_bruts/`

Un fichier JSON par article, rangé par source :

```
data/articles_bruts/<source>/<id>.json
```

- `<source>` : nom du journal en minuscules sans accents (`l-est-republicain`).
- Le dossier se règle avec la variable `ARTICLES_BRUTS_DIR` (par défaut `data/articles_bruts`). Dans Docker, `data/` est un volume persistant : les articles survivent à l'arrêt des conteneurs.
- Les articles sont gardés **tels que reçus** : aucune correction, aucun filtre de qualité.

### Préparation minimale (collecte) ou nettoyage (TD 4)

| Collecte (TD 3) : préparation minimale | Nettoyage (TD 4) |
|---|---|
| Retirer les balises HTML et décoder les entités de `titre` et `resume`, pour qu'ils soient lisibles | Normaliser (espaces, casse, ponctuation, dates incohérentes…) |
| Convertir la date en UTC | Exclure les pollueurs (horoscope, jeu, programme TV, publi-reportage…) |
| Tronquer `resume` (500) et `payload.summary` (1 000) | Rejeter avec un motif : titre vide, date absente ou hors fenêtre, etc. |
| Garder **tous** les items qui ont un lien, même sans titre | Dédoublonnage approximatif (même dépêche reprise par plusieurs titres) |

Les items **sans titre** sont stockés (titre vide) pour que le nettoyage les rejette avec leur motif et qu'ils apparaissent dans le rapport qualité. Les items **sans lien** ne peuvent pas être stockés (le lien fait partie de la clé) : ils sont comptés dans le journal de collecte (`items_sans_lien`).

| Champ | Type | Exemple | Description |
|---|---|---|---|
| `id` | texte (16 caractères hexadécimaux) | `3f9a1c0b7e2d4a51` | Identifiant stable : empreinte SHA-256 de `source` + `lien`. Le même article donne toujours le même id. |
| `source` | texte | `Le Monde` | Nom du journal, tel que dans `sources.csv` / la table `sources`. |
| `lien` | texte (URL) | `https://www.lemonde.fr/...` | Lien vers l'article d'origine (`<link>` en RSS, `<link href>` en Atom). |
| `titre` | texte (peut être vide) | `Réforme des retraites : ...` | Titre, débarrassé du HTML et des entités (`&amp;` → `&`). Vide si le flux n'en donne pas : rejeté au TD 4. |
| `resume` | texte (≤ 500 caractères) | `Les députés reprennent ...` | Chapô fourni par le flux (`description` en RSS, `summary` en Atom), sans HTML. Vide si absent. |
| `publie_le` | date ISO 8601 UTC ou `null` | `2026-11-30T07:47:41+00:00` | Date de publication (`pubDate` en RSS, `published` ou `updated` en Atom), convertie en UTC. `null` si le flux n'en donne pas. |
| `recupere_le` | date ISO 8601 UTC | `2026-11-30T10:00:12+00:00` | Moment où notre collecte a lu le flux. |
| `rubrique` | texte ou `null` | `Politique` | Première catégorie du flux (`<category>`), `null` si absente. |
| `payload` | objet JSON | `{"title": ..., "link": ...}` | Champs de l'item tels que reçus : `id`, `title`, `link`, `summary` (limité à 1 000 caractères), `published`, `updated`, `categories`. Sert à rejouer le nettoyage sans recollecter. |

**Ce qu'on ne garde jamais** : le texte intégral (`content`, et `summary` est plafonné car certains éditeurs y mettent presque tout l'article), les images (`enclosure`, `media:*`), les auteurs (donnée personnelle), les commentaires.

### Zéro doublon

La clé naturelle d'un article est **(source, lien)**. L'`id` est calculé sur cette clé et sert de nom de fichier : si le fichier existe déjà, l'article est **ignoré** (pas réécrit). Lancer la collecte deux fois de suite ne crée donc aucun doublon. Le `guid` des flux n'est pas utilisé comme clé : il n'est pas fiable partout.

L'écriture est atomique (fichier `.tmp` puis renommage) : une collecte interrompue ne laisse jamais de fichier à moitié écrit.

## 2. Table `sources` (PostgreSQL, migration versionnée)

Une ligne par journal. La migration et la gestion des échecs sont faites côté orchestration ; la collecte lit et renvoie les champs ci-dessous.

| Champ | Type | Description |
|---|---|---|
| `nom` | texte, unique | Nom du journal. |
| `type` | `PQR` ou `PQN` | Presse régionale ou nationale. |
| `url_flux` | texte (URL) | Adresse du flux RSS/Atom. |
| `actif` | booléen | `false` quand la source est en sommeil : elle n'est plus collectée. |
| `derniere_reussite` | date UTC ou `null` | Dernière collecte réussie (statut `ok` ou `non_modifie`). |
| `echecs_consecutifs` | entier | Remis à 0 à chaque réussite ; la source passe en sommeil à 3. |
| `etag` | texte ou `null` | Valeur `ETag` renvoyée par l'éditeur au dernier succès. |
| `last_modified` | texte ou `null` | Valeur `Last-Modified` renvoyée par l'éditeur au dernier succès. |

## 3. Résultat d'une collecte (interface collecte ↔ orchestration)

`src.collecte.collecteur.collecter_et_stocker(source)` prend une ligne de la table `sources` et renvoie une ligne de bilan, aussi écrite dans les journaux (JSON, une ligne par source) :

| Champ | Description |
|---|---|
| `source` | Nom du journal. |
| `statut` | `ok`, `non_modifie` (HTTP 304), `erreur_transitoire` (réseau, timeout, 429, 5xx : à réessayer avec backoff), `erreur_permanente` (404, 403, flux illisible : compte pour la mise en sommeil). |
| `statut_http` | Code HTTP reçu, `null` si pas de réponse. |
| `items_recus` | Articles valides lus dans le flux. |
| `items_ecrits` | Articles nouveaux écrits dans `articles_bruts/`. |
| `items_ignores` | Articles déjà présents (doublons évités). |
| `items_sans_lien` | Items du flux sans lien : impossibles à identifier, donc non stockés. |
| `duree_ms` | Durée de la requête et du parsing. |
| `erreur` | Message d'erreur, `null` si tout va bien. |
| `etag`, `last_modified` | Valeurs à réenregistrer dans la table `sources`. |

### Politesse envers les éditeurs

- `User-Agent: LaGazetteBot/0.1 (+https://github.com/chay-crypto/la-gazette)`.
- En-têtes conditionnels `If-None-Match` (etag) et `If-Modified-Since` (last_modified) : si le flux n'a pas changé, l'éditeur répond 304 et rien n'est retéléchargé.
- Timeout de 15 s, sources collectées une par une (pas de parallélisme sur un même éditeur), toutes les 30 min.
