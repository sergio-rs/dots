import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar

import QtQuick
import QtQuick.Layouts
import Quickshell
import Qt5Compat.GraphicalEffects

PopupFrame {
    id: root
    name: "github"
    style: PopupFrame.Compact
    animateChanges: true // A See all page eases the card to its height once
    canGoBack: cardPages.open

    readonly property bool signedIn: Github.login.length > 0
    readonly property int repositoryRowLimit: 8
    readonly property int reviewRowLimit: 8
    readonly property var sections: {
        const all = Github.sections(root.repositoryRowLimit, root.reviewRowLimit);
        return all.other.length > 0 ? Object.assign(Github.sections(root.repositoryRowLimit - 1, root.reviewRowLimit), {failedLimit: root.repositoryRowLimit - 1})
            : Object.assign(all, {failedLimit: root.repositoryRowLimit});
    }

    onActiveChanged: if (!root.active) Github.forgetOutcomes()
    // Leaves for the sidebar's tab, which goes on showing the outcomes
    function leave(go) {
        menu.close();
        root.forceClose();
        go();
    }
    // A row's menu is drawn over the card: the card is pinned while it's open, so it stays while the pointer is on the
    // menu, and unpinned as it closes unless it was pinned already (MediaCard's).
    property bool menuPinned: false
    keepOnOutsidePress: menu.shown
    onOutsidePressed: menu.pressedElsewhere()
    function openMenu(row, title, entries) {
        menu.openAt(row, title, entries);
        if (menu.shown && !root.pinned) {
            root.pinned = true;
            root.menuPinned = true;
        }
    }

    Item { // The card's content, and its rows' menu over it
        id: content
        // From the top, as the card grows down from the bar while a page opens
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        implicitWidth: cardColumn.implicitWidth
        implicitHeight: cardColumn.implicitHeight
        width: implicitWidth
        height: implicitHeight

        ColumnLayout {
            id: cardColumn
            anchors.fill: parent
            spacing: Appearance.sizes.panelBlockSpacing

            PopupHeader {
                icon: "code"
                image: root.signedIn ? Github.avatarUrl : ""
                title: root.signedIn ? (Github.name.length > 0 ? Github.name : Github.login) : "GitHub"
                subtitle: root.signedIn && Github.name.length > 0 ? `@${Github.login}` : ""
                tone: Github.account.error.length > 0 ? "error" : "neutral"
            }

            PopupCallout {
                visible: Github.account.error.length > 0
                icon: "error"
                error: true
                text: Github.account.error
            }

            PopupCallout {
                visible: Github.lastError.length > 0
                icon: "cloud_off"
                text: Github.lastError
            }

            PopupCallout {
                visible: Github.droppedText.length > 0
                text: Github.droppedText
            }

            PopupPages {
                id: cardPages
                frame: root

                GithubPrSection {
                    pages: cardPages
                    id: failingSection
                    source: Github.own
                    label: Translation.tr("Failing checks in your repositories")
                    onMenuRequested: (row, title, entries) => root.openMenu(row, title, entries)
                    leave: go => root.leave(go)
                    model: root.sections.failed
                    maxVisible: root.sections.failedLimit
                }

                GithubPrSection {
                    pages: cardPages
                    source: Github.review
                    label: Translation.tr("Pull requests to review")
                    onMenuRequested: (row, title, entries) => root.openMenu(row, title, entries)
                    leave: go => root.leave(go)
                    model: root.sections.review
                    maxVisible: root.reviewRowLimit
                    showOwnAuthor: true
                    emptyText: Translation.tr("No pull requests to review.")
                }

                GithubPrSection {
                    pages: cardPages
                    source: Github.own
                    label: Translation.tr("Pull requests in your repositories")
                    onMenuRequested: (row, title, entries) => root.openMenu(row, title, entries)
                    leave: go => root.leave(go)
                    model: root.sections.other
                    maxVisible: root.repositoryRowLimit - Math.min(failingSection.maxVisible, failingSection.model.length)
                    emptyText: Github.ownPrs.length === 0 ? Translation.tr("None open in your repositories.") : ""
                }

                PopupSection {
                    visible: Github.minutes.has || Github.minutes.error.length > 0
                    label: Translation.tr("Actions minutes this month")
                    note: Github.minutes.has ? Translation.tr("%1 / %2")
                        .arg(Translation.number(Math.round(Github.minutesUsed), 0))
                        .arg(Translation.number(Github.includedMinutes, 0)) : ""

                    PopupStateRows { // Above the group, not between two of its rows
                        id: minutesState
                        source: Github.minutes
                        count: 1
                        errorIcon: "info"
                        Layout.bottomMargin: minutesState.failed ? Appearance.sizes.sectionItemSpacing : 0
                    }
                    PopupCallout { // Why the minutes are old, which the heading says
                        visible: Github.minutes.stale
                        Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
                        text: Github.minutes.error
                    }
                    PopupRow {
                        visible: Github.overAllowance
                        icon: "payments"
                        label: Translation.tr("Over the allowance")
                        dotColor: Tokens.color.error
                    }

                    PopupRow {
                        tappable: true
                        label: Translation.tr("Open GitHub billing")
                        value: Github.minutes.has ? Translation.tr("Resets in %1 d").arg(Github.daysToReset()) : ""
                        onTapped: Quickshell.execDetached(["xdg-open", Github.billingUrl])
                    }
                }

                PopupSection { // Its pages on GitHub, an organisation's with its avatar
                    visible: root.signedIn
                    showIconsInCompact: true

                    PopupRow {
                        icon: "person"
                        label: Translation.tr("Profile")
                        tappable: true
                        onTapped: Quickshell.execDetached(["xdg-open", Github.profileUrl])
                    }
                    PopupRow {
                        icon: "folder_code"
                        label: Translation.tr("Repositories")
                        tappable: true
                        onTapped: Quickshell.execDetached(["xdg-open", `${Github.profileUrl}?tab=repositories`])
                    }
                    Repeater {
                        model: ScriptModel {
                            values: Github.visibleOrgs
                            objectProp: "login"
                        }

                        PopupRow {
                            id: orgRow
                            required property var modelData
                            label: orgRow.modelData.login
                            tappable: true
                            onTapped: Quickshell.execDetached(["xdg-open", orgRow.modelData.url])
                            leading: StyledImage {
                                id: avatar
                                width: Appearance.sizes.rowIconSlot
                                height: width
                                source: orgRow.modelData.avatarUrl
                                fillMode: Image.PreserveAspectCrop
                                layer.enabled: true
                                layer.effect: OpacityMask {
                                    maskSource: Rectangle {
                                        width: avatar.width
                                        height: avatar.height
                                        radius: Tokens.shape.full
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }

        ItemMenu {
            id: menu
            objectName: "itemMenu"
            parentShown: root.active && !root.leaving && !root.hidden
            onShownChanged: {
                if (menu.shown || !root.menuPinned)
                    return;
                root.menuPinned = false;
                if (root.popupHovered || menu.closedByPress) // Back to closing as the pointer leaves it
                    root.unpin();
                else
                    root.pinned = false;
            }
        }
        Timer { // The pointer off both the menu and the card for the card's own hide delay
            interval: root.closeDelay
            running: menu.shown && !menu.hovered && !root.popupHovered
            onTriggered: menu.close()
        }
    }
}
