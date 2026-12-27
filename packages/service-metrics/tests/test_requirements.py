"""NFR-POR-01: every service's image installs what the service imports.

The tests share one environment with every library in it, so a package missing from one
service's ``requirements.txt`` shows only when its container starts. This finds it earlier.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

SERVICES = Path(__file__).resolve().parents[3] / "services"
DISTRIBUTION = {"jwt": "pyjwt", "sklearn": "scikit-learn"}  # import name -> package name
OWN = {"care_events", "pathway_core", "service_metrics"}  # copied into the images by the Dockerfiles
WITH_FASTAPI = {"pydantic", "starlette"}


def imported(package: Path) -> set[str]:
    """Top-level names of every absolute import in the package."""
    names: set[str] = set()
    for file in package.rglob("*.py"):
        for node in ast.walk(ast.parse(file.read_text())):
            if isinstance(node, ast.Import):
                names |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names.add(node.module.split(".")[0])
    return names


@pytest.mark.parametrize("service", sorted(p.parent.name for p in SERVICES.glob("*/requirements.txt")))
def test_nfr_por01_requirements_cover_every_import(service: str) -> None:
    root = SERVICES / service
    text = (root / "requirements.txt").read_text().lower()
    listed = set(re.findall(r"^([a-z0-9][a-z0-9_-]*)", text, re.MULTILINE))
    needed = imported(root / service) - set(sys.stdlib_module_names) - OWN - WITH_FASTAPI - {service}
    assert {DISTRIBUTION.get(n, n) for n in needed} <= listed

    own = {n.replace("_", "-") for n in imported(root / service) & OWN}
    dockerfile = (root / "Dockerfile").read_text()
    assert all(f"packages/{n} " in dockerfile for n in own)
