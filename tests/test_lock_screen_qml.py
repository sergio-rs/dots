#!/usr/bin/env python3
"""The lock screen (modules/ii/lock/Lock.qml) in isolated, offscreen Quickshell, driven as a person does: keys typed,
buttons clicked. It never locks this session and never asks this machine's PAM about anyone. The session lock is a
stand-in that puts the lock's surface on two screens. PAM is either one the harness answers for or, in RealPamTest, the
real one on a folder of the test's own, whose one rule is a script. Powering off, the keyring's script and every
program the lock starts are stand-ins too, and a test stops before the shell starts if any of them is missing.

Run with: python3 tests/run.py lock_screen
"""
import json
import re
import shutil
import subprocess
import unittest

from shell_harness import KEYRING_STUB, SOURCE, ShellHarnessTest

PAM_LOG = '''pragma Singleton
import QtQuick
import Quickshell

Singleton {
    property var password: null
    property var finger: null
    property var answers: []
    property int passwordStarts: 0
    property int fingerStarts: 0
}
'''
# Quickshell's PamContext as its source has it (src/services/pam/qml.cpp): a start while active does nothing, the
# prompt comes later, active is false by the time `completed` is emitted, an error also completes, an abort says nothing
PAM_CONTEXT = '''import QtQuick
import Quickshell
import qs.fakes.pam

Scope {
    id: pam
    property bool active: false
    property string config: "login"
    property string configDirectory: "/etc/pam.d"
    property string user
    property string message
    property bool messageIsError: false
    property bool responseRequired: false
    property bool responseVisible: false
    signal completed(int result)
    signal error(int error)
    signal pamMessage()
    readonly property bool isFinger: pam.config === "fprintd.conf"
    property int conversation: 0

    function start() {
        if (pam.active)
            return true;
        if (pam.isFinger) {
            PamLog.finger = pam;
            PamLog.fingerStarts++;
        } else {
            PamLog.password = pam;
            PamLog.passwordStarts++;
        }
        pam.active = true;
        const mine = ++pam.conversation;
        if (!pam.isFinger)
            Qt.callLater(() => {
                if (!pam.active || pam.conversation !== mine)
                    return;
                pam.message = "Password: ";
                pam.responseRequired = true;
                pam.pamMessage();
            });
        return true;
    }
    function abort() {
        pam.active = false;
        pam.responseRequired = false;
        pam.message = "";
    }
    function respond(text) {
        if (!pam.active || !pam.responseRequired)
            return;
        pam.responseRequired = false;
        PamLog.answers.push(text);
    }
    function finish(result) {
        if (!pam.active)
            return;
        pam.abort();
        pam.completed(result);
    }
    function breaks() {
        if (!pam.active)
            return;
        pam.abort();
        pam.error(PamError.InternalError);
        pam.completed(PamResult.Error);
    }
}
'''
# In Quickshell's own order
PAM_RESULT = '''pragma Singleton
import Quickshell
Singleton { enum Values { Success, Failed, Error, MaxTries } }
'''
PAM_ERROR = '''pragma Singleton
import Quickshell
Singleton { enum Values { StartFailed, TryAuthFailed, InternalError } }
'''
SESSION_LOCK = '''import QtQuick
import Quickshell
import qs.fakes.wayland

Scope {
    id: lock
    default property Component surface
    property bool locked: false
    readonly property bool secure: lock.locked && !Screens.refuses && !Screens.late
    function cover() {
        if (lock.locked && Screens.refuses) // As Quickshell's when Hyprland says no: never secure, and it says so
            return Qt.callLater(() => lock.secureChanged());
        if (lock.locked && Screens.surfaces.length === 0)
            Screens.surfaces = [1, 2].map(() => lock.surface.createObject(lock));
        else if (!lock.locked) {
            for (const surface of Screens.surfaces)
                surface.destroy();
            Screens.surfaces = [];
        }
    }
    onLockedChanged: lock.cover()
    Component.onCompleted: lock.cover()
}
'''
SURFACE = '''import Quickshell
FloatingWindow {
    implicitWidth: 1200
    implicitHeight: 600
}
'''
SCREENS = '''pragma Singleton
import Quickshell
Singleton { property var surfaces: []; property var layers: []; property bool refuses: false; property bool late: false
    property bool drawing: true; property bool byHand: false // Or each layer's frames are a test's own to draw
    // The screen a surface is on: Qt puts both windows on the first
    function nameOf(item) {
        const at = surfaces.findIndex(surface => surface.contentItem === item);
        return at >= 0 ? (Quickshell.screens[at] ?? Quickshell.screens[0]).name : item ? nameOf(item.parent) : "";
    }
}
'''
LAYER = '''import QtQuick
import qs
QtObject {
    id: layer
    default property alias data: content.data
    readonly property Item contentItem: Item { id: content; width: 1200; height: 600 }
    property bool visible
    property var screen
    property color color
    signal afterAnimating() // A window's own, in this order for each frame
    signal afterSynchronizing()
    signal frameSwapped()
    function frame() {
        layer.afterAnimating();
        layer.afterSynchronizing();
        layer.frameSwapped();
    }
    readonly property StepTimer frames: StepTimer {
        interval: 16
        running: Screens.drawing && !Screens.byHand
        onFired: layer.frame()
    }
    Component.onCompleted: Screens.layers = [...Screens.layers, layer]
    Component.onDestruction: Screens.layers = Screens.layers.filter(other => other !== layer)
}
'''
SESSION = '''pragma Singleton
import Quickshell
Singleton {
    property var calls: []
    function poweroff() { calls.push("poweroff"); }
    function reboot() { calls.push("reboot"); }
    function suspend() { calls.push("suspend"); }
}
'''
CONTEXT = 'modules/common/panels/lock/LockContext.qml'
HIDDEN = 2147483647
STAND_IN = '''#!/bin/sh
echo "$(basename "$0") $*" >> "{log}"
{answer}
'''

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.ii.lock
import qs.fakes.pam
import qs.fakes.wayland
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})
    readonly property string rules: Quickshell.env("HOME") + "/pam.d" // RealPamTest's

    TestCase { id: input; when: false }

    LazyLoader { // As the shell has it: the panels come once the settings are read
        active: Config.ready
        component: Lock {}
    }

    function all(item, test, out) {
        out = out ?? [];
        for (const child of item.children) {
            if (test(child))
                out.push(child);
            harness.all(child, test, out);
        }
        return out;
    }
    function field(screen) {
        return harness.all(Screens.surfaces[screen].contentItem, c => c.echoMode !== undefined && c.selectAll !== undefined)[0];
    }
    function button(screen, symbol, variant) {
        return harness.all(Screens.surfaces[screen].contentItem, c => c.symbol === symbol && c.variant === variant && c.visible)[0];
    }
    function confirm(screen) {
        return harness.all(Screens.surfaces[screen].contentItem, c => c.variant === "filled" && c.symbol !== undefined)[0];
    }
    function click(item) {
        input.mouseClick(item, item.width / 2, item.height / 2);
    }
    function type(text) {
        for (const letter of text)
            input.keyClick(letter);
    }
    function note(name, more) {
        const fields = Screens.surfaces.map((s, i) => harness.field(i));
        harness.seen[name] = Object.assign({
            locked: GlobalStates.screenLocked, screens: Screens.surfaces.length,
            texts: fields.map(f => f.text), open: fields.map(f => f.enabled), says: fields.map(f => f.placeholderText),
            waits: Screens.surfaces.map((s, i) => harness.all(harness.confirm(i), c => c.morphSeconds !== undefined).length === 1), // The loading indicator
            dots: Screens.surfaces.map(s => harness.all(s.contentItem, c => c.charSize !== undefined)[0]?.length),
            failed: GlobalStates.screenUnlockFailed, holdsText: GlobalStates.screenLockContainsCharacters
        }, more ?? {});
    }
    function lock() {
        GlobalStates.screenLocked = true;
    }
    // How far each screen's lock and each veil over the desktop are: 0 none of it shows, 1 all
    function locks() {
        return Screens.surfaces.map(s => harness.all(s.contentItem, c => c.shown !== undefined && c.zoomed !== undefined)[0]);
    }
    function veils() {
        return Screens.layers.filter(l => l.visible);
    }
    function pictures() {
        return harness.veils().map(v => v.still.toString());
    }
    function look(name) {
        const locks = harness.locks();
        harness.seen[name] = { locks: locks.map(v => v.shown), zooms: locks.map(v => v.zoomed), veils: harness.veils().map(v => v.shown), texts: locks.map((v, i) => harness.field(i).text) };
    }
    // Run once the lock is on its way, in or out
    property var halfway: null
    StepTimer {
        interval: 5
        running: harness.halfway !== null
        onFired: {
            const shown = [...harness.locks(), ...harness.veils()][0]?.shown;
            if (shown > 0.1 && shown < 0.9) {
                const then = harness.halfway;
                harness.halfway = null;
                then();
            }
        }
    }
    function end() {
        console.log("TEST seen: " + JSON.stringify(harness.seen));
        console.log("TEST load ok: true");
        Qt.quit();
    }
    property var steps: [
%s
    ]
    StepTimer {
        property int step: 0
        interval: 250
        running: Config.ready && ForkConfig.ready && Persistent.ready
        onFired: {
            if (step >= harness.steps.length)
                return harness.end();
            const wait = harness.steps[step++]();
            interval = wait ?? 250;
        }
    }
}
'''

# One a line or more, each run a quarter of a second after the last, or after the time it gives back
STEPS = '''
        () => harness.note("atStart", { fetches: KeyringStorage.fetches }),
        () => { Quickshell.execDetached(["qs", "-c", "ii", "ipc", "call", "lock", "activate"]); return 1500; },
        () => harness.note("locked", { finger: PamLog.finger?.active, focused: harness.field(0).activeFocus || harness.field(1).activeFocus,
            hidden: harness.field(0).echoMode === TextInput.Password, asked: PamLog.passwordStarts }),
        () => { harness.type("abc"); harness.note("typed"); },

        // A wrong password, with keys and Enter while it's checked
        () => { input.keyClick(Qt.Key_Return); },
        () => { harness.type("xy"); input.keyClick(Qt.Key_Return); harness.click(harness.confirm(0)); },
        () => harness.note("checking", { asked: PamLog.passwordStarts, answers: [...PamLog.answers], confirm: [0, 1].map(s => harness.confirm(s).enabled) }),
        () => { PamLog.password.finish(PamResult.Failed); harness.note("wrong"); },
        () => { harness.type("d"); harness.note("typedAgain"); },
        () => { input.keyClick(Qt.Key_Escape); harness.note("escaped"); },

        // An error and too many tries: each leaves the field open for another try
        () => { harness.type("e"); input.keyClick(Qt.Key_Return); },
        () => { PamLog.password.breaks(); harness.note("error"); },
        () => { harness.type("f"); input.keyClick(Qt.Key_Return); },
        () => { PamLog.password.finish(PamResult.MaxTries); harness.note("maxTries"); },

        // The focus lost (Hyprland takes it after a wake), and asked back
        () => { for (const s of [0, 1]) harness.field(s).focus = false;
                harness.seen.focusLost = harness.field(0).activeFocus || harness.field(1).activeFocus;
                Quickshell.execDetached(["qs", "-c", "ii", "ipc", "call", "lock", "focus"]); return 1500; },
        () => { harness.seen.focusBack = harness.field(0).activeFocus || harness.field(1).activeFocus; },

        // The right one, from the other screen's button, with keep awake asked by an earlier wrong try only
        () => { input.keyClick(Qt.Key_Escape); harness.type("no"); input.keyClick(Qt.Key_Return, Qt.ControlModifier); },
        () => { PamLog.password.finish(PamResult.Failed); harness.type("right"); harness.click(harness.confirm(1)); },
        () => { harness.note("beforeRight", { answer: PamLog.answers[PamLog.answers.length - 1] }); PamLog.password.finish(PamResult.Success);
                harness.note("right", { awake: Idle.inhibit, finger: PamLog.finger.active }); return 1000; },
        () => { harness.seen.fetches = KeyringStorage.fetches; harness.lock(); },
        () => harness.note("lockedAgain", { finger: PamLog.finger.active, fingerStarts: PamLog.fingerStarts }),

        // A finger: read again after a timeout, not after a wrong one; the right one unlocks with nothing typed
        () => { harness.seen.fingerStarts = [PamLog.fingerStarts]; PamLog.finger.breaks(); return 1000; },
        () => { harness.seen.fingerStarts.push(PamLog.fingerStarts); harness.note("fingerError", { finger: PamLog.finger.active });
                PamLog.finger.finish(PamResult.Failed); },
        () => { harness.seen.fingerStarts.push(PamLog.fingerStarts); harness.note("fingerWrong", { finger: PamLog.finger.active });
                harness.type("right"); input.keyPress(Qt.Key_Control); input.keyClick(Qt.Key_Return, Qt.ControlModifier); input.keyRelease(Qt.Key_Control); },
        () => { PamLog.password.finish(PamResult.Success); harness.note("keepAwake", { awake: Idle.inhibit }); Idle.toggleInhibit(false); },
        () => { harness.lock(); },
        () => { const asked = PamLog.passwordStarts; PamLog.finger.finish(PamResult.Success);
                harness.note("fingerRight", { asked: PamLog.passwordStarts - asked }); },
        // A finger while a password is checked, after a wrong one: the next lock has nothing of either
        () => { harness.lock(); },
        () => { harness.type("no"); input.keyClick(Qt.Key_Return); },
        () => { PamLog.password.finish(PamResult.Failed); input.keyClick(Qt.Key_Return); },
        () => { PamLog.finger.finish(PamResult.Success); harness.note("fingerFirst"); harness.lock(); },
        () => { PamLog.password.finish(PamResult.Success); harness.note("lateAnswer"); GlobalStates.screenLocked = false; },
        // Another locker opens the session while a password is checked: neither check goes on, nor opens the next lock
        () => { harness.lock(); },
        () => { harness.type("right"); input.keyClick(Qt.Key_Return); },
        () => { harness.seen.checksWhileLocked = [PamLog.password.active, PamLog.finger.active]; GlobalStates.screenLocked = false;
                harness.seen.checksOnceOpen = [PamLog.password.active, PamLog.finger.active]; harness.lock(); },
        () => { PamLog.password.finish(PamResult.Success); harness.note("answerOfTheLast"); GlobalStates.screenLocked = false; },

        // Power off and restart, which ask no password unless the setting says so
        () => { harness.lock(); },
        () => { const asked = PamLog.passwordStarts; harness.click(harness.button(0, "power_settings_new", "icon")); harness.click(harness.button(0, "restart_alt", "icon"));
                harness.click(harness.button(0, "dark_mode", "icon"));
                harness.note("power", { calls: [...Session.calls], asked: PamLog.passwordStarts - asked }); Session.calls = []; },
        () => { Config.options.lock.security.requirePasswordToPower = true; harness.click(harness.button(0, "power_settings_new", "icon")); },
        () => { harness.note("powerAsked", { calls: [...Session.calls], confirm: harness.confirm(1).symbol, picked: harness.button(1, "power_settings_new", "icon").toggled });
                harness.type("bad"); input.keyClick(Qt.Key_Return); },
        () => { PamLog.password.finish(PamResult.Failed); harness.note("powerWrong", { calls: [...Session.calls] });
                harness.type("right"); input.keyClick(Qt.Key_Return); },
        () => { PamLog.password.finish(PamResult.Success); harness.note("powerRight", { calls: [...Session.calls] }); Session.calls = []; GlobalStates.screenLocked = false; },
        () => { harness.lock(); },
        () => { harness.click(harness.button(0, "restart_alt", "icon")); harness.click(harness.button(0, "restart_alt", "icon")); },
        () => { harness.note("unpicked", { confirm: harness.confirm(0).symbol }); harness.type("right"); input.keyClick(Qt.Key_Return); },
        () => { PamLog.password.finish(PamResult.Success); harness.note("unpickedRight", { calls: [...Session.calls] }); },

        // hyprlock in its place, when the setting says so
        () => { Config.options.lock.useHyprlock = true; Quickshell.execDetached(["qs", "-c", "ii", "ipc", "call", "lock", "activate"]); return 1500; },
        () => harness.note("hyprlock")'''

LEFT_ALONE_STEPS = '''
        () => { harness.lock(); },
        () => { harness.type("a"); return 3000; },
        () => { harness.type("b"); return 8500; }, // 11.5 s after the first key, 8.5 after the last
        () => { harness.note("stillThere"); return 3000; },
        () => harness.note("cleared")'''

HUNG_STEPS = '''
        () => { harness.note("shellRestarted"); harness.lock(); },
        () => { harness.type("slow"); input.keyClick(Qt.Key_Return); return 11500; },
        () => { harness.note("hung"); harness.type("again"); input.keyClick(Qt.Key_Return); },
        () => { harness.note("retried", { answers: [...PamLog.answers] }); PamLog.password.finish(PamResult.Success); harness.note("unlocked"); }'''

# The rules' file moved away, a check can't start: PamContext.start() gives false and completes nothing
REAL_STEPS = '''
        () => 1000,
        () => { harness.note("launched"); harness.type("wrong"); input.keyClick(Qt.Key_Return); return 1500; },
        () => { harness.note("wrong"); harness.type("right"); harness.note("typed"); input.keyClick(Qt.Key_Return); return 1500; },
        () => { harness.note("right"); Quickshell.execDetached(["mv", harness.rules + "/test", harness.rules + "/away"]); return 500; },
        () => { harness.lock(); },
        () => { harness.type("right"); input.keyClick(Qt.Key_Return); },
        () => { harness.note("cannotStart"); Quickshell.execDetached(["mv", harness.rules + "/away", harness.rules + "/test"]); return 500; },
        () => { harness.type("right"); input.keyClick(Qt.Key_Return); return 1500; },
        () => harness.note("rightAgain")'''

# The keyboard on the first of two monitors: Quickshell's screens have the other one last
FOCUS_STEPS = '''
        () => { const names = harness.seen.names = Quickshell.screens.map(s => s.name);
                HyprlandData.monitors = names.map((name, i) => ({ name, focused: i === 0, activeWorkspace: { id: 3 + i } }));
                harness.lock(); return 1000; },
        () => { HyprlandData.monitors = HyprlandData.monitors.map((m, i) => Object.assign({}, m, { focused: i === 1 }));
                GlobalStates.screenLocked = false; return 1000; }'''

# Locked again at once, with Hyprland's answer still naming the hidden workspaces; then a lock with a monitor not known yet
RELOCK_STEPS = '''
        () => { const names = Quickshell.screens.map(s => s.name);
                harness.seen.monitors = names.map((name, i) => ({ name, focused: i === 0, activeWorkspace: { id: 3 + i } }));
                HyprlandData.monitors = harness.seen.monitors; harness.lock(); return 1000; },
        () => { HyprlandData.monitors = harness.seen.monitors.map(m => Object.assign({}, m, { activeWorkspace: { id: 2147483647 - m.activeWorkspace.id } }));
                GlobalStates.screenLocked = false; harness.lock(); return 1000; },
        () => { GlobalStates.screenLocked = false; return 1000; },
        () => { Quickshell.execDetached(["hyprctl", "MARK"]); return 500; },
        () => { HyprlandData.monitors = []; harness.lock(); return 1000; },
        () => { GlobalStates.screenLocked = false; return 1000; }'''

# One monitor not known until later, the other on a workspace with a name and no number
NAMED_STEPS = '''
        () => { const names = harness.seen.names = Quickshell.screens.map(s => s.name);
                HyprlandData.monitors = [{ name: names[1], activeWorkspace: { address: "notes", name: "notes" } }];
                harness.lock(); return 1000; },
        () => { HyprlandData.monitors = [{ name: harness.seen.names[0], activeWorkspace: { id: 3, name: "3" } }, { name: harness.seen.names[1], activeWorkspace: { name: "shell-lock notes" } }]; return 1000; },
        () => { GlobalStates.screenLocked = false; return 1000; }'''

# One with a name that Lua reads otherwise than JavaScript
ODD_NAME_STEPS = '''
        () => { HyprlandData.monitors = Quickshell.screens.map((s, i) => ({ name: s.name, activeWorkspace: i ? { name: "a\\u0001\\"\\\\u0002" } : { id: 3, name: "3" } }));
                harness.lock(); return 1000; },
        () => { GlobalStates.screenLocked = false; return 1000; }'''

# The way back fails at first, and meanwhile the user goes to another workspace on the left screen, and locks again
GONE_ELSEWHERE_STEPS = '''
        () => { HyprlandData.monitors = Quickshell.screens.map((s, i) => ({ name: s.name, activeWorkspace: { id: 3 + i } })); harness.lock(); return 1000; },
        () => { HyprlandData.monitors = HyprlandData.monitors.map(m => Object.assign({}, m, { activeWorkspace: { id: 2147483647 - m.activeWorkspace.id } }));
                GlobalStates.screenLocked = false; return 600; },
        () => { HyprlandData.monitors = HyprlandData.monitors.map((m, i) => i ? m : Object.assign({}, m, { activeWorkspace: { id: 5 } }));
                harness.lock(); return 1000; },
        () => { GlobalStates.screenLocked = false; return 1000; }'''

# The picture each veil has, as what the lock shows changes
PICTURE_STEPS = '''
        () => { harness.lock(); return 2000; },
        () => { harness.seen.first = harness.pictures(); DateTime.time = "12:34"; return 1000; },
        () => { harness.seen.nextMinute = harness.pictures(); harness.type("abc"); DateTime.time = "12:35"; return 1000; },
        () => { harness.seen.typed = harness.pictures(); input.keyClick(Qt.Key_Backspace); return 1000; },
        () => { harness.seen.oneLess = harness.pictures(); input.keyClick(Qt.Key_Escape); return 1000; },
        () => { harness.seen.cleared = harness.pictures(); harness.type("no"); input.keyClick(Qt.Key_Return); return 1000; },
        () => { harness.seen.checking = harness.pictures(); PamLog.password.finish(PamResult.Failed); return 1000; },
        () => { harness.seen.wrong = harness.pictures(); }'''

# Hyprland's side of a move of the workspaces doing badly: it's locked, opened, and looked at soon and later
SLOW_HYPRLAND_STEPS = '''
        () => { HyprlandData.monitors = Quickshell.screens.map((s, i) => ({ name: s.name, activeWorkspace: { id: 3 + i } })); harness.lock(); return 3500; },
        () => { harness.look("locked"); GlobalStates.screenLocked = false; harness.look("opened"); return 700; },
        () => { harness.look("soon"); return 5000; }'''

# The password before a veil has drawn
EARLY_STEPS = '''
        () => { Screens.drawing = false; harness.lock(); return 1500; },
        () => { harness.look("locked"); harness.seen.made = Screens.layers.length; GlobalStates.screenLocked = false; return 20; },
        () => harness.look("opened")'''

# A key as the lock comes, the veil it leaves over the desktop, and the lock asked again as it opens
MOTION_STEPS = '''
        () => { HyprlandData.monitors = Quickshell.screens.map((s, i) => ({ name: s.name, focused: i === 0, activeWorkspace: { id: 3 + i } }));
                Screens.late = true; harness.lock(); return 50; },
        () => { Quickshell.execDetached(["sh", "-c", 'hyprctl "KEPT $(cat "$XDG_RUNTIME_DIR/hypr/$HYPRLAND_INSTANCE_SIGNATURE/shell-lock")"']);
                harness.look("uncovered"); harness.halfway = () => { harness.type("ab"); harness.look("coming"); }; return 1500; },
        () => { harness.look("slow"); Quickshell.execDetached(["hyprctl", "COVERED"]); return 500; },
        () => { Screens.late = false; return 1000; },
        () => { harness.look("locked"); GlobalStates.screenLocked = false; harness.look("opened");
                harness.halfway = () => { harness.look("opening"); harness.lock(); harness.look("lockedAgain"); }; return 1500; },
        () => { harness.look("settled"); GlobalStates.screenLocked = false; return 1500; },
        () => harness.look("open")'''

STILL_STEPS = '''
        () => { ForkConfig.options.appearance.reducedMotion = true; harness.lock(); },
        () => { GlobalStates.screenLocked = false; return 1000; },
        () => { harness.halfway = () => harness.look("coming"); harness.lock(); return 1000; }'''

# The second monitor's workspaces are 11 on, until the first goes off with the screen locked and it has them all
RENUMBERED_STEPS = '''
        () => { const names = Quickshell.screens.map(s => s.name);
                HyprlandData.monitors = names.map((name, i) => ({ name, focused: i === 0, activeWorkspace: { id: 3 + i * 9 } }));
                HyprlandData.offsets = { [names[1]]: 10 };
                harness.lock(); return 1000; },
        () => { HyprlandData.offsets = {}; GlobalStates.screenLocked = false; return 1000; }'''

# A shell that starts after one that died locked
TAKEN_OVER_STEPS = '''
        () => 1500,
        () => { harness.note("atStart"); GlobalStates.screenLocked = false; return 1000; },
        () => { harness.note("opened"); }'''

# The same, opened before its screens are covered
EARLY_FINGER_STEPS = '''
        () => { Screens.late = true; return 1500; },
        () => { harness.note("atStart"); GlobalStates.screenLocked = false; return 1000; },
        () => { harness.note("opened"); }'''

# Hyprland gives another program the lock without a word, and that one opens the session
OPENED_STEPS = '''
        () => { harness.lock(); return 3000; },
        () => { harness.note("opened"); harness.lock(); return 500; },
        () => { harness.note("next"); }'''

# The same, with the user on another workspace of the left screen by the time the shell hears of it
WORKING_STEPS = '''
        () => { HyprlandData.monitors = Quickshell.screens.map((s, i) => ({ name: s.name, activeWorkspace: { id: 3 + i } })); harness.lock(); return 100; },
        () => { HyprlandData.monitors = HyprlandData.monitors.map((m, i) => ({ name: m.name, activeWorkspace: { id: i ? 2147483647 - 4 : 5 } })); return 2500; },
        () => { harness.note("opened"); }'''

# Hyprland refuses the lock while another program has it
REFUSED_STEPS = '''
        () => { harness.note("atStart"); Screens.refuses = true; harness.lock(); return 1000; },
        () => { harness.note("refused"); Screens.refuses = false; harness.lock(); return 500; },
        () => { harness.note("next"); }'''


# Hyprland's side of a request that moves workspaces: monitors with what they show, and what each shows after it
LUA = '''
local function monitor(name, place)
    local m = { name = name }
    function m:set_workspace(to)
        local named = type(to) == "string" and to:match("^name:(.*)$")
        m.active_workspace = { id = not named and to or nil, name = named or tostring(to) }
    end
    function m:set_special_workspace() end
    m:set_workspace(type(place) == "string" and "name:" .. place or place)
    return m
end
local monitors = { %s }
hl = { get_monitors = function() return monitors end }
%s
for _, m in ipairs(monitors) do print(m.name .. "=" .. m.active_workspace.name) end
'''


class LockHarness(ShellHarnessTest):
    FINGERS = ''  # What fprintd-list answers
    STEPS = None
    OFFSETS = '{}'  # What each monitor's workspaces' ids are past their numbers
    EVAL = ':'  # How Hyprland takes a move of the workspaces: well
    LEFT_BEHIND = ''  # What the last shell's file for the next one says
    ANSWERS = {'hyprctl': """[ "$1" = locked ] && echo '{ "locked": false }'"""}  # What a program says, where it isn't a failure

    def install_services(self):
        super().install_services()
        fakes = ('IdleInhibit.qml', 'KeyringStorage.qml', 'Translation.qml', 'Battery.qml', 'HyprlandXkb.qml', 'HyprlandData.qml')
        services = self.config / 'services'
        shutil.copytree(SOURCE / 'services', services, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*fakes))
        (services / 'KeyringStorage.qml').write_text(KEYRING_STUB.replace(
            'function fetchKeyringData() {}', 'property int fetches: 0\n    function fetchKeyringData() { root.fetches++; }'))
        (services / 'HyprlandXkb.qml').write_text(
            'pragma Singleton\nimport Quickshell\nSingleton { property string currentLayoutCode: "us" }\n')
        (services / 'HyprlandData.qml').write_text(
            'pragma Singleton\nimport Quickshell\nSingleton { property var monitors: []; property var windowList: []; '
            f'property var offsets: ({self.OFFSETS}); ' 'function workspaceOffset(name) { return offsets[name] ?? 0; } }\n')

    def replace_pam(self):
        self.swap(CONTEXT, 'import Quickshell.Services.Pam\n', 'import qs.fakes.pam\n')
        self.assertNotIn('Quickshell.Services.Pam', (self.config / CONTEXT).read_text())

    def make_home(self):
        super().make_home()
        self.stub_bar_popups(up=False)  # The lock's tray (the bar's SysTray) has a popup
        (self.config / 'shell.qml').write_text(HARNESS % self.STEPS)
        pam, wayland = self.config / 'fakes/pam', self.config / 'fakes/wayland'
        for folder, files in ((pam, {'PamContext': PAM_CONTEXT, 'PamLog': PAM_LOG, 'PamResult': PAM_RESULT, 'PamError': PAM_ERROR}),
                              (wayland, {'WlSessionLock': SESSION_LOCK, 'WlSessionLockSurface': SURFACE, 'Screens': SCREENS, 'Layer': LAYER})):
            folder.mkdir(parents=True)
            for name, text in files.items():
                (folder / f'{name}.qml').write_text(text)
        self.replace_pam()
        self.swap('modules/common/panels/lock/LockScreen.qml', 'import Quickshell.Wayland\n', 'import qs.fakes.wayland\n')
        # The veil is a layer over the desktop, which takes a compositor
        self.swap('modules/ii/lock/LockVeil.qml', 'import Quickshell.Wayland\n', 'import qs.fakes.wayland\n')
        self.swap('modules/ii/lock/LockVeil.qml', 'PanelWindow {', 'Layer {')
        self.swap('modules/ii/lock/LockVeil.qml', 'target: picture.Window.window', 'target: root')
        self.swap('modules/ii/lock/LockView.qml', 'root.Screen.name', 'Screens.nameOf(root)')
        self.swap('modules/ii/lock/LockView.qml', 'import Quickshell\n', 'import Quickshell\nimport qs.fakes.wayland\n')
        veil = self.config / 'modules/ii/lock/LockVeil.qml'
        text = re.sub(r'\n    (?:WlrLayershell\.\w+|exclusionMode|mask): [^\n]*', '', veil.read_text())
        veil.write_text(re.sub(r'\n    anchors \{\n.*?\n    \}', '', text, count=1, flags=re.S))
        (self.config / 'modules/common/functions/Session.qml').write_text(SESSION)
        self.keyring = self.home / 'keyring-password'
        (self.config / 'scripts/keyring/unlock.sh').write_text(f'#!/bin/bash\nprintf %s "$UNLOCK_PASSWORD" > "{self.keyring}"\n')
        self.no_way_out()
        self.kept = self.runtime_dir() / 'hypr' / self.home.name / 'shell-lock'  # Its own: tests at once share the runtime folder
        self.kept.parent.mkdir(parents=True, exist_ok=True)
        self.kept.write_text(self.LEFT_BEHIND)
        self.calls, programs = self.home / 'calls.log', self.home / 'bin'
        self.calls.touch()
        programs.mkdir()
        for name in ('fprintd-list', 'hyprctl', 'hyprlock', 'pidof', 'loginctl', 'systemctl', 'reboot', 'killall', 'pkill',
                     'gnome-keyring-daemon', 'secret-tool'):
            answer = f"echo '{self.FINGERS}'" if name == 'fprintd-list' else self.ANSWERS.get(name, 'exit 1')
            if name == 'hyprctl':
                answer = f'if [ "$1" = eval ]; then {self.EVAL}; exit; fi\n{answer}'
            (programs / name).write_text(STAND_IN.format(log=self.calls, answer=answer))
            (programs / name).chmod(0o755)
        self.COMMAND_PREFIX = ('env', f'PATH={programs}:/usr/local/bin:/usr/bin:/bin', f'HYPRLAND_INSTANCE_SIGNATURE={self.home.name}')

    def swap(self, name, real, fake):
        path = self.config / name
        text = path.read_text()
        self.assertEqual(text.count(real), 1, f'{name} no longer has the line this test replaces')
        path.write_text(text.replace(real, fake))

    # A lock that reached this session or this machine's accounts would do so for real: checked before each start
    def no_way_out(self):
        for path in [*(self.config / 'modules/common/panels/lock').rglob('*.qml'), *(self.config / 'modules/ii/lock').rglob('*.qml')]:
            text = path.read_text()
            for name in ('Quickshell.Wayland', 'systemctl', 'loginctl'):
                self.assertNotIn(name, text, f'{path.name} would reach the real one')

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])
        self.log = self.last_output
        self.programs = self.calls.read_text().splitlines()
        self.left = self.kept.read_text()
        self.keyring_password = self.keyring.read_text() if self.keyring.is_file() else None

    def still_locked(self, name, **more):
        state = self.seen[name]
        self.assertEqual({key: state[key] for key in ('locked', 'screens', *more)}, {'locked': True, 'screens': 2, **more}, state)

    def open_for_another_try(self, name):
        self.still_locked(name, texts=['', ''], open=[True, True], says=['Incorrect password'] * 2, failed=True, holdsText=False)

    def unlocked(self, name):
        state = self.seen[name]
        self.assertEqual((state['locked'], state['screens'], state['holdsText']), (False, 0, False), state)


class LockScreenTest(LockHarness):
    FINGERS = 'Fingerprints for user user on Reader (press):'
    STEPS = STEPS

    def test_locking_covers_every_screen_with_an_empty_field_that_has_the_keys(self):
        self.unlocked('atStart')
        self.still_locked('locked', texts=['', ''], open=[True, True], says=['Enter password'] * 2, failed=False,
                          focused=True, hidden=True, asked=0)

    def test_what_is_typed_on_one_screen_shows_on_all(self):
        self.still_locked('typed', texts=['abc', 'abc'], dots=[3, 3], holdsText=True)

    def test_while_a_password_is_checked_nothing_is_typed_or_asked_twice(self):
        self.still_locked('checking', texts=['abc', 'abc'], open=[False, False], confirm=[False, False], asked=1, answers=['abc'])

    def test_the_buttons_show_that_a_password_is_checked_until_it_is_answered(self):
        self.assertEqual([self.seen[name]['waits'] for name in ('typed', 'checking', 'wrong', 'error')],
                         [[False, False], [True, True], [False, False], [False, False]])

    def test_a_wrong_password_empties_the_field_and_says_so_until_the_next_key(self):
        self.open_for_another_try('wrong')
        self.still_locked('typedAgain', texts=['d', 'd'], failed=False, says=['Enter password'] * 2)

    def test_escape_clears_the_field(self):
        self.still_locked('escaped', texts=['', ''], open=[True, True], holdsText=False)

    def test_an_error_leaves_the_field_open_for_another_try(self):
        self.open_for_another_try('error')
        self.open_for_another_try('maxTries')

    def test_the_focus_comes_back_when_hyprland_asks(self):
        self.assertEqual((self.seen['focusLost'], self.seen['focusBack']), (False, True))

    def test_the_right_password_unlocks_every_screen_and_the_keyring(self):
        self.still_locked('beforeRight', answer='right')
        self.unlocked('right')
        self.assertEqual(self.keyring_password, 'right')
        self.assertEqual(self.seen['fetches'], self.seen['atStart']['fetches'] + 1, 'the keyring is read once it is unlocked')

    def test_unlocking_leaves_nothing_typed_and_stops_the_reader(self):
        self.assertFalse(self.seen['right']['finger'])
        self.still_locked('lockedAgain', texts=['', ''], open=[True, True], says=['Enter password'] * 2, finger=True)

    def test_ctrl_enter_keeps_awake_only_for_the_try_that_asked(self):
        self.assertFalse(self.seen['right']['awake'], 'asked with a wrong password, not with the right one')
        self.unlocked('keepAwake')
        self.assertTrue(self.seen['keepAwake']['awake'])

    def test_a_finger_unlocks_with_nothing_typed(self):
        self.assertTrue(self.seen['locked']['finger'])
        self.unlocked('fingerRight')
        self.assertEqual(self.seen['fingerRight']['asked'], 0)

    def test_a_check_left_from_an_earlier_lock_does_not_open_the_next(self):
        self.unlocked('fingerFirst')
        self.still_locked('lateAnswer', texts=['', ''], open=[True, True], failed=False, says=['Enter password'] * 2)

    def test_nor_does_one_under_way_as_another_locker_opened_the_session(self):
        self.assertEqual((self.seen['checksWhileLocked'], self.seen['checksOnceOpen']), ([True, True], [False, False]))
        self.still_locked('answerOfTheLast', texts=['', ''], open=[True, True], failed=False)

    def test_the_reader_starts_again_after_a_timeout_and_a_wrong_finger_leaves_the_password(self):
        first = self.seen['fingerStarts'][0]
        self.assertEqual(self.seen['fingerStarts'], [first, first + 1, first + 1])
        self.still_locked('fingerError', finger=True)
        self.still_locked('fingerWrong', finger=False, open=[True, True])

    def test_the_power_buttons_act_at_once_and_stay_locked(self):
        self.still_locked('power', calls=['poweroff', 'reboot', 'suspend'], asked=0)

    def test_the_power_buttons_wait_for_the_right_password_when_set_to(self):
        self.still_locked('powerAsked', calls=[], confirm='power_settings_new', picked=True)
        self.still_locked('powerWrong', calls=[], texts=['', ''], open=[True, True])
        self.still_locked('powerRight', calls=['poweroff'])

    def test_a_power_button_clicked_again_goes_back_to_unlocking(self):
        self.still_locked('unpicked', confirm='arrow_right_alt')
        self.unlocked('unpickedRight')
        self.assertEqual(self.seen['unpickedRight']['calls'], [])

    def test_hyprlock_takes_its_place_when_set_to(self):
        self.unlocked('hyprlock')
        self.assertIn('hyprlock ', self.programs)

    def test_no_password_is_logged(self):
        for line in self.log.splitlines():
            if 'TEST ' not in line:
                self.assertNotIn('right', line.lower().replace('copyright', ''))


class LeftAloneTest(LockHarness):
    STEPS = LEFT_ALONE_STEPS

    def test_the_field_clears_ten_seconds_after_the_last_key(self):
        self.still_locked('stillThere', texts=['ab', 'ab'])
        self.still_locked('cleared', texts=['', ''], open=[True, True], failed=False)


class HungCheckTest(LockHarness):
    STEPS = HUNG_STEPS
    CONFIG = {'lock': {'launchOnStartup': True}}

    def make_home(self):
        super().make_home()
        states = self.home / 'state/quickshell/states.json'  # As this Hyprland's last shell left it
        states.parent.mkdir(parents=True)
        states.write_text(json.dumps({'hyprlandInstanceSignature': self.home.name}))

    def test_a_shell_restarted_in_an_open_session_does_not_lock_it(self):
        self.unlocked('shellRestarted')

    def test_a_check_that_never_answers_gives_the_field_back(self):
        self.still_locked('hung', texts=['', ''], open=[True, True], waits=[False, False])

    def test_and_the_next_password_is_asked_of_a_new_check(self):
        self.still_locked('retried', answers=['slow', 'again'])
        self.unlocked('unlocked')


class RealPamTest(LockHarness):
    STEPS = REAL_STEPS
    CONFIG = {'lock': {'launchOnStartup': True}}

    # The file as it is, on Quickshell's own PamContext and PamResult, but for where the password's rules are and whose
    # password it is: never /etc/pam.d, nor the user running the test. The other context, the finger's, never starts
    # (no finger is enrolled) and reads the shell's own folder.
    def replace_pam(self):
        rules, check = self.home / 'pam.d', self.home / 'check'
        rules.mkdir()
        # pam_exec gives the script what was typed, on its input
        check.write_text('#!/bin/sh\n[ "$(tr -d "\\000")" = right ]\n')
        check.chmod(0o755)
        (rules / 'test').write_text(f'auth required pam_exec.so quiet expose_authtok {check}\n')
        self.swap(CONTEXT, 'id: passwordCheck\n', f'id: passwordCheck\nconfigDirectory: "{rules}"\nconfig: "test"\nuser: "nobody"\n')
        text = (self.config / CONTEXT).read_text()
        self.assertEqual((text.count('PamContext {'), text.count('configDirectory:')), (2, 2), 'a context would read /etc/pam.d')

    def test_the_session_starts_locked_when_set_to(self):
        self.still_locked('launched', texts=['', ''], open=[True, True])

    def test_pam_refuses_the_wrong_password_and_the_next_try_unlocks(self):
        self.open_for_another_try('wrong')
        self.still_locked('typed', texts=['right', 'right'], failed=False)
        self.unlocked('right')

    def test_a_check_that_cannot_start_leaves_the_field_open_for_another_try(self):
        self.open_for_another_try('cannotStart')
        self.unlocked('rightAgain')


class TwoMonitors(LockHarness):
    def make_home(self):
        super().make_home()
        screens = self.home / 'screens.json'
        screens.write_text(json.dumps({'screens': [
            {'name': name, 'x': x, 'y': 0, 'width': 1920, 'height': 1080, 'logicalDpi': 96, 'logicalBaseDpi': 96, 'dpr': 1}
            for name, x in (('LEFT', 0), ('RIGHT', 1920))]}))
        self.COMMAND_PREFIX = (*self.COMMAND_PREFIX, f'QT_QPA_PLATFORM=offscreen:configfile={screens}')

    # The workspace each screen was sent to, by one request to Hyprland for all of them
    def moves(self):
        asked = [re.findall(r'\["(\w+)"\]=(?:(\d+)|"name:([^"]*)")', line) for line in self.programs]
        return [{screen: int(id) if id else name for screen, id, name in screens} for screens in asked if screens]

    # Where the last such request leaves these screens, each on a workspace's id or name, run as Hyprland does
    def after_last_move(self, **shown):
        lua = [line for line in self.programs if 'set_workspace' in line][-1].removeprefix('hyprctl eval ')
        screens = ', '.join(f'monitor("{name}", {json.dumps(place)})' for name, place in shown.items())
        done = subprocess.run(['lua', '-'], input=LUA % (screens, lua), capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        return {name: place if place.isascii() and not place.isdigit() else int(place)
                for name, place in (line.split('=', 1) for line in done.stdout.splitlines())}


class FocusTest(TwoMonitors):
    STEPS = FOCUS_STEPS

    # Qt can lose the keyboard for good when it hops between the lock's surfaces
    def test_the_workspaces_hide_and_come_back_with_no_monitor_gone_to(self):
        self.assertEqual(self.seen['names'], ['LEFT', 'RIGHT'])
        self.assertEqual(self.moves(), [{'LEFT': HIDDEN - 3, 'RIGHT': HIDDEN - 4}, {'LEFT': 3, 'RIGHT': 4}])
        self.assertEqual([line for line in self.programs if 'focus' in line], [])


class RelockTest(TwoMonitors):
    STEPS = RELOCK_STEPS

    def test_locking_again_at_once_keeps_the_workspaces_to_come_back_to(self):
        self.assertEqual(self.moves(), [{'LEFT': HIDDEN - 3, 'RIGHT': HIDDEN - 4}, {'LEFT': 3, 'RIGHT': 4}])

    def test_a_lock_that_hid_nothing_restores_nothing(self):
        after = self.programs[self.programs.index('hyprctl MARK') + 1:]
        self.assertEqual([line for line in after if re.search(r'\]=\d', line)], [])


class MotionTest(TwoMonitors):
    STEPS = MOTION_STEPS

    def test_the_workspaces_hide_before_the_lock_covers_them_and_come_back_each_time_it_opens(self):
        hidden, back = {'LEFT': HIDDEN - 3, 'RIGHT': HIDDEN - 4}, {'LEFT': 3, 'RIGHT': 4}
        before = self.programs[:self.programs.index('hyprctl COVERED')]
        self.assertEqual(len([line for line in before if 'set_workspace' in line]), 1)
        self.assertEqual(self.moves(), [hidden, back, hidden, back])

    def test_it_comes_over_the_bare_wallpaper_and_a_key_meanwhile_is_typed(self):
        self.assertEqual(self.seen['uncovered']['locks'], [0, 0])
        coming = self.seen['coming']
        self.assertLess(coming['locks'][0], 1)
        self.assertEqual(coming['locks'][0], coming['locks'][1])
        self.assertEqual(coming['texts'], ['ab', 'ab'])
        self.assertEqual((self.seen['locked']['locks'], self.seen['locked']['texts']), ([1, 1], ['ab', 'ab']))

    def test_the_next_shell_is_told_of_the_lock_before_it_covers_anything(self):
        before = self.programs[:self.programs.index('hyprctl COVERED')]
        self.assertIn('hyprctl KEPT {"LEFT":3,"RIGHT":4}', before)

    def test_a_screen_slow_to_be_covered_does_not_keep_the_field_from_showing(self):
        self.assertEqual((self.seen['slow']['locks'], self.seen['slow']['texts']), ([1, 1], ['ab', 'ab']))

    def test_the_password_leaves_it_over_the_desktop_to_fade_and_then_nothing(self):
        self.assertEqual(self.seen['opened'], {'locks': [], 'zooms': [], 'texts': [], 'veils': [1, 1]})
        self.assertEqual(self.seen['open'], {'locks': [], 'zooms': [], 'texts': [], 'veils': []})

    def test_locked_again_as_it_opens_it_turns_back_from_where_it_is(self):
        at = self.seen['opening']['veils'][0]
        self.assertTrue(0.1 < at < 0.9, self.seen)
        self.assertEqual(self.seen['lockedAgain']['locks'], [at, at])
        self.assertEqual((self.seen['settled']['locks'], self.seen['settled']['texts']), ([1, 1], ['', '']))


class NamedWorkspaceTest(TwoMonitors):
    STEPS = NAMED_STEPS

    def test_one_with_only_a_name_hides_and_comes_back_and_a_monitor_not_known_yet_holds_nothing_up(self):
        self.assertEqual(self.moves(), [{'RIGHT': 'shell-lock notes'}, {'LEFT': HIDDEN - 3, 'RIGHT': 'shell-lock notes'},
                                        {'LEFT': 3, 'RIGHT': 'notes'}])


class OddNameTest(TwoMonitors):
    STEPS = ODD_NAME_STEPS

    def test_control_characters_and_quotes_in_a_name_reach_hyprland_as_they_are(self):
        self.assertEqual(self.after_last_move(LEFT=HIDDEN - 3, RIGHT='shell-lock a'), {'LEFT': 3, 'RIGHT': 'a\x01"\\u0002'})


class GoneElsewhereTest(TwoMonitors):
    STEPS = GONE_ELSEWHERE_STEPS
    EVAL = 'echo . >> "$HOME/evals"; [ $(wc -l < "$HOME/evals") != 2 ] || exit 7'  # The first way back

    def test_locked_again_before_they_are_back_each_screen_hides_and_gets_back_what_it_showed(self):
        self.assertEqual(self.moves()[-2:], [{'LEFT': HIDDEN - 5, 'RIGHT': HIDDEN - 4}, {'LEFT': 5, 'RIGHT': 4}])

    def test_the_first_way_back_is_for_every_screen_as_one_plugged_in_again_may_show_another(self):
        self.assertEqual(self.after_last_move(LEFT=1, RIGHT=HIDDEN - 4), {'LEFT': 5, 'RIGHT': 4})


class PictureTest(TwoMonitors):
    FINGERS = LockScreenTest.FINGERS
    STEPS = PICTURE_STEPS

    def test_with_a_finger_to_open_it_the_picture_that_fades_is_taken_again_as_the_hour_changes_and_after_a_wrong_password(self):
        self.each_new('first', 'nextMinute')
        self.each_new('checking', 'wrong')

    def test_and_as_less_is_typed_so_it_never_shows_more_than_the_field_does(self):
        self.each_new('typed', 'oneLess', 'cleared')

    def each_new(self, *names):
        taken = [self.seen[name] for name in names]
        self.assertEqual([len(pictures) for pictures in taken], [2] * len(names))
        self.assertEqual(len({picture for pictures in taken for picture in pictures}), 2 * len(names), taken)


class FailedMoveTest(TwoMonitors):
    STEPS = SLOW_HYPRLAND_STEPS
    EVAL = 'echo . >> "$HOME/evals"; case $(wc -l < "$HOME/evals") in 2 | 3) exit 7 ;; esac'  # The way back, twice

    def test_workspaces_that_could_not_come_back_are_asked_again_until_they_do(self):
        self.assertEqual(self.moves(), [{'LEFT': HIDDEN - 3, 'RIGHT': HIDDEN - 4}, *[{'LEFT': 3, 'RIGHT': 4}] * 3])
        self.assertEqual(self.left, '')

    def test_but_not_on_a_screen_the_user_has_left_for_another_by_then(self):
        self.assertEqual(self.after_last_move(LEFT=7, RIGHT=HIDDEN - 4), {'LEFT': 7, 'RIGHT': 4})
        self.assertEqual(self.after_last_move(LEFT='notes', RIGHT='shell-lock x'), {'LEFT': 'notes', 'RIGHT': 4})

    def test_the_lock_goes_from_over_the_desktop_meanwhile(self):
        self.assertEqual((self.seen['opened']['veils'], self.seen['soon']['veils']), ([1, 1], []))


class HungMoveTest(TwoMonitors):
    STEPS = SLOW_HYPRLAND_STEPS
    EVAL = 'sleep 12'

    def test_the_lock_goes_from_over_the_desktop_and_what_it_hid_is_kept(self):
        self.assertEqual((self.seen['opened']['veils'], self.seen['soon']['veils']), ([1, 1], []))
        self.assertEqual(json.loads(self.left), {'LEFT': 3, 'RIGHT': 4})


class EarlyPasswordTest(TwoMonitors):
    STEPS = EARLY_STEPS

    def test_a_veil_that_has_not_drawn_yet_is_left_out_on_every_screen(self):
        self.assertEqual((self.seen['locked']['locks'], self.seen['made']), ([1, 1], 2))
        self.assertEqual(self.seen['opened']['veils'], [])


class ReduceMotionTest(TwoMonitors):
    STEPS = STILL_STEPS

    def test_the_wallpaper_is_at_its_zoom_at_once_and_the_lock_still_fades_in(self):
        self.assertEqual(self.seen['coming']['zooms'], [1, 1])
        self.assertLess(self.seen['coming']['locks'][0], 1)


class RenumberedTest(TwoMonitors):
    STEPS = RENUMBERED_STEPS

    def test_each_comes_back_to_its_number_there_whatever_its_id_is_by_then(self):
        self.assertEqual(self.moves(), [{'LEFT': HIDDEN - 3, 'RIGHT': HIDDEN - 12}, {'LEFT': 3, 'RIGHT': 2}])


class TakenOverTest(TwoMonitors):
    STEPS = TAKEN_OVER_STEPS
    OFFSETS = '{ RIGHT: 10 }'
    LEFT_BEHIND = '{"LEFT": 3, "RIGHT": 2}'
    # The first two questions get no answer
    ANSWERS = {'hyprctl': """if [ "$1" = locked ]; then
        echo . >> "$HOME/asked"; [ $(wc -l < "$HOME/asked") -gt 2 ] && echo '{ "locked": true }' || exit 1
    fi"""}

    def test_a_shell_that_starts_after_one_that_died_locked_shows_the_lock(self):
        self.still_locked('atStart', open=[True, True], texts=['', ''])

    def test_unlocking_it_goes_back_to_the_workspaces_the_last_one_hid_by_their_number(self):
        self.unlocked('opened')
        self.assertEqual(self.moves(), [{'LEFT': HIDDEN - 3, 'RIGHT': HIDDEN - 12}, {'LEFT': 3, 'RIGHT': 12}])


class OpenedUncoveredTest(TwoMonitors):
    STEPS = EARLY_FINGER_STEPS
    OFFSETS, LEFT_BEHIND, ANSWERS = TakenOverTest.OFFSETS, TakenOverTest.LEFT_BEHIND, TakenOverTest.ANSWERS

    def test_the_workspaces_the_last_shell_hid_come_back(self):
        self.still_locked('atStart')
        self.assertEqual(self.moves()[-1], {'LEFT': 3, 'RIGHT': 12})
        self.assertEqual(self.left, '')


class OpenedByAnotherTest(TwoMonitors):
    STEPS = OPENED_STEPS
    # Not locked yet, locked, and no longer
    ANSWERS = {'hyprctl': """if [ "$1" = locked ]; then
        echo . >> "$HOME/asked"; [ $(wc -l < "$HOME/asked") = 2 ] && echo '{ "locked": true }' || echo '{ "locked": false }'
    fi"""}

    def test_a_session_another_locker_opened_is_open_here_too_so_the_next_request_locks(self):
        self.unlocked('opened')
        self.still_locked('next')

    def test_its_own_lock_ends_a_hyprlock_that_lost_it(self):
        self.assertIn('killall -q hyprlock', self.programs)


class WorkingByThenTest(TwoMonitors):
    STEPS = WORKING_STEPS
    ANSWERS = OpenedByAnotherTest.ANSWERS

    def test_only_the_screen_that_still_shows_its_hidden_one_gets_its_own_back(self):
        self.unlocked('opened')
        self.assertEqual(self.after_last_move(LEFT=5, RIGHT=HIDDEN - 4), {'LEFT': 5, 'RIGHT': 4})


class LockedSinceTest(TwoMonitors):
    """Another locker opened the session, and by the time the shell hears of it one more has locked it."""
    STEPS = OPENED_STEPS
    # Locked, no longer, no answer, and locked from then on
    ANSWERS = {'hyprctl': """if [ "$1" = locked ]; then
        echo . >> "$HOME/asked"
        case $(wc -l < "$HOME/asked") in 2) echo '{ "locked": false }' ;; 3) exit 1 ;; *) echo '{ "locked": true }' ;; esac
    fi"""}

    def test_an_old_answer_does_not_open_it_and_the_shell_goes_on_asking(self):
        self.still_locked('opened')
        self.assertGreater(self.programs.count('hyprctl locked -j'), 3)


class DiedOpeningTest(TwoMonitors):
    """The last shell died after the password, before its screens' workspaces were back."""
    STEPS = TAKEN_OVER_STEPS
    OFFSETS, LEFT_BEHIND = TakenOverTest.OFFSETS, TakenOverTest.LEFT_BEHIND

    def test_the_next_brings_them_back_and_does_not_lock(self):
        self.unlocked('atStart')
        self.assertEqual(self.moves(), [{'LEFT': 3, 'RIGHT': 12}])

    def test_but_not_on_a_screen_the_user_has_left_for_another_by_then(self):
        self.assertEqual(self.after_last_move(LEFT=7, RIGHT=HIDDEN - 12), {'LEFT': 7, 'RIGHT': 12})

    def test_then_nothing_is_left_for_another(self):
        self.assertEqual(self.left, '')


class LateLockedTest(TwoMonitors):
    """The last shell died locked, and by the time this one hears so the session has been opened."""
    STEPS = TAKEN_OVER_STEPS
    OFFSETS, LEFT_BEHIND = TakenOverTest.OFFSETS, TakenOverTest.LEFT_BEHIND
    ANSWERS = {'hyprctl': """if [ "$1" = locked ]; then
        echo . >> "$HOME/asked"; [ $(wc -l < "$HOME/asked") = 1 ] && echo '{ "locked": true }' || echo '{ "locked": false }'
    fi"""}

    def test_it_is_not_locked_again_and_the_workspaces_come_back(self):
        self.unlocked('atStart')
        self.assertEqual(self.moves(), [{'LEFT': 3, 'RIGHT': 12}])


class AnotherLockerTest(TwoMonitors):
    STEPS = REFUSED_STEPS
    ANSWERS = {'hyprctl': """[ "$1" = locked ] && echo '{ "locked": true }'"""}

    def test_a_lock_that_is_not_the_shells_own_is_left_alone(self):
        self.unlocked('atStart')

    def test_a_refused_lock_leaves_it_open_so_the_next_request_locks(self):
        self.unlocked('refused')
        self.still_locked('next')

    def test_what_it_holds_is_written_for_the_shell_after_it(self):
        self.assertEqual(self.left, '{}')  # Locked, with no workspace hidden: the monitors aren't known here


if __name__ == '__main__':
    unittest.main()
