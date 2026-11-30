"""Tests demandés par le TD 3 : « deux passages, zéro doublon » et « source en panne »."""

import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx
import pytest

from src.collecte.collecteur import collecter_et_stocker, collecter_tout
from src.collecte.rss import ERREUR_TRANSITOIRE, NON_MODIFIE, OK

RSS = (Path(__file__).parent / "fixtures" / "flux_exemple.xml").read_bytes()
SOURCE = {
    "nom": "Journal d'exemple",
    "type": "PQN",
    "url_flux": "https://exemple.fr/rss",
}


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_deux_passages_zero_doublon(tmp_path):
    client = _client(lambda req: httpx.Response(200, content=RSS))

    premier = collecter_et_stocker(SOURCE, tmp_path, client)
    second = collecter_et_stocker(SOURCE, tmp_path, client)

    # 1er passage : 5 reçus, 5 écrits ; 2e passage : 5 reçus, 0 écrit, 5 ignorés
    assert premier["items_ecrits"] == 5 and premier["items_ignores"] == 0
    assert second["items_recus"] == 5
    assert second["items_ecrits"] == 0 and second["items_ignores"] == 5
    assert premier["items_sans_lien"] == 1
    assert len(list(tmp_path.rglob("*.json"))) == 5


def test_second_passage_avec_etag_ne_retelecharge_pas(tmp_path):
    def handler(req):
        if req.headers.get("if-none-match") == '"v1"':
            return httpx.Response(304)
        return httpx.Response(200, content=RSS, headers={"ETag": '"v1"'})

    client = _client(handler)
    premier = collecter_et_stocker(SOURCE, tmp_path, client)
    second = collecter_et_stocker({**SOURCE, "etag": premier["etag"]}, tmp_path, client)

    assert premier["statut"] == OK
    assert second["statut"] == NON_MODIFIE
    assert second["items_recus"] == 0 and second["erreur"] is None
    assert len(list(tmp_path.rglob("*.json"))) == 5


def test_bilan_contient_les_compteurs(tmp_path):
    bilan = collecter_et_stocker(
        SOURCE, tmp_path, _client(lambda req: httpx.Response(200, content=RSS))
    )
    for cle in (
        "source",
        "statut",
        "items_recus",
        "items_ecrits",
        "items_ignores",
        "items_sans_lien",
        "duree_ms",
    ):
        assert cle in bilan
    assert bilan["duree_ms"] >= 0


class _ServeurLocal(BaseHTTPRequestHandler):
    """Serveur HTTP local : /ok sert un flux valide, toute autre adresse renvoie 503."""

    def do_GET(self):  # nom de méthode imposé par http.server
        if self.path == "/ok":
            self.send_response(200)
            self.send_header("Content-Type", "application/rss+xml")
            self.end_headers()
            self.wfile.write(RSS)
        else:
            self.send_response(503)
            self.end_headers()

    def log_message(self, *args):  # silence dans la sortie des tests
        pass


@pytest.fixture
def serveur_local():
    serveur = HTTPServer(("127.0.0.1", 0), _ServeurLocal)
    fil = threading.Thread(target=serveur.serve_forever, daemon=True)
    fil.start()
    yield f"http://127.0.0.1:{serveur.server_address[1]}"
    serveur.shutdown()
    serveur.server_close()


def test_source_en_panne_503(tmp_path, serveur_local):
    bilan = collecter_et_stocker(
        {"nom": "Source en panne", "type": "PQR", "url_flux": f"{serveur_local}/panne"},
        tmp_path,
    )
    assert bilan["statut_http"] == 503
    assert bilan["statut"] == ERREUR_TRANSITOIRE
    assert bilan["erreur"] == "HTTP 503"
    assert bilan["items_ecrits"] == 0


def test_source_en_panne_ne_bloque_pas_les_autres(tmp_path, serveur_local):
    sources = [
        {"nom": "Source en panne", "type": "PQR", "url_flux": f"{serveur_local}/panne"},
        {"nom": "Source saine", "type": "PQN", "url_flux": f"{serveur_local}/ok"},
    ]
    bilan = collecter_tout(sources, tmp_path)
    panne, saine = bilan["details"]

    assert panne["statut"] == ERREUR_TRANSITOIRE
    assert saine["statut"] == OK and saine["items_ecrits"] == 5
    assert bilan["sources_en_erreur"] == 1
    assert bilan["items_ecrits"] == 5
