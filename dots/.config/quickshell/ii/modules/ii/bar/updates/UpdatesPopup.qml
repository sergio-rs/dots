import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar

import QtQuick
import QtQuick.Layouts
import Quickshell

PopupFrame {
    id: root
    name: "updates"
    style: PopupFrame.Glance
    animateChanges: true // A page opening eases the card to its height once

    function moment(at) {
        return DateTime.momentWords(new Date(at), DateTime.clock.date);
    }
    function sortedUpdates(list) {
        const critical = list.filter(u => SystemUpdates.isCritical(u.name)).sort((a, b) => a.name.localeCompare(b.name));
        const rest = list.filter(u => !SystemUpdates.isCritical(u.name)).sort((a, b) => a.name.localeCompare(b.name));
        return critical.concat(rest);
    }

    // A section past its first rows ends in See all, which opens a page of its own with every update (PopupPages)
    canGoBack: cardPages.open

    onActiveChanged: {
        if (root.active)
            SystemUpdates.readSystem();
        else
            SystemUpdates.see();
    }

    // A package: its version now and the next, or the next alone where both would crowd its name. While they are applied
    // its mark says where it is, a still one, as the first row is what turns: full once it is in, an arrow on the one
    // under way, a ring on those to come. No row moves. One of the AUR (`alone`) can be updated on its own.
    component UpdateRow: PopupRow {
        id: updateRow
        required property var modelData
        readonly property bool critical: SystemUpdates.isCritical(modelData.name)
        readonly property string standing: SystemUpdates.standing(modelData.name)
        readonly property string both: `${modelData.oldVer} → ${modelData.newVer}`
        property Item alone: null // Its button (UpdateOne)
        readonly property real room: updateRow.width - updateRow.labelInset - updateRow.sidePadding - Appearance.sizes.groupRowIconGap
            - (updateRow.alone ? updateRow.alone.width + Appearance.sizes.groupRowIconGap : 0)
        objectName: "update"
        keyStop: updateRow.alone !== null
        icon: ({ done: "check_circle", now: "arrow_circle_right", left: "circle" })[updateRow.standing] ?? (updateRow.critical ? "warning" : "package_2")
        iconColor: ["done", "now"].includes(updateRow.standing) ? Tokens.color.primary : Tokens.color.onSurfaceVariant
        muted: updateRow.standing === "done"
        strong: updateRow.standing === "now"
        label: modelData.name
        tag: updateRow.critical && updateRow.standing === "" ? Translation.tr("Core") : ""
        tagColor: Tokens.color.error
        value: modelData.oldVer && updateRow.tag === "" && nameWidth.advanceWidth + bothWidth.advanceWidth <= updateRow.room && bothWidth.advanceWidth <= updateRow.valueRoom ? updateRow.both : modelData.newVer
        TextMetrics {
            id: nameWidth
            font.family: Appearance.font.family.main
            font.pixelSize: Appearance.font.pixelSize.normal
            text: updateRow.label
        }
        TextMetrics {
            id: bothWidth
            font.family: Appearance.font.family.main
            font.pixelSize: Appearance.font.pixelSize.small
            text: updateRow.both
        }
    }
    component PageRow: UpdateRow { // On a page of its own, whose ends are its index's
        required property int index
        width: ListView.view.width
        segmented: true
        sidePadding: Appearance.sizes.groupRowSidePadding
        first: index === 0
        last: index === ListView.view.count - 1
    }

    // Updates the package of its row alone. Its room is kept on each row, so it moves nothing as it shows: under the
    // pointer, or with the keys on the row, as a song's heart (SongRow)
    component UpdateOne: PopupButton {
        id: updateOne
        required property UpdateRow row
        readonly property bool pointed: updateOne.enabled && (updateOne.row.plate.hovered || updateOne.hovered)
        readonly property MotionToken fade: updateOne.pointed ? Tokens.motion.standard.defaultEffects : Tokens.motion.exit
        property real hoverShown: updateOne.pointed ? 1 : 0
        Behavior on hoverShown {
            NumberAnimation {
                duration: updateOne.fade.duration
                easing.type: updateOne.fade.type
                easing.bezierCurve: updateOne.fade.bezierCurve
            }
        }
        objectName: "updates:one"
        enabled: !SystemUpdates.applying
        opacity: updateOne.enabled && updateOne.row.holdsFocus && KeyNav.shown ? 1 : updateOne.hoverShown
        variant: "icon"
        symbol: "download"
        tint: updateOne.row.metaColor
        tip: Translation.tr("Update only this one")
        onClicked: {
            const name = updateOne.row.label;
            if (cardPages.open)
                root.backRequested(); // What it does is said on the card
            else if (updateOne.activeFocus && KeyNav.shown)
                KeyNav.focus(updateOne.row.plate); // Off while it runs, it can't keep the focus
            SystemUpdates.updateOne(name);
        }
    }

    component UpdateSection: PopupSection {
        id: section
        required property string key
        required property LoadState source
        readonly property var sortedList: root.sortedUpdates(section.source.value ?? [])
        readonly property int count: section.sortedList.length
        property int maxVisible: 6
        readonly property alias seeAll: seeAllRow
        readonly property string pageTitle: section.label
        // How many of its own are in while they are all applied; else when it was last checked
        readonly property string progress: SystemUpdates.applying && !SystemUpdates.run.one ? Translation.tr("%1 of %2").arg(SystemUpdates.changedIn(section.sortedList)).arg(section.count) : ""
        property string rule: "" // How its packages are updated, for one where the rows don't show it
        readonly property string pageNote: section.progress || [section.rule, section.count === 1 ? Translation.tr("1 update") : Translation.tr("%1 updates").arg(section.count)].filter(part => part.length > 0).join(" · ")
        readonly property var pageRows: section.sortedList
        readonly property string pageKey: "name"
        property Component row: UpdateRow {}
        property Component pageRow: PageRow {}
        required property string errorText
        required property var retry
        note: section.count > 0 && section.progress ? section.progress : section.source.status === "idle" ? Translation.tr("Not checked")
            : section.source.status === "ready" ? [section.count > 0 ? section.rule : "", Translation.tr("Checked %1").arg(root.moment(section.source.updatedAt))].filter(part => part.length > 0).join(" · ") : ""

        PopupStateRows { // One row until the first check answers: how many updates wait isn't known before it
            source: section.source
            loadingText: Translation.tr("Checking…")
            emptyText: Translation.tr("Up to date")
            errorText: section.errorText
            retry: section.retry
        }
        Repeater {
            model: ScriptModel {
                values: section.sortedList.slice(0, section.maxVisible)
                objectProp: "name"
            }
            delegate: section.row
        }
        PopupSeeAll {
            id: seeAllRow
            visible: section.count > section.maxVisible
            pages: cardPages
            source: section
            count: section.count
        }
    }

    ColumnLayout {
        id: column
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: Appearance.sizes.panelBlockSpacing

        PopupHeader {
            id: header
            icon: "deployed_code_update"
            title: Translation.tr("System updates")
            subtitle: SystemUpdates.count > 0 && !SystemUpdates.applying ? Translation.tr("%1 to install").arg(SystemUpdates.count) : ""
            tone: SystemUpdates.applying ? "neutral" : SystemUpdates.severity === "critical" ? "error" : SystemUpdates.severity === "medium" ? "warn" : "neutral"
            badge: SystemUpdates.severity === "critical" && !SystemUpdates.applying ? Translation.tr("Update recommended") : ""
        }

        PopupPages {
            id: cardPages
            frame: root

            PopupSection { // First: what happens now or how it ended, over what it happens to
                visible: SystemUpdates.applying || SystemUpdates.outcome !== null || SystemUpdates.restart !== null
                PopupRow {
                    objectName: "updates:step"
                    visible: SystemUpdates.applying
                    busy: !SystemUpdates.asking
                    icon: "key"
                    label: SystemUpdates.asking ? Translation.tr("Waiting for your password") : SystemUpdates.stepText
                    value: SystemUpdates.step.done > 0 ? Translation.tr("%1 of %2").arg(SystemUpdates.step.done).arg(SystemUpdates.step.total) : ""
                    progress: SystemUpdates.step.total > 0 ? SystemUpdates.step.done / SystemUpdates.step.total : 0
                    subtitle: SystemUpdates.asking ? Translation.tr("It goes on once you give it")
                        : SystemUpdates.overdue ? Translation.tr("It's taking longer than usual. Don't turn the PC off") : Translation.tr("Don't turn the PC off")
                    subtitleLines: 2
                }
                PopupRow {
                    id: outcomeRow
                    objectName: "updates:outcome"
                    readonly property string kind: SystemUpdates.outcome?.kind ?? ""
                    readonly property bool opens: outcomeRow.kind === "done" && SystemUpdates.outcome.packages.length > 0
                    visible: SystemUpdates.outcome !== null
                    icon: ({ done: "check_circle", needs: "info", cancelled: "cancel", unknown: "help" })[outcomeRow.kind] ?? "error"
                    iconColor: ["failed", "stopped"].includes(outcomeRow.kind) ? Tokens.color.error : outcomeRow.kind === "unknown" ? Tokens.color.warning : Tokens.color.onSurfaceVariant
                    label: SystemUpdates.outcomeTitle
                    subtitle: SystemUpdates.outcomeText
                    subtitleLines: 4
                    value: SystemUpdates.outcome ? root.moment(SystemUpdates.outcome.at) : ""
                    tappable: outcomeRow.opens
                    onTapped: cardPages.openPage(updatedPage)
                    showsBelow: SystemUpdates.unfinished
                    below: PopupRowActions {
                        actions: [
                            outcomeRow.kind === "needs" ? { label: Translation.tr("Update now"), name: "updates:all", run: () => SystemUpdates.applyUpdates() }
                                : { label: Translation.tr("Try again"), name: "updates:again", run: () => SystemUpdates.tryAgain() },
                            { label: Translation.tr("Open log"), name: "updates:log", run: () => { SystemUpdates.openLog(); root.forceClose(); } }
                        ].filter(action => outcomeRow.kind !== "cancelled" || action.name !== "updates:log")
                        PopupButton {
                            objectName: "updates:dismiss"
                            variant: "icon"
                            size: "small" // The text buttons' height, so the glyph sits on their labels' line
                            symbol: "close"
                            tip: Translation.tr("Dismiss")
                            onClicked: SystemUpdates.dismiss()
                        }
                    }
                }
                PopupRow {
                    objectName: "updates:restart"
                    visible: SystemUpdates.restart !== null && !SystemUpdates.applying
                    icon: "restart_alt"
                    iconColor: Tokens.color.warning
                    label: Translation.tr("Restart needed")
                    subtitle: SystemUpdates.restartText
                    subtitleLines: 4
                    showsBelow: true
                    below: PopupRowActions { // The session screen has the button that does it, and says what is still running
                        actions: [{ label: Translation.tr("Restart…"), name: "updates:session", run: () => GlobalStates.sessionOpen = true }]
                    }
                }
            }

            UpdateSection {
                id: pacman
                key: "pacman"
                label: Translation.tr("Official repos · pacman")
                source: SystemUpdates.pacman
                rule: Translation.tr("Updated together")
                errorText: Translation.tr("Couldn't check the official repos.")
                retry: () => SystemUpdates.refreshPacman()
            }

            UpdateSection {
                id: aur
                key: "aur"
                label: Translation.tr("AUR · yay")
                source: SystemUpdates.aur
                row: UpdateRow {
                    id: aurRow
                    alone: rowButton
                    trailing: UpdateOne {
                        id: rowButton
                        row: aurRow
                    }
                }
                pageRow: PageRow {
                    id: aurPageRow
                    alone: pageButton
                    trailing: UpdateOne {
                        id: pageButton
                        row: aurPageRow
                    }
                }
                errorText: Translation.tr("Couldn't check the AUR.")
                retry: () => SystemUpdates.refreshAur()
            }

            PopupSection {
                visible: SystemUpdates.settingsFiles.length > 0
                PopupRow {
                    id: settingsRow
                    objectName: "updates:settings"
                    icon: "settings"
                    label: SystemUpdates.settingsFiles.length === 1 ? Translation.tr("1 settings file to review") : Translation.tr("%1 settings files to review").arg(SystemUpdates.settingsFiles.length)
                    tappable: true
                    onTapped: cardPages.openPage(settingsPage)
                }
            }

            PopupSection {
                visible: !SystemUpdates.applying && (applyRow.offered || checkRow.offered)
                PopupRow {
                    id: applyRow
                    objectName: "updates:apply"
                    readonly property bool offered: SystemUpdates.count > 0 && !(SystemUpdates.unfinished && (outcomeRow.kind === "needs" || !SystemUpdates.outcome.one)) // The ending's own button is the same then
                    visible: applyRow.offered
                    icon: "download"
                    label: Translation.tr("Update now")
                    tappable: true
                    showChevron: false
                    onTapped: SystemUpdates.applyUpdates()
                }
                PopupRow {
                    id: checkRow
                    objectName: "updates:check"
                    readonly property bool offered: SystemUpdates.canCheck && [SystemUpdates.pacman, SystemUpdates.aur].some(load => load.status !== "loading") // Else each says so already
                    visible: checkRow.offered
                    busy: SystemUpdates.checking
                    icon: "refresh"
                    label: SystemUpdates.checking ? Translation.tr("Checking…") : Translation.tr("Check now")
                    tappable: !SystemUpdates.checking
                    keyStop: true // The focus stays on it while it checks
                    showChevron: false
                    onTapped: SystemUpdates.refresh()
                }
            }
        }

        QtObject { // What the last one updated
            id: updatedPage
            readonly property string pageTitle: Translation.tr("Updated")
            readonly property string pageNote: SystemUpdates.outcome ? root.moment(SystemUpdates.outcome.at) : ""
            readonly property var pageRows: root.sortedUpdates(SystemUpdates.outcome?.packages ?? [])
            readonly property string pageKey: "name"
            readonly property Component pageRow: PageRow {
                tag: ""
                icon: "package_2"
            }
            readonly property Item seeAll: outcomeRow // Where the focus comes back to
        }
        QtObject { // The settings files a package brought beside the user's own: read only, as nothing here has the rights to change one
            id: settingsPage
            readonly property string pageTitle: Translation.tr("Settings files to review")
            readonly property string pageNote: String(SystemUpdates.settingsFiles.length)
            readonly property var pageRows: SystemUpdates.settingsFiles.map(path => ({ path, icon: "description", label: path.split("/").pop().replace(/\.pacnew$/, ""), subtitle: path }))
                .concat([{ path: "", icon: "terminal", label: "sudo pacdiff", subtitle: Translation.tr("In a terminal, compares each with yours and lets you choose") }])
            readonly property string pageKey: "path"
            readonly property Component pageRow: PopupRow {
                required property var modelData
                required property int index
                objectName: "settingsFile"
                width: ListView.view.width
                segmented: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                first: index === 0
                last: index === ListView.view.count - 1
                icon: modelData.icon
                label: modelData.label
                subtitle: modelData.subtitle
                subtitleLines: 2
            }
            readonly property Item seeAll: settingsRow
        }
    }
}
