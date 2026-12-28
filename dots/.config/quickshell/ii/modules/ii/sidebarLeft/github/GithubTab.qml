pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.github
import qs.modules.ii.library
import QtQuick
import QtQuick.Layouts

// The left sidebar's GitHub tab: every pull request the bar's card has a glance of (yours with checks failing, those
// waiting on your review, your others), in the card's own sections and rows, so what a row can do in place is the same.
// One opens as a page (PullPage), and a file's changes or a failed check's log as the next (PullReading), each under a
// back arrow that returns to where the one before was, as Escape does. GithubPull says which shows; the card opens one
// here through it. GitHub is asked as the tab shows, if what is held is old.
Item {
    id: root
    objectName: "githubTab"
    readonly property bool shown: GlobalStates.sidebarLeftOpen && LeftSidebar.tab === "github"
    readonly property bool up: GlobalStates.sidebarLeftSlide.shown && LeftSidebar.tab === "github" // Shown, or still sliding away
    readonly property var sections: Github.sections(Infinity, Infinity)
    property list<Item> cameFrom: [null, null] // What had the focus on the lists and on the page, as each was left
    property int depth: 0 // The one shown, to tell going on from going back
    property bool asking: false // The page's question is up, and Escape is its Cancel

    onShownChanged: if (root.shown) Github.refreshStale()
    Component.onCompleted: if (root.shown) Github.refreshStale()
    onUpChanged: if (!root.up) GithubPull.close() // It opens on the lists

    Connections {
        target: GithubPull
        function onOpened() {
            pullPage.show();
        }
        function onDepthChanged() {
            const depth = GithubPull.depth;
            const focused = root.Window.activeFocusItem;
            menu.close();
            if (KeyNav.shown || !root.up) // From the keys, or the sidebar opens on it
                pages.show(depth, true);
            if (depth > root.depth) {
                root.cameFrom[root.depth] = KeyNav.shown ? focused : null;
                if (KeyNav.shown)
                    KeyNav.focus(depth === 1 ? pullPage.heading.button : reading.backButton);
            } else if (KeyNav.shown && root.up && root.cameFrom[depth]?.visible) {
                KeyNav.focus(root.cameFrom[depth]);
            }
            root.depth = depth;
        }
    }
    PageStep {
        id: pullStep
        page: root
        open: GithubPull.depth > 0
        place: GithubPull.pull
        back: () => GithubPull.back()
        reopen: () => GithubPull.reopen()
    }
    PageStep {
        id: readingStep
        page: root
        open: GithubPull.depth === 2
        place: GithubPull.reading
        back: () => GithubPull.back()
        reopen: reading => GithubPull.reopenReading(reading)
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && GithubPull.depth > 0 && !menu.shown && !(root.asking && GithubPull.depth === 1)
        onActivated: {
            KeyNav.shown = true; // The keys drive: it's there at once
            (GithubPull.depth === 2 ? readingStep : pullStep).leave(true);
        }
    }

    ItemMenu {
        id: menu
        objectName: "itemMenu"
        parentShown: root.shown
        onShownChanged: {
            if (menu.shown)
                LeftSidebar.openMenu = menu;
            else if (LeftSidebar.openMenu === menu)
                LeftSidebar.openMenu = null;
        }
    }

    SharedAxisPages {
        id: pages
        anchors.fill: parent
        current: GithubPull.depth

        Item { // The lists on their own, as their flickable's fade (a layer effect) is a sibling SharedAxisPages would count as a page
            height: pages.height
            PopupFlickable {
                id: flick
                objectName: "githubFlick"
                anchors.fill: parent
                contentWidth: width
                contentHeight: column.implicitHeight + 2 * Appearance.sizes.panelPageMargin
                onMovementStarted: menu.close()

                ColumnLayout {
                    id: column
                    x: Appearance.sizes.panelPageMargin
                    y: Appearance.sizes.panelPageMargin
                    width: flick.width - 2 * Appearance.sizes.panelPageMargin
                    spacing: Appearance.sizes.panelBlockSpacing

                    PopupHeading { // Whose they are, and the ways to have them again and out
                        label: Github.login.length > 0 ? `@${Github.login}` : "GitHub"
                        PopupButton {
                            objectName: "githubRefresh"
                            variant: "icon"
                            symbol: "refresh"
                            tip: Translation.tr("Refresh")
                            enabled: Github.own.status !== "loading" && !Github.own.refreshing
                            onClicked: Github.refresh()
                        }
                        PopupButton {
                            objectName: "githubWeb"
                            variant: "icon"
                            symbol: "open_in_new"
                            tip: Translation.tr("Open on GitHub")
                            onClicked: Github.browse("https://github.com/pulls")
                        }
                    }
                    PopupCallout {
                        objectName: "githubAccountError"
                        visible: Github.account.error.length > 0
                        icon: "error"
                        error: true
                        text: Github.account.error
                    }
                    PopupCallout {
                        objectName: "githubError"
                        visible: Github.lastError.length > 0 && Github.lastError !== Github.account.error
                        icon: "cloud_off"
                        text: Github.lastError
                    }
                    PopupCallout {
                        objectName: "githubDropped"
                        visible: Github.droppedText.length > 0
                        text: Github.droppedText
                    }
                    TabSection {
                        objectName: "githubFailing"
                        source: Github.own
                        label: Translation.tr("Failing checks in your repositories")
                        model: root.sections.failed
                    }
                    TabSection {
                        objectName: "githubReview"
                        source: Github.review
                        label: Translation.tr("Pull requests to review")
                        model: root.sections.review
                        showOwnAuthor: true
                        emptyText: Translation.tr("No pull requests to review.")
                    }
                    TabSection {
                        objectName: "githubOwn"
                        source: Github.own
                        label: Translation.tr("Pull requests in your repositories")
                        model: root.sections.other
                        emptyText: Github.ownPrs.length === 0 ? Translation.tr("None open in your repositories.") : ""
                    }
                }
            }
        }

        SidebarItemPage {
            id: pullPage
            objectName: "pullPage"
            open: GithubPull.depth > 0
            height: pages.height
            title: GithubPull.current.number > 0 ? Translation.tr("Pull request #%1").arg(GithubPull.current.number) : Translation.tr("Pull request")
            onBack: pullStep.leave(false)
            view: Component {
                PullPage {
                    onAskingChanged: root.asking = asking
                    Component.onCompleted: root.asking = false
                }
            }
        }

        PullReading {
            id: reading
            objectName: "pullReading"
            height: pages.height
            onBack: readingStep.leave(false)
        }
    }

    component TabSection: GithubPrSection {
        maxVisible: Infinity // GitHub is asked for 30 of each
        onMenuRequested: (row, title, entries) => menu.openAt(row, title, entries)
    }
}
