from pathlib import Path

import httpx

from src.collecte.rss import (
    charger_sources,
    collecter_source,
    nettoyer_texte,
    parser_flux,
)

FIXTURE = Path(__file__).parent / "fixtures" / "flux_exemple.xml"
SOURCE = {
    "nom": "Journal d'exemple",
    "type": "PQN",
    "region": "National",
    "url": "https://exemple.fr/rss",
}
CHAMPS_AUTORISES = {"source", "type", "titre", "extrait", "lien", "date_publication"}


def articles_fixture():
    return parser_flux(FIXTURE.read_bytes(), SOURCE)


def test_sources_csv_contient_4_pqr_et_4_pqn():
    sources = charger_sources("sources.csv")
    types = [s["type"] for s in sources]
    assert types.count("PQR") >= 4
    assert types.count("PQN") >= 4
    assert all(s["url"].startswith("http") for s in sources)


def test_articles_sans_titre_ignores():
    liens = [a["lien"] for a in articles_fixture()]
    assert len(liens) == 3
    assert "https://exemple.fr/sans-titre" not in liens


def test_uniquement_les_champs_autorises():
    for article in articles_fixture():
        assert set(article) == CHAMPS_AUTORISES  # pas d'auteur, pas de texte complet


def test_cdata_et_html_nettoyes():
    premier = articles_fixture()[0]
    assert premier["titre"] == "Réforme des retraites : le débat reprend à l'Assemblée"
    assert "<" not in premier["extrait"]
    assert premier["extrait"] == "Les députés reprennent l’examen du texte ce lundi."


def test_date_convertie_en_utc():
    premier = articles_fixture()[0]
    assert premier["date_publication"] == "2026-11-30T07:47:41+00:00"  # 08:47 +01:00


def test_article_sans_date_garde_none():
    sans_date = articles_fixture()[2]
    assert sans_date["date_publication"] is None


def test_nettoyer_texte_vide():
    assert nettoyer_texte(None) == ""
    assert nettoyer_texte("  <br/>  ") == ""


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_collecte_ok_avec_faux_serveur():
    client = _client(lambda req: httpx.Response(200, content=FIXTURE.read_bytes()))
    resultat = collecter_source(SOURCE, client)
    assert resultat["statut_http"] == 200
    assert resultat["erreur"] is None
    assert resultat["nb_articles"] == 3


def test_user_agent_identifie():
    vus = {}

    def handler(req):
        vus["ua"] = req.headers["user-agent"]
        return httpx.Response(200, content=FIXTURE.read_bytes())

    collecter_source(SOURCE, _client(handler))
    assert vus["ua"].startswith("LaGazetteBot")


def test_source_bloquee_ne_plante_pas():
    resultat = collecter_source(SOURCE, _client(lambda req: httpx.Response(403)))
    assert resultat["statut_http"] == 403
    assert resultat["erreur"] == "HTTP 403"
    assert resultat["articles"] == []


def test_erreur_reseau_ne_plante_pas():
    def handler(req):
        raise httpx.ConnectError("pas de réseau")

    resultat = collecter_source(SOURCE, _client(handler))
    assert resultat["statut_http"] is None
    assert "ConnectError" in resultat["erreur"]
