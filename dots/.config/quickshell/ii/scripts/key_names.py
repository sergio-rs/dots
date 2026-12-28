#!/usr/bin/env python3
"""key_names.py KEYCODE...: what each key bound by its place ("code:36") is called on the keyboard layout Hyprland runs,
as {"36": "Return"} in JSON, a letter in capitals. A code that is no key of it is left out."""
import json
import re
import subprocess
import sys

from keyboard_layouts import compiled


def main(codes):
    said = subprocess.run(["hyprctl", "-j", "--batch", "getoption input:kb_layout ; getoption input:kb_variant"], capture_output=True, text=True).stdout
    # The first of several layouts: the one it starts on
    options = [option.split(",")[0].replace("[[EMPTY]]", "") for option in re.findall(r'"str":\s*"([^"]*)"', said)]
    keymap = compiled(*options) if len(options) == 2 else compiled("us", "")
    places = {code: place for place, code in re.findall(r"^\s*<([^>]+)>\s*=\s*(\d+);", keymap, re.M)}
    symbols = dict(re.findall(r"key <([^>]+)>\s*\{[^}]*?\[\s+([^\s,\]]+)", keymap))
    found = {code: symbols[places[code]] for code in codes if places.get(code) in symbols}
    print(json.dumps({code: name[0].upper() + name[1:] for code, name in found.items()}))


if __name__ == "__main__":
    main(sys.argv[1:])
