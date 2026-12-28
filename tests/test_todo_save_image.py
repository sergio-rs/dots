#!/usr/bin/env python3
"""Check scripts/todo/save-image.py, which saves the To Do widget's pictures, against a fake wl-paste.

The fake reads the "clipboard" from a folder named by FAKE_CLIPBOARD: one file per offered type,
named after the type with "/" as "_". Nothing touches the real clipboard or state.
Run with: python3 tests/run.py save_image
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/scripts/todo/save-image.py'

FAKE_WL_PASTE = '''#!/usr/bin/env python3
import os, sys
from pathlib import Path
clipboard = Path(os.environ['FAKE_CLIPBOARD'])
args = [a for a in sys.argv[1:] if a != '--no-newline']
types = sorted(p.name.replace('_', '/') for p in clipboard.iterdir())
if not types:
    sys.exit(1)
if args == ['--list-types']:
    print('\\n'.join(types))
elif args[:1] == ['--type']:
    sys.stdout.buffer.write((clipboard / args[1].replace('/', '_')).read_bytes())
'''


class SaveImageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='todo-save-image-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.bin = self.root / 'bin'
        self.bin.mkdir()
        (self.bin / 'wl-paste').write_text(FAKE_WL_PASTE)
        (self.bin / 'wl-paste').chmod(0o755)
        self.clipboard = self.root / 'clipboard'
        self.clipboard.mkdir()
        self.folder = self.root / 'state/todo-images'

    def offer(self, mime, data):
        (self.clipboard / mime.replace('/', '_')).write_bytes(data)

    def save(self, *args):
        env = dict(os.environ, PATH=f'{self.bin}:{os.environ["PATH"]}', FAKE_CLIPBOARD=str(self.clipboard))
        result = subprocess.run([sys.executable, str(SCRIPT), str(self.folder), '123', *args],
                                env=env, capture_output=True, text=True, timeout=30)
        return result.returncode, result.stdout.split()

    def test_image_data_is_saved(self):
        self.offer('image/jpeg', b'jpeg bytes')
        self.offer('image/png', b'png bytes')
        self.offer('text/html', b'<img>')
        self.assertEqual(self.save('--clipboard'), (0, ['123.png']))
        self.assertEqual((self.folder / '123.png').read_bytes(), b'png bytes')

    def test_text_is_left_to_paste(self):
        self.offer('text/plain;charset=utf-8', b'hello')
        self.offer('image/png', b'png bytes')
        self.assertEqual(self.save('--clipboard'), (2, []))
        self.assertFalse(self.folder.exists())

    def test_empty_clipboard(self):
        self.assertEqual(self.save('--clipboard'), (2, []))

    def test_copied_image_files(self):
        pictures = self.root / 'my pictures'
        pictures.mkdir()
        (pictures / 'a.PNG').write_bytes(b'a')
        (pictures / 'b.jpeg').write_bytes(b'b')
        uris = f'file://{pictures}/a.PNG\r\nfile://{str(pictures).replace(" ", "%20")}/b.jpeg\r\n'
        self.offer('text/uri-list', uris.encode())
        self.offer('text/plain', b'paths')
        self.assertEqual(self.save('--clipboard'), (0, ['123-1.png', '123-2.jpg']))
        self.assertEqual((self.folder / '123-2.jpg').read_bytes(), b'b')

    def test_copied_files_that_are_not_all_images_paste_as_text(self):
        (self.root / 'a.png').write_bytes(b'a')
        (self.root / 'notes.txt').write_text('n')
        self.offer('text/uri-list', f'file://{self.root}/a.png\nfile://{self.root}/notes.txt\n'.encode())
        self.offer('text/plain', b'paths')
        self.assertEqual(self.save('--clipboard'), (2, []))

    def test_dropped_paths(self):
        (self.root / 'a.webp').write_bytes(b'a')
        (self.root / 'notes.txt').write_text('n')
        self.assertEqual(self.save(f'file://{self.root}/a.webp', str(self.root / 'notes.txt')), (0, ['123.webp']))
        self.assertEqual(self.save(str(self.root / 'notes.txt')), (2, []))


if __name__ == '__main__':
    unittest.main()
