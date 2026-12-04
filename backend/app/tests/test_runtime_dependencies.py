"""Regression tests for dependencies required by the production runtime."""

import re
import tomllib
from importlib.metadata import version
from pathlib import Path

import greenlet
from sqlalchemy.util.concurrency import greenlet_spawn


def test_greenlet_is_a_runtime_dependency_for_sqlalchemy_async() -> None:
    project_file = Path(__file__).resolve().parents[2] / "pyproject.toml"
    project = tomllib.loads(project_file.read_text(encoding="utf-8"))
    runtime_dependencies = project["project"]["dependencies"]

    assert any(re.match(r"^greenlet(?:[<>=!~ ]|$)", dep) for dep in runtime_dependencies)
    assert callable(greenlet.getcurrent)
    assert callable(greenlet_spawn)


def test_redis_py_version_meets_kombu_redis_transport_minimum() -> None:
    installed_version = tuple(int(part) for part in version("redis").split(".")[:3])

    assert installed_version >= (6, 1, 0)
