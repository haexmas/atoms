"""Schema check for this molecule's manifest.json (T007, FR-001).

Validates the molecule's manifest against spaex Spec 014's canonical
``molecule-manifest.v4.schema.json`` using the repo's existing ``jsonschema``
dependency, without pulling in any spaex CLI machinery.
"""

from __future__ import annotations

import json
from pathlib import Path

import jsonschema

_ATOM_DIR = Path(__file__).resolve().parent.parent
_MOLECULE_MANIFEST = _ATOM_DIR / "manifest.json"
_PUBLISHER_MANIFEST = _ATOM_DIR.parent / "manifest.json"
_SCHEMA = Path(__file__).resolve().parent / "molecule-manifest.v4.schema.json"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_manifest_conforms_to_v4_schema() -> None:
    schema = _load_json(_SCHEMA)
    manifest = _load_json(_MOLECULE_MANIFEST)
    jsonschema.validate(instance=manifest, schema=schema)


def test_manifest_declares_expected_identity() -> None:
    manifest = _load_json(_MOLECULE_MANIFEST)
    assert manifest["id"] == "com.github.haexmas.atoms.graphify-first-authoring"
    assert manifest["spaex_version"] == "4"
    assert manifest["atoms"]["behavior"] == ["constitution.md", "context-map.md"]
    assert manifest["install_hook"] == {
        "interpreter": "python3",
        "script": "install.py",
        "on_failure": "warn",
    }
    assert manifest["version"] == "1.7.1"
    publisher = _load_json(_PUBLISHER_MANIFEST)
    publisher_entry = publisher["molecules"][manifest["id"]]
    assert publisher_entry["path"] == "graphify-first-authoring"
    assert "version" not in publisher_entry


def test_contributed_constitution_file_exists() -> None:
    manifest = _load_json(_MOLECULE_MANIFEST)
    for rel in manifest["atoms"]["behavior"]:
        assert (_MOLECULE_MANIFEST.parent / rel).is_file()


def test_behavior_fragment_has_required_header() -> None:
    expected_headers = {
        "constitution.md": "---\nid: graphify-first-authoring\n"
        "kind: constitution_fragment\n"
        "atom_source: graphify-first-authoring\n",
        "context-map.md": "---\nid: graphify-context-map\n"
        "kind: constitution_fragment\n"
        "atom_source: graphify-context-map\n",
    }
    for filename, header in expected_headers.items():
        fragment = (_MOLECULE_MANIFEST.parent / filename).read_text(
            encoding="utf-8"
        )
        assert fragment.startswith(header)

    context_map = (_MOLECULE_MANIFEST.parent / "context-map.md").read_text(
        encoding="utf-8"
    )
    assert "It\nanswers **structural questions** and does not answer **literal questions**" in context_map
    assert "For a literal question, the agent SHOULD search the text directly" in context_map
    assert "before a raw `grep`/`rg` search" in context_map
    assert "local one-file edit at a symbol whose location" in context_map
