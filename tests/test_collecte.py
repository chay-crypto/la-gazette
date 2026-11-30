from pathlib import Path

import httpx

from src.collecte.rss import (
    ERREUR_PERMANENTE,
    ERREUR_TRANSITOIRE,
    NON_MODIFIE,
    OK,
    PAYLOAD_SUMMARY_MAX,
    RESUME_MAX,
    charger_sources,
    classer_statut_http,
    collecter_source,
    entetes_conditionnels,
    identifiant,
    nettoyer_texte,
    parser_flux,
    parser_flux_detail,
)

FIXTURES = Path(__file__).parent / "fixtures"
RSS = (FIXTURES / "flux_exemple.xml").read_bytes()
ATOM = (FIXTURES / "flux_atom.xml").read_bytes()
SOURCE = {
    "nom": "Journal d'exemple",
    "type": "PQN",
    "url_flux": "https://exemple.fr/rss",
}
CONTRAT = {
    "id",
    "source",
    "lien",
    "titre",
    "resume",
    "publie_le",
    "recupere_le",
    "rubrique",
    "payload",
}


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


# --- sources.csv -------------------------------------------------------------


def test_sources_csv_contient_4_pqr_et_4_pqn():
    sources = charger_sources("sources.csv")
    types = [s["type"] for s in sources]
    assert types.count("PQR") >= 4
    assert types.count("PQN") >= 4
    assert all(s["url_flux"].startswith("https://") for s in sources)


# --- contrat des articles bruts ---------------------------------------------


def test_articles_respectent_le_contrat():
    for article in parser_flux(RSS, SOURCE):
        assert set(article) == CONTRAT


def test_article_sans_titre_garde_pour_le_nettoyage():
    # le rejet « titre vide » se fait au TD 4, avec son motif
    articles = parser_flux(RSS, SOURCE)
    sans_titre = [a for a in articles if a["lien"] == "https://exemple.fr/sans-titre"]
    assert len(sans_titre) == 1
    assert sans_titre[0]["titre"] == ""


def test_article_sans_lien_compte_mais_pas_garde():
    articles, sans_lien = parser_flux_detail(RSS, SOURCE)
    assert len(articles) == 5
    assert sans_lien == 1
    assert all(a["lien"] for a in articles)


def test_chapo_long_tronque_dans_resume_et_payload():
    long = next(a for a in parser_flux(RSS, SOURCE) if a["lien"].endswith("chapo-long"))
    assert len(long["resume"]) == RESUME_MAX
    assert len(long["payload"]["summary"]) == PAYLOAD_SUMMARY_MAX


def test_id_stable_et_calcule_sur_source_et_lien():
    premier = parser_flux(RSS, SOURCE)[0]
    assert premier["id"] == identifiant(
        "Journal d'exemple", "https://exemple.fr/politique/reforme-retraites"
    )
    assert premier["id"] == parser_flux(RSS, SOURCE)[0]["id"]  # même item, même id
    # même lien mais autre source : autre id
    assert identifiant("Le Monde", premier["lien"]) != premier["id"]


def test_cdata_et_html_nettoyes():
    premier = parser_flux(RSS, SOURCE)[0]
    assert premier["titre"] == "Réforme des retraites : le débat reprend à l'Assemblée"
    assert premier["resume"] == "Les députés reprennent l’examen du texte ce lundi."


def test_publie_le_en_utc_et_none_si_absent():
    articles = parser_flux(RSS, SOURCE)
    assert articles[0]["publie_le"] == "2026-11-30T07:47:41+00:00"  # 08:47 +01:00
    assert articles[2]["publie_le"] is None


def test_rubrique_lue_dans_category():
    articles = parser_flux(RSS, SOURCE)
    assert articles[0]["rubrique"] == "Politique"
    assert articles[1]["rubrique"] is None


def test_payload_sans_auteur_ni_image():
    payload = parser_flux(RSS, SOURCE)[0]["payload"]
    assert payload["link"] == "https://exemple.fr/politique/reforme-retraites"
    assert "author" not in payload  # donnée personnelle
    assert "enclosures" not in payload and "links" not in payload  # pas d'image


def test_flux_atom_meme_contrat():
    article = parser_flux(ATOM, SOURCE)[0]
    assert set(article) == CONTRAT
    assert article["titre"] == "Budget 2027 : les sénateurs votent le texte"
    assert article["lien"] == "https://atom.exemple.fr/economie/budget-2027"
    assert article["publie_le"] == "2026-11-30T09:00:00+00:00"  # <updated> en Atom
    assert article["rubrique"] == "Économie"
    assert "content" not in article["payload"]  # jamais le texte intégral
    assert "author" not in article["payload"]


def test_nettoyer_texte_vide():
    assert nettoyer_texte(None) == ""
    assert nettoyer_texte("  <br/>  ") == ""


# --- HTTP : politesse, en-têtes conditionnels, erreurs -----------------------


def test_user_agent_et_en_tetes_conditionnels():
    vus = {}

    def handler(req):
        vus.update(req.headers)
        return httpx.Response(304)

    source = {
        **SOURCE,
        "etag": '"abc"',
        "last_modified": "Mon, 30 Nov 2026 08:00:00 GMT",
    }
    resultat = collecter_source(source, _client(handler))
    assert vus["user-agent"].startswith("LaGazetteBot")
    assert vus["if-none-match"] == '"abc"'
    assert vus["if-modified-since"] == "Mon, 30 Nov 2026 08:00:00 GMT"
    assert resultat["statut"] == NON_MODIFIE
    assert resultat["articles"] == []
    assert resultat["erreur"] is None


def test_pas_d_en_tete_conditionnel_au_premier_passage():
    assert set(entetes_conditionnels(SOURCE)) == {"User-Agent"}


def test_etag_et_last_modified_recuperes():
    reponse = httpx.Response(
        200,
        content=RSS,
        headers={"ETag": '"v2"', "Last-Modified": "Mon, 30 Nov 2026 10:00:00 GMT"},
    )
    resultat = collecter_source(SOURCE, _client(lambda req: reponse))
    assert resultat["statut"] == OK
    assert resultat["etag"] == '"v2"'
    assert resultat["last_modified"] == "Mon, 30 Nov 2026 10:00:00 GMT"
    assert len(resultat["articles"]) == 5
    assert resultat["items_sans_lien"] == 1


def test_classement_des_erreurs():
    assert classer_statut_http(200) == OK
    assert classer_statut_http(304) == NON_MODIFIE
    assert classer_statut_http(503) == ERREUR_TRANSITOIRE
    assert classer_statut_http(429) == ERREUR_TRANSITOIRE
    assert classer_statut_http(404) == ERREUR_PERMANENTE
    assert classer_statut_http(403) == ERREUR_PERMANENTE


def test_erreur_reseau_transitoire_ne_plante_pas():
    def handler(req):
        raise httpx.ConnectError("pas de réseau")

    resultat = collecter_source(SOURCE, _client(handler))
    assert resultat["statut"] == ERREUR_TRANSITOIRE
    assert "ConnectError" in resultat["erreur"]


def test_flux_casse_est_une_erreur_permanente():
    resultat = collecter_source(
        SOURCE, _client(lambda req: httpx.Response(200, content=b"<html>pas un flux"))
    )
    assert resultat["statut"] == ERREUR_PERMANENTE
    assert resultat["erreur"] == "flux illisible"
