import subprocess
import sys
import unittest
from pathlib import Path

RENDER = Path(__file__).resolve().parents[1] / "login-keymap.py"


class LoginKeymapTests(unittest.TestCase):
    def test_real_console_tables_without_opening_a_tty(self):
        overlay = subprocess.check_output([sys.executable, RENDER])
        subprocess.run(
            ["loadkeys", "--unicode", "--bkeymap", "us", "-"],
            input=overlay, stdout=subprocess.DEVNULL, check=True,
        )
        dump = subprocess.check_output(
            ["loadkeys", "--unicode", "--tkeymap=8", "us", "-"], input=overlay
        ).decode("latin-1")
        entries = {}
        for line in dump.splitlines():
            words = line.split()
            if len(words) >= 5 and words[-4] == "keycode":
                entries[int(words[-3]), frozenset(words[:-4])] = words[-1]

        for code, modifiers, expected in (
            (18, "plain", "+e"), (18, "shiftl", "+f"),
            (18, "shift shiftl", "F"), (18, "control shiftl", "Control_f"),
            (20, "shiftl", "+b"), (44, "shiftl", "+x"), (48, "shiftl", "+z"),
            (64, "plain", "ShiftL_Lock"), (64, "shiftl", "ShiftL_Lock"),
            (64, "alt shiftl", "Console_6"), (64, "control alt", "Console_6"),
            (28, "shiftl", "Return"), (14, "shiftl", "Delete"),
            (58, "shiftl", "Caps_Lock"), (42, "shiftl", "Shift"),
            (2, "shift shiftl", "exclam"), (61, "shiftl", "F3"),
        ):
            with self.subTest(code=code, modifiers=modifiers):
                self.assertEqual(entries[code, frozenset(modifiers.split())], expected)


if __name__ == "__main__":
    unittest.main()
