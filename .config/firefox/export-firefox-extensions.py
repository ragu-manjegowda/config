#!/usr/bin/env python3
"""Export exact installed extension versions for firefox-install-extensions.sh."""

from __future__ import annotations

import argparse
import configparser
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import urlopen

AMO_API = "https://addons.mozilla.org/api/v5/addons/addon"
AMO_XPI = re.compile(
    r"https://addons\.mozilla\.org/firefox/downloads/file/[0-9]+/[^/\s?#]+\.xpi"
)
MANIFEST_HEADER = (
    "# Firefox WebExtension manifest for ~/.config/scripts/firefox-install-extensions.sh\n"
    "# Exact versions exported from a Firefox profile.\n"
    "#\n"
)


def default_profile() -> Path:
    home = Path.home()
    if os.environ.get("FIREFOX_PROFILE_ROOT"):
        root = Path(os.environ["FIREFOX_PROFILE_ROOT"]).expanduser()
    elif sys.platform == "darwin":
        root = home / "Library" / "Application Support" / "Firefox"
    else:
        xdg = Path(os.environ.get("XDG_CONFIG_HOME") or home / ".config")
        root = xdg / "mozilla" / "firefox"
        if not (root / "profiles.ini").is_file():
            root = home / ".mozilla" / "firefox"

    profiles_ini = Path(
        os.environ.get("FIREFOX_PROFILES_INI") or root / "profiles.ini"
    ).expanduser()
    profiles = configparser.ConfigParser(interpolation=None)
    with profiles_ini.open(encoding="utf-8") as file:
        profiles.read_file(file)

    defaults = {
        profiles[section]["Default"]
        for section in profiles.sections()
        if section.startswith("Install") and profiles[section].get("Default")
    }
    if not defaults:
        defaults = {
            profiles[section]["Path"]
            for section in profiles.sections()
            if section.startswith("Profile") and profiles[section].get("Default") == "1"
        }
    if len(defaults) != 1:
        raise ValueError(
            "could not identify one default profile; pass --profile with the Profile Directory from about:support"
        )
    return profiles_ini.parent / defaults.pop()


def download_url(extension_id: str, version: str) -> str | None:
    endpoint = (
        f"{AMO_API}/{quote(extension_id, safe='')}/versions/v{quote(version, safe='')}/"
    )
    try:
        with urlopen(endpoint, timeout=15) as response:
            release = json.load(response)
    except HTTPError as error:
        if error.code in (404, 410):
            return None
        raise

    url = (release.get("file") or {}).get("url")
    if (
        release.get("version") == version
        and isinstance(url, str)
        and AMO_XPI.fullmatch(url)
    ):
        return url
    return None


def build_manifest(profile: Path) -> str:
    with (profile / "extensions.json").open(encoding="utf-8") as file:
        database = json.load(file)
    if not isinstance(database, dict) or not isinstance(database.get("addons"), list):
        raise TypeError(f"missing add-on records in {profile / 'extensions.json'}")

    extensions = [
        addon
        for addon in database["addons"]
        if addon.get("type") == "extension"
        and addon.get("location") == "app-profile"
        and not addon.get("pendingUninstall")
    ]
    lines, unavailable = [], []
    for addon in sorted(extensions, key=lambda item: item["id"].casefold()):
        extension_id, version = addon["id"], addon["version"]
        url = download_url(extension_id, version)
        if url is None:
            unavailable.append(f"{extension_id} {version}")
            continue
        name = (addon.get("defaultLocale") or {}).get("name") or extension_id
        lines.append(f"{url} {extension_id} # {' '.join(name.split())}\n")

    if unavailable:
        raise ValueError(
            "no exact Mozilla Add-ons download for " + ", ".join(unavailable)
        )
    return MANIFEST_HEADER + "".join(lines)


def write_manifest(path: Path, contents: str) -> None:
    destination = path.expanduser().resolve()
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=destination.parent, delete=False
    ) as file:
        temporary = Path(file.name)
        try:
            if destination.is_file():
                os.fchmod(file.fileno(), destination.stat().st_mode & 0o777)
            file.write(contents)
            file.close()
            temporary.replace(destination)
        finally:
            temporary.unlink(missing_ok=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--profile",
        type=Path,
        help="Firefox profile directory, with the default profile used if omitted",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(__file__).resolve().with_name("extensions.txt"),
        help="Write to this path (default: extensions.txt next to the script). Use - for stdout.",
    )
    args = parser.parse_args()

    try:
        path = args.profile or os.environ.get("FIREFOX_PROFILE_PATH")
        profile = Path(path).expanduser() if path else default_profile()
        manifest = build_manifest(profile)
        if args.output == Path("-"):
            sys.stdout.write(manifest)
        else:
            write_manifest(args.output, manifest)
    except (OSError, ValueError, TypeError, KeyError, configparser.Error) as error:
        print(f"Export failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
