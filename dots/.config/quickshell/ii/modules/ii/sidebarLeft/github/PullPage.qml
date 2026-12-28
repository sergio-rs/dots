pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.github
import QtQuick
import QtQuick.Layouts
import Quickshell

// A pull request's page in the GitHub tab: its title whole, where it stands and what can be done to it (GithubPrActions:
// a question takes the standing's line, its answers the buttons' place), then its description, its checks with why each
// failed one did, what was said on it, and its changed files. A failed check opens its log and a file its changes, the
// next page of the tab. What its row said shows at once, the rest as GitHub answers (GithubPull.page). Each list shows
// its first few until more is asked for, as a big one has hundreds.
ColumnLayout {
    id: root
    readonly property var pull: GithubPull.current
    readonly property bool has: GithubPull.page.has
    readonly property var outcome: Github.outcomes[root.pull.url] ?? null
    readonly property alias asking: actions.asking
    readonly property bool over: ["MERGED", "CLOSED"].includes(root.pull.state)
    readonly property int step: 20 // Rows more each time
    property int checksShown: 8
    property int talkShown: 10
    property int filesShown: root.step
    readonly property var checks: root.pull.checks ?? []
    readonly property var talk: root.pull.talk ?? []
    readonly property var files: root.pull.files ?? []
    readonly property var unread: root.pull.unread ?? {} // The parts GitHub didn't give, each with what it said
    // What it holds is built over the frames after the answer, a part and then its rows, each in its turn (RowTurns), so
    // what shows grows only at its end
    function build() {
        [descriptionPart, checksPart, talkPart, filesPart].forEach(part => {
            part.active = false;
            root.has ? RowTurns.ask(part) : RowTurns.leave(part);
        });
    }
    onHasChanged: root.build()
    Component.onCompleted: if (root.has) root.build()
    spacing: Appearance.sizes.panelBlockSpacing

    Shortcut { // Before the tab's own, which goes back
        sequences: ["Escape"]
        enabled: actions.asking.length > 0 && GithubPull.depth === 1 && root.visible
        onActivated: actions.answer(false)
    }

    ColumnLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionItemSpacing

        StyledText {
            objectName: "pullTitle"
            Layout.fillWidth: true
            Layout.preferredWidth: 0
            horizontalAlignment: Text.AlignLeft
            wrapMode: Text.Wrap
            maximumLineCount: 4
            elide: Text.ElideRight
            text: root.pull.title ?? ""
            font.pixelSize: Appearance.font.pixelSize.large
            font.weight: Font.Medium
            color: Tokens.color.onSurface
        }
        StyledText {
            objectName: "pullFacts"
            Layout.fillWidth: true
            Layout.preferredWidth: 0
            horizontalAlignment: Text.AlignLeft
            elide: Text.ElideRight
            text: [root.pull.repo ?? "", root.pull.author ?? "", Github.relativeTime(root.pull.updatedAt)].filter(part => part.length > 0).join(" · ")
            font.pixelSize: Appearance.font.pixelSize.small
            color: Tokens.color.onSurfaceVariant
        }
        StyledText { // Its room kept until it comes
            objectName: "pullBranches"
            Layout.fillWidth: true
            Layout.preferredWidth: 0
            horizontalAlignment: Text.AlignLeft
            elide: Text.ElideMiddle
            text: root.has ? `${root.pull.head} → ${root.pull.base}` : " "
            font.pixelSize: Appearance.font.pixelSize.smallie
            color: Tokens.color.subtext
        }

        RowLayout { // Where it stands, the question in its place, or how what was asked of it went
            Layout.fillWidth: true
            Layout.topMargin: Tokens.space.groupGap - Appearance.sizes.sectionItemSpacing
            spacing: Appearance.sizes.iconTextSpacing
            PullRequestIcon {
                readonly property string verdict: root.over ? "" : Github.verdictIcon(root.pull)
                Layout.alignment: Qt.AlignTop
                visible: root.outcome?.state !== "running" && !actions.asking
                pullState: verdict.length > 0 ? "" : root.over ? root.pull.state.toLowerCase() : root.pull.isDraft ? "draft" : "open"
                checkState: Github.checkState(root.pull)
                plainIcon: verdict
                plainColor: verdict === "rule" ? Tokens.color.error : Tokens.color.success
                size: Appearance.font.pixelSize.larger
                textItem: standing
            }
            RowIcon {
                Layout.alignment: Qt.AlignTop
                visible: actions.asking.length > 0
                icon: "help"
                size: Appearance.font.pixelSize.larger
                textItem: standing
            }
            SpinnerRing {
                objectName: "pullActing"
                Layout.alignment: Qt.AlignTop
                visible: root.outcome?.state === "running"
                implicitSize: Appearance.font.pixelSize.larger
                lineWidth: 2
                colPrimary: Tokens.color.subtext
            }
            StyledText {
                id: standing
                objectName: "pullStanding"
                Layout.fillWidth: true
                Layout.preferredWidth: 0
                horizontalAlignment: Text.AlignLeft
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
                text: actions.asking ? actions.question
                    : root.outcome?.state === "running" ? Translation.tr("Waiting for GitHub…")
                    : root.outcome ? root.outcome.message
                    : Github.dropped[root.pull.url] ? Github.dropped[root.pull.url].why
                    : root.pull.state === "MERGED" ? Translation.tr("Merged")
                    : root.pull.state === "CLOSED" ? Translation.tr("Closed")
                    : Github.statusLabel(root.pull)
                color: root.outcome?.state === "failed" && !actions.asking ? Tokens.color.error : Tokens.color.onSurface
            }
        }
        GithubPrActions {
            id: actions
            objectName: "pullActions"
            Layout.topMargin: Tokens.space.groupGap - Appearance.sizes.sectionItemSpacing
            Layout.leftMargin: actions.actions.length > 0 ? 0 // A filled button's edge on the text's start, or the first glyph's ink
                : -(ButtonVariants.sizes.small.height - ButtonVariants.sizes.small.iconButtonIconSize) / 2
            pr: root.pull
            lead: "filled"
            others: "tonal"
            spacing: Appearance.sizes.detailButtonGap
            onAnswered: KeyNav.focus(web, !KeyNav.shown)
            PopupButton {
                id: web
                objectName: "pullWeb"
                variant: "icon"
                size: "small" // As tall as the buttons before it
                symbol: "open_in_new"
                tip: Translation.tr("Open on GitHub")
                onClicked: Github.browse(root.pull.url)
            }
            PopupButton {
                objectName: "pullRefresh"
                variant: "icon"
                size: "small" // As tall as the buttons before it
                symbol: "refresh"
                tip: Translation.tr("Refresh")
                enabled: GithubPull.page.status !== "loading" && !GithubPull.page.refreshing
                onClicked: GithubPull.refresh()
            }
        }
    }

    PopupCallout { // Under the buttons, so none moves from under the pointer
        objectName: "pullPushed"
        visible: GithubPull.pushed
        icon: "commit"
        text: Translation.tr("New commits came while it was open: this is how it is now")
    }

    PopupSection {
        objectName: "pullDescription"
        label: Translation.tr("Description")
        PopupStateRows {
            source: GithubPull.page
            count: 1 // One with no words says so itself
            room: 3
        }
        PopupCallout {
            visible: !!root.unread.description
            icon: "cloud_off"
            text: Translation.tr("Couldn't read its description: %1").arg(root.unread.description ?? "")
        }
        Part {
            id: descriptionPart
            visible: active && (!root.unread.description || root.pull.body?.length > 0)
            sourceComponent: Said {
                text: root.pull.body?.length > 0 ? root.pull.body : Translation.tr("No description")
            }
        }
    }

    Part {
        id: checksPart
        sourceComponent: PopupSection {
            objectName: "pullChecks"
            label: Translation.tr("Checks")
            note: root.checks.length > 0 ? String(root.pull.checkCount) : ""
            PopupCallout {
                visible: !!root.unread.checks
                icon: "cloud_off"
                text: Translation.tr("Couldn't read the checks: %1").arg(root.unread.checks ?? "")
            }
            PopupRow {
                visible: root.checks.length === 0 && !root.unread.checks
                muted: true
                icon: "check"
                label: Translation.tr("No checks ran on it")
            }
            Repeater {
                id: checkRows
                model: ScriptModel {
                    values: root.checks.slice(0, root.checksShown)
                    objectProp: "key"
                }
                PartRow {
                    id: slot
                    required property var modelData
                    sourceComponent: PopupRow {
                        id: check
                        readonly property bool failed: slot.modelData.state === "failed"
                        objectName: "check-" + slot.modelData.name
                        label: slot.modelData.name
                        subtitle: slot.modelData.why.length > 0 ? slot.modelData.why
                            : [slot.modelData.workflow, ({failed: Translation.tr("Failed"), pending: Translation.tr("Running"), passed: Translation.tr("Passed"),
                                skipped: Translation.tr("Skipped")})[slot.modelData.state]].filter(part => part.length > 0).join(" · ")
                        subtitleLines: 5
                        tappable: check.failed && slot.modelData.job.length > 0
                        onTapped: GithubPull.openLog(slot.modelData)
                        leading: PullRequestIcon {
                            pullState: slot.modelData.state === "skipped" ? "" : "open"
                            checkState: slot.modelData.state
                            plainIcon: "block"
                            textSize: Appearance.font.pixelSize.small
                            size: Appearance.font.pixelSize.larger
                        }
                        trailing: PopupButton { // One from outside Actions has its log on its own page
                            visible: check.failed && slot.modelData.job.length === 0 && slot.modelData.url.length > 0
                            variant: "icon"
                            symbol: "open_in_new"
                            tint: Tokens.color.subtext
                            tip: Translation.tr("Open its page")
                            onClicked: Github.browse(slot.modelData.url)
                        }
                    }
                }
            }
            MoreRow {
                objectName: "moreChecks"
                rows: checkRows
                held: root.checks.length
                shown: root.checksShown
                count: root.pull.checkCount ?? 0
                page: "/checks"
                onMore: root.checksShown += root.step
            }
        }
    }

    Part {
        id: talkPart
        sourceComponent: PopupSection {
            objectName: "pullTalk"
            label: Translation.tr("Comments and reviews")
            note: root.talk.length > 0 ? String(root.pull.talkCount) : ""
            PopupCallout {
                visible: !!root.unread.talk
                icon: "cloud_off"
                text: Translation.tr("Couldn't read all the comments: %1").arg(root.unread.talk ?? "")
            }
            PopupRow {
                visible: root.talk.length === 0 && !root.unread.talk
                muted: true
                icon: "chat_bubble"
                label: Translation.tr("Nobody has said anything yet")
            }
            MoreRow { // The earlier ones, over the last few
                objectName: "moreTalk"
                earlier: true
                held: root.talk.length
                shown: root.talkShown
                count: root.pull.talkCount ?? 0
                onMore: root.talkShown += root.step
            }
            Repeater {
                model: ScriptModel {
                    values: root.talk.slice(-root.talkShown)
                    objectProp: "key"
                }
                PartRow {
                    id: slot
                    required property var modelData
                    sourceComponent: PopupRow {
                        id: said
                        readonly property var look: ({
                            comment: {icon: "chat_bubble", text: ""},
                            line: {icon: "code", text: slot.modelData.path + (slot.modelData.line > 0 ? `:${slot.modelData.line}` : "")},
                            approved: {icon: "verified", text: Translation.tr("Approved it")},
                            changes: {icon: "rule", text: Translation.tr("Asked for changes")},
                            dismissed: {icon: "block", text: Translation.tr("Review dismissed")},
                            review: {icon: "rate_review", text: Translation.tr("Reviewed it")}
                        })[slot.modelData.kind]
                        objectName: "said-" + slot.modelData.key
                        icon: said.look.icon
                        iconColor: slot.modelData.kind === "approved" ? Tokens.color.success : slot.modelData.kind === "changes" ? Tokens.color.error : Tokens.color.onSurfaceVariant
                        label: slot.modelData.author
                        subtitle: said.look.text
                        value: Github.relativeTime(slot.modelData.at)
                        showsBelow: slot.modelData.body.length > 0
                        below: Said {
                            text: slot.modelData.body
                            lines: 8
                            // A row leaves what's below it to a button's own room; words need the row's padding
                            Layout.bottomMargin: endsInButton ? 0 : Appearance.sizes.settingsRowVerticalPadding - Appearance.sizes.sectionItemSpacing
                        }
                    }
                }
            }
        }
    }

    Part {
        id: filesPart
        sourceComponent: PopupSection {
            objectName: "pullFiles"
            label: Translation.tr("Changed files")
            note: root.unread.files && root.files.length === 0 ? "" : `${root.pull.fileCount ?? 0} · +${root.pull.additions ?? 0} −${root.pull.deletions ?? 0}`
            PopupCallout {
                visible: !!root.unread.files
                icon: "cloud_off"
                text: Translation.tr("Couldn't read the changed files: %1").arg(root.unread.files ?? "")
            }
            PopupRow {
                visible: root.files.length === 0 && !root.unread.files
                muted: true
                icon: "description"
                label: Translation.tr("No files changed")
            }
            Repeater {
                id: fileRows
                model: ScriptModel {
                    values: root.files.slice(0, root.filesShown)
                    objectProp: "path"
                }
                PartRow {
                    id: slot
                    required property var modelData
                    sourceComponent: PopupRow {
                        id: file
                        readonly property int slash: slot.modelData.path.lastIndexOf("/")
                        objectName: "file-" + slot.modelData.path
                        icon: ({added: "note_add", deleted: "delete", renamed: "drive_file_rename_outline"})[slot.modelData.change] ?? "description"
                        label: slot.modelData.path.slice(file.slash + 1)
                        subtitle: slot.modelData.path.slice(0, Math.max(0, file.slash))
                        value: `+${slot.modelData.additions} −${slot.modelData.deletions}`
                        tappable: true
                        onTapped: GithubPull.openFile(slot.modelData.path)
                    }
                }
            }
            MoreRow {
                objectName: "moreFiles"
                rows: fileRows
                held: root.files.length
                shown: root.filesShown
                count: root.pull.fileCount ?? 0
                page: "/files"
                onMore: root.filesShown += root.step
            }
        }
    }

    // What someone wrote on it, a "#12" in it one of its repository's
    component Said: MarkdownView {
        numberLinks: `https://github.com/${root.pull.repo ?? ""}/issues/`
        onLinkActivated: link => Github.browse(link)
    }

    component Part: Loader {
        id: slot
        Layout.fillWidth: true
        active: false
        visible: slot.active
        Component.onDestruction: RowTurns.leave(slot)
    }
    component PartRow: PopupRowLoader {
        active: false
        visible: active
        Component.onCompleted: RowTurns.ask(this)
        Component.onDestruction: RowTurns.leave(this)
    }

    // The rest of a list: more of what is held, and past that on GitHub
    component MoreRow: PopupRow {
        id: row
        property int held
        property int shown
        property int count
        property bool earlier: false
        property Repeater rows: null // Those over it: it shows once they are there
        readonly property int over: Math.min(row.held, row.shown)
        readonly property bool whole: !row.rows || row.over === 0 || row.rows.count === row.over && !!row.rows.itemAt(row.over - 1).item
        property bool due: false // And stays as more come
        onWholeChanged: row.due = row.due || row.whole
        Component.onCompleted: row.due = row.due || row.whole
        property string page: ""
        readonly property bool here: row.held > row.shown
        signal more()
        visible: row.due && row.count > row.over
        icon: row.here ? (row.earlier ? "expand_less" : "expand_more") : "open_in_new"
        label: row.here ? (row.earlier ? Translation.tr("Show earlier") : Translation.tr("Show more")) : Translation.tr("The rest is on GitHub")
        value: String(row.count - row.over)
        showChevron: false
        tappable: true
        onTapped: row.here ? row.more() : Github.browse(root.pull.url + row.page)
    }
}
