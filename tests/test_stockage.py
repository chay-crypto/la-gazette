import json
from datetime import datetime, timezone

from src.stockage.brut import sauver_brut, slug

QUAND = datetime(2026, 11, 30, 6, 0, 5, tzinfo=timezone.utc)
RESULTATS = [
    {
        "source": "L'Est Républicain",
        "statut_http": 200,
        "erreur": None,
        "articles": [{"titre": "Un titre", "lien": "https://x.fr/a"}],
    },
    {"source": "Le Monde", "statut_http": 403, "erreur": "HTTP 403", "articles": []},
]


def test_slug():
    assert slug("L'Est Républicain") == "l-est-republicain"
    assert slug("Le Dauphiné libéré") == "le-dauphine-libere"


def test_un_fichier_par_source_dans_le_bon_dossier(tmp_path):
    fichiers = sauver_brut(RESULTATS, base=tmp_path, quand=QUAND)
    assert [f.name for f in fichiers] == ["l-est-republicain.json", "le-monde.json"]
    assert fichiers[0].parent == tmp_path / "2026-11-30" / "060005"


def test_contenu_json_relisible(tmp_path):
    fichiers = sauver_brut(RESULTATS, base=tmp_path, quand=QUAND)
    contenu = json.loads(fichiers[0].read_text(encoding="utf-8"))
    assert contenu["source"] == "L'Est Républicain"
    assert contenu["articles"][0]["titre"] == "Un titre"


def test_source_en_echec_est_quand_meme_tracee(tmp_path):
    fichiers = sauver_brut(RESULTATS, base=tmp_path, quand=QUAND)
    contenu = json.loads(fichiers[1].read_text(encoding="utf-8"))
    assert contenu["erreur"] == "HTTP 403"
