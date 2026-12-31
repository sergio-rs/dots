#!/usr/bin/env python3
"""tests/pr_body.py: what a pull request's description must carry, by the files it changes.
Run with: python3 tests/run.py pr_body
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from pr_body import missing

QML = 'dots/.config/quickshell/ii/modules/common/widgets/StatusPill.qml'
SURFACE = 'dots/.config/quickshell/ii/modules/ii/bar/StatusPill.qml'
MANIFEST = 'modules/calendar.toml'
TEST = 'tests/test_status_pill_qml.py'
LIVE = '## To check live\n\n1. Hover the status pill: no fill\n'


class PrBodyTest(unittest.TestCase):
    def test_a_desktop_change_needs_its_live_checklist(self):
        self.assertEqual(missing(LIVE, [QML, TEST]), [])
        self.assertEqual(missing('### Check live\n* [x] The pill\n', [QML, TEST]), [])
        self.assertEqual(missing('## To check in the running shell\n- Hover the pill: no fill\n', [QML, TEST]), [])
        self.assertEqual(missing('Nothing to check live: only a comment changed.', [QML, TEST]), [])
        self.assertEqual(missing('## Nothing to check live\nOnly a comment changed in the file.', [QML, TEST]), [])
        self.assertEqual(missing(LIVE, ['dots/.config/hypr/custom/rules.lua']), [])
        self.assertEqual(missing('**Check live**\n\nOpen the sidebar and close it.\n', [QML, TEST]), [])
        self.assertEqual(missing('To check live, ten seconds: click the weather pill.', [QML, TEST]), [])
        for body in ('', 'It works.', '## To check live\n\nAll.\n', '## To check live\n## Tests\n- [ ] ran them all\n',
                     '## Tests\n- [x] alive and live, all of them\n', 'Nothing to check live', 'Nothing to check live: n/a'):
            with self.subTest(body=body):
                self.assertEqual(len(missing(body, [QML, TEST])), 1)

    def test_a_qml_change_without_a_test_says_why(self):
        self.assertEqual(len(missing(LIVE, [QML])), 1)
        self.assertEqual(len(missing(LIVE + 'No test:\n', [QML])), 1)
        self.assertEqual(missing(LIVE + 'No test: a font size, which only the eye judges.', [QML]), [])
        self.assertEqual(missing(LIVE, ['dots/.config/quickshell/ii/scripts/x.sh']), [])
        self.assertEqual(missing(LIVE + '- **No test:** a font size, which only the eye judges.', [QML]), [])
        self.assertEqual(len(missing(LIVE, [QML, 'tests/unused_imports.txt'])), 1)
        self.assertEqual(len(missing('', [QML])), 2)

    def test_a_new_setting_module_or_shortcut_updates_the_docs_or_says_why_not(self):
        for path in (MANIFEST, 'cli/main.py', 'cli/install.py'):
            with self.subTest(path=path):
                self.assertEqual(len(missing('It works.', [path])), 1)
                self.assertEqual(missing('It works.', [path, 'docs/cli.md']), [])
                self.assertEqual(missing('Docs: nothing changes, only a check is fixed.', [path]), [])
        for path in ('dots/.config/hypr/custom/keybinds.lua', 'dots/.config/quickshell/ii/modules/common/ForkConfig.qml'):
            with self.subTest(path=path):
                self.assertEqual(len(missing(LIVE, [path, TEST])), 1)
                self.assertEqual(missing(LIVE, [path, TEST, 'README.md']), [])

    def test_a_surface_says_what_of_the_video_is_out_of_date(self):
        self.assertEqual(len(missing(LIVE, [SURFACE, TEST])), 1)
        self.assertEqual(missing(LIVE, [SURFACE, TEST, 'demo/tour/tour.toml']), [])
        for line in ('README video: record "One glance" again.', '- **README video:** none, as it never shows this.',
                     '**README video**: Music', 'README video: Photos, and Music'):
            with self.subTest(line=line):
                self.assertEqual(missing(f'{line}\n\n{LIVE}', [SURFACE, TEST]), [])
        for line in ('README video:', 'README video: none', 'README video: n/a', 'README video and pictures all look right.',
                     'README video: https://example.com/hover.mp4', 'README video:\nAnother line that answers nothing.',
                     'Video: https://example.com/hover.mp4', '<!-- README video: which section is out of date -->'):
            with self.subTest(line=line):
                self.assertEqual(len(missing(f'{line}\n\n{LIVE}', [SURFACE, TEST])), 1)

    def test_other_changes_owe_nothing(self):
        self.assertEqual(missing('', ['README.md', 'tests/run.py', 'packages/arch/x/PKGBUILD', '.github/workflows/ci.yml']), [])

    def test_the_command_exits_1_and_says_what_is_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            body = Path(folder, 'body.md')
            body.write_text('It works.')
            run = lambda: subprocess.run([sys.executable, str(Path(__file__).with_name('pr_body.py')), str(body)],
                                         input=QML + '\n', capture_output=True, text=True)
            failed = run()
            self.assertEqual(failed.returncode, 1)
            self.assertIn('Nothing to check live', failed.stdout)
            self.assertIn('No test:', failed.stdout)
            body.write_text(LIVE + 'No test: only the eye judges it.')
            self.assertEqual(run().returncode, 0)


if __name__ == '__main__':
    unittest.main()
