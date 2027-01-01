#!/usr/bin/env python3
"""scripts/clipboard/texts.py: which copied texts are code, and in what language, and which are a colour and its other ways.
Run with: python3 tests/run.py clipboard_texts
"""
import sys
import time
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/scripts/clipboard'))
import texts  # noqa: E402

CODE = {
    'Bash': ('git switch -c feat/garden', 'ls -la | grep x', 'sudo pacman -Syu', '#!/bin/sh\nx=1', 'echo "$HOME"', 'cd $HOME/garden', 'for f in *.jpg; do\n  magick "$f" -resize 50% \\\n    "small/$f"\ndone'),
    'Python': ('def water(plant):\n    return plant.water()', 'from a import b\nb()', '#!/usr/bin/env python3\nx = 1', 'if x == 1:\n    print(x)', 'print("dry")', 'import os\r\nprint(os.name)\r\nprint(1)\r\n'),
    'JSON': ('{"a": 1,\n "b": 2}', '[{"a": 1}]', '{\n  "a": 1,\n  "b": ['),
    'JavaScript': ('for (const x of y) {\n  go(x);\n}', 'const a = () => 2;'),
    'TypeScript': ('interface Plant {\n  name: string;\n}',),
    'HTML': ('<div>\n  <p>Hi</p>\n</div>', '<!DOCTYPE html>\n<html>'),
    'XML': ('<?xml version="1.0"?>\n<plants/>',),
    'CSS': ('.plant {\n  color: green;\n}',),
    'QML': ('import QtQuick\nItem {\n}',),
    'Rust': ('fn main() {\n    go();\n}',),
    'Go': ('package main\n\nfunc main() {\n}',),
    'C++': ('#include <a>\nint main() {\n}',),
    'SQL': ('SELECT * FROM plants\nWHERE dry = 1;',),
    'Lua': ('local x = 1\nif x == 1 then\nend',),
    'TOML': ('[garden]\nplants = 3',),
    'Diff': ('@@ -1 +1 @@\n-a = 1\n+a = 2;',),
    'None': ('x = 1\ny = 2',),
}
PROSE = ('Meet at the climbing gym at 18:30', 'cat food, and milk', 'import duties went up again', 'Hello,\nsee you on Friday.\nUser', '#7D9B76', 'It costs $5', 'What is there to do\nand then',
         '- buy milk\n- call User', '[see the note]', 'https://example.com/recipes/focaccia', '123', '"quoted"', 'done', 'end', 'Done\nend', 'Madrid(Spain)', 'Madrid(Spain)\nParis(France)', 'the file(s)', 'Price: $USD', 'about $USD 5', '')
GREEN = {'hex': '#7D9B76', 'rgb': [125, 155, 118], 'hsl': [109, 16, 54]}


class TextsTest(unittest.TestCase):
    def test_code_is_told_from_prose_and_its_language_from_the_others(self):
        for language, samples in CODE.items():
            for text in samples:
                self.assertEqual(texts.language(text), language, text)
        for text in PROSE:
            self.assertEqual(texts.language(text), '', text)

    def test_a_long_text_is_read_at_once(self):
        pieces = ('a', 'a ', ' ', '\n', ' \n', '\t', '(', ')', 'a.', '.a', '-', '#', '"', '"\n', '[', '{', '{"a": [', '$', '<', '<a', 'a(', 'a{', 'a: ', 'x = 1\n', 'for ', 'for a in ', ' in ', 'if (', 'def a(', 'elif ', 'class a ', 'function ',
                  'let ', 'SELECT ', 'fn a ', 'func ', 'public static ', 'interface a', 'export ', 'from a ', 'void a(')
        for text in (*((piece * 20_000)[:19_999] + ';' for piece in pieces), 'x = 1;\n' + '\n' * 19_990, 'def a(' + ')' * 19_990, 'for a' + ' in ' * 5_000, 'rgb(' + ' ' * 19_000):
            start = time.process_time()
            texts.language(text), texts.color(text)
            for _, mark in texts.LANGUAGES:  # The ones a surer one came before, too
                mark.search(text)
            self.assertLess(time.process_time() - start, 0.4, text[:20])

    def test_a_colour_has_each_way_it_is_written(self):
        for text in ('#7D9B76', '#7d9b76', ' #7D9B76\n', 'rgb(125, 155, 118)', 'RGB(125,155,118)', 'rgb(125 155 118)'):
            self.assertEqual(texts.color(text), GREEN, text)
        self.assertEqual(texts.color('hsl(109, 16%, 54%)')['hsl'], GREEN['hsl'])
        self.assertEqual(texts.color('hsl(-240deg 100% 50%)'), {'hex': '#00FF00', 'rgb': [0, 255, 0], 'hsl': [120, 100, 50]})
        self.assertEqual([texts.color(text)['hex'] for text in ('#ab1', '#fff', 'rgb(300, -5, 0)', 'rgb(50%, 0%, 100%)', 'hsl(0, 0%, 100%)')], ['#AABB11', '#FFFFFF', '#FF0000', '#8000FF', '#FFFFFF'])

    def test_what_only_looks_like_one_is_none(self):
        for text in ('#12', '#12345', '#7D9B7G', 'see #7D9B76', '#7D9B76 and more', '7D9B76', 'rgb(1, 2)', 'rgb(1, 2, 3, 4)', 'hsl(109, 16, 54)', 'rgb(a, b, c)', '#123 #456', '#add', '#bad', '#fee', '#facade', '#Decade', ''):
            self.assertIsNone(texts.color(text), text)


if __name__ == '__main__':
    unittest.main()
