pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Services.Polkit

Singleton {
    id: root
    readonly property PolkitAgent agent: agentLoader.item
    readonly property bool registered: root.agent?.isRegistered ?? false // The system asks this shell for passwords
    readonly property bool active: root.agent?.isActive ?? false
    readonly property var flow: root.agent?.flow ?? null
    property bool interactionAvailable: false // No while a response is checked
    property bool ahead: false // The response was given before it was asked for (a finger is awaited first): polkit keeps it for when it asks
    property bool failed: false // The last response was refused, until something new is typed
    property string cleanMessage: {
        if (!root.flow) return "";
        return root.flow.message.endsWith(".")
            ? root.flow.message.slice(0, -1)
            : root.flow.message
    }
    property string cleanPrompt: {
        const inputPrompt = PolkitService.flow?.inputPrompt.trim() ?? "";
        const cleanedInputPrompt = inputPrompt.endsWith(":") ? inputPrompt.slice(0, -1) : inputPrompt;
        const usePasswordChars = !PolkitService.flow?.responseVisible ?? true
        return cleanedInputPrompt || (usePasswordChars ? Translation.tr("Password") : Translation.tr("Input"))
    }

    function cancel() {
        root.flow.cancelAuthenticationRequest()
    }

    function submit(string) {
        root.ahead = !root.flow.isResponseRequired
        root.flow.submit(string)
        root.failed = false
        root.interactionAvailable = false
    }

    // Opens the field when a response is awaited with no other word of it: a second one, a code after the password, or
    // that of a request a reloaded shell takes over from the one before it
    function openIfAsked() {
        if (!root.flow?.isResponseRequired)
            return;
        if (!root.ahead)
            root.interactionAvailable = true;
        root.ahead = false;
    }
    onFlowChanged: { // Closed first, so what was typed for the last request is cleared as this one opens
        root.ahead = false;
        root.interactionAvailable = false;
        root.openIfAsked();
    }
    Connections {
        target: root.flow
        function onIsResponseRequiredChanged() {
            root.openIfAsked();
        }
        function onAuthenticationFailed() {
            root.ahead = false;
            root.failed = true;
            root.interactionAvailable = true;
        }
    }

    LazyLoader {
        id: agentLoader
        active: true
        component: PolkitAgent {
            onAuthenticationRequestStarted: {
                root.failed = false;
                root.interactionAvailable = true;
            }
        }
    }

    // An agent registers once, as it's made, and is refused while the session has another: the one of a shell that has
    // just crashed, for a moment. So one that isn't registered is taken away and a new one made. Its wait starts once it
    // is made, which is after the whole shell has loaded: Quickshell crashes if an agent goes before the answer to its
    // registration has come.
    property int refusals: 0
    onRegisteredChanged: root.refusals = 0
    Timer {
        interval: Math.min(10 * 2 ** root.refusals, 600) * 1000 // Another program's agent may be there to stay
        running: root.agent !== null && !root.registered
        onTriggered: {
            root.refusals++;
            agentLoader.active = false;
        }
    }
    Timer {
        interval: 1000
        running: root.agent === null
        onTriggered: agentLoader.active = true
    }
}
