import qs.modules.common
import QtQuick

// A pull request's state as a row's icon, the one way the rail, the changes view and the bar's
// popup say it.  While it is open or a draft its checks are the icon, as they are what wants a look;
// with none, or once it is closed or merged, it is the pull request's own mark.  With no pull
// request it is `plainIcon`, in `plainColor`.
RowIcon {
    id: root

    property string pullState: "" // "open" | "draft" | "merged" | "closed" | ""
    property string checkState: "" // "failed" | "pending" | "passed" | ""
    // Whether its checks passing means it can merge: "ready", "blocked", or "" where nothing says.
    // Green is "you can merge this", so passed checks are only green if nothing says otherwise.
    property string mergeState: ""
    property string plainIcon: ""
    property color plainColor: Tokens.color.subtext

    readonly property bool checksShown: checkState.length > 0 && ["open", "draft"].includes(pullState)
    readonly property bool readyShown: checksShown && checkState === "passed" && mergeState === "ready"

    mark: checksShown ? "" : ({open: "git-pull-request-symbolic", draft: "git-pull-request-draft-symbolic",
                               closed: "git-pull-request-closed-symbolic", merged: "git-merge-symbolic"})[pullState] ?? ""
    icon: !checksShown ? plainIcon : ({failed: "cancel", passed: readyShown ? "done_all" : "check"})[checkState] ?? ""
    fill: checksShown && checkState === "failed" ? 1 : 0
    color: checksShown ? ({failed: Tokens.color.error, passed: mergeState === "blocked" ? Tokens.color.subtext : Tokens.color.success})[checkState] ?? Tokens.color.subtext
        : ({open: Tokens.color.tertiary, draft: Tokens.color.subtext, closed: Tokens.color.subtext,
            merged: Tokens.color.success})[pullState] ?? plainColor

    SpinnerRing { // On the text's line, as the glyph is
        visible: root.checksShown && root.checkState === "pending"
        readonly property real middle: isNaN(root.capMiddle) ? root.height / 2 : root.capMiddle
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.round(middle - height / 2)
        implicitSize: Math.round(root.size * 0.8)
        lineWidth: 2
        colPrimary: Tokens.color.pending
    }
}
