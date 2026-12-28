pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// A file's changes, or a failed check's log, read whole in the GitHub tab: the back arrow, which file of how many with
// the ones beside it a click away, its path, then its lines in a list that builds only those in view (GithubPull caps
// how many there are and how long each is). Added and removed lines keep their + and −, so the tint is never the only
// sign. A log opens at its end, where the reason is.
Item {
    id: root
    readonly property bool log: GithubPull.reading?.kind === "log"
    readonly property var file: GithubPull.current.files?.[GithubPull.fileAt] ?? null
    readonly property var lines: GithubPull.text.value?.lines ?? []
    readonly property alias backButton: heading.button
    signal back()
    // The widest line number's room, so the lines start in one column
    readonly property real numberWidth: digit.advanceWidth * String(root.lines.reduce((most, line) => Math.max(most, line.now, line.old), 0)).length

    TextMetrics {
        id: digit
        font.family: Appearance.font.family.monospace
        font.pixelSize: Appearance.font.pixelSize.smallie
        text: "0"
    }
    Keys.onPressed: event => {
        const page = list.height * 0.9;
        const step = ({[Qt.Key_Down]: page / 8, [Qt.Key_Up]: -page / 8, [Qt.Key_PageDown]: page, [Qt.Key_PageUp]: -page,
            [Qt.Key_End]: Infinity, [Qt.Key_Home]: -Infinity})[event.key];
        if (step === undefined || event.modifiers !== Qt.NoModifier)
            return;
        list.smoothScroll = false; // From the keys, at once
        if (step === Infinity)
            list.positionViewAtEnd();
        else if (step === -Infinity)
            list.positionViewAtBeginning();
        else
            list.contentY = Math.max(0, Math.min(list.contentY + step, list.contentHeight - list.height));
        list.smoothScroll = true;
        event.accepted = true;
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Appearance.sizes.panelPageMargin
        anchors.bottomMargin: 0
        spacing: Appearance.sizes.sectionTitleGap

        RowLayout {
            Layout.fillWidth: true
            spacing: Appearance.sizes.sectionItemSpacing
            PopupBackHeading {
                id: heading
                objectName: "readingHeading"
                Layout.fillWidth: true
                label: root.log ? Translation.tr("Log") : GithubPull.fileAt < 0 ? Translation.tr("Changed files") : Translation.tr("File %1 of %2").arg(GithubPull.fileAt + 1).arg(GithubPull.current.fileCount ?? 0)
                note: !root.log && root.file ? `+${root.file.additions} −${root.file.deletions}` : ""
                onBack: root.back()
            }
            PopupButton {
                objectName: "previousFile"
                visible: !root.log
                variant: "icon"
                symbol: "keyboard_arrow_up"
                tip: Translation.tr("Previous file")
                enabled: GithubPull.fileAt > 0
                onClicked: GithubPull.stepFile(-1)
            }
            PopupButton {
                objectName: "nextFile"
                visible: !root.log
                variant: "icon"
                symbol: "keyboard_arrow_down"
                tip: Translation.tr("Next file")
                enabled: GithubPull.fileAt >= 0 && GithubPull.fileAt < (GithubPull.current.files?.length ?? 0) - 1
                onClicked: GithubPull.stepFile(1)
            }
        }
        StyledText {
            objectName: "readingName"
            Layout.fillWidth: true
            Layout.preferredWidth: 0
            horizontalAlignment: Text.AlignLeft
            wrapMode: Text.WrapAnywhere
            maximumLineCount: 3
            elide: Text.ElideRight
            text: root.log ? GithubPull.reading.check.name : GithubPull.reading?.path ?? ""
            color: Tokens.color.onSurface
        }
        PopupCallout {
            objectName: "readingPushed"
            visible: GithubPull.pushed
            icon: "commit"
            text: root.log ? Translation.tr("New commits came while it was open: this log may be of the ones before")
                : Translation.tr("New commits came while it was open: this is how it is now")
        }
        PopupSection {
            objectName: "readingState"
            visible: root.lines.length === 0
            PopupStateRows {
                source: GithubPull.text
                count: root.lines.length
                emptyIcon: root.log ? "description" : "hide_source"
                emptyText: root.log ? Translation.tr("GitHub kept no log of it")
                    : GithubPull.text.value?.gone ? Translation.tr("It isn't among the changed files any more") : Translation.tr("GitHub shows no lines of it: it's binary, too large, or only moved")
            }
        }

        PopupListView {
            id: list
            objectName: "readingLines"
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 0
            animateAppearance: false // Another file's lines are there at once
            model: root.lines
            bottomMargin: Appearance.sizes.panelPageMargin
            onModelChanged: {
                list.smoothScroll = false;
                if (root.log)
                    list.positionViewAtEnd();
                else
                    list.positionViewAtBeginning();
                list.smoothScroll = true;
            }

            delegate: Rectangle {
                id: line
                required property var modelData
                readonly property string kind: line.modelData.kind
                readonly property color tint: line.kind === "add" ? Tokens.color.success : line.kind === "del" || line.kind === "error" ? Tokens.color.error : "transparent"
                width: ListView.view.width
                implicitHeight: words.implicitHeight + (line.kind === "hunk" ? Appearance.sizes.sectionTitleGap : 0)
                color: Qt.colorEqual(line.tint, "transparent") ? "transparent" : Tokens.stateLayer(line.tint, Tokens.state.drag)

                StyledText {
                    id: number
                    visible: !root.log
                    anchors.left: parent.left
                    anchors.leftMargin: Appearance.sizes.sectionItemSpacing
                    anchors.top: words.top
                    width: root.numberWidth
                    horizontalAlignment: Text.AlignRight
                    text: line.modelData.now || line.modelData.old || ""
                    font.family: Appearance.font.family.monospace
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.subtext
                }
                StyledText {
                    id: words
                    anchors.left: root.log ? parent.left : number.right
                    anchors.leftMargin: root.log ? Appearance.sizes.sectionItemSpacing : Appearance.sizes.iconTextSpacing
                    anchors.right: parent.right
                    anchors.rightMargin: Appearance.sizes.sectionItemSpacing
                    anchors.bottom: parent.bottom
                    horizontalAlignment: Text.AlignLeft
                    wrapMode: Text.WrapAnywhere
                    text: line.modelData.text
                    font.family: line.kind === "note" ? Appearance.font.family.main : Appearance.font.family.monospace
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: line.kind === "hunk" || line.kind === "note" ? Tokens.color.subtext : Tokens.color.onSurface
                }
            }
        }
    }
}
