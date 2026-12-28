import qs.services
import qs.modules.common.functions
import qs.modules.ii.bar
import QtQuick

// What a pull request offers in place (Github.actionsFor) as buttons, under its row in the card or the tab and on its
// page: one with a question asks it first (`question`, which its owner shows), its answers in the actions' place.
// While another pull request's action runs, the buttons stay, not to be pressed. A question whose answer can't run any more
// (a push, a review request taken back) goes, and Github.dropped says why.
PopupRowActions {
    id: root
    required property var pr
    property string lead: "text" // The first action's look, and the yes's: a page's is filled
    property string others: "text"
    readonly property var offered: Github.actionsFor(root.pr)
    property string asking: "" // The action whose question shows
    readonly property string question: root.asking ? Github.actions[root.asking].question : ""
    signal answered() // The focus goes back to its owner

    // The pull request as it was when the question was asked: a refresh under the question must not turn the yes into
    // one for a head they never saw (GitHub refuses a merge whose head has moved). The focus goes with the question and
    // back: onto Cancel, so that Enter held can't also say yes. Cancel takes the pressed button's place, so a double
    // click can't say yes either.
    property var asked: null
    function run(action) {
        if (!Github.actions[action].question) {
            Github.act(root.pr, action);
            return;
        }
        Github.drop(root.pr, "");
        root.asked = root.pr;
        root.asking = action;
        Qt.callLater(() => {
            if (root.asking) // It may have gone already
                KeyNav.focus(root.button(0), !KeyNav.shown);
        });
    }
    function answer(yes) {
        const action = root.asking;
        root.asking = "";
        root.answered();
        if (yes)
            Github.act(root.asked, action, root.pr);
    }
    readonly property string blocked: root.asking ? Github.blockedBy(root.asked, root.asking, root.pr) : ""
    onBlockedChanged: if (root.blocked) Qt.callLater(root.withdraw)
    function withdraw() {
        if (!root.blocked)
            return;
        const focused = [0, 1].some(at => root.button(at)?.activeFocus);
        Github.drop(root.asked, root.blocked);
        root.asking = "";
        if (focused)
            root.answered();
    }
    Component.onDestruction: { // Its row went with the question up: the lists were read again
        const why = root.asking ? Github.blockedBy(root.asked, root.asking, null) : "";
        if (why)
            Github.drop(root.asked, why);
    }

    actions: root.asking
        ? [{name: "githubCancel", label: Translation.tr("Cancel"), variant: root.others, run: () => root.answer(false)},
           {name: "githubConfirm", label: Github.actions[root.asking].text, variant: root.lead, run: () => root.answer(true)}]
        : root.offered.map((action, i) => ({name: `githubAction:${action}`, label: Github.actions[action].text,
            variant: i === 0 ? root.lead : root.others, enabled: Github.canAct, run: () => root.run(action)}))
}
