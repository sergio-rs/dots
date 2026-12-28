pragma ComponentBehavior: Bound

import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.services
import qs.modules.ii.bar
import qs.modules.ii.home
import QtQuick
import QtQuick.Layouts
import Quickshell

// The Home pill's card, the left sidebar's Home tab at a glance, from the card's own sections (homeAssistant.card, or
// with none the tab's): the glance chips, its attention sections while something in them applies, then the others as
// the tab's cards, folded to their primary rows, and a way out to the dashboard. A menu (a cleaning plan day's options)
// opens beside its cell in the card and sets the option as the tab's does (HomeAssistant.act); a chip opens the tab.
PopupFrame {
    id: root
    objectName: "homeCard"
    name: "home"
    style: PopupFrame.Card
    animateChanges: true // Its rows change as Home Assistant answers, and a section unfolds
    readonly property var settings: ForkConfig.options.bar.homeAssistant
    readonly property var attentionSections: HomeAssistant.cardSections.filter(section => section.kind === "attention")
    readonly property var glanceSections: HomeAssistant.cardSections.filter(section => section.kind !== "attention")
    property real now: Date.now()
    property Timer clockTimer: Timer {
        running: root.active
        repeat: true
        interval: 10000
        triggeredOnStart: true
        onTriggered: root.now = Date.now()
    }
    function openTab() {
        menu.close();
        root.forceClose();
        LeftSidebar.open("home");
    }

    // The menu is a window apart: the card is pinned while it's open, so it stays while the pointer is on the menu,
    // and unpinned as it closes unless it was pinned already (MediaCard's).
    property bool menuPinned: false
    keepOnOutsidePress: menu.shown
    onOutsidePressed: menu.pressedElsewhere()
    function openMenu(anchor, title, entries) {
        menu.openAt(anchor, title, entries);
        if (menu.shown && !root.pinned) {
            root.pinned = true;
            root.menuPinned = true;
        }
    }

    Item { // The frame sizes the card from this implicit width, and the column lays out at the same width
        // From the top, as the card grows down from the bar while a section unfolds
        anchors.top: parent.top
        anchors.topMargin: Appearance.sizes.popupMargin
        anchors.horizontalCenter: parent.horizontalCenter
        implicitWidth: Appearance.sizes.mediaCardColumnWidth
        implicitHeight: column.implicitHeight
        width: implicitWidth
        height: implicitHeight

        ColumnLayout {
            id: column
            anchors.fill: parent
            spacing: Appearance.sizes.panelBlockSpacing

            PopupHeader {
                Layout.fillWidth: true
                icon: "home"
                title: Translation.tr("Home")
                readonly property int minutes: Math.round((root.now - HomeAssistant.load.updatedAt) / 60000)
                subtitle: !HomeAssistant.load.has ? Translation.tr("Home Assistant")
                    : minutes < 1 ? Translation.tr("Home Assistant · just now")
                    : Translation.tr("Home Assistant · %1 min ago").arg(minutes)
                tone: HomeAssistant.load.errorKind === "rejected" ? "error" : "neutral"
                badge: HomeAssistant.load.errorKind === "unreachable" ? Translation.tr("Offline")
                    : HomeAssistant.load.errorKind === "rejected" ? Translation.tr("Token rejected") : ""
            }

            HomeState {
                dated: false
            }

            PopupCallout {
                id: callErrorCallout
                objectName: "homeCallError"
                visible: HomeAssistant.callError.length > 0
                // A call failing while it's open: it fades in, as a row arriving does
                onVisibleChanged: if (visible && PopupStyle.settled(callErrorCallout)) callErrorAppear.restart()
                FadeIn {
                    id: callErrorAppear
                    target: callErrorCallout
                }
                icon: "error"
                error: true
                text: Translation.said(HomeAssistant.callError)
            }

            PopupCallout {
                objectName: "homeNoSections"
                visible: HomeAssistant.cardSections.length === 0
                icon: "info"
                text: Translation.tr("Nothing to show yet: list the entities in homeAssistant.sections, in fork.json")
            }

            PopupChipRow {
                objectName: "homeGlance"
                visible: HomeAssistant.load.has && HomeAssistant.glanceNow.length > 0
                Repeater {
                    model: ScriptModel { // A refresh keeps the chips
                        values: HomeAssistant.glanceNow
                        objectProp: "entity"
                    }
                    PopupChip {
                        required property var modelData
                        objectName: "homeChip:" + modelData.entity
                        kind: "assist"
                        symbol: modelData.icon ?? ""
                        label: modelData.label ?? ""
                        count: HomeAssistant.text(modelData)
                        onClicked: root.openTab()
                    }
                }
            }

            Repeater {
                model: root.attentionSections
                HomeSection {
                    required property var modelData
                    objectName: "homeAttention"
                    section: modelData
                    active: root.active
                    easesHeight: false
                    onMenuAsked: (anchor, title, entries) => root.openMenu(anchor, title, entries)
                }
            }

            Repeater {
                model: root.glanceSections
                HomeSection {
                    required property var modelData
                    section: modelData
                    active: root.active
                    easesHeight: false
                    onMenuAsked: (anchor, title, entries) => root.openMenu(anchor, title, entries)
                }
            }

            PopupSection { // A way out to the whole dashboard, as a row of its own group
                showIconsInCompact: true
                visible: root.settings.dashboardPath.length > 0
                PopupRow {
                    icon: "open_in_new"
                    label: Translation.tr("Open in Home Assistant")
                    tappable: true
                    onTapped: {
                        root.forceClose();
                        HomeAssistant.openDashboard();
                    }
                }
            }
        }

        ItemMenu {
            id: menu
            objectName: "homeMenu"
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
