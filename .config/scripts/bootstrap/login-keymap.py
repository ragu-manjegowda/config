"""Render a Linux console overlay; the normal US tables stay untouched except for F6."""

import subprocess


def bindings(layout):
    output = subprocess.check_output(
        ["loadkeys", "--unicode", "--tkeymap=8", layout], encoding="latin-1"
    )
    keys = {}
    for line in output.splitlines():
        fields = line.split()
        if len(fields) >= 5 and fields[-4] == "keycode" and fields[-2] == "=":
            modifiers = tuple(name for name in fields[:-4] if name != "plain")
            keys[(int(fields[-3]), modifiers)] = fields[-1]
    if keys.get((64, ())) != "F6":
        raise ValueError(f"Missing plain F6 in {layout}")
    return keys


def main():
    alternate = bindings("us") | bindings("mod-dh-ansi-us")
    alternate[(64, ())] = "ShiftL_Lock"
    print("keymaps 16-31")
    print("plain keycode 64 = ShiftL_Lock")
    for (code, modifiers), symbol in alternate.items():
        if symbol != "VoidSymbol":
            print("shiftl", *modifiers, "keycode", code, "=", symbol)


if __name__ == "__main__":
    main()
