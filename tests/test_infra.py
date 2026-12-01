from pathlib import Path

import feedparser
import httpx
import jinja2
import sklearn


def test_project_structure():
    root = Path(__file__).resolve().parents[1]

    assert (root / "src").is_dir()
    assert (root / "sources.csv").is_file()
    assert (root / "Dockerfile").is_file()
    assert (root / "docker-compose.yml").is_file()


def test_runtime_dependencies():
    assert callable(feedparser.parse)
    assert callable(httpx.get)
    assert callable(jinja2.Environment)
    assert sklearn.__version__