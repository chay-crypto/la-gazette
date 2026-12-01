"""Un test par fonction de normalisation."""

from datetime import UTC, datetime

from src.nettoyage.normalisation import (
    EXTRAIT_MAX,
    a_encodage_casse,
    borner_extrait,
    date_utc,
    decoder_entites,
    nettoyer_texte,
    normaliser_article,
    normaliser_espaces,
    normaliser_unicode,
    reparer_encodage,
    retirer_html,
    titre_comparable,
)


def test_retirer_html():
    assert retirer_html("<p>Les <b>pompiers</b></p>").split() == ["Les", "pompiers"]
    assert retirer_html(None) == ""


def test_decoder_entites():
    assert decoder_entites("Tom &amp; Jerry l&#8217;été") == "Tom & Jerry l’été"
    assert decoder_entites("a&nbsp;b") == "a b"


def test_reparer_encodage():
    assert a_encodage_casse("RÃ©forme")
    assert reparer_encodage("RÃ©forme des dÃ©putÃ©s") == "Réforme des députés"
    assert reparer_encodage("lâ€™examen") == "l’examen"
    assert reparer_encodage("Déjà correct") == "Déjà correct"


def test_normaliser_espaces():
    assert normaliser_espaces("  un\n\tdeux   trois ") == "un deux trois"


def test_normaliser_unicode():
    decompose = "éte"  # « été » écrit avec un accent combinant
    assert normaliser_unicode(decompose) == "éte"


def test_borner_extrait():
    court = "Texte court."
    assert borner_extrait(court) == court
    long = "mot " * 200
    borne = borner_extrait(long)
    assert len(borne) <= EXTRAIT_MAX + 1
    assert borne.endswith("…") and not borne.endswith(" …")


def test_date_utc():
    assert date_utc("2026-11-30T08:47:41+01:00") == datetime(
        2026, 11, 30, 7, 47, 41, tzinfo=UTC
    )
    assert date_utc("2026-11-30T08:00:00") == datetime(2026, 11, 30, 8, 0, tzinfo=UTC)
    assert date_utc(None) is None
    assert date_utc("pas une date") is None


def test_nettoyer_texte_enchaine_tout():
    assert (
        nettoyer_texte("<p>Les dÃ©putÃ©s &amp;\n  votent</p>") == "Les députés & votent"
    )


def test_titre_comparable():
    assert (
        titre_comparable("Procès : l'arrêt est rendu !") == "proces l arret est rendu"
    )


def test_normaliser_article():
    brut = {
        "id": "x",
        "source": "Midi Libre",
        "lien": " https://m.fr/a ",
        "titre": "<b>Inondations</b> &amp; alerte",
        "resume": "<p>Texte</p>",
        "publie_le": "2026-11-30T08:00:00+01:00",
        "recupere_le": "2026-11-30T09:00:00+00:00",
        "rubrique": None,
        "payload": {},
    }
    a = normaliser_article(brut)
    assert a["titre"] == "Inondations & alerte"
    assert a["extrait"] == "Texte"
    assert a["lien"] == "https://m.fr/a"
    assert a["publie_le"] == datetime(2026, 11, 30, 7, 0, tzinfo=UTC)
    assert a["titre_normalise"] == "inondations alerte"
