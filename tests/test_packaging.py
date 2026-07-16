from pathlib import Path
import tomllib


def test_setuptools_discovers_only_application_packages():
    config = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    discovery = config["tool"]["setuptools"]["packages"]["find"]

    assert discovery["include"] == [
        "offerte_site*",
        "sources*",
        "taxonomy*",
        "offers*",
        "ingestion*",
        "public*",
    ]
    assert discovery["exclude"] == ["tests*", "docs*", "tmp*"]
