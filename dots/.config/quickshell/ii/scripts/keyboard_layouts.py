#!/usr/bin/env python3
"""keyboard_layouts.py LANGUAGE [BASE_LST]: the keyboard layouts XKB knows, as [{"value", "name"}] in JSON, their names in
that language and in its order. The value is Hyprland's kb_layout, with ":" and kb_variant for a variant. Of the variants
only the one the desktop comes with is listed, and no layout that can't type a password in Latin letters and numbers: on
its own it would lock its user out. Those are for one's own Hyprland files. hypr/custom/general.lua asks the same of the
layout it applies."""
import gettext
import json
import re
import string
import subprocess
import sys
import unicodedata
from pathlib import Path

DEFAULT = ("us", "altgr-intl")


def layouts(lines):
    section = ""
    for line in lines:
        if line.startswith("!"):
            section = line[1:].strip()
        elif section == "layout" and line.strip():
            code, name = line.split(None, 1)
            if code != "custom":  # A layout of the user's own making, which most don't have
                yield code, name.strip()
        elif section == "variant" and line.strip():
            variant, name = line.split(None, 1)
            layout, _, name = name.partition(": ")
            if (layout, variant) == DEFAULT:
                yield f"{layout}:{variant}", name.strip()


def compiled(layout, variant):
    """The keymap XKB makes of it, in its text form; empty when it knows no such layout."""
    return subprocess.run(["xkbcli", "compile-keymap", "--layout", layout, "--variant", variant], capture_output=True, text=True).stdout


def types_a_password(value):
    """Whether the layout's compiled keymap has every Latin letter and number with no more than Shift and AltGr. In some,
    such as the Burmese, the right Alt isn't AltGr, so what they have behind it is out of reach."""
    layout, _, variant = value.partition(":")
    keymap = compiled(layout, variant)
    reached = 4 if re.search(r"key <RALT>[^}]*ISO_Level3_Shift", keymap) else 2
    typed = {symbol for levels in re.findall(r"\[(\s[^\](]*)\]", keymap) for symbol in re.findall(r"[^\s,]+", levels)[:reached]}
    return typed.issuperset(string.ascii_lowercase + string.digits)


def main(language, base="/usr/share/X11/xkb/rules/base.lst"):
    said = gettext.translation("xkeyboard-config", languages=[language], fallback=True).gettext
    found = [{"value": value, "name": said(name)} for value, name in layouts(Path(base).read_text().splitlines()) if types_a_password(value)]
    # An accent doesn't send a name to the end
    found.sort(key=lambda layout: unicodedata.normalize("NFKD", layout["name"]).casefold())
    print(json.dumps(found, ensure_ascii=False))


if __name__ == "__main__":
    main(*sys.argv[1:])
