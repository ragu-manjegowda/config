import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path


class MailPolicyTests(unittest.TestCase):
    def test_arch_profile_includes_oauth_and_resolver_access(self):
        packaged = Path("/etc/apparmor.d")
        override = (
            Path(__file__).resolve().parents[2]
            / "misc/etc/apparmor.d/local/mbsync"
        )
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            for name in ("abi", "abstractions", "tunables"):
                (base / name).symlink_to(packaged / name)
            (base / "local").mkdir()
            shutil.copyfile(override, base / "local/mbsync")
            shutil.copyfile(packaged / "mbsync", base / "mbsync")
            parser = ["apparmor_parser", "-K", "-b", str(base)]

            def parse(*flags):
                return subprocess.check_output(
                    [*parser, *flags, str(base / "mbsync")], text=True
                )

            parse("-Q")
            self.assertIn("mbsync//neomutt-oauth", parse("-N").splitlines())
            parent, child = parse("-p").split("profile neomutt-oauth {", 1)
            for policy in (parent, child):
                self.assertRegex(
                    policy,
                    r"@\{run\}/systemd/resolve/io\.systemd\.Resolve\s+rw,",
                )


if __name__ == "__main__":
    unittest.main()
