"""Règles d'exclusion, dédoublonnage, rapport et contrôles, sur une fixture d'articles pollués."""

import json
from datetime import UTC, datetime
from pathlib import Path

from src.nettoyage.nettoyage import (
    charger_articles_bruts,
    controler,
    ecrire_rapport,
    nettoyer,
)
from src.nettoyage.regles import REGLES, jaccard

FIXTURE = Path(__file__).parent / "fixtures" / "articles_bruts_pollues.json"
BRUTS = json.loads(FIXTURE.read_text(encoding="utf-8"))
MAINTENANT = datetime(2026, 11, 30, 10, 0, tzinfo=UTC)


def resultat():
    return nettoyer(BRUTS, MAINTENANT)


def regle_de(article_id):
    rejets = {r["id"]: r["regle"] for r in resultat()["rejets"]}
    return rejets.get(article_id)


# --- une règle = au moins un test ---------------------------------------------


def test_r01_publi():
    assert regle_de("id02") == "R01_publi"  # « bons plans »
    assert regle_de("id03") == "R01_publi"  # « contenu partenaire »


def test_r02_horoscope():
    assert regle_de("id04") == "R02_horoscope"


def test_r03_programme_tv():
    assert regle_de("id05") == "R03_programme_tv"


def test_r04_jeux():
    assert regle_de("id06") == "R04_jeux"


def test_r04_ne_rejette_pas_un_concours_de_recrutement():
    # « concours » seul n'est pas dans la liste : sinon la règle serait trop gourmande
    assert regle_de("id15") is None


def test_r05_titre_vide():
    assert regle_de("id07") == "R05_titre_vide"


def test_r11_titre_gabarit():
    # vu dans nos données le 30/11 : Le Progrès publie des vidéos sans vrai titre
    assert regle_de("id16") == "R11_titre_gabarit"


def test_r06_date_future():
    assert regle_de("id08") == "R06_date_future"


def test_r07_date_absente():
    assert regle_de("id09") == "R07_date_absente"


def test_encodage_repare_est_garde():
    propres = {p["id"]: p for p in resultat()["propres"]}
    assert propres["id10"]["titre"] == "Réforme des retraites : le débat reprend"


def test_r09_doublon_exact_garde_la_premiere_publication():
    assert regle_de("id11") is None  # publié à 5 h 30 : gardé
    assert regle_de("id12") == "R09_doublon_exact"  # même titre à 5 h 45


def test_r10_doublon_approximatif():
    assert regle_de("id13") == "R10_doublon_approx"  # un mot ajouté : « enfin »


def test_jaccard():
    assert jaccard("le senat vote", "le senat vote") == 1.0
    assert jaccard("le senat vote", "rien a voir") == 0.0
    assert jaccard("", "x") == 0.0


def test_articles_sains_gardes_et_normalises():
    propres = {p["id"]: p for p in resultat()["propres"]}
    assert set(propres) == {"id01", "id10", "id11", "id14", "id15"}
    assert propres["id14"]["extrait"] == "Les pompiers sont mobilisés depuis la nuit."


# --- contrat des tables -------------------------------------------------------


def test_contrat_articles_propres():
    champs = {
        "id",
        "source",
        "lien",
        "titre",
        "extrait",
        "rubrique",
        "publie_le",
        "recupere_le",
        "titre_normalise",
        "nettoye_le",
    }
    for p in resultat()["propres"]:
        assert set(p) == champs


def test_contrat_rejets():
    champs = {
        "id",
        "source",
        "lien",
        "titre",
        "regle",
        "motif",
        "detail",
        "publie_le",
        "nettoye_le",
    }
    for r in resultat()["rejets"]:
        assert set(r) == champs
        assert r["regle"] in REGLES


def test_tracabilite_meme_id_que_le_brut():
    ids_bruts = {b["id"] for b in BRUTS}
    r = resultat()
    assert {p["id"] for p in r["propres"]} | {x["id"] for x in r["rejets"]} == ids_bruts


def test_nettoyer_est_idempotent():
    assert nettoyer(BRUTS, MAINTENANT) == nettoyer(list(reversed(BRUTS)), MAINTENANT)


# --- rapport et contrôles -----------------------------------------------------


def test_rapport_compte_par_regle_et_par_source():
    rapport = resultat()["rapport"]
    assert rapport["entrees"] == 16
    assert rapport["gardes"] == 5
    assert rapport["rejetes"] == 11
    assert rapport["par_regle"]["R01_publi"] == 2
    assert set(rapport["par_regle"]) == set(REGLES)  # toutes les règles, même à 0
    assert rapport["par_source"]["Le Figaro"]["rejetes"] == 1
    assert rapport["top_rejets"][0]["regle"] == "R01_publi"
    assert len(rapport["top_rejets"]) <= 5


def test_controles_ok_sur_les_propres():
    r = resultat()
    controles = {c["nom"]: c for c in controler(r["propres"], r["rapport"], MAINTENANT)}
    assert controles["aucune_date_future"]["ok"]
    assert controles["aucun_titre_vide"]["ok"]
    assert controles["aucun_doublon_source_lien"]["ok"]


def test_controle_detecte_une_date_future_et_un_taux_de_rejet_trop_haut():
    propres = [
        {
            "source": "X",
            "lien": "l",
            "titre": "t",
            "publie_le": "2030-01-01T00:00:00+00:00",
        }
    ]
    rapport = {
        "par_source": {
            "X": {
                "entrees": 10,
                "rejetes": 9,
                "taux_rejet": 0.9,
            }
        }
    }
    controles = {c["nom"]: c for c in controler(propres, rapport, MAINTENANT)}
    assert not controles["aucune_date_future"]["ok"]
    assert not controles["taux_rejet_par_source"]["ok"]
    assert controles["taux_rejet_par_source"]["valeur"] == {"X": 0.9}


def test_ecrire_rapport(tmp_path):
    r = resultat()
    controles = controler(r["propres"], r["rapport"], MAINTENANT)
    chemin = ecrire_rapport(r["rapport"], controles, tmp_path)
    assert chemin.name == "qualite-2026-11-30.md"
    texte = chemin.read_text(encoding="utf-8")
    assert "16 articles entrés, 5 gardés, 11 rejetés" in texte
    assert "`R01_publi`" in texte
    assert (
        json.loads(chemin.with_suffix(".json").read_text(encoding="utf-8"))["entrees"]
        == 16
    )


def test_charger_articles_bruts(tmp_path):
    dossier = tmp_path / "le-monde"
    dossier.mkdir()
    (dossier / "id01.json").write_text(json.dumps(BRUTS[0]), encoding="utf-8")
    assert charger_articles_bruts(tmp_path) == [BRUTS[0]]
