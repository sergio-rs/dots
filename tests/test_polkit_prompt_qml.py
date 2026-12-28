#!/usr/bin/env python3
"""The password prompt (PolkitContent on the shell's own PolkitService), in isolated, offscreen Quickshell, answered as
a person does. Quickshell's agent is a stand-in: a real one would register for this session and ask this machine.
Run with: python3 tests/run.py polkit_prompt
"""
import json
import unittest

from shell_harness import ShellHarnessTest

# A flow as Quickshell's (src/services/polkit/flow.cpp): a refusal emits authenticationFailed and the same flow asks again
AGENT = '''import QtQuick
QtObject {
    id: agent
    property bool isActive: true
    property bool isRegistered: true
    signal authenticationRequestStarted()
    property QtObject flow: flows.createObject(agent)
    function request(asks) { // Another program's: its flow is there before it is said to have started
        flow = flows.createObject(agent, { isResponseRequired: asks });
        authenticationRequestStarted();
    }
    readonly property Component flows: Component { QtObject {
        property string message: "Authentication is needed to run a test."
        property string inputPrompt: "Password: "
        property bool responseVisible: false
        property bool isResponseRequired: true
        property var submitted: []
        signal authenticationFailed()
        function submit(text) { submitted = submitted.concat([text]); isResponseRequired = false; }
        function refuse() { authenticationFailed(); isResponseRequired = true; }
        function cancelAuthenticationRequest() {}
    } }
}
'''

# The same, refused until the third one made, as while the session still has a crashed shell's agent
REFUSED_AGENT = AGENT.replace('property bool isRegistered: true', '''property bool isRegistered: false
    Component.onCompleted: {
        PolkitService.made++;
        isRegistered = PolkitService.made >= 3;
    }''').replace('import QtQuick\n', 'import QtQuick\nimport qs.services\n')

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs.services
import qs.modules.common
import qs.modules.ii.polkit
import QtQuick
import QtTest
import Quickshell

ShellRoot {
    id: harness
    property var seen: ({})
    TestCase { id: input; when: false }
    FloatingWindow {
        implicitWidth: 600
        implicitHeight: 500
        PolkitContent { id: prompt; anchors.fill: parent }
    }
    function find(item, test) {
        for (const child of item.children) {
            const found = test(child) ? child : harness.find(child, test);
            if (found)
                return found;
        }
        return null;
    }
    function note(name) {
        const field = harness.find(prompt, c => c.echoMode !== undefined && c.placeholderText !== undefined);
        const ok = harness.find(prompt, c => c.label === "OK" && c.variant !== undefined);
        harness.seen[name] = {
            says: field.placeholderText, red: Qt.colorEqual(field.placeholderTextColor, Tokens.color.error), text: field.text, open: field.enabled,
            focused: field.activeFocus, waits: harness.find(ok, c => c.morphSeconds !== undefined) !== null, width: ok.width
        };
    }
    function type(text) {
        for (const letter of text)
            input.keyClick(letter);
    }
    property var steps: [
        () => { harness.note("takenOver"); PolkitService.agent.authenticationRequestStarted(); },
        () => { harness.note("asked"); harness.type("no"); input.keyClick(Qt.Key_Return); },
        () => { harness.note("checking"); PolkitService.flow.refuse(); },
        () => { harness.note("refused"); harness.type("y"); harness.note("typedAgain"); input.keyClick(Qt.Key_Return); },
        () => { harness.note("checkingAgain"); PolkitService.flow.refuse(); },
        () => { harness.seen.submitted = PolkitService.flow.submitted; harness.type("half"); PolkitService.flow.refuse(); PolkitService.agent.request(true); }, // Both left behind: the text and the refusal
        () => { harness.note("another"); harness.type("p"); input.keyClick(Qt.Key_Return); },
        () => { PolkitService.flow.isResponseRequired = true; }, // The password was right: a code is asked for next
        () => { harness.note("askedMore"); PolkitService.agent.request(false); }, // A finger is awaited before the password
        () => { harness.note("finger"); harness.type("f"); input.keyClick(Qt.Key_Return); },
        () => { PolkitService.flow.isResponseRequired = true; }, // Asked for now, and polkit has the answer
        () => { harness.note("answeredAhead"); PolkitService.flow.refuse(); },
        () => { harness.note("aheadRefused"); }
    ]
    StepTimer {
        property int step: 0
        interval: 200
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (step < harness.steps.length)
                return harness.steps[step++]();
            console.log("TEST seen: " + JSON.stringify(harness.seen));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


class PolkitPromptTest(ShellHarnessTest):
    SHELL = HARNESS
    KEPT_SERVICES = (*ShellHarnessTest.KEPT_SERVICES, 'PolkitService.qml')

    def install_services(self):
        super().install_services()
        self.fake_agent(AGENT)

    def fake_agent(self, agent):
        path, real = self.config / 'services/PolkitService.qml', 'import Quickshell.Services.Polkit\n'
        text = path.read_text()
        self.assertEqual(text.count(real), 1, 'the prompt would register as this session\'s agent')
        path.write_text(text.replace(real, 'import qs.fakes.polkit\n'))
        fakes = self.config / 'fakes/polkit'
        fakes.mkdir(parents=True)
        (fakes / 'PolkitAgent.qml').write_text(agent)

    def run_once(self):
        self.seen = json.loads(self.run_harness()['seen'])

    def shows(self, name, **expected):
        state = self.seen[name]
        self.assertEqual({key: state[key] for key in expected}, expected, self.seen)

    def test_the_button_shows_that_a_password_is_checked_until_it_is_answered(self):
        self.shows('asked', waits=False, open=True)
        self.shows('checking', waits=True, open=False)
        self.shows('refused', waits=False, open=True)
        self.shows('checkingAgain', waits=True, open=False, says='Password')
        self.assertEqual(self.seen['checking']['width'], self.seen['asked']['width'], 'the button holds its width')

    def test_a_refused_password_is_said_so_until_the_next_key(self):
        self.shows('asked', says='Password', red=False)
        self.shows('refused', says='Incorrect password', red=True, text='', focused=True)
        self.shows('typedAgain', says='Password', red=False, text='y')

    def test_another_request_starts_with_nothing_said(self):
        self.shows('another', says='Password', red=False, text='', waits=False)

    def test_a_request_open_when_the_shell_reloads_can_be_answered(self):
        self.shows('takenOver', open=True, focused=True, waits=False)

    def test_a_second_answer_can_be_given(self):
        self.shows('askedMore', open=True, focused=True, waits=False, text='', red=False)

    def test_a_password_given_before_it_is_asked_for_is_checked_when_it_is(self):
        self.shows('finger', open=True, waits=False)
        self.shows('answeredAhead', open=False, waits=True)
        self.shows('aheadRefused', open=True, waits=False, says='Incorrect password', text='')

    def test_each_try_is_submitted_once(self):
        self.assertEqual(self.seen['submitted'], ['no', 'y'])


class RefusedAgentTest(ShellHarnessTest):
    """An agent the system refuses is made again until one registers, and then left alone."""
    KEPT_SERVICES = PolkitPromptTest.KEPT_SERVICES
    SHELL = '''//@ pragma UseQApplication
import qs.services
import QtQuick
import Quickshell
ShellRoot {
    StepTimer {
        property int ticks: 0
        property int registered: 0
        interval: 100
        running: true
        onFired: {
            registered += PolkitService.registered ? 1 : 0;
            if (registered < 5 && ++ticks < 100) // Five ticks are several more turns: a registered one stays
                return;
            console.log("TEST seen: " + JSON.stringify({ made: PolkitService.made, registered: PolkitService.registered, flow: PolkitService.flow !== null }));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''

    def install_services(self):
        super().install_services()
        PolkitPromptTest.fake_agent(self, REFUSED_AGENT)
        path = self.config / 'services/PolkitService.qml'
        text = path.read_text()
        for wait, short in (('Math.min(10 * 2 ** root.refusals, 600) * 1000', '60'), ('interval: 1000\n', 'interval: 30\n'),
                            ('    id: root\n', '    id: root\n    property int made: 0\n')):
            self.assertEqual(text.count(wait), 1, wait)
            text = text.replace(wait, short)
        path.write_text(text)

    def test_a_refused_agent_is_made_again_until_one_registers(self):
        self.assertEqual(json.loads(self.run_harness()['seen']), {'made': 3, 'registered': True, 'flow': True})


if __name__ == '__main__':
    unittest.main()
