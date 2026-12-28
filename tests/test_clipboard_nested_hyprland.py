"""Super+V's paste in a real Hyprland of the test's own (nested_hyprland.py): the overview over a normal window (a GTK
text box) and a terminal (kitty), with the real script, cliphist and wl-copy on a clipboard and a history of its own. Which
window has the focus once the launcher goes, and what a window does with the key sent to it, only these can say. Skipped
where it can't run (CI) or there is little memory.
Run with: python3 tests/run.py clipboard_nested
"""
import importlib.util
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import nested_hyprland
from test_clipboard import ODD, picture

SHELL = nested_hyprland.ROOT / 'dots/.config/quickshell/ii'
OVERVIEW = '''//@ pragma UseQApplication
import qs.modules.ii.bar
import qs.modules.ii.overview
import qs.services
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland
ShellRoot {
    Component.onCompleted: Cliphist.refresh() // From the start, as in shell.qml
    Overview {}
    PanelWindow { // One that stays up whoever has the keyboard, as the overlay's Notes
        id: notes
        visible: false
        anchors.right: true
        implicitWidth: 300
        implicitHeight: 300
        exclusiveZone: 300
        WlrLayershell.keyboardFocus: WlrKeyboardFocus.OnDemand
        Component.onCompleted: GlobalFocusGrab.addUngrabbed(notes)
        TextInput { anchors.fill: parent; focus: true }
    }
    PanelWindow { // The bar, with a card that has a text field
        anchors.top: true
        implicitWidth: 200
        implicitHeight: 40
        Item {
            id: pill
            anchors.fill: parent
            PopupFrame {
                id: card
                hoverTarget: pill
                Item {
                    implicitWidth: 300
                    implicitHeight: 200
                    TextInput { id: field; anchors.fill: parent; focus: true }
                }
            }
        }
    }
    IpcHandler {
        target: "card"
        function pin(): void { card.togglePin(); }
        function typed(): string { return `${field.activeFocus} ${field.text}`; }
    }
    IpcHandler {
        target: "notes"
        function up(on: bool): void { notes.visible = on; }
    }
}
'''
LOCK = '''import Quickshell
import Quickshell.Wayland
ShellRoot { WlSessionLock { locked: true; WlSessionLockSurface { color: "black" } } }
'''
# Each writes what it is given in the file it is told
EDITOR = '''
import sys, gi
gi.require_version("Gtk", "4.0")
from gi.repository import Gtk
def start(app):
    window, text = Gtk.ApplicationWindow(application=app, title="editor"), Gtk.TextView()
    window.set_child(text)
    window.present()
    text.grab_focus()
    text.get_buffer().connect("changed", lambda box: open(sys.argv[1], "w").write(box.get_text(*box.get_bounds(), False)))
app = Gtk.Application(application_id="test.editor")
app.connect("activate", start)
app.run([])
'''
TERMINAL = '''
import os, sys, tty
tty.setraw(0)
os.write(1, b"\\x1b[?2004h") # Pastes come in brackets, so one is told from typing
while True:
    open(sys.argv[1], "ab").write(os.read(0, 65536))
'''
SCRIPT = r'''
import json, subprocess, time
from pathlib import Path
home, shell, said = Path.home(), Path.home() / '.config/hypr/ii', {}
ODD, PICTURE = %r, %r

def start(title, *command):
    subprocess.Popen(command, stdout=h.log, stderr=h.log)
    h.until(lambda: title in h.windows())
    time.sleep(1)

def ipc(*words):
    subprocess.run(['qs', '-p', str(shell), 'ipc', 'call', *words])

def got(name):
    time.sleep(1)
    path = home / name
    content = path.read_bytes().decode() if path.exists() else ''
    path.unlink(missing_ok=True)
    return content

def store(*contents):
    """Copied somewhere: what the desktop's own `wl-paste --watch` does with it (hypr/hyprland/execs.lua)."""
    for content in contents:
        subprocess.run(['cliphist', 'store'], input=content)
    ipc('cliphistService', 'update')
    time.sleep(0.5)

def launcher():
    """Super+V on the shortcut's own way in, until its layer and the history are there."""
    h.do('hl.dsp.global("quickshell:overviewClipboardToggle")')
    h.until(lambda: 'quickshell:overview' in json.dumps(h.ask('layers')))
    time.sleep(0.6)

start('editor', 'python3', str(home / 'editor.py'), str(home / 'editor.txt'))
subprocess.Popen(['qs', '-p', str(shell)], stdout=h.log, stderr=h.log)
h.until(lambda: 'clipboardToggle' in subprocess.run(['qs', '-p', str(shell), 'ipc', 'show'], capture_output=True, text=True).stdout, 40)
store(b'last', ODD)

launcher()
h.press('key return')
said['editor'] = got('editor.txt')

store(PICTURE)
launcher()
h.press('key return')
said['picture'] = [got('editor.txt'), subprocess.run(['wl-paste', '--list-types'], capture_output=True, text=True).stdout.split()]
store(ODD) # The newest again

ipc('notes', 'up', 'true')
time.sleep(0.5)
box = h.boxes()['editor']
window, panel = f'move {box[0] + box[2] // 2} {box[1] + box[3] // 2}', 'move 1130 360'
said['panel'] = []
for at in (panel, window, panel, window): # A click gives each the keyboard; the panel stays up
    h.press(at, 'click left')
    launcher()
    h.press('key return')
    said['panel'].append(got('editor.txt').count('odd'))
ipc('notes', 'up', 'false')
h.press(window, 'click left')

ipc('card', 'pin')
time.sleep(1)
layer = next(layer for monitor in h.ask('layers').values() for level in monitor['levels'].values() for layer in level
             if layer['namespace'] == 'quickshell:popupSwitch')
h.press(f'move {layer["x"] + layer["w"] // 2} {layer["y"] + 120}', 'click left', 'key a')
said['card'] = [subprocess.run(['qs', '-p', str(shell), 'ipc', 'call', 'card', 'typed'], capture_output=True, text=True).stdout.strip()]
launcher()
h.press('key return')
said['card'].append(got('editor.txt'))
h.press(window, 'click left')

start('terminal', 'kitty', '--title', 'terminal', '--class', 'notes', 'python3', str(home / 'terminal.py'), str(home / 'terminal.txt'))
box = h.boxes()['editor']
h.press(f'move {box[0] + box[2] // 2} {box[1] + box[3] // 2}') # The pointer on the other window
h.do('hl.dsp.focus({ window = "title:terminal" })')
launcher()
h.press('key return')
said['terminal'], said['editor meanwhile'] = got('terminal.txt'), got('editor.txt')

launcher()
h.do('hl.dsp.window.close({ window = "title:terminal" })') # Its window goes while the launcher is up
time.sleep(0.5)
h.press('key return')
said['closed'] = got('editor.txt')

h.do('hl.dsp.focus({ workspace = 5 })')
subprocess.run(['wl-copy', 'before'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
launcher()
h.press('key return')
said['no window'] = [got('editor.txt'), subprocess.run(['wl-paste', '--no-newline'], capture_output=True).stdout.decode()]

h.do('hl.dsp.focus({ workspace = 1 })')
address = h.ask('activewindow')['address']
subprocess.Popen(['qs', '-p', str(home / 'lock.qml')], stdout=h.log, stderr=h.log)
h.until(lambda: h.ask('locked')['locked'])
number = subprocess.run(['cliphist', 'list'], capture_output=True, text=True).stdout.split('\t')[0]
done = subprocess.run(['python3', str(shell / 'scripts/clipboard/clipboard.py'), str(home / 'pins'), 'paste', address, 'kitty', number])
said['locked'] = [done.returncode, got('editor.txt')]
answer(said)
'''


class ClipboardPasteTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.run_once()

    @classmethod
    def run_once(cls):
        why = nested_hyprland.missing() or next((f'needs {name}' for name in ('qs', 'cliphist', 'wl-copy') if not shutil.which(name)), '')
        why = why or ('' if importlib.util.find_spec('gi') else 'needs python-gobject')
        if why:
            raise unittest.SkipTest(why)
        with tempfile.TemporaryDirectory(prefix='clipboard-', dir='/var/tmp') as folder:
            hypr = shutil.copytree(nested_hyprland.ROOT / 'dots/.config/hypr', Path(folder) / 'hypr')
            shutil.copytree(SHELL, hypr / 'ii', ignore=shutil.ignore_patterns('__pycache__'))
            (hypr / 'ii/shell.qml').write_text(OVERVIEW)
            cls.said = nested_hyprland.run(SCRIPT % (ODD, picture(1)), hypr, {'editor.py': EDITOR, 'terminal.py': TERMINAL, 'lock.qml': LOCK})

    def test_enter_pastes_into_the_window_under_the_launcher(self):
        self.assertEqual(self.said['editor'], ODD.decode())

    def test_a_picture_is_offered_as_one(self):
        self.assertEqual(self.said['picture'], ['', ['image/png']], 'which a text box has no use for')

    def test_with_the_keyboard_in_a_panel_of_the_shell_the_window_behind_gets_nothing(self):
        self.assertEqual([bool(pasted) for pasted in self.said['panel']], [False, True, False, True], 'in the panel, then in the window')

    # It closes as the launcher opens
    def test_with_the_keyboard_in_a_card_of_the_bar_the_window_behind_gets_nothing(self):
        self.assertEqual(self.said['card'], ['true a', ''])

    def test_a_terminal_gets_a_paste_not_a_raw_key(self):
        self.assertEqual(self.said['terminal'].replace('\r', '\n'), '\x1b[200~' + ODD.decode() + '\x1b[201~')
        self.assertEqual(self.said['editor meanwhile'], '', 'and the window under the pointer nothing')

    def test_with_its_window_gone_or_none_nothing_is_typed(self):
        self.assertEqual(self.said['closed'], '')
        self.assertEqual(self.said['no window'], ['', ODD.decode()], 'copied all the same')

    def test_nothing_is_typed_behind_the_lock(self):
        self.assertEqual(self.said['locked'], [0, ''])


if __name__ == '__main__':
    unittest.main()
