#!/usr/bin/env python3
"""The README's module tables are what modules/*.toml says (scripts/readme_modules.py writes them).
Run with: python3 tests/run.py readme_modules
"""
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / 'scripts'))
import readme_modules
from cli.checks import ManifestError, parse_module


class ReadmeModulesTest(unittest.TestCase):
    maxDiff = None

    def test_the_readme_has_the_manifests_tables(self):
        readme = readme_modules.README.read_text()
        self.assertEqual(readme, readme_modules.written(readme), 'run: python3 scripts/readme_modules.py')

    def test_a_module_that_uses_something_goes_with_what_it_needs(self):
        text = readme_modules.tables([
            {'title': 'Desktop', 'always': True},
            {'title': 'Tasks', 'tagline': 'Your tasks', 'group': 'Your own server', 'uses': 'Vikunja'},
            {'title': 'Weather', 'tagline': "Today's", 'group': 'Your desktop'}])
        alone, using = text.split('These need')
        self.assertIn("| Weather | Today's |", alone)
        self.assertIn('| Tasks | Your tasks | Vikunja |', using)
        self.assertNotIn('Desktop', text)

    def test_a_manifest_that_asks_for_a_server_says_which(self):
        manifest = {'title': 'Tasks', 'on': 'fork:library.photos',
                    'ask': [{'name': 'token', 'to': 'keyring:immich', 'label': 'A token', 'optional': True}]}
        with self.assertRaisesRegex(ManifestError, 'uses'):
            parse_module('tasks', manifest)
        self.assertEqual(parse_module('tasks', manifest | {'uses': 'Vikunja'}).title, 'Tasks')


if __name__ == '__main__':
    unittest.main()
