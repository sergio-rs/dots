#!/usr/bin/env python3
"""The real PopupFrame in isolated, offscreen Quickshell (tests/shell_harness.py), on a bar of two
widgets and an empty stretch, driven by QtTest's mouse moves: the popup window is created at its
final size, a popup closed while the pointer is on it opens again on the next hover, and hover
intent: a sweep across the bar opens nothing, a popup opens once the pointer rests on its widget,
and moving on from an open one switches at once, in its own style and size, without Hyprland's entrance.
Run with: python3 tests/run.py bar_popup_window
"""
import json
import unittest

from shell_harness import ShellHarnessTest

# Each step is [ms to wait before it, what it does]; the last one quits. After the first, a function in place of
# the ms is waited on until it returns true.
HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic

import qs
import qs.modules.common
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts
import QtTest
import Quickshell
import Quickshell.Wayland

ShellRoot {
    id: harnessRoot
    property real firstHeight: -1
    property int contentClicks: 0
    property bool keyboardDropped: false
    property int opened: 0
    property int openedB: 0
    property real firstHeightB: -1
    property int firstStyleB: -1
    // Each time the first card's window goes: whether its content is in another card then, read as it goes rather than
    // a set time after the hover (on CI's loaded cores the window was still up 50 ms after it)
    property var lentAsCardWent: []

    component Content: ColumnLayout {
        anchors.centerIn: parent
        spacing: 10
        PopupHeader { icon: "memory"; title: "Resources" }
        PopupRow { icon: "memory"; label: "Memory in use"; value: "47%%" }
        Rectangle {
            Layout.fillWidth: true; Layout.minimumWidth: 340; implicitHeight: 34
            MouseArea { objectName: "contentButton"; anchors.fill: parent; onClicked: harnessRoot.contentClicks++ }
        }
        PopupCallout {
            text: "Not set up: no key at ~/.ssh/homeserver-bar yet. Disk, memory and deploy show up once it is, from the homeserver runbook."
        }
    }

    // Offscreen, every window sits at the origin, the pointer starting there too: the widgets are
    // far along the bar, off the popups' windows, so a popup never opens under the pointer.
    FloatingWindow {
        implicitWidth: 1600
        implicitHeight: 40

        MouseArea {
            id: trigger
            x: 1200
            width: 100
            height: 40
            hoverEnabled: true
        }
        MouseArea {
            id: triggerB
            x: 1300
            width: 101 // Odd beside the others' even: centred under one of them, a card's edge would fall on half a pixel
            height: 40
            hoverEnabled: true
        }
        MouseArea {
            id: triggerTall
            x: 1400
            width: 100
            height: 40
            hoverEnabled: true
        }
        // A card with more than any screen holds, as the updates card's summary was on a laptop, its column of one
        // width and a text in it asking for six times that, as the Weather card's condition did
        PopupFrame {
            id: tallPopup
            hoverTarget: triggerTall
            ColumnLayout {
                anchors.top: parent.top
                anchors.topMargin: Appearance.sizes.popupMargin
                anchors.horizontalCenter: parent.horizontalCenter
                width: 340
                Item { implicitWidth: 2040; Layout.fillWidth: true }
                Repeater {
                    model: 60
                    PopupRow { label: "Row " + (index + 1) }
                }
            }
        }
        // A card that eases its changes (animateChanges), its content centred in it: rows that come once it's up
        MouseArea {
            id: triggerEasing
            x: 1100
            width: 100
            height: 40
            hoverEnabled: true
        }
        PopupFrame {
            id: easingPopup
            hoverTarget: triggerEasing
            animateChanges: true
            property int rows: 1
            ColumnLayout {
                anchors.centerIn: parent
                Repeater {
                    model: easingPopup.rows
                    PopupRow { label: "Row " + (index + 1) }
                }
            }
        }
        // The rest of the bar: no widget.

        PopupFrame {
            id: popup
            hoverTarget: trigger
            onItemChanged: if (popup.item) {
                harnessRoot.opened++;
                if (harnessRoot.firstHeight < 0)
                    harnessRoot.firstHeight = popup.item.implicitHeight;
            } else {
                harnessRoot.lentAsCardWent.push(popup.contentItem.parent?.objectName === "lentLayer");
            }
            Content {}
        }
        PopupFrame {
            id: popupB
            hoverTarget: triggerB
            style: PopupFrame.Glance
            onItemChanged: if (popupB.item) {
                harnessRoot.openedB++;
                harnessRoot.firstHeightB = popupB.item.implicitHeight;
                harnessRoot.firstStyleB = popupB.contentItem.children[0].popupStyle;
            }
            Content {}
        }
    }

    TestCase {
        id: pointer
        name: "pointer"
        when: false
    }
    function hoverA() { pointer.mouseMove(trigger, 10, 10); }
    function hoverB() { pointer.mouseMove(triggerB, 10, 10); }
    function hoverTall() { pointer.mouseMove(triggerTall, 10, 10); }
    function hoverEasing() { pointer.mouseMove(triggerEasing, 10, 10); }
    function hoverBar() { pointer.mouseMove(trigger, 300, 10); }
    function say(key, value) { console.log("TEST " + key + ": " + value); }
    function find(item, name) {
        if (!item || item.objectName === name)
            return item;
        for (const child of item.children) {
            const found = find(child, name);
            if (found)
                return found;
        }
        return null;
    }

    StepTimer { // While an easing card resizes: where its content starts in the card, and how tall the card is
        id: easingWatch
        property var tops: []
        property var heights: []
        interval: 4
        function top() {
            return easingPopup.contentItem.mapToItem(find(easingPopup.item.contentItem, "popupBackground"), 0, 0).y;
        }
        onFired: {
            easingWatch.tops.push(easingWatch.top());
            easingWatch.heights.push(find(easingPopup.item.contentItem, "popupBackground").height);
        }
    }
    StepTimer { // While a card travels: where each one's card is, from its first frame on
        id: travelWatch
        property real turnAt: -1
        property var aHome: null
        property var bFirst: null
        property bool bBetween: false
        property var cFirst: null
        property var cLast: null
        property var bUnderC: null // B's card from the third's first frame until it goes: [least x, most x]
        interval: 4
        function card(frame) {
            return frame.item?.shown ? find(frame.item.contentItem, "popupBackground") : null;
        }
        function report() {
            return { aHome: travelWatch.aHome, bFirst: travelWatch.bFirst, bBetween: travelWatch.bBetween, turnAt: travelWatch.turnAt,
                bHome: popupB.item ? popupB.item.homeX : (travelWatch.bHomeSeen ?? -1), cFirst: travelWatch.cFirst,
                cLast: travelWatch.cLast, cHome: tallPopup.item.homeX, bUnderC: travelWatch.bUnderC, aBack: popup.contentItem.parent === popup.parking };
        }
        property var bHomeSeen
        function setOff() { // B has left A's place, where it covered A for its first frames
            const b = travelWatch.card(popupB);
            return b !== null && travelWatch.aHome !== null && Math.abs(b.x - travelWatch.aHome[0]) > 1;
        }
        function arrived() { // The third is in its own place, and what the cards faded out on the way is back in its own
            return travelWatch.cFirst !== null && tallPopup.item?.travel === 1 && popup.contentItem.parent === popup.parking;
        }
        onFired: travelWatch.look()
        function look() {
            const a = travelWatch.card(popup), b = travelWatch.card(popupB), c = travelWatch.card(tallPopup);
            if (a && !travelWatch.aHome)
                travelWatch.aHome = [a.x, a.width];
            if (b) {
                travelWatch.bHomeSeen = popupB.item.homeX;
                if (!travelWatch.bFirst)
                    travelWatch.bFirst = [b.x, b.width];
                const lo = Math.min(travelWatch.aHome[0], popupB.item.homeX), hi = Math.max(travelWatch.aHome[0], popupB.item.homeX);
                travelWatch.bBetween = travelWatch.bBetween || (b.x > lo + 1 && b.x < hi - 1);
            }
            if (c) {
                if (!travelWatch.cFirst)
                    travelWatch.cFirst = [c.x, c.width];
                travelWatch.cLast = [c.x, c.width];
                if (b)
                    travelWatch.bUnderC = travelWatch.bUnderC ? [Math.min(travelWatch.bUnderC[0], b.x), Math.max(travelWatch.bUnderC[1], b.x)] : [b.x, b.x];
            }
        }
    }
    // The second's and the third's first frame as it comes, and each move of the second: a card taken over goes two frames
    // after the next one's first, which a poll missed on loaded cores
    Connections {
        target: travelWatch.running ? popupB.item : null
        function onShownChanged() { travelWatch.look(); }
    }
    Connections {
        target: travelWatch.running ? tallPopup.item : null
        function onShownChanged() { travelWatch.look(); }
    }
    Connections {
        target: travelWatch.running ? popupB.item?.cardBackground ?? null : null
        function onXChanged() { travelWatch.look(); }
    }
    StepTimer { // A detail opened in a card's place and the way back: where each card is on its first frame, and its home
        id: detailWatch
        property var firsts: ({})
        interval: 4
        onFired: {
            for (const [key, frame] of [["detail", popupB], ["back", popup]]) {
                const card = travelWatch.card(frame);
                if (card && !detailWatch.firsts[key] && (key === "detail" || frame.takeoverPopup === popupB))
                    detailWatch.firsts[key] = [card.x, frame.item.homeX];
            }
        }
    }
    StepTimer { // A card opened in another's place: a click on it as its first frame comes, and how long that is after
        // the press that asked for it
        id: clickWatch
        property var frame: null
        property real since: 0
        property var first: null
        interval: 4
        function watch(frame) {
            clickWatch.frame = frame;
            clickWatch.since = Date.now();
            clickWatch.first = null;
            clickWatch.start();
        }
        onFired: {
            if (!clickWatch.frame.item?.shown)
                return;
            clickWatch.stop();
            const before = harnessRoot.contentClicks, after = Date.now() - clickWatch.since;
            // Its own button: a card that travels also holds the last one's content on its way out, which takes none
            pointer.mouseClick(find(clickWatch.frame.contentItem, "contentButton"), 10, 10);
            clickWatch.first = [after, harnessRoot.contentClicks - before];
        }
    }
    StepTimer { // A card's first frame on: its state and how far it has grown, read as that frame comes rather than a set
        // time after the hover (CI's loaded cores drew it later than that)
        id: growWatch
        property var first: null
        interval: 4
        running: growWatch.first === null
        onFired: {
            const card = popup.item?.shown ? find(popup.item.contentItem, "popupCard") : null;
            if (card)
                growWatch.first = [card.state, card.transform[0].xScale, harnessRoot.opened];
        }
    }
    Connections { // While a card opens in a pinned one's place: at each change of what the focus grab holds, how many
        // cards it holds and whether one of them is on screen
        id: grabWatch
        target: GlobalFocusGrab
        enabled: false
        property var held: []
        function onDismissableChanged() {
            grabWatch.held.push([GlobalFocusGrab.dismissable.length, GlobalFocusGrab.dismissable.some(w => w?.shown === true)]);
        }
    }
    Connections { // The first card's content, lent to the second, as the first takes it back: how far it had faded
        // there, and how clear it is in its own card, both on that change itself. Read on a poll, the first was a
        // frame old, and the second was read before the pointer turned back
        id: backWatch
        target: popup.contentItem
        enabled: false
        property bool turned: false
        property Item holder: null
        property real lent: -1
        property real first: -1
        function turn() {
            backWatch.holder = popup.contentItem.parent;
            backWatch.turned = popup.item === null && backWatch.holder?.objectName === "lentLayer";
            backWatch.enabled = true;
            hoverA();
        }
        function own() {
            return popup.item ? find(popup.item.contentItem, "cardContent") : null;
        }
        function onParentChanged() {
            const own = backWatch.own();
            if (backWatch.first >= 0 || !own || popup.contentItem.parent?.parent?.parent !== own)
                return;
            backWatch.lent = backWatch.holder.opacity;
            backWatch.first = own.opacity;
        }
    }
    StepTimer { // While a sweep runs: whether the card passed over shows, and whether the first goes before the next has drawn
        id: sweepWatch
        property bool skippedShown: false
        property bool cut: false
        interval: 4
        onFired: {
            const skipped = popupB.item ? find(popupB.item.contentItem, "popupCard") : null;
            sweepWatch.skippedShown = sweepWatch.skippedShown || (skipped !== null && skipped.opacity > 0);
            sweepWatch.cut = sweepWatch.cut || (popup.item !== null && popup.hidden && !(tallPopup.item?.shown ?? false));
        }
    }
    property var steps: [%s]
    property int step: 0
    Timer {
        id: stepTimer
        property var waitsOn: null // What the next step waits on, if not a time; after 5 s it runs anyway, and fails on what it reads
        property real since: 0
        running: Config.ready
        interval: harnessRoot.steps[0][0]
        onTriggered: {
            if (stepTimer.waitsOn && !stepTimer.waitsOn() && Date.now() - stepTimer.since < 5000) {
                stepTimer.restart();
                return;
            }
            try {
                harnessRoot.steps[harnessRoot.step++][1]();
            } catch (error) {
                harnessRoot.say("step " + harnessRoot.step + " failed", error);
                harnessRoot.say("load ok", true);
                Qt.quit();
                return;
            }
            if (harnessRoot.step < harnessRoot.steps.length) {
                const wait = harnessRoot.steps[harnessRoot.step][0];
                stepTimer.waitsOn = typeof wait === "function" ? wait : null;
                stepTimer.since = Date.now();
                stepTimer.interval = stepTimer.waitsOn ? 4 : wait;
                stepTimer.restart();
            }
        }
    }
}
'''

QUIT = '[0, () => { say("load ok", true); Qt.quit(); }]'

# Offscreen has no layer shell, so the popup's PanelWindow is swapped for a FloatingWindow taking the same properties,
# and its WlrLayershell lines are left out, but for whether it takes the keyboard.
PANEL_STUB = '''import QtQuick
import Quickshell

FloatingWindow {
    component Anchors: QtObject { // PanelWindow's own are booleans too
        property bool left
        property bool right
        property bool top
        property bool bottom
    }
    component Edges: QtObject {
        property real left
        property real right
        property real top
        property real bottom
    }
    property Anchors anchors: Anchors {}
    property Edges margins: Edges {}
    property int exclusionMode
    property int keyboardFocus
}
'''


# The real PopupFrame in a test's copy of the shell, its window the stand-in.
def offscreen_popup_window(config):
    bar = config / 'modules/ii/bar'
    (bar / 'OffscreenPanelWindow.qml').write_text(PANEL_STUB)
    popup = bar / 'PopupFrame.qml'
    lines = popup.read_text().replace('component: PanelWindow {', 'component: OffscreenPanelWindow {').replace('WlrLayershell.keyboardFocus:', 'keyboardFocus:').splitlines()
    popup.write_text('\n'.join(line for line in lines if not line.strip().startswith('WlrLayershell.')))


class PopupHarnessTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('GlobalFocusGrab.qml',)
    CONFIG = {}
    STEPS = []

    @classmethod
    def setUpClass(cls):
        cls.SHELL = HARNESS % ', '.join(cls.STEPS + [QUIT])
        super().setUpClass()

    def setUp(self):
        super().setUp()
        if self.run_once is None:
            offscreen_popup_window(self.config)


class PopupWindowTest(PopupHarnessTest):
    STEPS = [
        '[500, () => hoverA()]',
        '''[500, () => {
            say("first height", firstHeight);
            say("settled height", popup.item.implicitHeight);
            pointer.mouseMove(trigger, 10, -50);
            const background = find(popup.item.contentItem, "popupBackground");
            pointer.mouseMove(background, background.width / 2, background.height / 2);
            say("hovered on the popup", popup.popupHovered);
            popup.forceClose();
            say("closed under the pointer", popup.hidden);
        }]''',
        '[500, () => { say("hovered once closed", popup.popupHovered); hoverA(); }]',
        '[500, () => { say("open on the next hover", popup.item !== null); hoverBar(); }]',
        '[500, () => say("closed after leaving", popup.item === null)]',
    ]

    def test_a_popup_opens_at_its_final_size_and_after_closing_under_the_pointer(self):
        values = self.run_harness()
        # The callout's wrapping line is measured before the window exists, so the window never grows after it maps.
        self.assertEqual(values['first height'], values['settled height'])
        self.assertEqual(values['hovered on the popup'], 'true')
        # Closed while hovered (Bitwarden's copy, the tray's overflow): it fades out, and hovering its widget still opens it.
        self.assertEqual(values['closed under the pointer'], 'true')
        self.assertEqual(values['hovered once closed'], 'false')
        self.assertEqual(values['open on the next hover'], 'true')
        self.assertEqual(values['closed after leaving'], 'true')


# Hyprland ends the focus grab of what opened meanwhile when a window goes that it has down as focused and that no longer
# takes the keyboard: a sidebar opened with a pinned card under the pointer closed at once (25 Dec 2026). In a real
# Hyprland: test_pinned_card_nested_hyprland.py.
class LeavingKeyboardTest(PopupHarnessTest):
    STEPS = [
        '[100, () => popup.togglePin()]',
        """[500, () => {
            say("pinned", popup.item.keyboardFocus !== WlrKeyboardFocus.None);
            GlobalStates.sidebarLeftOpen = true;
            say("on its way out", popup.leaving && !popup.pinned);
            harnessRoot.keyboardDropped = popup.item.keyboardFocus === WlrKeyboardFocus.None;
            popup.item.keyboardFocusChanged.connect(() => harnessRoot.keyboardDropped = true);
        }]""",
        """[() => popup.item === null, () => {
            say("kept to the end", !harnessRoot.keyboardDropped);
            GlobalStates.sidebarLeftOpen = false;
            popup.togglePin();
        }]""",
        """[500, () => {
            popup.forceClose();
            say("closed on its own", popup.leaving && popup.item.keyboardFocus === WlrKeyboardFocus.None);
        }]""",
    ]

    def test_a_pinned_card_a_panel_closes_takes_the_keyboard_until_its_window_goes(self):
        values = self.run_harness()
        self.assertEqual(values['pinned'], 'true')
        self.assertEqual(values['on its way out'], 'true')
        self.assertEqual(values['kept to the end'], 'true')
        self.assertEqual(values['closed on its own'], 'true', 'the window under it gets the keyboard back at once')


class HoverIntentTest(PopupHarnessTest):
    STEPS = [
        # A sweep: across both widgets and off them, faster than the open delay.
        '[500, () => { hoverA(); hoverB(); hoverBar(); }]',
        # Resting on a widget for less than the delay, then leaving: an aborted open.
        '[400, () => { say("windows after a sweep", opened + openedB); hoverA(); }]',
        '[60, () => { say("open before the delay", popup.item !== null); hoverBar(); }]',
        '[400, () => { say("windows after an aborted open", opened + openedB); hoverA(); }]',
        # Resting: it opens; then moving on to the next widget switches at once.
        '''[400, () => {
            say("open after resting", popup.item !== null);
            say("entrance on a cold open", popup.entrance);
        }]''',
        # Once the first has grown in: a card still growing is not travelled from but crossfaded with, and on CI's loaded
        # cores it was still growing 400 ms after the hover
        '''[() => popup.item?.carriable === true, () => {
            hoverB();
            say("next open at once", popupB.item !== null);
            say("last whole till the next is drawn", popup.item !== null && !popup.hidden);
            say("window across the bar", popupB.item.implicitWidth === popupB.barScreen.width);
            say("entrance on a warm switch", popupB.entrance);
        }]''',
        # The popup switched to is made in its own style (Glance, the first is Card) and at its final size.
        '''[50, () => {
            say("switched style first", firstStyleB);
            say("switched style settled", popupB.contentItem.children[0].popupStyle);
            say("switched height first", firstHeightB);
            say("switched height settled", popupB.item.implicitHeight);
        }]''',
        '''[400, () => {
            // As its card went, its content was fading out in the next card, which took its place
            say("first fading under it", popup.item === null && lentAsCardWent[0] === true);
            say("first content back", popup.contentItem.parent === popup.parking);
            hoverBar();
        }]''',
        # Just after the last one has faded out, still warm: back onto a widget opens at once.
        '[500, () => { say("first gone after fading", popup.item === null); say("all closed", popup.item === null && popupB.item === null); hoverA(); say("open at once while warm", popup.item !== null); hoverBar(); }]',
        # Long after: cold again, so the delay is back.
        '[900, () => { hoverB(); say("open at once when cold", popupB.item !== null); }]',
        '[400, () => say("open after resting when cold", popupB.item !== null)]',
    ]

    def test_a_popup_opens_on_a_resting_pointer_and_switches_at_once(self):
        values = self.run_harness()
        self.assertEqual(values['windows after a sweep'], '0')
        self.assertEqual(values['open before the delay'], 'false')
        self.assertEqual(values['windows after an aborted open'], '0')
        self.assertEqual(values['open after resting'], 'true')
        self.assertEqual(values['next open at once'], 'true')
        # The next card shows at once at its own size, nothing travelling; the last stays under it until it's drawn, then goes.
        # Its window spans the bar from the start, so nothing resizes a window that's up as the card travels
        self.assertEqual(values['window across the bar'], 'true')
        self.assertEqual(values['first fading under it'], 'true')
        self.assertEqual(values['first content back'], 'true')
        # The last card doesn't start fading until the next one's window has drawn, so no frame shows neither
        self.assertEqual(values['last whole till the next is drawn'], 'true')
        self.assertEqual(values['first gone after fading'], 'true')
        # Hyprland's popin plays on a cold open only: a switch maps under the namespace with no animation.
        self.assertEqual(values['entrance on a cold open'], 'true')
        self.assertEqual(values['entrance on a warm switch'], 'false')
        self.assertEqual(values['switched style first'], '2')
        self.assertEqual(values['switched style settled'], '2')
        self.assertEqual(values['switched height first'], values['switched height settled'])
        self.assertEqual(values['all closed'], 'true')
        self.assertEqual(values['open at once while warm'], 'true')
        self.assertEqual(values['open at once when cold'], 'false')
        self.assertEqual(values['open after resting when cold'], 'true')


class AlongTheBarTest(PopupHarnessTest):
    STEPS = [
        '[500, () => hoverA()]',
        # Off its widget onto the bar, as on the way to a widget further along: it stays while the pointer is on the bar
        '[500, () => { GlobalStates.hoveredBar = trigger.QsWindow.window; hoverBar(); }]',
        '[500, () => { say("open along the bar", popup.item !== null && !popup.leaving); hoverB(); }]',
        '[400, () => { say("handed over along the bar", popupB.item !== null && popup.item === null); hoverBar(); }]',
        # Off the bar: it goes after the usual delay
        '[400, () => { say("still open on the bar", popupB.item !== null && !popupB.leaving); GlobalStates.hoveredBar = null; }]',
        '[500, () => say("closed off the bar", popupB.item === null)]',
    ]

    def test_a_card_stays_while_the_pointer_moves_along_the_bar(self):
        values = self.run_harness()
        self.assertEqual(values['open along the bar'], 'true')
        self.assertEqual(values['handed over along the bar'], 'true')
        self.assertEqual(values['still open on the bar'], 'true')
        self.assertEqual(values['closed off the bar'], 'true')


class TravelTest(PopupHarnessTest):
    SCREEN_WIDTH = 1920 # The widgets are far along the bar: each card in its own place under its own
    STEPS = [
        # A card is in its place 219 ms after it sets off and within 5 px of it after 110, while the third card's window
        # takes hundreds to draw on loaded cores. Ten times slower, the third takes over mid-way however late it draws.
        # Past 300 ms a card nobody covers yet goes by itself (leaveTimer), and the next has nowhere to start from: not here
        '[500, () => { Tokens.motion.move.settle *= 10; hoverA(); }]',
        # Grown in: a card still growing is crossfaded with, not travelled from
        '[() => popup.item?.carriable === true, () => { travelWatch.look(); travelWatch.start(); hoverB(); popup.leaveTimer.stop(); }]',
        # Mid-way to the second widget's place, on to the third: the card turns from where it is
        '[() => travelWatch.setOff(), () => { travelWatch.turnAt = travelWatch.card(popupB).x; Tokens.motion.move.settle /= 10; hoverTall(); popupB.leaveTimer.stop(); }]',
        '[() => travelWatch.arrived(), () => { travelWatch.triggered(); travelWatch.stop(); say("travel", JSON.stringify(travelWatch.report())); }]',
    ]

    def check(self, travel):
        # B, switched to along the bar, starts where A is and as wide, then moves to its own place, through the way
        self.assertAlmostEqual(travel['bFirst'][0], travel['aHome'][0], delta=1)
        self.assertAlmostEqual(travel['bFirst'][1], travel['aHome'][1], delta=1)
        self.assertTrue(travel['bBetween'], 'B passes between the two places rather than jumping')
        # The third, taken on mid-way, starts where B is then, not where B was going, and ends at its own place
        self.assertGreaterEqual(travel['cFirst'][0], travel['turnAt'] - 1)
        self.assertLess(travel['cFirst'][0], travel['bHome'] - 5)
        self.assertAlmostEqual(travel['cLast'][0], travel['cHome'], delta=1)
        # B, taken over, stops where it is under the third until it goes, rather than going on beside it
        self.assertIsNotNone(travel['bUnderC'])
        self.assertAlmostEqual(travel['bUnderC'][0], travel['bUnderC'][1], delta=1)
        self.assertAlmostEqual(travel['bUnderC'][0], travel['cFirst'][0], delta=1)
        # A's content, in B and then in the third as they fade it out, is back in its place once they have
        self.assertTrue(travel['aBack'])

    def test_a_card_switched_to_along_the_bar_travels_from_where_the_last_is(self):
        travel = json.loads(self.run_harness()['travel'])
        self.check(travel)
        homes = [travel['aHome'][0], travel['bHome'], travel['cHome']]
        self.assertEqual(homes, [round(home) for home in homes], 'each card rests on a whole pixel, under a widget of odd or even width')


class TravelReducedMotionTest(TravelTest):
    CONFIG = {'appearance': {'reducedMotion': True}}

    def check(self, travel):
        # Reduce motion: the card covers the last for its first frames, then is in its own place at once, never between,
        # its content still fading
        self.assertAlmostEqual(travel['bFirst'][0], travel['aHome'][0], delta=1)
        self.assertFalse(travel['bBetween'], 'B jumps to its place')
        self.assertAlmostEqual(travel['cLast'][0], travel['cHome'], delta=1)
        self.assertTrue(travel['aBack'])


class ReversalTest(PopupHarnessTest):
    SCREEN_WIDTH = 1920
    STEPS = [
        # The content fades out of the second card in 100 ms and is under 5% 50 ms after the first card goes, while the
        # first card's new window takes 35 ms to draw, and 60 on loaded cores. Ten times slower, the first card takes its
        # content back mid-way however late it draws
        '[500, () => { Tokens.motion.popupSwitchExit.settle *= 10; hoverA(); }]',
        '[() => popup.item?.carriable === true, () => hoverB()]',  # Grown in: a card still growing is crossfaded with
        # Back as soon as the first card has gone, its content fading out in the second
        '[() => popup.item === null, () => backWatch.turn()]',
        # Once the first card is back in its place: its content, which fades in as the card sets off, has had its time
        '''[() => backWatch.first >= 0 && popup.item?.travel === 1, () => {
            say("back", JSON.stringify([backWatch.turned, backWatch.lent, backWatch.first, backWatch.own().opacity]));
        }]''',
    ]

    def test_back_to_the_last_card_mid_way_its_content_goes_on_from_where_it_is(self):
        values = self.run_harness()
        turned, lent, first, last = json.loads(values['back'])
        self.assertTrue(turned)
        self.assertGreater(lent, 0.05, 'still fading out in the second card as the first takes it back')
        # Its content comes back from where it was fading, not from nothing
        self.assertGreaterEqual(first, lent - 0.05)
        self.assertEqual(last, 1)


class DetailInPlaceTest(PopupHarnessTest):
    SCREEN_WIDTH = 1920  # The two cards far apart along the bar, so one carried starts away from its own place
    STEPS = [
        '[100, () => popup.togglePin()]',
        # A row's detail opened in the card's place (TodayBar's openDetail), then its way back
        """[500, () => {
            detailWatch.start();
            grabWatch.enabled = true;
            popupB.takeoverPopup = popup;
            popupB.cameFrom = popup;
            popupB.entrance = false;
            popupB.pinned = true;
        }]""",
        '[500, () => popupB.goBack()]',
        """[500, () => {
            detailWatch.stop();
            say("firsts", JSON.stringify(detailWatch.firsts));
            say("back up", popup.active && !popupB.active);
            say("grab", JSON.stringify(grabWatch.held));
        }]""",
    ]

    def run_once(self):
        offscreen_popup_window(self.config)
        self.values = self.run_harness()

    # Hyprland ends a focus grab left with no surface, and the shell takes that as a click outside: every card closed
    # (a pinned Today card's weather row, 20 Dec 2026). A card not yet on screen has no surface, so through a detail
    # opening in a pinned card's place and the way back, the grab holds a card that is on screen at every change.
    # The pinned card leaving the grab as the detail is asked for, the detail alone in it before its first frame, fails.
    def test_the_grab_holds_a_card_on_screen_all_through_a_detail_opening_in_a_pinned_card_and_back(self):
        held = json.loads(self.values['grab'])
        self.assertGreaterEqual(len(held), 4, held)  # In and out of the grab, there and back
        self.assertEqual([state for state in held if not state[1]], [], held)
        self.assertEqual(held[-1][0], 1, held)

    # A detail crossfading in at its own place, over the card that opened it, read as a flick: it is one card, so
    # it travels as one along the bar does.
    def test_a_detail_and_the_way_back_travel_from_the_card_they_take_over(self):
        values = self.values
        firsts = json.loads(values['firsts'])
        self.assertEqual(set(firsts), {'detail', 'back'})
        # Each shows first where the other is at home, not at its own place
        self.assertAlmostEqual(firsts['detail'][0], firsts['back'][1], delta=1)
        self.assertAlmostEqual(firsts['back'][0], firsts['detail'][1], delta=1)
        self.assertEqual(values['back up'], 'true')


class DoubleClickTest(PopupHarnessTest):
    STEPS = [
        '[100, () => popup.togglePin()]',
        # A click on the pinned card's row opens its detail in its place (TodayBar's openDetail), under the pointer
        """[500, () => {
            clickWatch.watch(popupB);
            pointer.mouseClick(find(popup.item.contentItem, "contentButton"), 10, 10);
            popupB.takeoverPopup = popup;
            popupB.cameFrom = popup;
            popupB.entrance = false;
            popupB.pinned = true;
        }]""",
        """[700, () => {
            const before = contentClicks;
            pointer.mouseClick(find(popupB.item.contentItem, "contentButton"), 10, 10);
            say("rest of the double click", JSON.stringify(clickWatch.first));
            say("a click of its own", contentClicks - before);
            say("interval", Qt.styleHints.mouseDoubleClickInterval);
        }]""",
        # The way back with no press behind it, as Escape goes
        '[700, () => { clickWatch.watch(popup); popupB.goBack(); }]',
        '[500, () => say("no press before it", JSON.stringify(clickWatch.first))]',
    ]

    def run_once(self):
        offscreen_popup_window(self.config)
        self.values = self.run_harness()

    # A card that opens in another's place comes up under the pointer that pressed there, and took the second press of
    # a double click: over a row that opens the browser it opened that, and on Weather's way back it went straight into
    # Weather again (20 Dec 2026). The time is Qt's, the desktop's double click time.
    def test_a_card_opened_by_a_click_on_another_takes_no_click_for_the_rest_of_the_double_click(self):
        after, taken = json.loads(self.values['rest of the double click'])
        if after >= int(self.values['interval']):
            self.skipTest(f'its first frame came {after} ms after the click: no double click any more')
        self.assertEqual(taken, 0)

    def test_it_takes_a_click_once_the_double_click_time_is_over(self):
        self.assertEqual(self.values['a click of its own'], '1')

    def test_a_card_opened_in_another_s_place_with_no_press_takes_a_click_from_its_first_frame(self):
        self.assertEqual(json.loads(self.values['no press before it'])[1], 1)


class QuickSweepTest(PopupHarnessTest):
    STEPS = [
        '[500, () => hoverA()]',
        # On past the next widget before its card has drawn: that card never shows, and the first stays whole until the
        # third has drawn
        '[500, () => { hoverB(); sweepWatch.start(); }]',
        '[10, () => hoverTall()]',
        '''[400, () => {
            sweepWatch.stop();
            say("skipped card shown", sweepWatch.skippedShown);
            say("first cut before the third drew", sweepWatch.cut);
            say("third up", tallPopup.item !== null && !tallPopup.leaving);
        }]''',
    ]

    def test_a_card_passed_over_never_shows(self):
        values = self.run_harness()
        self.assertEqual(values['skipped card shown'], 'false')
        self.assertEqual(values['first cut before the third drew'], 'false')
        self.assertEqual(values['third up'], 'true')


class TallCardTest(PopupHarnessTest):
    STEPS = [
        '[500, () => hoverTall()]',
        '''[600, () => {
            const scroll = find(tallPopup.item.contentItem, "cardScroll");
            scroll.smoothScroll = false;
            scroll.contentY = 200;
            say("tall", JSON.stringify({
                cardTop: tallPopup.item.margins.top + Appearance.sizes.elevationMargin,
                cardBottom: tallPopup.item.margins.top + tallPopup.item.implicitHeight - Appearance.sizes.elevationMargin,
                screen: tallPopup.QsWindow.window.screen.height,
                windowTop: Appearance.sizes.barReservedHeight + Appearance.sizes.hyprlandGapsOut,
                gap: Appearance.sizes.hyprlandGapsOut,
                content: tallPopup.contentItem.implicitHeight,
                asked: tallPopup.contentItem.implicitWidth,
                cardWidth: find(tallPopup.item.contentItem, "popupBackground").implicitWidth,
                sideMargins: 2 * Appearance.sizes.popupMargin,
                scrolls: scroll.interactive,
                movedUp: tallPopup.contentItem.mapToItem(scroll, 0, 0).y < 0
            }));
        }]''',
    ]

    def test_a_card_starts_where_windows_do_never_runs_off_its_screen_and_is_as_wide_as_its_column(self):
        tall = json.loads(self.run_harness()['tall'])
        self.assertGreater(tall['content'], tall['screen'], 'the content outgrows the screen')
        # It starts where a tiled window does under the bar and ends a window's gap above the screen's edge; the rest scrolls
        self.assertEqual(tall['cardTop'], tall['windowTop'])
        self.assertLessEqual(tall['cardBottom'], tall['screen'] - tall['gap'])
        self.assertTrue(tall['scrolls'])
        self.assertTrue(tall["movedUp"], 'scrolled, the content moves up under the card')
        # As wide as its column, whatever its content asks for
        self.assertEqual(tall['asked'], 2040, 'a text in the column asks for more than the column')
        self.assertEqual(tall['cardWidth'], 340 + tall['sideMargins'])


class EasingTest(PopupHarnessTest):
    # Each change is the rows the card then holds: it grows, then shrinks, its content measured from the change's own
    # tick until the card has settled.
    CHANGES = [6, 2]
    STEPS = ['[500, () => hoverEasing()]', '[600, () => say("margin", Appearance.sizes.popupMargin)]'] + [step for rows in CHANGES for step in (
        '''[0, () => {
            easingWatch.tops = [];
            easingWatch.heights = [find(easingPopup.item.contentItem, "popupBackground").height];
            easingPopup.rows = %d;
            easingWatch.start();
        }]''' % rows,
        '''[500, () => {
            easingWatch.stop();
            say("rows %d", JSON.stringify({tops: easingWatch.tops, heights: easingWatch.heights, settled: easingWatch.top()}));
        }]''' % rows)]

    def test_an_easing_cards_content_sits_still_while_the_card_resizes(self):
        values = self.run_harness()
        margin = float(values['margin'])
        for rows in self.CHANGES:
            seen = json.loads(values[f'rows {rows}'])
            start, end = seen['heights'][0], seen['heights'][-1]
            self.assertNotEqual(start, end, f'{rows} rows: the card changed height')
            between = [height for height in seen['heights'] if min(start, end) + 1 < height < max(start, end) - 1]
            self.assertTrue(between, f'{rows} rows: the card eased to its height, read on its way: {seen["heights"]}')
            self.assertEqual(set(seen['tops']), {margin}, f"{rows} rows: the content starts at the card's top margin all the way")
            self.assertEqual(seen['settled'], margin)


class GrowTest(PopupHarnessTest):
    STEPS = [
        '[500, () => hoverA()]',
        '''[400, () => {
            const card = harnessRoot.find(popup.item.contentItem, "popupCard");
            say("growing", JSON.stringify(growWatch.first));
            const background = find(popup.item.contentItem, "popupBackground");
            say("origin", JSON.stringify({origin: [card.origin.x, card.origin.y], widget: trigger.x + trigger.width / 2,
                left: background.x, right: background.x + background.width, top: background.y}));
        }]''',
        '''[200, () => {
            const card = harnessRoot.find(popup.item.contentItem, "popupCard");
            say("settled", JSON.stringify([card.opacity, card.transform[0].xScale]));
            hoverBar();
        }]''',
        '''[popup.closeDelay + 60, () => {
            const card = harnessRoot.find(popup.item?.contentItem ?? null, "popupCard");
            say("fading out", JSON.stringify([popup.item !== null, popup.hidden, card ? card.opacity : -1]));
            hoverA();
            say("back on its way out", JSON.stringify([popup.item !== null, popup.hidden, opened]));
        }]''',
        '''[400, () => {
            const card = harnessRoot.find(popup.item.contentItem, "popupCard");
            say("turned round", JSON.stringify([card.opacity, card.transform[0].xScale, opened]));
            hoverBar();
        }]''',
        '[600, () => say("gone", popup.item === null)]',
        '[400, () => hoverA()]',
        '''[popup.openTimer.interval + 60, () => {
            const scale = harnessRoot.find(popup.item.contentItem, "popupCard").transform[0];
            const growing = scale.xScale;
            popup.forceClose();
            say("let go while growing", JSON.stringify([growing, scale.xScale, popup.leaveMotion === Tokens.motion.exit]));
            popup.pinned = true;
            say("pinned on its way out", JSON.stringify([popup.item !== null, popup.hidden]));
        }]''',
        '''[400, () => {
            popup.dismissed();
            say("closed by a click outside", JSON.stringify([popup.item !== null, popup.hidden]));
        }]''',
        '[400, () => { pointer.mouseMove(trigger, 10, 300); popup.togglePin(); }]',
        '''[400, () => {
            popup.forceClose(true);
            say("closed for a capture", popup.item === null);
        }]''',
        '[600, () => hoverA()]',
        '''[600, () => {
            pointer.mouseClick(harnessRoot.find(popup.item.contentItem, "contentButton"), 10, 10);
            say("click while open", contentClicks);
            hoverBar();
        }]''',
        '''[popup.closeDelay + 40, () => {
            const button = harnessRoot.find(popup.item.contentItem, "contentButton");
            pointer.mouseClick(button, 10, 10);
            say("click while fading", JSON.stringify([contentClicks, popup.item.contentItem.children[0].children.length > 0]));
        }]''',
        '''[0, () => {
            pointer.mouseMove(harnessRoot.find(popup.item.contentItem, "contentButton"), 20, 10);
            say("pointed at on its way out", JSON.stringify([popup.item !== null, popup.hidden]));
        }]''',
    ]

    def test_a_card_grows_out_of_its_widget_and_turns_round_on_its_way_out(self):
        values = self.run_harness()
        state, scale, opened = json.loads(values['growing'])
        self.assertEqual(state, '', 'it has drawn its first frame and is growing')
        self.assertTrue(0.95 <= scale < 1, scale)
        self.assertEqual(opened, 1)
        seen = json.loads(values['origin'])
        self.assertEqual(seen['origin'], [max(seen['left'], min(seen['widget'], seen['right'])), seen['top']],
                         "a top bar's card grows from its edge by the bar, under its widget's middle")
        self.assertEqual(json.loads(values['settled']), [1, 1])
        present, hidden, opacity = json.loads(values['fading out'])
        self.assertTrue(present and hidden and 0 < opacity < 1, 'let go, it fades out where it is')
        self.assertEqual(json.loads(values['back on its way out']), [True, False, 1], 'back on its widget, the same card comes back')
        self.assertEqual(json.loads(values['turned round']), [1, 1, 1], 'from where it was, with no new window')
        self.assertEqual(values['gone'], 'true')
        growing, let_go, on_exit = json.loads(values['let go while growing'])
        self.assertTrue(growing < 1 and let_go == growing, 'let go mid-grow, it fades from where it was, with no jump to its size')
        self.assertTrue(on_exit, 'on the exit token, which Reduce motion keeps')
        self.assertEqual(json.loads(values['pinned on its way out']), [True, False], 'pinned again on its way out, it comes back')
        self.assertEqual(json.loads(values['closed by a click outside']), [True, True], 'a pinned card a click outside lets go fades out too')
        self.assertEqual(values['closed for a capture'], 'true', 'closed for a capture of the screen, its window goes at once')
        self.assertEqual(values['click while open'], '1')
        self.assertEqual(json.loads(values['click while fading'])[0], 1, 'on its way out its content takes no click')
        self.assertEqual(json.loads(values['pointed at on its way out']), [True, False], 'the pointer back on the card brings it back')


class OutsidePressTest(PopupHarnessTest):
    STEPS = [
        '''[300, () => {
            GlobalFocusGrab.persistent = [trigger];
            popup.keepOnOutsidePress = true;
            say("kept in the grab while a menu is open", GlobalFocusGrab.persistent.length);
            GlobalFocusGrab.addPersistent(triggerB);
            popup.keepOnOutsidePress = false;
            say("kept in the grab once it closes", GlobalFocusGrab.persistent.map(w => w === trigger ? "bar" : w === triggerB ? "new bar" : "?").join(","));
        }]''',
    ]

    def test_the_bar_counts_as_outside_while_a_menu_is_open(self):
        values = self.run_harness()
        # The focus grab keeps the bar while a popup has the keyboard: a click on it would never reach the popup.
        self.assertEqual(values['kept in the grab while a menu is open'], '0')
        # Then the bar is back, and a bar made meanwhile (a reload) stays.
        self.assertEqual(values['kept in the grab once it closes'], 'bar,new bar')


if __name__ == '__main__':
    unittest.main()
