import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

import QtQuick
import QtQuick.Layouts
import Quickshell
import qs.modules.ii.bar

// A pull request's row in a GithubPrSection, in its group or on the section's See all page: a tap opens its page in the
// left sidebar's GitHub tab. What can be done in place shows as buttons under its text (GithubPrActions; a right click
// opens the same in a menu); one with a question asks it in the row's place.
PopupRow {
    id: prRow
    required property var modelData
    required property GithubPrSection section
    readonly property var outcome: Github.outcomes[prRow.modelData.url] ?? null
    // Which checks failed, the first two by name
    readonly property var failedChecks: prRow.modelData.failedChecks ?? []
    readonly property string failedText: prRow.failedChecks.length === 0 ? ""
        : prRow.failedChecks.length <= 2 ? Translation.tr("%1 failed").arg(prRow.failedChecks.join(", "))
        : Translation.tr("%1 and %2 more failed").arg(prRow.failedChecks[0]).arg(prRow.failedChecks.length - 1)
    readonly property string place: prRow.modelData.repo + (prRow.modelData.number > 0 ? `#${prRow.modelData.number}` : "")
    readonly property string outcomeText: prRow.outcome?.message ?? Github.dropped[prRow.modelData.url]?.why ?? ""
    readonly property bool checksRun: Github.runningText(prRow.modelData).length > 0
    function parts(texts) {
        return texts.filter(part => part.length > 0).join(" · ");
    }

    function menuEntries() {
        const opens = [{icon: "left_panel_open", text: Translation.tr("Open in the sidebar"), action: () => prRow.section.open(prRow.modelData)},
            {icon: "open_in_new", text: Translation.tr("Open on GitHub"), action: () => Github.browse(prRow.modelData.url)}];
        const acts = !Github.canAct ? [] : rowActions.offered.map(action => ({icon: Github.actions[action].icon, text: Github.actions[action].text,
            action: () => rowActions.run(action)}));
        return acts.length > 0 ? opens.concat([{separator: true}], acts) : opens;
    }
    function openMenu() {
        if (!rowActions.asking)
            prRow.section.menuRequested(prRow, prRow.modelData.title, prRow.menuEntries());
    }

    objectName: `githubPr:${prRow.modelData.number}`
    tappable: !rowActions.asking
    showChevron: false
    spokenAs: StringUtils.spoken([prRow.modelData.title, prRow.modelData.number > 0 ? `#${prRow.modelData.number}` : ""])
    label: rowActions.asking ? rowActions.question : prRow.modelData.title
    subtitle: prRow.parts([prRow.outcomeText, prRow.failedText, prRow.place, Github.runningText(prRow.modelData),
        prRow.section.showOwnAuthor || prRow.modelData.author !== Github.login ? prRow.modelData.author : "",
        prRow.checksRun ? "" : Github.relativeTime(prRow.modelData.updatedAt)])
    // While its checks run, where it is and how far they are come before whose it is
    subtitleShort: prRow.checksRun ? prRow.parts([prRow.outcomeText, prRow.place, Github.runningText(prRow.modelData, true)]) : ""
    onTapped: prRow.section.open(prRow.modelData)
    onMenuRequested: prRow.openMenu()

    HoverHandler {
        id: rowHover
    }
    StyledToolTip {
        extraVisibleCondition: rowHover.hovered && !rowActions.asking && !webButton.hovered && !rowActions.hovered
        text: Github.statusLabel(prRow.modelData)
    }

    leading: PullRequestIcon { // Centred on the row's two lines, so no textItem
        readonly property string verdict: Github.verdictIcon(prRow.modelData)
        pullState: verdict.length > 0 ? "" : prRow.modelData.isDraft ? "draft" : "open"
        checkState: Github.checkState(prRow.modelData)
        plainIcon: verdict
        plainColor: verdict === "rule" ? Tokens.color.error : Tokens.color.success
        textSize: Appearance.font.pixelSize.small
        size: Appearance.font.pixelSize.larger
    }

    showsBelow: rowActions.actions.length > 0
    below: GithubPrActions {
        id: rowActions
        pr: prRow.modelData
        onAnswered: KeyNav.focus(prRow.plate, !KeyNav.shown)
    }

    trailing: [
        PopupButton { // Its GitHub page, the way out: the row itself opens the sidebar
            id: webButton
            visible: !rowActions.asking
            variant: "icon"
            symbol: "open_in_new"
            tint: Tokens.color.subtext
            tip: Translation.tr("Open on GitHub")
            onClicked: Github.browse(prRow.modelData.url)
        },
        Item { // A button's room, so the row doesn't move as the ring takes the buttons' place
            visible: prRow.outcome?.state === "running"
            implicitWidth: Appearance.sizes.rowButtonSize
            implicitHeight: Appearance.sizes.rowButtonSize
            SpinnerRing {
                objectName: "githubPrActing"
                anchors.centerIn: parent
                implicitSize: Appearance.font.pixelSize.larger
                lineWidth: 2
                colPrimary: Tokens.color.subtext
            }
        }
    ]
}
