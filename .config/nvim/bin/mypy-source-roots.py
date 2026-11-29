# -----------------------------------------------------------------------------
# -- Author       : Ragu Manjegowda
# -- Github       : @ragu-manjegowda
# -----------------------------------------------------------------------------

"""Expose setuptools package-dir mappings to mypy without running the build."""

import json
import sys
import tomllib
from pathlib import Path


def source_roots(project, aliases):
    with (project / "pyproject.toml").open("rb") as manifest:
        settings = tomllib.load(manifest)
    for key in ("tool", "setuptools", "package-dir"):
        settings = settings.get(key) if isinstance(settings, dict) else None
    if not isinstance(settings, dict):
        return []

    roots = []
    for package, directory in settings.items():
        if not isinstance(directory, str):
            continue
        source = (project / directory).resolve()
        if not source.is_dir():
            continue
        if not package:
            roots.append(str(source))
        elif package.isidentifier():
            aliases.mkdir(mode=0o700, exist_ok=True)
            (aliases / package).symlink_to(source, target_is_directory=True)
    return ([str(aliases)] if aliases.is_dir() else []) + roots


if __name__ == "__main__":
    print(json.dumps(source_roots(Path(sys.argv[1]), Path(sys.argv[2]))))
