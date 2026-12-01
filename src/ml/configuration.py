"""Lecture de config/clustering.yaml."""

from __future__ import annotations

from pathlib import Path

import yaml

CHEMIN_PAR_DEFAUT = Path(__file__).resolve().parents[2] / "config" / "clustering.yaml"


def charger_configuration(chemin: str | Path = CHEMIN_PAR_DEFAUT) -> dict:
    """Renvoie la configuration du regroupement sous forme de dictionnaire."""
    return yaml.safe_load(Path(chemin).read_text(encoding="utf-8"))
