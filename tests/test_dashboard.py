"""Ouvre chaque vue du dashboard et vérifie l'absence d'erreur."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "dashboard/app.py")
sys.path.insert(0, str(ROOT / "dashboard"))
VIEWS = ["Vue d'ensemble", "MongoDB", "Neo4j", "Réseau d'un aéroport", "Itinéraire", "Ponctualité", "Analyse croisée"]


def open_view(view):
    from streamlit.testing.v1 import AppTest

    app = AppTest.from_file(APP, default_timeout=60).run()
    if any("Connexion impossible" in e.value for e in app.error):
        pytest.skip("bases indisponibles")
    return app.radio[0].set_value(view).run()


def assert_clean(app):
    assert not app.exception and not app.error and not app.warning


@pytest.mark.parametrize("view", VIEWS)
def test_view_renders(view):
    assert_clean(open_view(view))


def test_every_analysis_can_be_selected():
    for view in ("MongoDB", "Neo4j"):
        app = open_view(view)
        for option in app.selectbox[0].options:
            assert_clean(app.selectbox[0].set_value(option).run())


def test_unknown_airports_are_handled():
    app = open_view("Itinéraire")
    app.text_input[1].set_value("???").run()
    assert not app.exception and not app.error
    app = open_view("Réseau d'un aéroport")
    app.text_input[0].set_value("").run()
    assert not app.exception and not app.error
