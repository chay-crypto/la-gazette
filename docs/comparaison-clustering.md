# Comparaison des méthodes de regroupement (TD5)

## Le jeu de données

- Fichier : `articles_propres_24h.csv`, exporté de PostgreSQL le 01/12/2026 à 13 h 49 (non versionné).
- SHA-256 : `520eca0cf06ecdb0c790a825e94c79a10fdde93f01556c829d8bddc87ae14a5f`
- 405 articles propres, du 30/11 12 h 50 au 01/12 12 h 27 (UTC), 8 sources.
- Texte vectorisé : « titre. extrait » (`src/ml/embeddings.py::texte_article`). C'est le même texte qui sert au
  hash du cache des embeddings.

## Le modèle

`sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` : multilingue (dont le français), tourne
sur CPU, 384 dimensions, vecteurs normalisés. Les mêmes vecteurs sont donnés aux trois méthodes.

## Les trois méthodes

| Méthode | Principe | Pour | Contre |
|---|---|---|---|
| K-means | On fixe le nombre de groupes (8) | Simple, rapide, reproductible | Pas de bruit : un article isolé est forcé dans un groupe |
| HDBSCAN | Groupes trouvés selon la densité, articles isolés en bruit | Nombre de thèmes non fixé, accepte le bruit | Sur 384 dimensions, beaucoup d'articles peuvent tomber dans le bruit |
| BERTopic | UMAP (384 → 5 dimensions), puis HDBSCAN, puis mots-clés c-TF-IDF | Thèmes plus nets, bruit séparé, fusion si plus de 10 thèmes | Plus lent, plus de dépendances |

Pour une comparaison équitable, le nommage est le même pour les trois méthodes : c-TF-IDF
(`src/ml/nommage.py`), avec les mots vides de `config/mots_vides_fr.txt`.

## Résultats sur les données réelles (01/12/2026)

Commande : `bash bin/comparer data_ml/articles_propres_24h.csv` (rapport complet dans
`rapports/comparaison-clustering.md`, non versionné). Vectorisation des 405 articles : 14 s sur CPU.

| Variante | Thèmes | Taille médiane | Bruit | Silhouette | Durée (s) |
|---|---|---|---|---|---|
| K-means (k = 8) | 8 | 46,5 | 0 % | 0,095 | 0,1 |
| HDBSCAN (sur les 384 dimensions) | 13 | 6 | 63 % | **0,378** | 0,1 |
| BERTopic, fusion forcée à 10 thèmes | 10 | 21 | 11 % | 0,119 | 32* |
| BERTopic, min_cluster_size = 5 | 25 | 9 | 11 % | 0,159 | 0,5 |
| **BERTopic, min_cluster_size = 8 (retenu)** | **14** | **21** | **6 %** | 0,139 | 0,5 |

\* Le premier lancement de BERTopic compile UMAP, environ 30 s. Les suivants prennent moins d'une seconde.

**Lecture des métriques :**
- **Silhouette** (de -1 à 1) : plus elle est haute, plus les thèmes sont nets et séparés. Elle est calculée sans
  le bruit, sur les 384 dimensions. BERTopic regroupe dans un espace réduit à 5 dimensions, sa silhouette
  sur 384 dimensions est donc mécaniquement plus basse.
- **Bruit** : la part d'articles rattachés à aucun thème. Un peu de bruit est sain, car toute l'actualité ne
  forme pas un thème.

### Ce qu'on observe

- **K-means** force les 405 articles dans 8 groupes, ce qui donne des fourre-tout : « Monde · France · vie »
  (83 articles, du jeu vidéo au rugby), et un groupe « Sarkozy » qui contient aussi Duterte et le Pakistan.
- **HDBSCAN** donne les thèmes **les plus précis** : Sarkozy condamné en appel, législatives en Espagne,
  Kim Jong-un en Chine, Léon Marchand, le restaurant d'altitude condamné… Mais il laisse **63 % des
  articles** dans le bruit, et ses 13 thèmes sont petits (6 articles en médiane).
- **BERTopic avec fusion forcée** pour tenir 10 thèmes **mélange des sujets** : « Sarkozy » avec Duterte et
  l'Iran, la présidentielle française avec les législatives espagnoles. On a donc abandonné la fusion forcée.
- **BERTopic, min_cluster_size = 5** : 25 thèmes, trop éparpillés pour une gazette.
- **BERTopic, min_cluster_size = 8** : 14 thèmes et 6 % de bruit. 9 thèmes sont précis : Sarkozy en appel,
  présidentielle 2027, grève de la fonction publique, législatives en Espagne, guerre en Ukraine,
  Moyen-Orient, Kim Jong-un en Chine, le restaurant d'altitude, les départs chez Teddy Riner.

## Choix retenu : BERTopic, min_cluster_size = 8, sans fusion forcée

C'est le meilleur compromis : peu de bruit (6 %), des thèmes de taille utile (21 articles en médiane) et une
majorité de sujets d'actualité précis. On dépasse la cible de 10 thèmes (14), mais on a choisi de
**ne pas forcer** : la fusion produisait des thèmes absurdes. Paramètres : `config/clustering.yaml`.

## Limites connues (pour le TD 6)

- **Thèmes fourre-tout** : « Prix · noël · france » (67 articles) mêle la hausse des prix au sida et à
  l'innovation. « Monde · france · français » (40) rassemble des sports différents. « Mort · femme · accident »
  et « Wagon · arly · gorges » rassemblent des faits divers sans lien entre eux.
  *Hypothèse* : ces articles n'ont pas de vrai sujet commun et se regroupent par « genre » (faits divers,
  sport, consommation) plutôt que par événement. Un `min_cluster_size` plus grand ou un titre sans extrait
  sont à tester.
- **Noms parfois trop génériques** (« Monde · france · français ») : certains mots comme « france » ou
  « monde » sont à ajouter aux mots vides.
- Un sujet couvert par un seul journal ne forme pas de thème : il finit dans le bruit.
