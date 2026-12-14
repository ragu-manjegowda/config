import contextlib
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

CONFIG = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "exporter", CONFIG / "export-firefox-extensions.py"
)
EXPORTER = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(EXPORTER)
URL = "https://addons.mozilla.org/firefox/downloads/file/123/fixture-1.0.xpi"


class ExportTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        profile = self.root / "default"
        profile.mkdir()
        (self.root / "profiles.ini").write_text(
            "[InstallFixture]\nDefault=default\n"
        )
        addon = {
            "id": "fixture@test",
            "type": "extension",
            "version": "1.0",
            "location": "app-profile",
            "defaultLocale": {"name": "My Fixture"},
        }
        (profile / "extensions.json").write_text(
            json.dumps(
                {
                    "addons": [
                        addon,
                        dict(addon, location="app-builtin"),
                        dict(addon, pendingUninstall=True),
                    ]
                }
            )
        )
        self.output = self.root / "manifest"
        self.output.write_text("previous\n")

    def export(self, reply):
        with (
            patch.dict(
                os.environ,
                {"FIREFOX_PROFILE_ROOT": str(self.root)},
                clear=True,
            ),
            patch.object(
                sys, "argv", ["export", "--output", str(self.output)]
            ),
            patch.object(EXPORTER, "urlopen", side_effect=reply) as lookup,
            contextlib.redirect_stderr(io.StringIO()),
        ):
            status = EXPORTER.main()
            lookup.assert_called_once_with(
                f"{EXPORTER.AMO_API}/fixture%40test/versions/v1.0/", timeout=15
            )
            return status

    def test_default_profile_exports_only_installed_profile_extensions(self):
        response = {"version": "1.0", "file": {"url": URL}}
        self.assertEqual(
            self.export([io.BytesIO(json.dumps(response).encode())]), 0
        )
        self.assertEqual(
            self.output.read_text(),
            EXPORTER.MANIFEST_HEADER + f"{URL} fixture@test # My Fixture\n",
        )

    def test_missing_or_mismatched_release_preserves_manifest(self):
        for response in (
            HTTPError(URL, 404, "missing", {}, None),
            io.BytesIO(
                json.dumps({"version": "1.1", "file": {"url": URL}}).encode()
            ),
        ):
            with self.subTest(response=response):
                self.assertEqual(self.export([response]), 1)
                self.assertEqual(self.output.read_text(), "previous\n")

    def test_checked_in_manifest_has_unique_ids_and_exact_xpi_urls(self):
        ids = set()
        for line in (CONFIG / "extensions.txt").read_text().splitlines():
            if not line or line.startswith("#"):
                continue
            url, extension, description = line.split(maxsplit=2)
            self.assertIsNotNone(EXPORTER.AMO_XPI.fullmatch(url))
            self.assertTrue(description.startswith("# "))
            self.assertNotIn(extension, ids)
            ids.add(extension)
        self.assertTrue(ids)


if __name__ == "__main__":
    unittest.main()
