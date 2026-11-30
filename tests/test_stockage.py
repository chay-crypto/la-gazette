import json

from src.stockage.brut import chemin_article, compter_articles, ecrire_articles, slug

ARTICLE = {
    "id": "abc123",
    "source": "L'Est Républicain",
    "lien": "https://x.fr/a",
    "titre": "Un titre",
    "resume": "",
    "publie_le": None,
    "recupere_le": "2026-11-30T10:00:00+00:00",
    "rubrique": None,
    "payload": {},
}


def test_slug():
    assert slug("L'Est Républicain") == "l-est-republicain"
    assert slug("Le Dauphiné libéré") == "le-dauphine-libere"


def test_un_fichier_par_article_dans_le_dossier_de_la_source(tmp_path):
    ecrire_articles([ARTICLE], tmp_path)
    assert (
        chemin_article(ARTICLE, tmp_path)
        == tmp_path / "l-est-republicain" / "abc123.json"
    )
    contenu = json.loads(chemin_article(ARTICLE, tmp_path).read_text(encoding="utf-8"))
    assert contenu == ARTICLE


def test_article_deja_ecrit_n_est_pas_reecrit(tmp_path):
    assert ecrire_articles([ARTICLE], tmp_path) == {"ecrits": 1, "ignores": 0}
    modifie = {**ARTICLE, "titre": "Titre changé"}
    assert ecrire_articles([modifie], tmp_path) == {"ecrits": 0, "ignores": 1}
    contenu = json.loads(chemin_article(ARTICLE, tmp_path).read_text(encoding="utf-8"))
    assert contenu["titre"] == "Un titre"  # le premier enregistrement est conservé


def test_pas_de_fichier_temporaire_restant(tmp_path):
    ecrire_articles([ARTICLE], tmp_path)
    assert list(tmp_path.rglob("*.tmp")) == []


def test_compter_articles(tmp_path):
    ecrire_articles([ARTICLE, {**ARTICLE, "id": "def456"}], tmp_path)
    assert compter_articles(tmp_path) == {"l-est-republicain": 2}
    assert compter_articles(tmp_path / "absent") == {}
