"""Helpers shared by tests for the four projects that all use ``app``."""

from __future__ import annotations

import sys
from contextlib import contextmanager
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def clear_app_package() -> None:
    """Remove one project's ``app`` modules before importing another project."""
    for module_name in list(sys.modules):
        if module_name == "app" or module_name.startswith("app."):
            del sys.modules[module_name]


@contextmanager
def project_imports(project_dir: str):
    """Temporarily resolve ``import app`` against exactly one project folder."""
    project_path = ROOT / project_dir
    clear_app_package()
    sys.path.insert(0, str(project_path))
    try:
        yield
    finally:
        sys.path.remove(str(project_path))
        clear_app_package()
