
"""Tests unitaires du cache des embeddings."""

import pytest

from src.stockage.embeddings import (
    charger_embeddings_cache,
    enregistrer_embeddings,
    valider_hash_contenu,
    valider_vecteur,
)


def test_vecteur_valide():
    vecteur = [0.1] * 384

    resultat = valider_vecteur(vecteur)

    assert len(resultat) == 384
    assert resultat == vecteur


def test_conversion_vecteur():
    resultat = valider_vecteur([1] * 384)

    assert isinstance(resultat[0], float)


@pytest.mark.parametrize("dimension", [0, 10, 383, 385])
def test_dimension_invalide(dimension):
    with pytest.raises(ValueError):
        valider_vecteur([0.1] * dimension)


@pytest.mark.parametrize(
    "valeur",
    [float("nan"), float("inf"), float("-inf")],
)
def test_valeur_non_finie(valeur):
    vecteur = [0.1] * 384
    vecteur[0] = valeur

    with pytest.raises(ValueError):
        valider_vecteur(vecteur)


def test_hash_valide():
    valider_hash_contenu("a" * 64)


@pytest.mark.parametrize(
    "hash_invalide",
    ["", "abc", "g" * 64, "a" * 65],
)
def test_hash_invalide(hash_invalide):
    with pytest.raises(ValueError):
        valider_hash_contenu(hash_invalide)


def test_chargement_cache_vide():
    assert charger_embeddings_cache(
        [], "modele-test", "revision-test"
    ) == {}


def test_enregistrement_vide():
    assert enregistrer_embeddings(
        [], "modele-test", "revision-test"
    ) == 0
