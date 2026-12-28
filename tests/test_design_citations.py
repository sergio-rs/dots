#!/usr/bin/env python3
"""DESIGN.md holds the shared rules in short and points to docs/design, one file a topic, for each rule whole. It stays
short enough to be read whole, it points to every one of those files and to none that doesn't exist, and every test
file they name (a rule marked *checked*) exists.
Run with: python3 tests/run.py design_citations
"""
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
DESIGN = REPO / 'DESIGN.md'
TOPICS = sorted((REPO / 'docs/design').glob('*.md'))
COMPONENTS = sorted((REPO / 'docs/design/components').glob('*.md'))
MOST = 16_000  # Bytes: about 4,000 tokens. It had grown to 285,000, and few agents read it to the end


class DesignCitationsTest(unittest.TestCase):
    def test_every_test_file_the_rules_cite_exists(self):
        text = '\n'.join(path.read_text() for path in [DESIGN, *TOPICS, *COMPONENTS])
        cited = set(re.findall(r'\b(?:tests/)?(test_\w+\.py)\b', text))
        self.assertTrue(cited)
        self.assertEqual(sorted(name for name in cited if not (REPO / 'tests' / name).is_file()), [])

    def test_design_md_stays_short(self):
        self.assertLessEqual(DESIGN.stat().st_size, MOST, 'move a rule to its file in docs/design')

    def test_every_topic_is_in_design_md_and_every_link_leads_somewhere(self):
        self.assertEqual([path.name for path in TOPICS if f'(docs/design/{path.name})' not in DESIGN.read_text()], [])
        broken = [f'{path.name}: {link}' for path in [DESIGN, *TOPICS, *COMPONENTS]
                  for link in re.findall(r'\]\(([^)#:]+)\)', path.read_text()) if not (path.parent / link).exists()]
        self.assertEqual(broken, [])


if __name__ == '__main__':
    unittest.main()
