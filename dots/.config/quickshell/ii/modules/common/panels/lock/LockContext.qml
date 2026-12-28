import qs
import qs.modules.common
import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Services.Pam

/**
 * A lock's state, one for all its screens: the password as far as it's typed, whether it's being checked, and what the
 * right one is for. A LockSurface on each screen draws it and types into it; LockScreen does what `sessionAllowed` and
 * `powerAllowed` say.
 *
 * Only PAM's success, for the password or a finger, gets to `sessionAllowed`. Every other end of a password's check, an
 * error or one that couldn't start included, goes through refuse(), which gives the field back for another try.
 */
Scope {
    id: root

    enum Goal { Unlock, PowerOff, Restart }

    signal sessionAllowed()
    signal powerAllowed(goal: int)
    signal focusWanted()

    property string password: ""
    property bool checking: false
    property int goal: LockContext.Goal.Unlock
    property bool keepAwake: false // Asked with Ctrl+Enter, for once it's unlocked
    property bool hasFingerprints: false

    // A lock starts with nothing left from the one before it
    function begin() {
        root.stop();
        root.forget();
        root.keepAwake = false;
        GlobalStates.screenUnlockFailed = false;
        root.readFinger();
    }

    function forget() {
        root.password = "";
        root.goal = LockContext.Goal.Unlock;
        root.checking = false;
    }

    // Left alone, the field empties, and opens again if a check never answered
    function keyPressed() {
        leftAlone.restart();
    }
    Timer {
        id: leftAlone
        interval: 10 * 1000
        onTriggered: root.forget()
    }

    onPasswordChanged: {
        const typed = root.password !== "";
        GlobalStates.screenLockContainsCharacters = typed;
        if (typed)
            GlobalStates.screenUnlockFailed = false;
        root.keyPressed();
    }

    function check(keepAwake = false) {
        if (root.checking)
            return;
        root.keepAwake = keepAwake;
        root.checking = true;
        leftAlone.restart();
        passwordCheck.abort(); // One that never answered: while it's active, start() does nothing
        if (!passwordCheck.start())
            root.refuse();
    }

    function refuse() {
        root.password = "";
        root.checking = false;
        GlobalStates.screenUnlockFailed = true;
    }

    // Both checks end with the lock they were for, so that neither can answer later, in the next one
    function stop() {
        passwordCheck.abort();
        fingerCheck.abort();
        readAgain.stop();
    }

    function accept() {
        root.stop();
        if (root.goal === LockContext.Goal.Unlock)
            root.sessionAllowed();
        else
            root.powerAllowed(root.goal);
        root.password = "";
    }

    PamContext { // On PAM's own rules for a login
        id: passwordCheck
        onPamMessage: if (passwordCheck.responseRequired) passwordCheck.respond(root.password)
        onCompleted: outcome => outcome === PamResult.Success ? root.accept() : root.refuse()
    }

    function readFinger() {
        if (root.hasFingerprints && GlobalStates.screenLocked)
            fingerCheck.start();
    }

    // A wrong finger, tried as often as the reader allows, leaves the password. An error is mostly the reader's
    // timeout: it reads again a moment later, as a reader that fails at once would otherwise be asked without a pause.
    PamContext {
        id: fingerCheck
        configDirectory: "pam"
        config: "fprintd.conf"
        onCompleted: outcome => {
            if (outcome === PamResult.Success)
                root.accept();
            else if (outcome === PamResult.Error)
                readAgain.restart();
        }
    }

    Timer {
        id: readAgain
        interval: 200
        onTriggered: root.readFinger()
    }

    Process {
        running: !Fixture.active // The fixture's user has no fingerprints
        command: ["bash", "-c", "fprintd-list $(whoami)"]
        stdout: StdioCollector {
            onStreamFinished: root.hasFingerprints = text.includes("Fingerprints for user")
        }
    }
}
