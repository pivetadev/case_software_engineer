from pathlib import Path

import yaml
from openapi_spec_validator import validate


def test_openapi_valid():
    path = Path(__file__).resolve().parents[1] / "docs" / "openapi.yaml"
    with open(path, "r", encoding="utf-8") as f:
        spec = yaml.safe_load(f)
    validate(spec)


def test_paths_required():
    path = Path(__file__).resolve().parents[1] / "docs" / "openapi.yaml"
    with open(path, "r", encoding="utf-8") as f:
        spec = yaml.safe_load(f)
    paths = spec.get("paths", {})
    assert "/sobreviventes" in paths
    assert "/sobreviventes/{id}" in paths
    assert "get" in paths["/sobreviventes"]
    assert "post" in paths["/sobreviventes"]
    assert "get" in paths["/sobreviventes/{id}"]
    assert "delete" in paths["/sobreviventes/{id}"]
