# Dictionnaire de données

Ce document est le contrat des données de la gazette : la collecte (TD 3), le nettoyage (TD 4), puis les thèmes et l'édition (TD suivants).

## 1. Articles bruts : `articles_bruts/`

Un fichier JSON par article, rangé par source :

```
data/articles_bruts/<source>/<id>.json
```

- `<source>` : nom du journal en minuscules sans accents (`l-est-republicain`).
- Le dossier se règle avec la variable `ARTICLES_BRUTS_DIR` (par défaut `data/articles_bruts`). Dans Docker, `data/` est un volume persistant : les articles survivent à l'arrêt des conteneurs.
- Les articles sont gardés **tels que reçus** : aucune correction, aucun filtre de qualité.

### Préparation minimale (collecte) ou nettoyage (TD 4)

| Collecte (TD 3) : préparation minimale                                                              | Nettoyage (TD 4)                                                       |
| --------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------- |
| Retirer les balises HTML et décoder les entités de `titre` et `resume`, pour qu'ils soient lisibles | Normaliser (espaces, casse, ponctuation, dates incohérentes…)          |
| Convertir la date en UTC                                                                            | Exclure les pollueurs (horoscope, jeu, programme TV, publi-reportage…) |
| Tronquer `resume` (500) et `payload.summary` (1 000)                                                | Rejeter avec un motif : titre vide, date absente ou hors fenêtre, etc. |
| Garder **tous** les items qui ont un lien, même sans titre                                          | Dédoublonnage approximatif (même dépêche reprise par plusieurs titres) |

Les items **sans titre** sont stockés (titre vide) pour que le nettoyage les rejette avec leur motif et qu'ils apparaissent dans le rapport qualité. Les items **sans lien** ne peuvent pas être stockés (le lien fait partie de la clé) : ils sont comptés dans le journal de collecte (`items_sans_lien`).

| Champ         | Type                               | Exemple                       | Description                                                                                                                                                                         |
| ------------- | ---------------------------------- | ----------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `id`          | texte (16 caractères hexadécimaux) | `3f9a1c0b7e2d4a51`            | Identifiant stable : empreinte SHA-256 de `source` + `lien`. Le même article donne toujours le même id.                                                                             |
| `source`      | texte                              | `Le Monde`                    | Nom du journal, tel que dans `sources.csv` / la table `sources`.                                                                                                                    |
| `lien`        | texte (URL)                        | `https://www.lemonde.fr/...`  | Lien vers l'article d'origine (`<link>` en RSS, `<link href>` en Atom).                                                                                                             |
| `titre`       | texte (peut être vide)             | `Réforme des retraites : ...` | Titre, débarrassé du HTML et des entités (`&amp;` → `&`). Vide si le flux n'en donne pas : rejeté au TD 4.                                                                          |
| `resume`      | texte (≤ 500 caractères)           | `Les députés reprennent ...`  | Chapô fourni par le flux (`description` en RSS, `summary` en Atom), sans HTML. Vide si absent.                                                                                      |
| `publie_le`   | date ISO 8601 UTC ou `null`        | `2026-11-30T07:47:41+00:00`   | Date de publication (`pubDate` en RSS, `published` ou `updated` en Atom), convertie en UTC. `null` si le flux n'en donne pas.                                                       |
| `recupere_le` | date ISO 8601 UTC                  | `2026-11-30T10:00:12+00:00`   | Moment où notre collecte a lu le flux.                                                                                                                                              |
| `rubrique`    | texte ou `null`                    | `Politique`                   | Première catégorie du flux (`<category>`), `null` si absente.                                                                                                                       |
| `payload`     | objet JSON                         | `{"title": ..., "link": ...}` | Champs de l'item tels que reçus : `id`, `title`, `link`, `summary` (limité à 1 000 caractères), `published`, `updated`, `categories`. Sert à rejouer le nettoyage sans recollecter. |

**Ce qu'on ne garde jamais** : le texte intégral (`content`, et `summary` est plafonné car certains éditeurs y mettent presque tout l'article), les images (`enclosure`, `media:*`), les auteurs (donnée personnelle), les commentaires.

### Zéro doublon

La clé naturelle d'un article est **(source, lien)**. L'`id` est calculé sur cette clé et sert de nom de fichier : si le fichier existe déjà, l'article est **ignoré** (pas réécrit). Lancer la collecte deux fois de suite ne crée donc aucun doublon. Le `guid` des flux n'est pas utilisé comme clé : il n'est pas fiable partout.

L'écriture est atomique (fichier `.tmp` puis renommage) : une collecte interrompue ne laisse jamais de fichier à moitié écrit.

## 2. Table `sources` (PostgreSQL, migration versionnée)

Une ligne par journal. La migration et la gestion des échecs sont faites côté orchestration ; la collecte lit et renvoie les champs ci-dessous.

| Champ                | Type               | Description                                                         |
| -------------------- | ------------------ | ------------------------------------------------------------------- |
| `nom`                | texte, unique      | Nom du journal.                                                     |
| `type`               | `PQR` ou `PQN`     | Presse régionale ou nationale.                                      |
| `url_flux`           | texte (URL)        | Adresse du flux RSS/Atom.                                           |
| `actif`              | booléen            | `false` quand la source est en sommeil : elle n'est plus collectée. |
| `derniere_reussite`  | date UTC ou `null` | Dernière collecte réussie (statut `ok` ou `non_modifie`).           |
| `echecs_consecutifs` | entier             | Remis à 0 à chaque réussite ; la source passe en sommeil à 3.       |
| `etag`               | texte ou `null`    | Valeur `ETag` renvoyée par l'éditeur au dernier succès.             |
| `last_modified`      | texte ou `null`    | Valeur `Last-Modified` renvoyée par l'éditeur au dernier succès.    |

## 3. Résultat d'une collecte (interface collecte ↔ orchestration)

`src.collecte.collecteur.collecter_et_stocker(source)` prend une ligne de la table `sources` et renvoie une ligne de bilan, aussi écrite dans les journaux (JSON, une ligne par source) :

| Champ                   | Description                                                                                                                                                                                   |
| ----------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `source`                | Nom du journal.                                                                                                                                                                               |
| `statut`                | `ok`, `non_modifie` (HTTP 304), `erreur_transitoire` (réseau, timeout, 429, 5xx : à réessayer avec backoff), `erreur_permanente` (404, 403, flux illisible : compte pour la mise en sommeil). |
| `statut_http`           | Code HTTP reçu, `null` si pas de réponse.                                                                                                                                                     |
| `items_recus`           | Articles valides lus dans le flux.                                                                                                                                                            |
| `items_ecrits`          | Articles nouveaux écrits dans `articles_bruts/`.                                                                                                                                              |
| `items_ignores`         | Articles déjà présents (doublons évités).                                                                                                                                                     |
| `items_sans_lien`       | Items du flux sans lien : impossibles à identifier, donc non stockés.                                                                                                                         |
| `duree_ms`              | Durée de la requête et du parsing.                                                                                                                                                            |
| `erreur`                | Message d'erreur, `null` si tout va bien.                                                                                                                                                     |
| `etag`, `last_modified` | Valeurs à réenregistrer dans la table `sources`.                                                                                                                                              |

### Politesse envers les éditeurs

- `User-Agent: LaGazetteBot/0.1 (+https://github.com/chay-crypto/la-gazette)`.
- En-têtes conditionnels `If-None-Match` (etag) et `If-Modified-Since` (last_modified) : si le flux n'a pas changé, l'éditeur répond 304 et rien n'est retéléchargé.
- Timeout de 15 s, sources collectées une par une (pas de parallélisme sur un même éditeur), toutes les 30 min.

## 4. Table `articles_propres` (PostgreSQL, migration versionnée)

Une ligne par article gardé par le nettoyage. Elle est remplie à chaque passage par `nettoyer()` (voir section 6) et sert d'entrée au regroupement par thèmes.

| Champ             | Type SQL proposé | Contrainte                       | Description                                                                                 |
| ----------------- | ---------------- | -------------------------------- | ------------------------------------------------------------------------------------------- |
| `id`              | `char(16)`       | clé primaire                     | **Le même `id` que l'article brut.** C'est ce qui permet de retrouver le brut.              |
| `source`          | `text`           | non nul, référence `sources.nom` | Nom du journal.                                                                             |
| `lien`            | `text`           | non nul, unique avec `source`    | Lien vers l'article d'origine.                                                              |
| `titre`           | `text`           | non nul, non vide                | Titre nettoyé : sans HTML, entités décodées, encodage réparé, espaces normalisés.           |
| `extrait`         | `text`           | ≤ 300 caractères                 | Chapô nettoyé et coupé sur un mot (« … »). Vide si absent.                                  |
| `rubrique`        | `text`           | peut être nul                    | Rubrique du flux, nettoyée.                                                                 |
| `publie_le`       | `timestamptz`    | non nul, ≤ maintenant            | Date de publication en UTC.                                                                 |
| `recupere_le`     | `timestamptz`    | non nul                          | Moment de la collecte.                                                                      |
| `titre_normalise` | `text`           | non nul                          | Titre en minuscules, sans accents ni ponctuation. Sert au dédoublonnage et au regroupement. |
| `nettoye_le`      | `timestamptz`    | non nul                          | Moment du passage de nettoyage.                                                             |

Index utiles : `(publie_le)` pour la fenêtre de 24 h de l'édition, `(source)` pour le rapport.

## 5. Table `rejets` (PostgreSQL, migration versionnée)

Une ligne par article écarté. On garde le motif pour pouvoir expliquer chaque rejet et corriger une règle trop gourmande.

| Champ        | Type SQL proposé | Contrainte                            | Description                                                                                          |
| ------------ | ---------------- | ------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| `id`         | `char(16)`       | clé primaire                          | Même `id` que l'article brut.                                                                        |
| `source`     | `text`           | non nul                               | Nom du journal.                                                                                      |
| `lien`       | `text`           | non nul                               | Lien de l'article.                                                                                   |
| `titre`      | `text`           | peut être vide                        | Titre nettoyé (vide pour `R05_titre_vide`).                                                          |
| `regle`      | `text`           | non nul, l'une des valeurs ci-dessous | Identifiant de la règle qui a rejeté l'article.                                                      |
| `motif`      | `text`           | non nul                               | Nom lisible de la règle (« Horoscope »).                                                             |
| `detail`     | `text`           | peut être nul                         | Pourquoi, précisément : `mot-clé « horoscope »`, `Jaccard 0.92 avec 3f9a…`, `publié le 2027-01-15…`. |
| `publie_le`  | `timestamptz`    | peut être nul                         | Date de publication (nulle pour `R07_date_absente`).                                                 |
| `nettoye_le` | `timestamptz`    | non nul                               | Moment du passage.                                                                                   |

Valeurs possibles de `regle` (détail dans `docs/qualite.md`) : `R01_publi`, `R02_horoscope`, `R03_programme_tv`, `R04_jeux`, `R05_titre_vide`, `R06_date_future`, `R07_date_absente`, `R08_encodage`, `R09_doublon_exact`, `R10_doublon_approx`, `R11_titre_gabarit`.

Un article est soit dans `articles_propres`, soit dans `rejets`, jamais dans les deux. Le nettoyage est **rejouable** : relancé sur les mêmes bruts, il donne le même résultat. On peut donc vider les deux tables et tout recalculer après avoir changé une règle (insertion avec `ON CONFLICT (id) DO UPDATE`).

## 6. Interface nettoyage ↔ orchestration

```python
from src.nettoyage.nettoyage import charger_articles_bruts, nettoyer, controler, ecrire_rapport

resultat = nettoyer(charger_articles_bruts())        # fonction pure : n'écrit rien
# resultat["propres"]  -> lignes pour articles_propres (dates en texte ISO 8601 UTC)
# resultat["rejets"]   -> lignes pour rejets
# resultat["rapport"]  -> entrees, gardes, rejetes, taux_rejet, par_regle, par_source, top_rejets
controles = controler(resultat["propres"], resultat["rapport"])
# -> [{"nom": ..., "ok": True/False, "valeur": ..., "seuil": ...}]  : métriques + alerte si ok == False
ecrire_rapport(resultat["rapport"], controles)       # rapports/qualite-AAAA-MM-JJ.md et .json
```

Pour lancer à la main : `python -m src.nettoyage` (code de sortie 1 si un contrôle échoue).

## 7. Fraîcheur, rétention, ce qu'on ne stocke pas

| Donnée             | Fraîcheur                                     | Rétention                                                          |
| ------------------ | --------------------------------------------- | ------------------------------------------------------------------ |
| Articles bruts     | Collecte toutes les 30 min                    | 90 jours, puis suppression. Cela suffit pour rejouer le nettoyage. |
| `articles_propres` | Nettoyage après chaque collecte               | 90 jours, comme les bruts.                                         |
| `rejets`           | Nettoyage après chaque collecte               | 30 jours : ils servent à régler les règles, pas à l'édition.       |
| Rapports qualité   | Un par jour (écrasé à chaque passage du jour) | 1 an : ce sont de petits fichiers et ils montrent l'évolution.     |
| Éditions           | Une par jour à 7 h                            | Un mois en accès direct, puis archivées en stockage froid.         |

**Ce qu'on ne stocke pas** : le texte intégral des articles, les images, les noms d'auteurs (donnée personnelle), les commentaires des lecteurs, les cookies et les pages HTML des sites. On ne garde que ce que le flux RSS publie déjà : titre, chapô court, lien, date et rubrique.

## 8. Traçabilité

D'un article propre, on remonte à sa source en trois étapes :

1. `articles_propres.id` est **le même** que l'`id` de l'article brut ;
2. le brut est dans `articles_bruts/<slug source>/<id>.json` : il contient le `payload` tel que reçu et `recupere_le` ;
3. `source` renvoie à la ligne de la table `sources` (URL du flux).

Dans l'autre sens, un article absent de la gazette se trouve dans `rejets` avec sa règle et son détail. Pour un doublon, le détail donne l'`id` de l'article gardé à sa place.

## 9. Implémentation du stockage TD4

Les tables `articles_propres` et `rejets` sont créées par
la migration `infra/migrations/002_nettoyage.sql`.

Le module `src/stockage/nettoyage.py` enregistre les résultats
dans une transaction PostgreSQL unique.

Les insertions utilisent `ON CONFLICT (id) DO UPDATE`
pour garantir l'idempotence du stockage.

Lorsqu'un article change de classification, il est supprimé
de son ancienne table avant d'être enregistré dans la nouvelle.

Un verrou transactionnel PostgreSQL sérialise les écritures.

Les fichiers persistants de supervision sont :

- `data/rapports/qualite-AAAA-MM-JJ.md`
- `data/rapports/qualite-AAAA-MM-JJ.json`
- `data/alertes/etat_qualite.json`

Les rapports quotidiens sont actualisés à chaque passage.
Prefect conserve également les versions des Artifacts.

Les durées de rétention définies dans la section 7 constituent
la politique cible. Leur purge automatique reste à implémenter.

La sélection des articles publiés durant les dernières 24 heures
sera appliquée lors de la préparation de l'édition quotidienne.
