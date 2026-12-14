#!/usr/bin/env python3
"""Check the user-owned Awesome session without starting a desktop."""

import fcntl
import os
import pty
import select
import shlex
import shutil
import signal
import struct
import subprocess
import tempfile
import termios
import time
import tomllib
import unittest
from pathlib import Path

CHECK = Path(__file__).resolve().parents[2] / "check-awesome-session.sh"
LAUNCHER = (
    Path(__file__).resolve().parents[3]
    / "misc/usr/local/libexec/awesome-session"
)
SESSION = (
    Path(__file__).resolve().parents[4]
    / ".local/share/xsessions/awesome.desktop"
)
GREETER = Path(__file__).resolve().parents[3] / "misc/etc/greetd/config.toml"


class DesktopSessionTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="desktop session ")
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.source = (
            self.home / ".config/misc/usr/local/libexec/awesome-session"
        )
        self.launcher = self.home / ".local/bin/awesome-session"
        self.session = self.home / ".local/share/xsessions/awesome.desktop"
        self.configuration = self.home / ".config/awesome/rc.lua"
        self.awesome = self.home / ".local/bin/awesome"
        for destination in (
            self.source,
            self.launcher,
            self.session,
            self.configuration,
        ):
            destination.parent.mkdir(parents=True, exist_ok=True)
        self.source.write_text("#!/usr/bin/env bash\nexit 0\n")
        self.source.chmod(0o755)
        self.launcher.symlink_to(
            "../../.config/misc/usr/local/libexec/awesome-session"
        )
        self.session.write_text(SESSION.read_text())
        self.configuration.touch()
        self.awesome.write_text(
            '#!/bin/bash\n[[ "$1" == -k && "$2" == -c && -f "$3" ]]\n'
        )
        self.awesome.chmod(0o755)
        self.environment = dict(
            os.environ,
            HOME=str(self.home),
            PATH=f"{self.awesome.parent}:/usr/bin:/bin",
        )

    def check(self):
        return subprocess.run(
            ["/bin/bash", str(CHECK)],
            env=self.environment,
            text=True,
            capture_output=True,
        )

    def assert_failure(self, message):
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(message, result.stderr)

    def test_valid_session(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_absolute_session_for_current_account(self):
        self.session.write_text(
            f"[Desktop Entry]\nExec={self.launcher}\nTryExec={self.launcher}\n"
        )
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_reject_compound_command_broken_by_startx(self):
        self.session.write_text(
            self.session.read_text().replace(
                'Exec=/usr/bin/sh -c "~/.local/bin/awesome-session"',
                'Exec=/usr/bin/sh -c "exec ~/.local/bin/awesome-session"',
            )
        )
        self.assert_failure("Exec must point to")

    def test_portable_entry_launches_authenticated_users_home(self):
        self.prepare_launcher()
        command = next(
            line.removeprefix("Exec=")
            for line in self.session.read_text().splitlines()
            if line.startswith("Exec=")
        )
        result = subprocess.run(
            shlex.split(command),
            cwd="/",
            env=self.environment,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.arguments.read_text().splitlines(),
            ["x11", "/usr/bin/env", str(self.launcher), "--"],
        )

    def test_greeter_defaults_to_authenticated_users_awesome_launcher(self):
        self.prepare_launcher()
        greeter = shlex.split(
            tomllib.loads(GREETER.read_text())["default_session"]["command"]
        )
        self.assertNotIn("--remember-session", greeter)
        self.assertNotIn("--remember-user-session", greeter)
        self.assertIn(
            "/etc/greetd/sessions",
            greeter[greeter.index("--sessions") + 1].split(":"),
        )
        subprocess.run(
            shlex.split(greeter[greeter.index("--cmd") + 1]),
            cwd="/",
            env=self.environment,
            check=True,
            capture_output=True,
        )
        self.assertEqual(
            self.arguments.read_text().splitlines(),
            ["x11", "/usr/bin/env", str(self.launcher), "--"],
        )

    def test_missing_launcher(self):
        self.launcher.unlink()
        self.assert_failure("launcher is missing")

    @unittest.skipUnless(shutil.which("tuigreet"), "tuigreet is not installed")
    def test_stock_f3_menu_lists_terminal_and_awesome(self):
        args = shlex.split(
            tomllib.loads(GREETER.read_text())["default_session"]["command"]
        )
        args[args.index("--cmd") + 1] = "fixture-default"
        paths = args.index("--sessions") + 1
        args[paths] = ":".join(
            str(
                GREETER.parent / "sessions"
                if path == "/etc/greetd/sessions"
                else self.home / "empty"
            )
            for path in args[paths].split(":")
        )
        paths = args.index("--xsessions") + 1
        self.assertEqual(
            Path(args[paths]).parts[-3:], (".local", "share", "xsessions")
        )
        args[paths] = str(self.session.parent)
        pid, master = pty.fork()
        if pid == 0:
            try:
                fcntl.ioctl(
                    0, termios.TIOCSWINSZ, struct.pack("HHHH", 36, 110, 0, 0)
                )
                os.execvpe(
                    args[0],
                    [*args, "--no-config", "--mock"],
                    self.environment
                    | {"TERM": "xterm-256color", "LC_ALL": "C"},
                )
            finally:
                os._exit(1)

        def wait_for(*labels):
            output = bytearray()
            deadline = time.monotonic() + 5
            while not all(label in output for label in labels):
                remaining = deadline - time.monotonic()
                if (
                    remaining <= 0
                    or not select.select([master], [], [], remaining)[0]
                ):
                    self.fail(f"tuigreet did not display {labels!r}")
                output.extend(os.read(master, 65536))

        try:
            wait_for(b"Username")
            os.write(master, b"\x1bOR")
            wait_for(b"Terminal (zsh)", b"awesome")
        finally:
            os.kill(pid, signal.SIGTERM)
            os.close(master)
            os.waitpid(pid, 0)

    @unittest.skipUnless(
        Path("/usr/bin/startx").is_file(), "xorg-xinit is not installed"
    )
    def test_greetd_wrapper_through_real_startx(self):
        self.source.write_text(LAUNCHER.read_text())
        self.environment.pop("DISPLAY", None)
        self.environment.pop("XINITRC", None)
        self.environment.pop("XSERVERRC", None)
        self.environment["XAUTHORITY"] = str(self.home / ".Xauthority")
        marker = self.home / "profile-reached"
        self.environment["SESSION_TEST_ARGS"] = str(marker)
        (self.home / ".profile").write_text(
            'printf "reached\\n" > "$SESSION_TEST_ARGS"\nexit 23\n'
        )
        for name in ("xauth", "deallocvt"):
            stub = self.awesome.parent / name
            stub.write_text("#!/bin/sh\nexit 0\n")
            stub.chmod(0o755)
        xinit = self.awesome.parent / "xinit"
        xinit.write_text(
            "#!/bin/bash\nclient=()\n"
            'while [[ "$#" -gt 0 && "$1" != -- ]]; do\n'
            '    client+=("$1")\n    shift\ndone\n'
            'export DISPLAY=:99\nexec "${client[@]}"\n'
        )
        xinit.chmod(0o755)
        greeter = shlex.split(
            tomllib.loads(GREETER.read_text())["default_session"]["command"]
        )
        wrapper = greeter[greeter.index("--xsession-wrapper") + 1]
        command = next(
            line.removeprefix("Exec=")
            for line in self.session.read_text().splitlines()
            if line.startswith("Exec=")
        )
        result = subprocess.run(
            ["/usr/bin/sh", "-c", f"{wrapper} {command}"],
            cwd="/",
            env=self.environment,
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 23, result.stderr)
        self.assertEqual(marker.read_text(), "reached\n")

    def test_nonexecutable_source(self):
        self.source.chmod(0o644)
        self.assert_failure("not executable")

    def test_stale_launcher_copy(self):
        self.launcher.unlink()
        self.launcher.write_text(self.source.read_text())
        self.launcher.chmod(0o755)
        self.assert_failure("does not link to the maintained copy")

    def test_wrong_session_paths(self):
        for key in ("Exec", "TryExec"):
            for stale in (
                "/usr/local/libexec/awesome-session",
                "/home/ragu/.local/bin/awesome-session",
            ):
                with self.subTest(key=key, stale=stale):
                    self.session.write_text(
                        f"[Desktop Entry]\nExec={self.launcher}\nTryExec={self.launcher}\n".replace(
                            f"{key}={self.launcher}", f"{key}={stale}"
                        )
                    )
                    self.assert_failure(f"{key} must point to")

    def test_invalid_launcher_syntax(self):
        self.source.write_text("if then\n")
        self.assert_failure("invalid shell syntax")

    def test_missing_session(self):
        self.session.unlink()
        self.assert_failure("session entry is missing")

    def test_missing_configuration(self):
        self.configuration.unlink()
        self.assert_failure("configuration is missing")

    def test_invalid_configuration(self):
        self.awesome.write_text("#!/bin/bash\nexit 1\n")
        self.assert_failure("configuration validation failed")

    def prepare_launcher(self):
        self.source.write_text(LAUNCHER.read_text())
        self.arguments = self.home / "session-arguments"
        self.environment["SESSION_TEST_ARGS"] = str(self.arguments)
        self.environment.pop("DISPLAY", None)
        self.startx = self.home / ".local/bin/startx"
        self.startx.write_text(
            '#!/bin/bash\nprintf "%s\\n" "$XDG_SESSION_TYPE" "$@" > "$SESSION_TEST_ARGS"\n'
        )
        self.startx.chmod(0o755)

    def test_freeform_command_starts_x_without_display(self):
        self.prepare_launcher()
        (self.home / ".profile").write_text("exit 23\n")
        result = subprocess.run(
            [str(self.launcher)],
            env=self.environment,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            self.arguments.read_text().splitlines(),
            ["x11", "/usr/bin/env", str(self.launcher), "--"],
        )

    def test_x11_wrapper_does_not_start_nested_x_server(self):
        self.prepare_launcher()
        self.environment["DISPLAY"] = ":42"
        (self.home / ".profile").write_text("exit 23\n")
        result = subprocess.run(
            [str(self.launcher)],
            env=self.environment,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 23, result.stderr)
        self.assertFalse(self.arguments.exists())

    def test_startx_failure_is_propagated(self):
        self.prepare_launcher()
        self.startx.write_text("#!/bin/bash\nexit 17\n")
        result = subprocess.run(
            [str(self.launcher)],
            env=self.environment,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 17, result.stderr)


if __name__ == "__main__":
    unittest.main()
