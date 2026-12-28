#!/usr/bin/env python3
"""What the lock says under its clock (modules/ii/lock/LockGlance.qml), on the lock's own stand-ins (test_lock_screen_qml,
which never locks this session): the next event with its title kept to itself unless asked for, the music and its buttons,
which leave the keys to the password, and the apps with notifications not seen yet, with nothing of what they sent. Then
the still that fades as the lock opens, which never says what's no longer so; the scrim, darker only over a wallpaper that
needs it; and a lock whose new parts are broken, which locks and opens. The player and the notifications come over a
session bus of the test's own. Then the sizes, on two screens of different heights: all of it larger on the larger one,
the password's field as good to type in and click there, the clock never moved by what comes under it, and on a short one
no more than fits. How it all looks is by eye.

Run with: python3 tests/run.py lock_glance
"""
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

import test_lock_screen_qml as lock
from bar_fakes import private_bus

LOCK = 'modules/ii/lock'
# What an app sends with a notification, all of it a person's
SENT = {'title': 'Alice Doe wrote', 'body': 'the private message', 'icon': 'alice-face', 'app': 'Alice Doe'}
SEND = '''import sys, dbus
bus = dbus.SessionBus()
server = dbus.Interface(bus.get_object("org.freedesktop.Notifications", "/org/freedesktop/Notifications"), "org.freedesktop.Notifications")
app, entry, count, transient = sys.argv[1:]
hints = {"image-path": "%(icon)s"}
if entry: hints["desktop-entry"] = entry
if transient == "transient": hints["transient"] = True
for _ in range(int(count)):
    server.Notify(app, 0, "%(icon)s", "%(title)s", "%(body)s", [], hints, -1)
''' % SENT

# A desktop's, until a step plugs it in
BATTERY = '''pragma Singleton
import QtQuick
import Quickshell
Singleton {
    property bool available: false
    property real percentage: 0.8
    property bool isPluggedIn: available
    property bool isCharging: available
    property bool isLow: false
}
'''

# What the lock's surfaces show and say, and its parts
FUNCTIONS = '''
    function parts(name, screen) {
        return harness.all(Screens.surfaces[screen ?? 0].contentItem, c => c.objectName === name);
    }
    function words(item, out) {
        for (const child of item.children) {
            if (!child.visible)
                continue;
            for (const word of [child.text, child.Accessible.name, child.Accessible.description])
                if (typeof word === "string" && word.length > 0)
                    out.push(word);
            harness.words(child, out);
        }
        return out;
    }
    function glance(name) { // On each screen
        harness.seen[name] = Screens.surfaces.map(s => harness.all(s.contentItem, c => c.objectName === "lockGlance")[0])
            .map(loader => loader.item ? harness.words(loader, []) : null);
    }
    function holder() { // Of the keyboard: the glance's or not, and what it is
        const screen = [0, 1].find(n => harness.field(n).Window.window.activeFocusItem !== null && harness.field(n).Window.active) ?? 0;
        const item = harness.field(screen).Window.activeFocusItem;
        let up = item;
        while (up && up.objectName !== "lockGlance")
            up = up.parent;
        return [up ? "glance" : "", String(item).split("(")[0]];
    }
    property var lowest: ({}) // How far down the opacity of each part went since dips()
    function dips() {
        harness.lowest = { lockMusic: 1, lockNotifications: 1 };
        for (const name in harness.lowest) {
            const part = harness.parts(name)[0];
            part.opacityChanged.connect(() => harness.lowest[name] = Math.min(harness.lowest[name], part.opacity));
        }
    }
    readonly property var under: ["lockEvent", "lockMusic", "lockNotifications"]
    function places(name) { // Of the clock and the date, on each screen
        harness.seen[name] = [0, 1].map(screen => ["lockTime", "lockDate"].map(part => {
            const item = harness.parts(part, screen)[0];
            return item.mapToItem(null, 0, item.baselineOffset).y;
        }));
    }
    function shown(name) { // Of what's under them
        harness.seen[name] = [0, 1].map(screen => harness.under.map(part => harness.parts(part, screen)[0].visible));
    }
    function sizes(name) {
        harness.seen[name] = [0, 1].map(screen => [...["lockDate", ...harness.under, "lockPlay", "lockIndication"].map(part => harness.parts(part, screen)[0]),
            harness.field(screen), harness.confirm(screen), harness.button(screen, "dark_mode", "icon")].map(item => [item.width, item.height]));
    }
    function writes(name) { // The size of each word and symbol, of all but the time
        harness.seen[name] = Screens.surfaces.map(s => harness.all(s.contentItem, c => c.visible && c.text?.length > 0 && c.font && c.objectName !== "lockTime").map(c => [c.text, c.font.pixelSize]));
    }
    function icons() {
        return harness.all(harness.parts("lockNotifications")[0], c => c.appIconSource !== undefined).map(c => [c.appIcon, c.image, c.summary]);
    }
    function count(said) { // Of the first app, as a still's label has it
        const apps = JSON.parse(said)?.[2];
        return apps ? JSON.parse(apps)[1][0]?.[1] ?? 0 : 0;
    }
    function keep(most) { // The oldest notifications, as the later ones are dismissed
        Notifications.list.slice(most).forEach(notif => Notifications.discardNotification(notif.notificationId));
    }
    function finger() {
        PamLog.finger.finish(PamResult.Success);
        return 20;
    }
    function at(day, hour, minute, second) {
        DateTime.clock = { date: new Date(2026, 11, day, hour, minute, second ?? 0) };
    }
    function send(app, entry, count, kind) {
        Quickshell.execDetached(["python3", Quickshell.env("HOME") + "/send.py", app, entry, String(count), kind ?? ""]);
        return 1200;
    }
    function event(day, title, hour, minute, more) {
        const start = new Date(2026, 11, day, hour, minute);
        return Object.assign({ title, allDay: false, start, end: new Date(start.getTime() + 3600000), firstDay: true, lastDay: true, location: "", url: "" }, more ?? {});
    }
    function plan() {
        GoogleCalendar.load.succeed({
            "2026-12-26": [harness.event(26, "Holiday", 0, 0, { allDay: true }), harness.event(26, "Night train", 0, 0, { start: new Date(2026, 11, 25, 22, 0), end: new Date(2026, 11, 26, 23, 30) }),
                harness.event(26, "Clinic visit", 12, 15), harness.event(26, "Loan review", 18, 40)],
            "2026-12-27": [harness.event(27, "Notary", 9, 5)] });
    }
'''

EVENT_STEPS = '''
        () => { harness.plan(); harness.at(26, 10, 24);
                harness.halfway = () => harness.seen.coming = [0, 1].map(n => harness.parts("lockGlance", n)[0].status === Loader.Null);
                harness.lock(); return 1200; },
        () => { harness.glance("morning"); ForkConfig.options.lock.eventTitle = true; },
        () => { harness.glance("titled"); harness.at(26, 12, 14, 59); },
        () => { harness.glance("aSecondBefore"); harness.at(26, 12, 15); },
        () => { harness.glance("started"); harness.at(26, 18, 40); },
        () => { harness.glance("noneLeft"); harness.at(26, 23, 59, 59); },
        () => { harness.glance("lastSecond"); harness.at(27, 0, 0); },
        () => { harness.glance("midnight"); }'''

NOTIFICATION_STEPS = '''
        () => { Notifications.list; return 1000; }, // Its server starts as it is first asked for
        () => harness.send("Zapp", "zapp", 4),
        () => { GlobalStates.sidebarRightOpen = true; return harness.send("Zapp", "zapp", 1); },
        () => { GlobalStates.sidebarRightOpen = false; harness.lock(); return 1200; },
        () => { harness.glance("allSeen"); harness.seen.there = Notifications.list.length; return harness.send("Zapp", "zapp", 2); },
        () => harness.send("Mailer", "", 1),
        () => harness.send("%(app)s", "", 3),
        () => harness.send("Mailer", "", 1, "transient"),
        () => { harness.glance("came"); harness.seen.icons = harness.icons(); harness.seen.labels = harness.veils().map(v => v.said); Notifications.silent = true; return harness.send("Zapp", "zapp", 1); },
        () => { harness.glance("quiet"); Notifications.discardAllNotifications(); },
        () => harness.glance("gone")''' % SENT

MUSIC_STEPS = '''
        () => 1000,
        () => { harness.lock(); return 1500; },
        () => { harness.glance("playing"); harness.type("a"); harness.click(harness.parts("lockPlay")[0]); return 500; },
        () => { harness.seen.paused = !MprisController.isPlaying; harness.type("b"); harness.glance("whilePaused");
                harness.click(harness.button(0, "skip_next", "icon")); return 500; },
        () => { harness.type("c"); harness.glance("next"); harness.note("typed");
                harness.seen.tint = harness.parts("lockMusicTint")[0].opacity;
                const plate = Tokens.color.surfaceContainer; harness.seen.plate = [plate.r, plate.g, plate.b];
                harness.seen.words = ["lockMusicTitle", "lockMusicArtist"].map(name => { const c = harness.parts(name)[0].color; return [c.r, c.g, c.b]; }); },
        () => { harness.seen.tabbed = []; for (let n = 0; n < 16; n++) { // Held: it's the password's again as any key is let go
                    input.keyPress(Qt.Key_Tab);
                    harness.seen.tabbed.push(harness.holder());
                }
                input.keyRelease(Qt.Key_Tab); harness.seen.letGo = harness.holder(); },
        () => { harness.type("d"); harness.note("afterTab"); harness.click(harness.parts("lockPlay", 1)[0]); input.keyClick(Qt.Key_Space); return 500; },
        () => { harness.note("space"); harness.seen.playsAgain = MprisController.isPlaying; harness.click(harness.parts("lockPlay", 1)[0]); input.keyClick(Qt.Key_Return); return 500; },
        () => { harness.note("enter"); harness.seen.pausedAgain = !MprisController.isPlaying; PamLog.password.finish(PamResult.Failed); harness.dips(); return harness.send("Zapp", "zapp", 1); },
        () => { harness.seen.notificationCame = harness.lowest; harness.dips(); harness.plan(); harness.at(26, 10, 24); return 1000; },
        () => { harness.seen.eventCame = harness.lowest; Quickshell.execDetached(["sh", "-c", "kill $(cat ~/player.pid)"]); return 1000; },
        () => harness.glance("noPlayer")'''

STILL_STEPS = '''
        () => { harness.plan(); harness.at(26, 10, 24); harness.lock(); return 2000; },
        () => { harness.seen.first = harness.pictures(); harness.seen.said = harness.veils().map(v => v.said); harness.at(26, 12, 15); return 1000; },
        () => { harness.seen.later = harness.pictures(); harness.seen.laterSaid = harness.veils().map(v => v.said);
                PamLog.finger.finish(PamResult.Success); return 20; },
        () => { harness.seen.fresh = harness.veils().length; return 1500; },
        () => { harness.at(26, 10, 24); harness.lock(); return 2000; },
        () => { harness.at(26, 12, 15); PamLog.finger.finish(PamResult.Success); return 20; },
        () => { harness.look("stale"); return 1500; },
        () => harness.look("after")'''

# The frames of each screen's veil drawn by hand from when its still is up. A finger opens it each time
RACE_STEPS = '''
        () => { Notifications.list; return 1000; },
        () => harness.send("Zapp", "zapp", 3),
        () => { harness.lock(); return 2000; },
        () => { harness.seen.published = []; for (const veil of harness.veils())
                    veil.saidChanged.connect(() => harness.seen.published.push(harness.count(veil.said)));
                harness.keep(2); harness.keep(1); return 1000; },
        () => { harness.seen.once = harness.seen.published.slice(); Screens.byHand = true; return harness.send("Zapp", "zapp", 1); },
        () => { harness.seen.replaced = harness.veils().map(v => harness.count(v.said)); harness.keep(1); return harness.finger(); },
        () => { harness.look("dismissed"); Screens.byHand = false; return 1500; },

        () => { harness.lock(); return 2000; },
        () => { Screens.byHand = true; return harness.send("Zapp", "zapp", 1); },
        () => { harness.veils()[0].frame(); return harness.finger(); },
        () => { harness.look("stalled"); Screens.byHand = false; harness.keep(1); return 1500; },

        () => { harness.lock(); return 2000; },
        () => { Screens.byHand = true; return harness.send("Zapp", "zapp", 1); },
        () => { harness.veils().forEach(v => v.frameSwapped()); return harness.finger(); },
        () => { harness.look("earlierFrame"); Screens.byHand = false; harness.keep(1); return 1500; },

        () => { harness.lock(); return 2000; },
        () => { Screens.byHand = true; return harness.send("Zapp", "zapp", 1); },
        () => { harness.veils().forEach(v => v.frame()); harness.seen.kept = Object.keys(lazily.item.said).length; return harness.finger(); },
        () => { harness.seen.drawn = harness.veils().length; Screens.byHand = false; return 1500; },
        () => { harness.look("over"); harness.seen.forgotten = Object.keys(lazily.item.said).length; }'''

COVER_STEPS = '''
        () => { if (%(event)s) { harness.plan(); harness.at(26, 10, 24); } return 1000; },
        () => { harness.lock(); return 1500; },
        () => { harness.seen.rows = harness.parts("lockMusic").map(c => c.visible); MprisController.activePlayer.next(); return 250; }, // Its cover takes 0.4 s to come
        () => { harness.seen.notesMeanwhile = [0, 1].map(n => harness.parts("lockMusicNote", n)[0]?.visible); return 2250; },
        () => { harness.seen.titles = [0, 1].map(n => harness.parts("lockMusicTitle", n)[0].text); harness.seen.notes = [0, 1].map(n => harness.parts("lockMusicNote", n)[0].visible); harness.seen.covers = [0, 1].map(n => harness.parts("lockMusicCover", n)[0].visible); }'''

SCALE_STEPS = '''
        () => { Notifications.list; return 1000; },
        () => { harness.lock(); return 1500; },
        () => { harness.places("music"); Battery.available = true; harness.plan(); harness.at(26, 10, 24); return harness.send("Zapp", "zapp", 2); },
        () => { harness.places("all"); harness.shown("allShown"); harness.sizes("sizes"); harness.writes("writes");
                harness.click(harness.field(1)); harness.type("abc"); harness.note("typed");
                const field = harness.field(1), marks = harness.all(field, c => c.settle !== undefined);
                harness.seen.marks = marks.map(c => { const at = c.mapToItem(field, 0, 0); return [at.x, at.y, at.x + c.width, at.y + c.height]; });
                harness.seen.fieldSize = [field.width, field.height];
                const button = harness.confirm(1); input.mouseClick(button, button.width - 4, button.height / 2); },
        () => { harness.note("checking"); PamLog.password.finish(PamResult.Failed); harness.note("wrong");
                Quickshell.execDetached(["sh", "-c", "kill $(cat ~/player.pid)"]); Notifications.discardAllNotifications(); harness.at(26, 23, 0); return 1000; },
        () => { harness.places("nothing"); harness.shown("noneShown"); }'''

ON_END_STEPS = '''
        () => { Notifications.list; harness.plan(); harness.at(26, 10, 24); Battery.available = true; return 1000; },
        () => harness.send("Zapp", "zapp", 2),
        () => { harness.lock(); return 1500; },
        () => { harness.shown("allShown"); harness.sizes("sizes"); harness.writes("writes");
                harness.seen.stands = Screens.surfaces.map((s, n) => { const time = harness.parts("lockTime", n)[0]; return time.mapToItem(s.contentItem, 0, time.baselineOffset).y / s.contentItem.height; }); }'''

SHORT_STEPS = '''
        () => { Notifications.list; harness.plan(); harness.at(26, 10, 24); return 1000; },
        () => harness.send("Zapp", "zapp", 1),
        () => { harness.lock(); return 1500; },
        () => { harness.shown("onMains"); Battery.available = true; return 500; },
        () => harness.shown("charging")'''

BROKEN_STEPS = '''
        () => { harness.plan(); harness.at(26, 10, 24); harness.lock(); return 1500; },
        () => { harness.glance("broken"); harness.seen.scrims = [0, 1].map(screen => harness.parts("lockScrim", screen)[0].most); harness.type("right"); input.keyClick(Qt.Key_Return); },
        () => { harness.note("checking"); harness.seen.veils = harness.veils().length; PamLog.password.finish(PamResult.Success); harness.note("opened"); return 1000; },
        () => { harness.lock(); return 1000; },
        () => { harness.note("again"); }'''

SCRIM_STEPS = '''
        () => 2500,
        () => { harness.lock(); return 1200; },
        () => { const scrim = harness.parts("lockScrim")[0]; harness.seen.most = scrim.most;
                harness.seen.colours = [Tokens.color.onSurface, Tokens.color.surface].map(c => [c.r, c.g, c.b]); }'''

PATCH_STEPS = '''
        () => { Notifications.list; return 2500; },
        () => { harness.lock(); return 1200; },
        () => { harness.seen.nothing = harness.parts("lockScrim")[0].most; harness.plan(); harness.at(26, 10, 24); return harness.send("Zapp", "zapp", 1); },
        () => { harness.seen.shelf = harness.parts("lockScrim")[0].most; Notifications.discardAllNotifications(); return 500; },
        () => { harness.seen.gone = harness.parts("lockScrim")[0].most; }'''


def contrast(one, other):
    """WCAG 2's, of two colours of 0 to 1."""
    def luminance(colour):
        r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in colour)
        return 0.2126 * r + 0.7152 * g + 0.0722 * b
    light, dark = sorted((luminance(one), luminance(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def over(top, alpha, under):
    return [alpha * a + (1 - alpha) * b for a, b in zip(top, under)]


class GlanceHarness(lock.TwoMonitors):
    SIZES = ((1200, 1080),) * 2  # Of the two screens: room for all of it, as on a real one

    def make_home(self):
        super().make_home()
        session_lock = self.config / 'fakes/wayland/WlSessionLock.qml'
        one_size = '[1, 2].map(() => lock.surface.createObject(lock))'
        self.assertIn(one_size, session_lock.read_text())
        sizes = [{'implicitWidth': width, 'implicitHeight': height} for width, height in self.SIZES]
        session_lock.write_text(session_lock.read_text().replace(one_size, f'{json.dumps(sizes)}.map(size => lock.surface.createObject(lock, size))'))
        (self.config / 'services/Battery.qml').write_text(BATTERY)
        shell = self.config / 'shell.qml'
        text = shell.read_text().replace('component: Lock {}', 'id: lazily\n        component: Lock {}')
        shell.write_text(text.replace('    function lock() {', FUNCTIONS + '    function lock() {', 1))


@unittest.skipUnless(shutil.which('dbus-daemon'), 'dbus-daemon is required')
class OnABus(GlanceHarness):
    PLAYER = False
    NEXT_COVER = ''

    def make_home(self):
        super().make_home()
        (self.home / 'send.py').write_text(SEND)
        applications = self.home / '.local/share/applications'
        applications.mkdir(parents=True)
        for name, icon in (('Zapp', 'zapp-icon'), ('Mailer', 'mailer-icon')):
            (applications / f'{name.lower()}.desktop').write_text(f'[Desktop Entry]\nType=Application\nName={name}\nIcon={icon}\nExec=true\n')

    def run_once(self):
        try:
            import dbus  # noqa: F401
            import gi  # noqa: F401
        except ImportError:
            self.skipTest('python-dbus and PyGObject are required')
        bus, address = private_bus(self.scratch)
        self.addCleanup(bus.wait)
        self.addCleanup(bus.kill)
        patch = mock.patch.dict(os.environ, {'DBUS_SESSION_BUS_ADDRESS': address})
        patch.start()
        self.addCleanup(patch.stop)
        time.sleep(0.5)
        if self.PLAYER:
            player = subprocess.Popen([sys.executable, str(Path(__file__).parent / 'fake_mpris.py'), '', 'Playing', self.NEXT_COVER],
                                      env=dict(os.environ, FAKE_MPRIS_TITLE='Harbour Lights'))
            self.addCleanup(player.wait)
            self.addCleanup(player.kill)
            (self.home / 'player.pid').write_text(str(player.pid))
            time.sleep(0.5)
        super().run_once()


class NextEventTest(GlanceHarness):
    STEPS = EVENT_STEPS

    def said(self, name):
        first, second = self.seen[name]
        self.assertEqual(first, second, 'the two screens say the same')
        return [word for word in dict.fromkeys(first) if word != 'event']  # Less the symbol's own name

    # Loading it holds up the keys and the fade, the first time for a few hundred ms
    def test_none_of_it_loads_until_the_lock_is_all_in(self):
        self.assertEqual(self.seen['coming'], [True, True])

    def test_it_says_when_and_nothing_of_what_until_the_setting_asks_for_the_title(self):
        self.assertEqual(self.said('morning'), ['Next event', '12:15'])
        self.assertEqual(self.said('titled'), ['Clinic visit', '12:15'])

    def test_it_moves_on_as_the_event_starts_and_goes_with_the_last(self):
        self.assertEqual(self.said('aSecondBefore'), ['Clinic visit', '12:15'])
        self.assertEqual(self.said('started'), ['Loan review', '18:40'])
        self.assertEqual(self.said('noneLeft'), [])

    def test_at_midnight_the_new_day_s_shows(self):
        self.assertEqual(self.said('lastSecond'), [])
        self.assertEqual(self.said('midnight'), ['Notary', '09:05'])


class UnseenNotificationsTest(OnABus):
    STEPS = NOTIFICATION_STEPS

    def said(self, name):
        first, second = self.seen[name]
        self.assertEqual(first, second, 'the two screens say the same')
        return first

    def test_only_those_that_came_since_the_sidebar_was_open_count(self):
        self.assertEqual((self.seen['there'], self.said('allSeen')), (5, []))
        self.assertIn('Zapp, 2 notifications', self.said('came'))

    def test_one_that_only_passes_by_does_not_and_one_that_came_quietly_does(self):
        self.assertIn('Mailer, 1 notification', self.said('came'))
        self.assertIn('Zapp, 3 notifications', self.said('quiet'))

    def test_the_icon_is_the_installed_app_s_and_a_symbol_for_one_that_is_not(self):
        self.assertEqual(self.seen['icons'], [['', '', ''], ['mailer-icon', '', ''], ['zapp-icon', '', '']])

    def test_nothing_that_was_sent_is_shown_or_said(self):
        everything = json.dumps([self.seen[name] for name in ('came', 'quiet', 'labels', 'icons')])
        for sent in SENT.values():
            self.assertNotIn(sent, everything)
        self.assertIn('3 notifications', self.said('came'))

    def test_they_go_as_they_are_dismissed(self):
        self.assertEqual(self.said('gone'), [])


class MusicOnTheLockTest(OnABus):
    STEPS = MUSIC_STEPS
    PLAYER = True

    def test_a_button_acts_and_the_next_key_is_still_the_password_s(self):
        self.assertTrue(self.seen['paused'])
        self.assertIn('Wait', self.seen['next'][0])
        self.still_locked('typed', texts=['abc', 'abc'])

    def test_space_and_enter_after_a_button_are_the_password_s_too_on_the_other_screen(self):
        self.still_locked('space', texts=['abcd ', 'abcd '])
        self.assertTrue(self.seen["playsAgain"], 'the click played it, and the space paused nothing')
        self.assertTrue(self.seen['pausedAgain'], 'the click paused it, and Enter played nothing')
        self.still_locked('enter', waits=[True, True], texts=['abcd ', 'abcd '])

    def test_what_plays_shows_paused_too_until_the_player_goes(self):
        for name in ('playing', 'whilePaused'):
            self.assertIn('Harbour Lights', self.seen[name][0])
            self.assertEqual(*self.seen[name])
        self.assertNotIn('Harbour Lights', self.seen['noPlayer'][0])

    def test_tab_goes_where_it_went_and_never_to_the_music(self):
        ring = [what.split('_')[0] for _, what in self.seen['tabbed'][:5]]
        self.assertEqual(ring, ['PopupButton', 'PopupButton', 'PasswordGuardedIconToolbarButton', 'PasswordGuardedIconToolbarButton', 'ToolbarTextField'])
        self.assertEqual({where for where, _ in self.seen['tabbed']}, {''})
        self.assertIn('ToolbarTextField', self.seen['letGo'][1])
        self.still_locked('afterTab', texts=['abcd', 'abcd'])

    def test_what_comes_fades_in_and_what_it_moves_but_nothing_else(self):
        self.assertEqual(self.seen['notificationCame'], {'lockMusic': 1, 'lockNotifications': 0})
        self.assertEqual(self.seen['eventCame'], {'lockMusic': 0, 'lockNotifications': 0})

    def test_its_words_read_over_any_cover(self):
        plate = self.seen['plate']
        hides = 1 - self.seen['tint']
        for words in self.seen['words']:
            for cover in ([0, 0, 0], [1, 1, 1]):
                self.assertGreaterEqual(contrast(words, over(plate, hides, cover)), 4.5)


class StillTest(GlanceHarness):
    FINGERS = lock.LockScreenTest.FINGERS
    STEPS = STILL_STEPS

    def test_the_picture_that_fades_is_taken_again_as_what_it_says_changes(self):
        self.assertEqual((len(self.seen['first']), len(self.seen['later'])), (2, 2))
        self.assertFalse(set(self.seen['first']) & set(self.seen['later']))
        self.assertTrue(all('12:15' in said for said in self.seen['said']), self.seen['said'])
        self.assertTrue(all('18:40' in said for said in self.seen['laterSaid']), self.seen['laterSaid'])
        self.assertEqual(self.seen['fresh'], 2)

    def test_opened_before_that_nothing_fades_rather_than_what_is_no_longer_so(self):
        self.assertEqual((self.seen['stale']['locks'], self.seen['stale']['veils']), ([], []))
        self.assertEqual(self.seen['after']['veils'], [])


class StillRaceTest(OnABus):
    FINGERS = lock.LockScreenTest.FINGERS
    STEPS = RACE_STEPS

    def test_a_still_that_something_changed_under_is_taken_again_not_used(self):
        self.assertEqual(self.seen['once'], [1, 1])

    def test_one_not_drawn_yet_never_fades_though_the_last_one_said_what_is_so(self):
        self.assertEqual(self.seen['replaced'], [2, 2])
        self.assertEqual(self.seen['dismissed']['veils'], [])

    def test_one_screen_that_has_not_drawn_its_own_cuts_them_all(self):
        self.assertEqual(self.seen['stalled']['veils'], [])

    def test_a_frame_from_before_the_still_does_not_count(self):
        self.assertEqual(self.seen['earlierFrame']['veils'], [])

    def test_drawn_on_every_screen_it_fades(self):
        self.assertEqual((self.seen['drawn'], self.seen['over']['veils']), (2, []))

    def test_what_it_said_is_forgotten_once_open(self):
        self.assertEqual((self.seen['kept'], self.seen['forgotten']), (2, 0))


class CoverHarness(OnABus):
    PLAYER = True
    EVENT = 'false'
    STATUS = 200

    @property
    def STEPS(self):
        return COVER_STEPS % {'event': self.EVENT}

    def run_once(self):
        cover = self.scratch / 'cover.png'
        subprocess.run(['magick', '-size', '64x64', 'xc:red', str(cover)], check=True)
        self.asked = []

        class Covers(http.server.BaseHTTPRequestHandler):
            def do_GET(handler):
                self.asked.append(handler.path)
                time.sleep(0.4)  # So a second screen's own would come before this one is kept
                handler.send_response(self.STATUS)
                handler.end_headers()
                handler.wfile.write(cover.read_bytes())

            def log_message(self, *args):
                pass
        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Covers)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.NEXT_COVER = f'http://127.0.0.1:{server.server_address[1]}/cover'
        super().run_once()


class SharedCoverTest(CoverHarness):
    def test_a_song_that_changes_fetches_its_cover_once_for_both_screens(self):
        self.assertEqual((self.seen['titles'], self.seen['covers']), (['Wait', 'Wait'], [True, True]))
        self.assertEqual(self.asked, ['/cover'])
        self.assertEqual((self.seen['notesMeanwhile'], self.seen['notes']), ([False, False], [False, False]))  # Nothing blinks in its place


class HiddenMusicCoverTest(CoverHarness):
    SIZES = ((1200, 520),) * 2  # Room for the event and not for the music
    EVENT = 'true'

    def test_with_no_room_for_the_music_no_cover_is_fetched(self):
        self.assertEqual((self.seen['rows'], self.seen['titles']), ([False], ['Wait', 'Wait']))
        self.assertEqual(self.asked, [])


class MissingCoverTest(CoverHarness):
    STATUS = 404

    def test_a_cover_that_is_not_there_leaves_the_plate(self):
        self.assertEqual((self.seen['titles'], self.seen['covers']), (['Wait', 'Wait'], [False, False]))
        self.assertEqual(self.seen['notes'], [True, True])


class LargerScreenTest(OnABus):
    SIZES = ((1920, 1080), (2560, 1440))
    PLAYER = True
    STEPS = SCALE_STEPS

    def test_all_of_it_grows_with_the_screen(self):
        self.assertEqual(self.seen['allShown'], [[True] * 3] * 2)
        for small, large in zip(*self.seen['sizes']):
            for one, other in zip(small, large):
                self.assertAlmostEqual(other, one * 1440 / 1080, delta=max(2, 0.03 * other), msg=self.seen['sizes'])  # Whole pixels

    def test_so_does_every_word_and_symbol(self):
        small, large = self.seen['writes']
        self.assertEqual([text for text, _ in small], [text for text, _ in large])
        self.assertLessEqual({'Harbour Lights', 'Next event', 'keyboard_alt', 'arrow_right_alt', 'power_settings_new', '2', '80% • Charging'}, {text for text, _ in small})
        for (text, one), (_, other) in zip(small, large):
            self.assertAlmostEqual(other, one * 1440 / 1080, delta=2, msg=text)  # A symbol's is even

    def test_the_clock_stays_where_it_is_whatever_comes_or_goes(self):
        self.assertEqual(self.seen['noneShown'], [[False] * 3] * 2)
        self.assertEqual(self.seen['all'], self.seen['music'])
        self.assertEqual(self.seen['nothing'], self.seen['music'])
        (small, _), (large, _) = self.seen['music']
        self.assertAlmostEqual(small / 1080, large / 1440, delta=0.001)
        self.assertLess(small, 1080 / 2)  # In the upper half, with the room for the rest under it

    def test_its_field_takes_the_password_and_shows_each_key_inside_it(self):
        self.still_locked('typed', texts=['abc', 'abc'])
        width, height = self.seen['fieldSize']
        self.assertEqual(len(self.seen['marks']), 3)
        for left, top, right, bottom in self.seen['marks']:
            self.assertTrue(0 <= left < right <= width and 0 <= top < bottom <= height, self.seen['marks'])

    def test_a_click_by_the_edge_of_its_arrow_asks_and_a_wrong_password_is_said(self):
        self.still_locked('checking', waits=[True, True])
        self.still_locked('wrong', texts=['', ''], says=['Incorrect password'] * 2, open=[True, True])


class ScreenOnEndTest(OnABus):
    SIZES = ((1080, 1920), (1920, 1080))
    PLAYER = True
    STEPS = ON_END_STEPS

    def test_all_but_the_time_goes_by_the_shorter_side(self):
        self.assertEqual(self.seen['allShown'], [[True] * 3] * 2)
        self.assertEqual(*self.seen['sizes'])
        self.assertEqual(*self.seen['writes'])

    def test_the_time_stands_at_a_third_of_the_height_either_way(self):
        for share in self.seen['stands']:
            self.assertAlmostEqual(share, 0.33, delta=0.001)  # A whole pixel


class ShortScreenTest(OnABus):
    SIZES = ((1280, 720), (1920, 1080))
    PLAYER = True
    STEPS = SHORT_STEPS

    def test_what_does_not_fit_over_the_toolbars_is_left_out_there_alone(self):
        self.assertEqual(self.seen['onMains'], [[True] * 3] * 2)
        self.assertEqual(self.seen['charging'], [[True, True, False], [True] * 3])


class BrokenPartsTest(GlanceHarness):
    STEPS = BROKEN_STEPS

    def make_home(self):
        super().make_home()
        for name in ('LockGlance.qml', 'LockBackdrop.qml'):
            path = self.config / LOCK / name
            path.write_text(path.read_text() + '\nnot QML {\n')

    def test_the_lock_comes_without_them_and_opens_and_locks_again(self):
        self.assertEqual(self.seen['broken'], [None, None])
        self.assertEqual(self.seen['scrims'], [0.3, 0.3])
        self.still_locked('checking', texts=['right', 'right'])
        self.unlocked('opened')
        self.still_locked('again', texts=['', ''], open=[True, True])

    def test_and_still_leaves_a_picture_to_fade(self):
        self.assertEqual(self.seen['veils'], 2)


@unittest.skipUnless(shutil.which('magick'), 'ImageMagick is required')
class ScrimHarness(GlanceHarness):
    STEPS = SCRIM_STEPS
    PICTURE = ()
    BLUR = True

    def make_home(self):
        super().make_home()
        wallpaper = self.home / 'wall paper.png'
        subprocess.run(['magick', '-size', '1920x1080', *self.PICTURE, str(wallpaper)], check=True)
        for name in ('config.json', 'fork.json'):
            path = self.home / 'config/illogical-impulse' / name
            path.write_text(json.dumps(dict(json.loads(path.read_text()), background={'wallpaperPath': str(wallpaper)}, lock={'blur': {'enable': self.BLUR}})))


class LightWallpaperTest(ScrimHarness):
    PICTURE = ('xc:white',)

    def test_it_is_darkened_until_the_words_read_and_no_more(self):
        words, surface = self.seen['colours']
        self.assertGreaterEqual(contrast(words, over(surface, self.seen['most'], [1, 1, 1])), 4.5)
        self.assertLess(contrast(words, over(surface, self.seen['most'] - 0.05, [1, 1, 1])), 4.5)


class DarkWallpaperTest(ScrimHarness):
    PICTURE = ('xc:#101018', '-fill', 'white', '-draw', 'rectangle 0,0 500,300')  # With a light corner, away from the words

    def test_it_keeps_the_scrim_it_always_had(self):
        self.assertEqual(self.seen['most'], 0.3)


class LightPatchTest(ScrimHarness, OnABus):
    STEPS = PATCH_STEPS
    BLUR = False  # Measured finer, and with no scrim where none is needed
    PICTURE = ('xc:#101018', '-fill', 'white', '-draw', 'rectangle 0,480 1920,950')  # From under the event's line to over the toolbars

    def test_only_what_is_under_words_darkens_it(self):
        self.assertEqual((self.seen['nothing'], self.seen['gone']), (0, 0))
        self.assertGreater(self.seen['shelf'], 0.5)


if __name__ == '__main__':
    unittest.main()
