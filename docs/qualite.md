# Qualité des données : règles d'exclusion

Le nettoyage (`src/nettoyage/`) transforme les articles bruts en articles propres.
Il se fait en trois temps :

1. **Normalisation** (`normalisation.py`). On ne rejette rien, on répare : HTML retiré,
   entités décodées (`&amp;` devient `&`), encodage réparé (`Ã©` devient `é`), espaces
   normalisés, dates converties en UTC, extrait limité à 300 caractères.
2. **Règles d'exclusion** (`regles.py`). Chaque règle a un identifiant. Un article rejeté
   va dans la table `rejets` avec le **premier** motif trouvé.
3. **Doublons**. On compare chaque article à ceux déjà gardés et on garde le plus ancien.

Les mots-clés et les seuils sont dans des listes lisibles en haut de `regles.py`.
Pour régler une règle, on modifie sa liste et on note le changement dans le journal
en bas de cette page. On n'utilise pas de modèle : chaque rejet doit pouvoir s'expliquer.

Les exemples marqués **(30/11)** viennent de notre premier passage sur les vraies données :
295 articles entrés, 273 gardés, 22 rejetés (7 %). Ceux marqués _(fixture)_ viennent du jeu de
test `tests/fixtures/articles_bruts_pollues.json`, car la règle n'a rien rejeté ce jour-là.
Pour revoir les rejets réels : `docker compose run --build --rm pipeline python -m src.nettoyage.explorer`.

## Les règles

| Id                   | Nom                  | Ce qu'elle écarte                                                                                                        | Pourquoi                                           | Exemple                                                                                                                                                                                                                                                                             |
| -------------------- | -------------------- | ------------------------------------------------------------------------------------------------------------------------ | -------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `R01_publi`          | Publi-reportage      | « contenu partenaire », « publi-reportage », « sponsorisé », « bons plans », « code promo » (titre, rubrique ou extrait) | De la publicité, pas de l'information              | _(fixture)_ « Black Friday : nos bons plans high-tech du jour »                                                                                                                                                                                                                     |
| `R02_horoscope`      | Horoscope            | « horoscope », « astrologie » (titre ou rubrique)                                                                        | Ni une actualité, ni un thème                      | _(fixture)_ « Horoscope du lundi 30 novembre 2026 »                                                                                                                                                                                                                                 |
| `R03_programme_tv`   | Programme TV         | « programme TV », « ce soir à la télé », « que regarder ce soir »                                                        | Un service, pas une actualité                      | _(fixture)_ « Programme TV : que regarder ce soir à la télé ? »                                                                                                                                                                                                                     |
| `R04_jeux`           | Jeux et concours     | « jeu-concours », « à gagner », « mots croisés », « sudoku », « quiz », résultats du loto                                | Pas de l'information                               | **(30/11)** L'Est Républicain : « Quiz. Êtes-vous incollable sur l'actualité en Lorraine en novembre ? »                                                                                                                                                                            |
| `R05_titre_vide`     | Titre vide           | titre de moins de 3 caractères après nettoyage                                                                           | Impossible à classer ou à afficher                 | _(fixture)_ item sans `<title>`                                                                                                                                                                                                                                                     |
| `R06_date_future`    | Date dans le futur   | Toute date de publication après maintenant                                                                               | Date fausse : elle fausserait la fenêtre de 24 h   | _(fixture)_ article daté du 15/01/2027                                                                                                                                                                                                                                              |
| `R07_date_absente`   | Date absente         | aucune date de publication dans le flux                                                                                  | On ne peut pas savoir s'il a moins de 24 h         | _(fixture)_ item sans `<pubDate>`                                                                                                                                                                                                                                                   |
| `R08_encodage`       | Encodage cassé       | texte encore illisible (`Ã©`) **après** tentative de réparation                                                          | Illisible dans la gazette                          | _(fixture)_ ; en réalité la réparation suffit                                                                                                                                                                                                                                       |
| `R09_doublon_exact`  | Doublon exact        | même titre (sans casse, accents ni ponctuation) qu'un article déjà gardé                                                 | Dépêche reprise à l'identique par plusieurs titres | **(30/11)** « Célébrités. Louis de Funès était marié à une emmerdeuse… » publié par L'Est Républicain **et** Le Progrès ; « Disparition de Marion Wagon : 30 ans après, une perquisition… » ; « Italie. Allergique aux protéines de lait, une adolescente… » (17 rejets ce jour-là) |
| `R10_doublon_approx` | Doublon approximatif | titre presque identique : Jaccard ≥ 0,8 sur les mots, titres d'au moins 4 mots                                           | Même dépêche légèrement réécrite                   | **(30/11)** Condamnation de Rima Hassan reprise par L'Est Républicain, Le Progrès (Jaccard 0,89), Libération (0,81) et Le Figaro (0,93) : une seule version gardée                                                                                                                  |
| `R11_titre_gabarit`  | Titre de gabarit     | titre contenant une variable non remplie (`$content.TitleNoTags`, `{{ … }}`)                                             | Le site publie le modèle au lieu du vrai titre     | **(30/11)** Le Progrès : « Vidéo. $content.TitleNoTags »                                                                                                                                                                                                                            |

**Ce qu'on a appris le 30/11 :**

- Le doublon est le premier pollueur (21 rejets sur 22). L'Est Républicain, Le Progrès et
  Le Dauphiné libéré appartiennent au même groupe de presse et publient souvent **le même
  article mot pour mot** : c'est exactement le cas de la « dépêche reprise par plusieurs titres ».
- Nos flux sont des flux « à la une » : peu d'horoscopes ou de publi-reportages. Les règles
  R01 à R03 restent utiles si on ajoute des flux de rubriques.

### Ordre d'application

Titre vide → titre de gabarit → encodage → date absente → date future → publi → horoscope → TV → jeux → doublons.
Les doublons passent **en dernier** : un horoscope ne doit pas « réserver » un titre.
Les articles sont triés par date de publication avant les doublons, donc on garde
toujours **la première publication**.

### Choix et limites

- **Jaccard** = mots communs ÷ mots au total. Pour « rend son arrêt » et « rend enfin son
  arrêt », on a 11 mots communs sur 12, soit 0,92. On ne compare pas les titres de moins
  de 4 mots, parce que « Météo du jour » et « Météo du week-end » se ressembleraient trop.
- « concours » seul **n'est pas** dans `R04_jeux`, sinon « Concours de recrutement des
  enseignants » serait rejeté (un test le vérifie).
- Les mots-clés doivent correspondre à des **mots entiers** : « quiz » ne touche pas « quizz-show ».
- On ne regroupe pas les articles d'un même sujet écrits différemment : ce sera le rôle
  du regroupement par thèmes (TD 5).

## Contrôles après chaque passage

`controler()` vérifie sur les articles **gardés** :

| Contrôle                    | Attendu                                            |
| --------------------------- | -------------------------------------------------- |
| `aucune_date_future`        | 0 article daté dans le futur                       |
| `aucun_titre_vide`          | 0 article sans titre                               |
| `aucun_doublon_source_lien` | 0 paire (source, lien) en double                   |
| `taux_rejet_par_source`     | Aucune source non vide avec plus de 80 % de rejets |

Un taux de rejet trop haut veut souvent dire que **notre règle** est trop gourmande, ou
que le flux a changé de format. Dans les deux cas, il faut aller voir. L'orchestrateur
publie ces valeurs en métriques et envoie une alerte quand un contrôle échoue.

## Rapport quotidien

À chaque passage, on écrit `rapports/qualite-AAAA-MM-JJ.md` (et un `.json` pour les
machines). Il contient le nombre d'articles entrés, gardés et rejetés, les rejets par
règle et par source, les cinq rejets les plus fréquents avec des exemples, et le
résultat des contrôles. Pour le produire à la main : `python -m src.nettoyage`.

## Journal des ajustements

Pour la prochaine séance : lire le rapport trois matins de suite, ajuster au moins une
règle, et noter ici ce qui a changé et pourquoi.

| Date         | Règle                          | Changement                                                                                   | Pourquoi (ce qu'on a vu dans le rapport)                                                                                                                                                         |
| ------------ | ------------------------------ | -------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| 30/11        | `R11_titre_gabarit` (nouvelle) | Ajout d'une règle : un titre contenant une variable comme `$content.TitleNoTags` est rejeté. | Au premier passage, Le Progrès publiait des vidéos avec ce titre. Elles étaient prises pour des doublons entre elles (R09), mais **la première était gardée** et serait arrivée dans la gazette. |
| `01/12/2026` | `R06_date_future `             | `Suppression de la tolérance de 15 minutes`                                                  | `Alignement avec les contrôles qualité et les contraintes PostgreSQL.`                                                                                                                           |

## Automatisation et supervision Prefect

Le pipeline est exécuté automatiquement toutes les 30 minutes
par le déploiement `collecte-30min`.

Les trois tâches du flow sont :

1. Initialisation de PostgreSQL et application des migrations.
2. Collecte des sources RSS actives.
3. Nettoyage, stockage et contrôles qualité.

Les résultats sont enregistrés dans PostgreSQL, dans les
tables `articles_propres` et `rejets`.

Les indicateurs sont publiés dans Prefect sous deux Artifacts :

- `metriques-qualite` : tableau des indicateurs par source.
- `rapport-qualite` : rapport Markdown du nettoyage.

Les rapports quotidiens Markdown et JSON sont conservés
dans le volume Docker, sous `data/rapports/`.

## Notifications par email

Une alerte est envoyée par SMTP Gmail lorsque l'un des
contrôles qualité échoue.

Les deux membres du binôme reçoivent les notifications.

Les paramètres SMTP sont configurés dans le fichier `.env`,
exclu du dépôt Git. Aucun secret n'est versionné.

Le fichier `data/alertes/etat_qualite.json` conserve les
anomalies déjà signalées afin d'éviter les mails répétitifs.

Une anomalie résolue peut déclencher une nouvelle notification
si elle réapparaît.

Les tests automatisés simulent les envois SMTP sans envoyer
de véritables emails.

## Validation du 01/12/2026

- 8 sources collectées sans erreur.
- 522 articles analysés.
- 481 articles gardés.
- 41 articles rejetés.
- Taux de rejet global : environ 7,9 %.
- 4 contrôles qualité réussis.
- Idempotence du stockage vérifiée sur deux passages.
- Alerte réelle reçue par les deux membres du binôme
  après simulation d'un taux de rejet de 85 %.
- 72 tests réussis, 2 tests PostgreSQL ignorés
  lors de l'exécution standard.
- Vérification Ruff réussie.

La période d'observation sur trois matinées est en cours.
