"""The shell in isolated, offscreen Quickshell: for the QML tests of the shell's own parts.

A whole copy of the shell's folder, with the services that would reach the desktop or the network
stubbed (the keyring above all: a test could otherwise read or write the user's real keys).
"""
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / 'dots/.config/quickshell/ii'
# Numbers and dates by no country's formats, as on CI: a machine with Spanish ones wrote "1,5" where a test reads "1.5"
for name in [name for name in os.environ if name == 'LANGUAGE' or name.startswith('LC_')]:
    del os.environ[name]
os.environ['LANG'] = 'C.UTF-8'
STEP_TIMER = Path(__file__).resolve().parent / 'qml/StepTimer.qml'

# Stands in for KeyringStorage, which reads and writes the session keyring over D-Bus. HOME/XDG
# isolation cannot contain that, and an "entry not found" saves an empty object back, so a test run
# could wipe real stored keys.
KEYRING_STUB = '''pragma Singleton
import QtQuick
import Quickshell

Singleton {
    id: root
    signal dataChanged()
    signal fetched()

    property bool loaded: true
    property var keyringData: ({})

    function fetchKeyringData() {}
    function setNestedField(path, value) {}
    function deleteNestedField(path) {}
}
'''

TRANSLATION_STUB = '''pragma Singleton
import QtQuick
import Quickshell

Singleton {
    readonly property var dateLocale: Qt.locale("en_GB")
    function tr(text, sense) { return text; }
    function date(at, format) { return at ? Qt.formatDateTime(at, format) : ""; }
    function number(value, decimals) { return value.toLocaleString(Qt.locale(), "f", decimals); }
    function said(message) { return message ?? ""; }
}
'''

# Asks for no password, unless a test says that something does: the real one registers with the session's polkit.
POLKIT_STUB = '''pragma Singleton
import QtQuick
import Quickshell

Singleton {
    property bool active: false
    property var flow: null
    property int cancels: 0
    function cancel() { cancels++; active = false; }
}
'''

# A bar popup is a PanelWindow, which needs Wayland: this one lays its content out in place, so the
# pill and its popup's bindings still load and run.
POPUP_STUB = '''import QtQuick
import qs.modules.common.widgets

Item {
    id: root
    enum Style { Card, Compact, Glance }
    property int style: PopupFrame.Card
    property string name
    readonly property int resolvedStyle: PopupStyle.resolve(root.name, root.style)
    readonly property int popupStyle: root.resolvedStyle
    property Item hoverTarget
    default property Item contentItem
    property bool popupHovered: false
    property bool focusable: false
    property bool hoverOpens: true
    property bool pinned: false
    property bool entrance: true
    property var takeoverPopup: null
    property bool animateChanges: false
    property bool changesAtOnce: false
    property real maxContentHeight: 0
    property var barScreen: null
    property bool canGoBack: false
    signal backRequested()
    property var cameFrom: null
    property string title
    function openFrom(from) { root.takeoverPopup = from; root.cameFrom = from; root.entrance = false; root.pinned = true; }
    function goBack() {}
    property bool open: true
    property bool active: true
    property bool hidden: false
    property bool leaving: false
    readonly property int closeDelay: 200
    signal dismissed()
    property bool keepOnOutsidePress: false
    signal outsidePressed()
    property bool fadesOut: true
    property bool instant: false
    function forceClose(now) {}
    property int unpins: 0
    function unpin() { root.unpins++; root.pinned = false; }
    function togglePin() { root.pinned = !root.pinned; }
    implicitWidth: contentItem.implicitWidth
    implicitHeight: contentItem.implicitHeight
    children: [contentItem]
}
'''

# A pill's card is made the first time it opens (BarCard): this one makes it with the pill and puts it among the pill's
# children, for a test of what the card or the pill shows. When it is made is tests/test_bar_card_qml.py's.
CARD_STUB = '''import QtQuick

Item {
    id: root
    default property PopupFrame card
    property bool hoverOpens: true
    function made() { return root.card; }
    function forceClose(now) { root.card.forceClose(now); }
    Binding {
        target: root.card
        property: "parent"
        value: root.parent
    }
}
'''


# A QML error inside a delegate is logged and Quickshell keeps running, so a harness has to fail on
# the error text itself; these are the ones this isolated environment always prints.
EXPECTED_ERRORS = ('SystemInfo is not defined', 'config.json failed')
ERROR_MARKERS = ('TypeError', 'ReferenceError', 'SyntaxError', 'is not defined', 'is not a function',
                 'non-existent', 'Invalid write', 'Cannot call', 'Cannot read', 'Cannot assign',
                 'Unable to assign', 'is not declared', 'Cannot anchor')
# A binding loop in the fork's own sidebar and library files, in the screen translator, in the connected buttons, which lay themselves out, and in
# end-4's buttons, which are on the fork's tokens (the rest of his have some of their own, left until their surface moves)
W = 'modules/common/widgets/'
LOOP_FOLDERS = ('modules/ii/sidebarLeft/', 'modules/ii/library/', 'modules/ii/screenTranslator/') + tuple(
    W + name + '.qml' for name in ('ConnectedButton', 'PopupButtonGroup', 'SplitButton', 'RippleButton', 'ButtonFill', 'GroupButton', 'ButtonGroup', 'SelectionGroupButton',
                                   'VerticalButtonGroup', 'FloatingActionButton', 'ToolbarPairedFab', 'ToolbarTabBar'))


def qml_errors(output):
    return [line for line in output.splitlines()
            if (any(marker in line for marker in ERROR_MARKERS) and not any(ok in line for ok in EXPECTED_ERRORS))
            or ('Binding loop' in line and any(folder in line for folder in LOOP_FOLDERS))]


# What the shell logged, less the undefined its teardown assigns. The harness quits after its last TEST line, and the
# engine's teardown can then re-run a binding on an object it has already freed, which assigns undefined: DateTime's and
# Hyprsunset's clock bindings, about one shell in a hundred under load (CI's two cores). Any other error after that
# line still counts.
def before_teardown(output):
    lines = output.splitlines()
    last = max((i for i, line in enumerate(lines) if 'TEST ' in line), default=len(lines) - 1)
    return '\n'.join(lines[:last + 1] + [line for line in lines[last + 1:] if 'Unable to assign [undefined]' not in line])


# What the shell turns on by itself and reads from this machine or the network: off, unless a test's
# CONFIG turns it on, so the Now pill doesn't show the agents at work on the machine running the tests.
OFFLINE_CONFIG = {'bar': {'agents': {'enable': False}, 'downloads': {'enable': False}}}

# The desktop's session bus, as the tests started with it, and an address no bus answers at.
DESKTOP_BUS = os.environ.get('DBUS_SESSION_BUS_ADDRESS')
NO_BUS = 'unix:path=/nonexistent'


def merged(base, override):
    result = dict(base)
    for key, value in override.items():
        result[key] = merged(base[key], value) if isinstance(value, dict) and isinstance(base.get(key), dict) else value
    return result


@unittest.skipUnless(shutil.which('qs'), 'Quickshell is required')
class ShellHarnessTest(unittest.TestCase):
    # A harness (SHELL) over a whole copy of the shell, its config (CONFIG) the shell's file.
    CONFIG = {}
    SHELL = None
    LANGUAGE = None  # The shell's real texts in this language ('es_ES'); without one, each text as the code has it
    TIMEOUT = 120  # Seconds a harness has to end by itself
    SCREEN_WIDTH = None  # The offscreen screen's width, when the harness depends on it (else Qt's own)
    SCREEN_HEIGHT = 1080  # Its height, with a width given
    # A class whose tests only read what one run logged defines run_once instead of running the harness in setUp: it
    # runs once for the class, what it sets on self is set on the class, and tests/run.py runs the class in one process.
    run_once = None
    # Run before `qs` and its arguments, which it is given to start: a test of the notification server starts the
    # shell on a D-Bus session of its own (dbus-run-session), never the desktop's
    COMMAND_PREFIX = ()

    @classmethod
    def setUpClass(cls):
        if cls.run_once is None:
            return
        harness = cls()
        harness.make_home()
        before = set(vars(harness))
        try:
            harness.run_once()
        finally:
            if not harness.doCleanups():
                raise RuntimeError(f'a cleanup of {cls.__name__}.run_once failed')
        for name in set(vars(harness)) - before:
            setattr(cls, name, getattr(harness, name))

    def setUp(self):
        if self.run_once is None:
            self.make_home()

    def make_home(self):
        self.temp = tempfile.TemporaryDirectory(prefix='shell-qml-')
        self.addCleanup(self.temp.cleanup)
        self.home = Path(self.temp.name)
        # The config has to live under XDG_CONFIG_HOME for `qs -c ii` to find it.
        self.config = self.home / 'config/quickshell/ii'
        shutil.copytree(SOURCE, self.config, ignore=shutil.ignore_patterns('__pycache__', '.git'))
        shutil.copy(STEP_TIMER, self.config)  # Beside shell.qml: a harness's steps run on it
        self.scratch = self.home / 'scratch'
        self.scratch.mkdir()
        self.patch_directories()
        self.install_services()
        config_dir = self.home / 'config/illogical-impulse'
        config_dir.mkdir(parents=True, exist_ok=True)
        config = merged(self.CONFIG, {'language': {'ui': self.LANGUAGE}}) if self.LANGUAGE else self.CONFIG
        # One dict for both files: Config reads end-4's keys from config.json, ForkConfig the fork's
        # from fork.json, and each leaves the other's keys alone.
        for name in ('config.json', 'fork.json'):
            (config_dir / name).write_text(json.dumps(merged(OFFLINE_CONFIG, config)))
        if self.SHELL is not None:
            (self.config / 'shell.qml').write_text(self.SHELL)

    # The real Directories singleton cleans up a hardcoded /tmp/quickshell path that the live
    # shell owns, so repoint it at this test's scratch dir; everything else is untouched.
    def patch_directories(self):
        path = self.config / 'modules/common/Directories.qml'
        text = path.read_text()
        text = text.replace('FileUtils.trimFileProtocol(`/tmp/quickshell/media/cliphist`)',
                            f'FileUtils.trimFileProtocol(`{self.scratch}/cliphist`)')
        path.write_text(text)

    # The real services/ tree reaches for the network and the keyring, and pulls in Wayland-only windows that cannot
    # exist offscreen. These stay: the GitHub services (off in config: no `gh`) and LeftSidebar, whose tab they open, and Agents, which Idle reads (off in
    # OFFLINE_CONFIG), and AppSearch, which only reads the desktop entries (the Resources card names its rows by it).
    # EventDraft starts nothing until an event is saved, and GlobalFocusGrab, which the bar's keys use, grabs nothing offscreen.
    KEPT_SERVICES = ('DateTime.qml', 'Idle.qml', 'Agents.qml', 'Github.qml', 'GithubPull.qml', 'LeftSidebar.qml', 'ResourceApps.qml', 'AppSearch.qml',
                     'EventDraft.qml', 'GlobalFocusGrab.qml')

    def install_services(self):
        services = self.config / 'services'
        reader = ('Reader.qml', 'WatchRequests.qml', 'ReadRequests.qml', 'WatchLibrary.qml', 'ReadLibrary.qml') if 'Library.qml' in self.KEPT_SERVICES else ()  # What opens a manga wherever Library lists it, and what its tabs and cards list of what was asked for
        reader += ('MusicRequests.qml',) if 'Music.qml' in self.KEPT_SERVICES else ()  # Its tab's Requests page
        reader += ('DocumentReader.qml', 'DocumentDraft.qml') if 'Documents.qml' in self.KEPT_SERVICES else ()  # Its tab opens a document's pages, and edits it
        kept = {name: (services / name).read_text() for name in (*self.KEPT_SERVICES, *reader)}
        shutil.rmtree(services)
        for name, text in kept.items():
            path = services / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        (services / 'KeyringStorage.qml').write_text(KEYRING_STUB)
        (services / 'Translation.qml').write_text((SOURCE / 'services/Translation.qml').read_text() if self.LANGUAGE else TRANSLATION_STUB)
        if 'SystemUpdates.qml' in self.KEPT_SERVICES:  # It says when an upgrade waits for the password
            (services / 'PolkitService.qml').write_text(POLKIT_STUB)
        (services / 'Battery.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool available: false
    property bool isPluggedIn: true
}
''')
        (services / 'IdleInhibit.qml').write_text('''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool enabled: false
    property bool userIdle: true
}
''')

    # The runtime folder the harness's shell gets: the run's own (tests/run.py's), or one in this test's home when the
    # test was started some other way with the desktop's. Never the desktop's: a shell there leaves its folder beside
    # the live shell's, and one with the vault on would end the live shell's `bw serve` as a leftover.
    def runtime_dir(self):
        given = os.environ.get('XDG_RUNTIME_DIR', '')
        if given and Path(given).resolve() != Path(f'/run/user/{os.getuid()}'):
            return Path(given)
        own = self.home / 'runtime'
        own.mkdir(mode=0o700, exist_ok=True)
        return own

    def run_harness(self):
        # Without the desktop's display: a shell that found it could put its windows on the real screen. And without
        # Quickshell's crash reporter: it outlives a shell that crashed, holding this pipe open, so the crash showed as
        # a timeout with no output, and the reporter stayed running for good.
        desktop = ('WAYLAND_DISPLAY', 'DISPLAY', 'HYPRLAND_INSTANCE_SIGNATURE')
        env = dict({key: value for key, value in os.environ.items() if key not in desktop},
                   HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / 'config'),
                   XDG_STATE_HOME=str(self.home / 'state'), XDG_CACHE_HOME=str(self.home / 'cache'),
                   QT_QPA_PLATFORM='offscreen', QS_DISABLE_CRASH_HANDLER='1')
        env['XDG_RUNTIME_DIR'] = str(self.runtime_dir())
        env['QT_QUICK_CONTROLS_HOVER_ENABLED'] = '1'  # A button hovers by the platform theme's hint: the desktop's has it on, CI has none
        # Nor the desktop's buses, which CI has none of: the island showed what this machine played, and a laptop's
        # battery, network and Bluetooth made the status pill longer than CI's. A test with a session bus of its own
        # (bar_fakes.private_bus) has put its address in the environment.
        if env.get('DBUS_SESSION_BUS_ADDRESS') == DESKTOP_BUS:
            env['DBUS_SESSION_BUS_ADDRESS'] = NO_BUS
        env['DBUS_SYSTEM_BUS_ADDRESS'] = NO_BUS
        # The sidebar builds its pages in the background, and Qt 6.12.1's garbage collection, done in steps, can free the
        # properties and functions of objects still in use there (QTBUG-152364, fixed in 6.12.2: then this can go).
        # Whole collections don't; the shell itself keeps the steps, as a whole one stops its frames for 60 to 110 ms.
        if 'HomeSidebarContent' in (self.config / 'shell.qml').read_text():
            env['QV4_GC_TIMELIMIT'] = '0'
        if self.SCREEN_WIDTH:
            screens = self.home / 'screens.json'
            screens.write_text(json.dumps({'screens': [{'name': 'S', 'x': 0, 'y': 0, 'width': self.SCREEN_WIDTH, 'height': self.SCREEN_HEIGHT,
                                                        'logicalDpi': 96, 'logicalBaseDpi': 96, 'dpr': 1}]}))
            env['QT_QPA_PLATFORM'] = f'offscreen:configfile={screens}'
        try:
            result = subprocess.run([*self.COMMAND_PREFIX, 'qs', '-c', 'ii', '--no-color'], cwd=self.config, env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=self.TIMEOUT)
        except subprocess.TimeoutExpired as late:  # Its output comes as bytes, even in text mode
            self.fail(f'the harness was still running after {self.TIMEOUT} s, having logged:\n{(late.output or b"").decode(errors="replace")}')
        output = result.stdout  # One stream, in the order the shell logged it, for before_teardown
        self.last_output = output
        self.assertNotIn('Failed to load configuration', output)
        self.assertEqual(result.returncode, 0, output)  # A crash, even one after the last TEST line
        self.assert_no_qml_errors(before_teardown(output))
        values = {}
        for line in output.splitlines():
            if 'TEST ' not in line:
                continue
            key, _, value = line.partition('TEST ')[2].partition(': ')
            values[key.strip()] = value.strip()
        self.assertIn('load ok', values, output)
        return values

    # Every popup is up, its content laid out, unless `up` is False: then each is closed until the test opens it, as in
    # the shell (a media pill shows while its popup is up). Drawn in place it's an Item, which the real one isn't: with
    # `item` False it's none here either and draws nothing: what a card gives itself to has to take it as it is.
    def stub_bar_popups(self, up=True, item=True):
        stub = POPUP_STUB if up else POPUP_STUB.replace('property bool active: true', 'property bool active: false')
        if not item:
            stub = stub.replace('\nItem {', '\nQtObject {').partition('    implicitWidth:')[0] + '    readonly property Item inside: Item { children: [root.contentItem] }\n}\n'
        (self.config / 'modules/ii/bar/PopupFrame.qml').write_text(stub)
        (self.config / 'modules/ii/bar/BarCard.qml').write_text(CARD_STUB)

    # A failure says where its first error came, against the harness's TEST lines, and what the shell logged just
    # before it: the errors alone (a tooltip's and a button's, from the sidebar's pages on CI) didn't say what the
    # harness was doing when they came.
    def assert_no_qml_errors(self, output):
        problems = qml_errors(output)
        if not problems:
            return
        lines = output.splitlines()
        first = lines.index(problems[0])
        last = max((i for i, line in enumerate(lines) if 'TEST ' in line), default=-1)
        where = 'with no TEST line logged' if last < 0 else f"the first {'after' if first > last else 'before'} the harness's last TEST line"
        self.fail(f'{len(problems)} QML errors, {where}. '
                  'It and the 15 lines before it:\n' + '\n'.join(lines[max(0, first - 15):first + 1])
                  + '\nEach error once:\n' + '\n'.join(dict.fromkeys(problems)))
