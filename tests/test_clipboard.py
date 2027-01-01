#!/usr/bin/env python3
"""scripts/clipboard/clipboard.py: the clipboard's history with what is pinned in it, and pasting into the window that had
the focus. The real cliphist on a history of the test's own, and a fake wl-copy and Hyprland (clipboard_fakes.py).
Run with: python3 tests/run.py clipboard
"""
import json
import shutil
import stat
import struct
import subprocess
import tempfile
import time
import unittest
import zlib
from pathlib import Path

from clipboard_fakes import WINDOW, Fakes, key

SCRIPT = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii/scripts/clipboard/clipboard.py'
ODD = b"-n it's \"odd\" $(touch hacked) `id`\n\\ttwo\t\xc3\xb1 \n"
TERMINALS = 'kitty,org.wezfurlong.wezterm,,foot'


def picture(red):
    """A PNG, 20 by 10, whose preview says the same whatever its colour."""
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    rows = b''.join(b'\0' + bytes([red, 0, 0]) * 20 for _ in range(10))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', 20, 10, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b'')


@unittest.skipUnless(shutil.which('cliphist'), 'cliphist is required')
class ClipboardTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='clipboard-')
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.fakes = Fakes(self.home)
        self.pins = self.home / 'state/user/clipboard'

    def store(self, *contents):
        for content in contents:
            self.fakes.cliphist('store', given=content)

    def script(self, *words, **options):
        return self.fakes.script(SCRIPT, str(self.pins), *words, **options)

    def done(self, *words):
        said = self.script(*words)
        self.assertEqual(said.returncode, 0, said.stderr)
        return said.stdout

    def shown(self):
        """The previews as the launcher has them: the pins, and the history without what they hold."""
        found = json.loads(self.done('list'))
        rest = [line.split('\t', 1) for line in found['entries']]
        return [line.split('\t', 1)[1] for line in found['pins']], [preview for number, preview in rest if number not in found['held']]

    def number(self, preview):
        return next(line.split('\t')[0] for line in json.loads(self.done('list'))['entries'] if preview in line)

    def pin_of(self, preview):
        return next(line.split('\t')[0] for line in json.loads(self.done('list'))['pins'] if preview in line)

    def pin(self, preview):
        self.done('pin', self.number(preview))
        return self.pin_of(preview)

    def paste(self, *entries, window=WINDOW, **options):
        said = self.script('paste', window, TERMINALS, *entries, **options)
        return said.returncode, self.fakes.asked()


class PinTest(ClipboardTest):
    def test_nothing_copied_yet_is_an_empty_history(self):
        self.assertEqual(self.shown(), ([], []))

    def test_pins_are_first_in_the_order_pinned_and_each_shows_once(self):
        self.store(b'one', b'two', b'three')
        self.pin('two')
        self.pin('one')
        self.assertEqual(self.shown(), (['two', 'one'], ['three']))
        self.done('pin', self.number('two'))  # Asked twice, as by a key pressed twice
        self.assertEqual(self.shown(), (['two', 'one'], ['three']))
        self.store(b'four', b'two')  # Copied again, so cliphist gives it another number
        self.assertEqual(self.shown(), (['two', 'one'], ['four', 'three']))

    def test_two_that_look_the_same_cut_short_are_told_apart(self):
        self.store(b'a' * 150 + b'1', b'a' * 150 + b'2', picture(1), picture(2))
        self.done('pin', self.number('aaa'))
        self.done('pin', self.number('png'))
        pins, rest = self.shown()
        self.assertEqual((len(pins), len(rest)), (2, 2))
        self.assertEqual(self.fakes.cliphist('decode', self.number('aaa'))[-1:], b'2', 'the newest one is the one pinned')

    def test_a_pin_outlives_a_wipe_and_what_cliphist_drops(self):
        self.store(ODD, picture(200), b'other')
        odd, image = self.pin("it's"), self.pin('png')
        self.done('wipe')
        self.assertEqual([len(part) for part in self.shown()], [2, 0])
        for pin, content in ((odd, ODD), (image, picture(200))):
            self.done('copy', pin)
            self.assertEqual(self.fakes.clipboard(), content)

    def test_only_its_user_can_read_what_is_pinned(self):
        self.store(b'private')
        self.pin('private')
        modes = {path.name: stat.S_IMODE(path.stat().st_mode) for path in self.pins.iterdir()}
        self.assertEqual(stat.S_IMODE(self.pins.stat().st_mode), 0o700)
        self.assertEqual(set(modes.values()), {0o600}, modes)

    def test_unpinned_it_goes_back_to_the_history(self):
        self.store(b'one', b'two')
        self.done('unpin', self.pin('one'))
        self.assertEqual(self.shown(), ([], ['two', 'one']), 'in its place, if it is still there')
        pin = self.pin('one')
        self.fakes.cliphist('wipe')
        self.done('unpin', pin)
        self.assertEqual(self.shown(), ([], ['one']), 'and again, if a wipe took it')

    def test_deleting_a_pin_forgets_it_and_its_copies(self):
        self.store(b'secret plan', b'two')
        self.done('delete', self.pin('secret'))
        self.assertEqual(self.shown(), ([], ['two']))
        self.assertEqual([path.name for path in self.pins.iterdir() if b'secret' in path.read_bytes()], [])
        self.done('delete', self.number('two'))
        self.assertEqual(self.shown(), ([], []))

    def test_what_a_crash_left_half_done_is_swept(self):
        self.store(b'one', b'two')
        self.pin('one')
        (self.pins / 'f00').write_text('pinned, but not in the index yet')
        self.pin('two')
        self.assertFalse((self.pins / 'f00').exists())
        self.assertEqual(self.shown(), (['one', 'two'], []))

    def test_what_a_password_manager_marks_never_gets_there(self):
        self.store(b'one')
        self.fakes.cliphist('store', given=b'hunter2', CLIPBOARD_STATE='sensitive')
        self.assertEqual(self.shown(), ([], ['one']))


class ShowTest(ClipboardTest):
    """What `show` answers of an entry, and what `list` says of the files copied."""
    def setUp(self):
        super().setUp()
        self.link = self.home / 'decoded' / 'link'

    def shows(self, content, number=None):
        if content is not None:
            self.store(content)
        number = number or json.loads(self.done('list'))['entries'][0].split('\t')[0]
        return json.loads(self.done('show', number, str(self.link)))

    def test_a_text_is_whole_as_it_was_copied(self):
        text = 'One\n\n  two <b>ñ</b>\n'
        self.assertEqual(self.shows(text.encode()), {'text': text, 'characters': len(text), 'words': 3, 'lines': 3, 'cut': 0, 'link': None, 'color': None, 'language': ''})

    def test_a_line_ends_as_another_computer_ends_it(self):
        said = self.shows(b'x = 1\r\ny = 2\r\n')
        self.assertEqual((said['text'], said['lines'], said['language']), ('x = 1\r\ny = 2\r\n', 2, 'None'))

    def test_a_huge_text_is_cut_and_still_counted(self):
        said = self.shows(b'word and word\n' * 100_000)
        self.assertEqual((len(said['text']), said['characters'], said['words'], said['lines'], said['cut']), (20_000, 1_400_000, 300_000, 100_000, 20_000))

    def test_what_is_neither_text_nor_an_image_is_said_to_be_that(self):
        for content in (b'\x7fELF\x02\x01\xff\xfe data', b'a\0b'):
            self.assertEqual(self.shows(content), {'binary': len(content)})

    def test_each_kind_of_text_is_told_from_the_others(self):
        for text, kind in (('git switch -c feat/garden', 'language'), ('https://example.com/recipes?for=two', 'link'), ('#7D9B76', 'color'), ('Meet at the climbing gym at 18:30', None),
                           ('https://example.com/a and https://example.com/b', None), ('see #7D9B76', None), ('https://example.com/a\n', 'link'), (' rgb(1, 2, 3)\n', 'color')):
            said = self.shows(text.encode())
            self.assertEqual([name for name in ('link', 'color', 'language') if said[name]], [kind] if kind else [], text)
        self.assertEqual(self.shows(b'https://docs.example.com/garden?lang=en')['link'],
                         {'site': 'docs.example.com', 'user': '', 'path': ['garden'], 'parameters': [['lang', 'en']], 'more': 0, 'section': '', 'known': False})
        self.assertTrue(self.shows(b'https://youtu.be/focaccia-01')['link']['known'])

    def test_a_link_opens_as_it_was_copied_and_nothing_else_does(self):
        self.store(b'https://user:hunter2@example.com/a?b=c%20d&e=$(id)#f', b'a text', b'file:///etc/passwd')
        self.done('open', self.number('hunter2'))
        for _ in range(100):  # It is started, not waited for
            if (self.fakes.folder / 'asked').exists():
                break
            time.sleep(0.05)
        self.assertEqual(self.fakes.asked(), ['open https://user:hunter2@example.com/a?b=c%20d&e=$(id)#f'])
        for text in ('a text', 'file:///etc'):
            self.assertEqual(self.script('open', self.number(text)).returncode, 1)
        self.assertEqual(self.fakes.asked(), [])

    def test_a_link_no_site_is_asked_about_is_nothing_and_one_it_cannot_reach_is_an_error_that_says_no_more(self):
        self.store(b'https://example.com/reset?token=once', b'https://youtu.be/focaccia-01')
        self.fakes.env.update(https_proxy='http://127.0.0.1:1', no_proxy='')  # No one is there
        self.assertEqual(self.done('card', self.number('example.com')), 'null\n')
        said = self.script('card', self.number('youtu.be'))
        self.assertEqual((said.returncode, said.stdout, said.stderr), (1, '', ''))

    def test_a_file_is_its_name_and_its_folder(self):
        plan = self.home / 'My plans' / 'Año 1.pdf'
        said = self.shows(plan.as_uri().encode())
        self.assertEqual(said, {'files': ['Año 1.pdf'], 'count': 1, 'folder': '~/My plans', 'gone': True, 'picture': ''})
        plan.parent.mkdir()
        plan.write_text('a plan')
        self.assertFalse(self.shows(None)['gone'])

    def test_a_picture_among_files_is_linked_where_only_its_user_gets_whatever_its_name(self):
        photo, notes = self.home / 'a photo', self.home / 'notes.png'
        photo.write_bytes(picture(1))
        notes.write_text('not a picture')
        self.assertEqual(self.shows(notes.as_uri().encode())['picture'], '')
        self.assertFalse(self.link.is_symlink())
        self.assertEqual(self.shows(photo.as_uri().encode())['picture'], str(self.link), 'not its own address, which Qt logs if it cannot draw it')
        self.assertEqual(self.link.read_bytes(), picture(1))
        self.assertEqual(stat.S_IMODE(self.link.parent.stat().st_mode), 0o700, 'made, as it was not there')
        self.assertEqual(self.shows(None)['files'], ['a photo'], 'still named with the link taken')
        self.link.unlink()
        self.link.parent.chmod(0o755)
        self.assertEqual(self.shows(None)['picture'], str(self.link))
        self.assertEqual(stat.S_IMODE(self.link.parent.stat().st_mode), 0o700, 'closed, as an older version left it open')

    def test_several_files_are_named_and_counted_past_what_the_preview_holds(self):
        paths = [f'/srv/shared folder/photo number {number}.jpg' for number in range(60)]
        self.store('\n'.join(Path(path).as_uri() for path in paths).encode())
        (said,) = json.loads(self.done('list'))['files'].values()
        self.assertEqual((said['count'], said['names'][:2], len(said['names'])), (60, ['photo number 0.jpg', 'photo number 1.jpg'], 50))
        shown = self.shows(None)
        self.assertEqual((shown['count'], len(shown['files']), shown['folder'], shown['gone']), (60, 50, '/srv/shared folder', False))

    def test_the_list_names_files_pinned_or_not_and_nothing_else(self):
        self.store(b'file:///srv/a%20b.txt', b'file:///srv/c.txt', b'see file:///srv/d.txt', b'text')
        pin = self.pin('c.txt')
        found = json.loads(self.done('list'))['files']
        self.assertEqual({entry: said['names'] for entry, said in found.items() if len(entry) == 64}, {pin: ['c.txt']})
        self.assertEqual(sorted({said['names'][0] for said in found.values()}), ['a b.txt', 'c.txt'])

    def test_a_pin_is_read_from_its_own_file_and_one_that_is_gone_says_so(self):
        self.store(b'kept')
        pin = self.pin('kept')
        self.done('wipe')
        self.assertEqual(self.shows(None, pin)['text'], 'kept')
        self.assertEqual(self.shows(None, '999'), {'unread': True})


class PasteTest(ClipboardTest):
    def setUp(self):
        super().setUp()
        self.store(ODD, picture(1), b'plain')

    def test_an_odd_text_goes_whole_into_a_normal_window(self):
        code, asked = self.paste(self.number("it's"))
        self.assertEqual((code, self.fakes.clipboard()), (0, ODD))
        self.assertTrue(asked[0].startswith('copy --type text/plain'), 'the text never in an argument')
        self.assertEqual(asked[1:], [key('CTRL')])
        self.assertFalse(list(self.home.rglob('hacked')))

    def test_a_picture_too_with_wl_copy_saying_what_it_is(self):
        code, asked = self.paste(self.number('png'))
        self.assertEqual((code, self.fakes.clipboard(), asked[1:]), (0, picture(1), [key('CTRL')]))
        self.assertTrue(asked[0].startswith("copy b'\\x89PNG"), asked)

    def test_a_terminal_by_its_class_or_its_program_takes_shift_too(self):
        self.fakes.desktop({'window': WINDOW, 'class': 'org.wezfurlong.wezterm'})
        self.assertEqual(self.paste(self.number('plain'))[1][1:], [key('CTRL SHIFT')])
        with subprocess.Popen(['sleep', '20']) as app:  # A window of a class of its own, whose program is a terminal's
            self.fakes.desktop({'window': WINDOW, 'class': 'notes', 'pid': app.pid})
            self.script('paste', WINDOW, 'kitty,sleep', self.number('plain'))
            app.kill()
        self.assertEqual(self.fakes.asked()[1:], [key('CTRL SHIFT')])

    def test_a_terminal_started_through_a_wrapper_makes_no_terminal_of_what_else_uses_it(self):
        with subprocess.Popen(['bash', '-c', 'read'], stdin=subprocess.PIPE) as app:  # Its program's name is bash
            self.fakes.desktop({'window': WINDOW, 'class': 'electron', 'pid': app.pid})
            said = self.script('paste', WINDOW, 'env,bash,electron,kitty', self.number('plain'))
            app.stdin.close()
        self.assertEqual((said.returncode, self.fakes.asked()[1:]), (0, [key('CTRL')]))

    def test_it_waits_for_the_launcher_to_go_and_the_focus_to_return(self):
        up = {'window': WINDOW, 'launcher': True}
        self.fakes.desktop(up, up, {'window': '0xother'}, {'window': WINDOW})
        self.assertEqual(self.paste(self.number('plain'), wait=15)[1][1:], [key('CTRL')])
        self.assertEqual(json.loads((self.fakes.folder / 'desktop.json').read_text()), [{'window': WINDOW}], 'it asked until then')

    def test_another_window_with_the_focus_gets_nothing(self):
        for state in ({'window': '0xother'}, {'window': WINDOW, 'launcher': True}):
            self.fakes.desktop(state)
            code, asked = self.paste(self.number('plain'))
            self.assertEqual((code, len(asked)), (3, 1), asked)
            self.assertEqual(self.fakes.clipboard(), b'plain')

    def test_with_no_window_or_locked_it_only_copies(self):
        self.assertEqual(self.paste(self.number('plain'), window=''), (0, ["copy --type text/plain b'plain'"]))
        for state in ({'window': None}, {'window': WINDOW, 'locked': True}):
            self.fakes.desktop(state)
            self.assertEqual(self.paste(self.number('plain')), (0, ["copy --type text/plain b'plain'"]))

    def test_a_layout_without_a_v_is_pasted_by_the_keys_place(self):
        self.fakes.set('refuses', 'key = "V"')
        self.assertEqual(self.paste(self.number('plain'))[1][1:], [key('CTRL'), key('CTRL', 'code:55')])

    def test_a_tool_that_fails_or_is_gone_leaves_it_copied_and_says_so(self):
        self.fakes.set('refuses', 'send_shortcut')
        self.assertEqual(self.paste(self.number('plain'))[0], 3)
        (self.fakes.bin / 'hyprctl').write_text('#!/bin/sh\nexit 1\n')
        self.assertEqual(self.paste(self.number("it's"))[0], 3)
        self.assertEqual(self.fakes.clipboard(), ODD)

    def test_what_cannot_be_copied_is_another_failure(self):
        self.assertEqual(self.paste('999')[0], 1)
        self.fakes.set('no-copy')
        self.assertEqual(self.paste(self.number('plain')), (1, []))

    def test_several_go_one_after_another(self):
        code, asked = self.paste(self.pin('plain'), self.number("it's"))
        self.assertEqual((code, [line.split()[0] for line in asked]), (0, ['copy', 'key', 'copy', 'key']))


if __name__ == '__main__':
    unittest.main()
