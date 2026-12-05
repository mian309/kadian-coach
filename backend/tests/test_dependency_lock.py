"""Catch silent resolver drift even when upstream changes happen to pass API tests."""
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def pins(path):
    result = {}
    for line in path.read_text(encoding='utf-8').splitlines():
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        requirement = Requirement(line)
        result[canonicalize_name(requirement.name)] = str(requirement.specifier)
    return result


def test_installed_shared_dependencies_match_validated_locks():
    root = Path(__file__).resolve().parents[2]
    local = pins(root / 'backend/requirements-lock.txt')
    server_path = root / 'deploy/requirements-server-lock.txt'
    # Docker copies only backend/ and uses the local profile.
    server = pins(server_path) if server_path.exists() else local
    # OCR/NumPy profiles intentionally differ. Check their common runtime pins,
    # including transitive Starlette, Pydantic and OpenTelemetry dependencies.
    mismatches = []
    for name, constraint in local.items():
        if server.get(name) != constraint:
            continue
        try:
            installed = version(name)
        except PackageNotFoundError:
            continue  # Optional OCR packages need not be installed.
        if not Requirement(name + constraint).specifier.contains(installed):
            mismatches.append(f'{name}=={installed}, expected {constraint}')
    assert not mismatches, 'Reinstall the project requirements: ' + '; '.join(mismatches)
