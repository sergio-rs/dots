pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.home
import QtQuick
import Quickshell
import QtQuick.Layouts

// The left sidebar's Home tab, all of homeAssistant.sections where the Home card has a glance: its glance chips
// (homeAssistant.glance, what applies now first) and its attention sections pinned at the top, those only while
// something in them applies, then the others on one page, folded to their primary rows, and a way out to the
// dashboard. A chip scrolls to the section that holds its entity and unfolds it.
Item {
    id: root
    objectName: "homeTab"
    readonly property bool shown: GlobalStates.sidebarLeftOpen && LeftSidebar.tab === "home"
    readonly property bool up: root.visible && GlobalStates.sidebarLeftSlide.shown // Shown, or still on its way out
    readonly property var attentionSections: HomeAssistant.sections.filter(section => section.kind === "attention")
    readonly property var pageSections: HomeAssistant.sections.filter(section => section.kind !== "attention")

    // The section's place, within what can scroll; asked again once its unfold has grown the page
    property Item revealed: null
    function scrollTo(section) {
        flick.contentY = Math.max(0, Math.min(section.y + page.y + column.y, flick.contentHeight - flick.height)); // StyledFlickable eases it
    }
    function reveal(entityId) {
        const section = page.children.find(item => item.section?.rows.some(row => HomeAssistant.idsOf(row).includes(entityId)));
        if (!section)
            return;
        section.open = true;
        root.revealed = section;
        root.scrollTo(section);
        settled.restart();
    }
    Timer {
        id: settled
        interval: Tokens.motion.resize.settle
        onTriggered: if (root.revealed) root.scrollTo(root.revealed)
    }

    function refresh() {
        HomeAssistant.refresh();
        HomeAssistant.refreshHistory();
    }
    onShownChanged: if (root.shown) root.refresh()
    Component.onCompleted: if (root.shown) root.refresh()
    // The trend lines' history, every 10 minutes while the tab shows, and once Home Assistant first answers
    Timer {
        running: root.shown
        repeat: true
        interval: HomeAssistant.historyInterval
        onTriggered: HomeAssistant.refreshHistory()
    }
    Connections {
        target: HomeAssistant.load
        function onStatusChanged() {
            if (root.shown)
                HomeAssistant.refreshHistory();
        }
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        PopupChipRow {
            objectName: "homeGlance"
            visible: HomeAssistant.load.has && HomeAssistant.glanceNow.length > 0
            Layout.fillWidth: true
            Layout.margins: Appearance.sizes.panelPageMargin
            Layout.bottomMargin: 0

            Repeater {
                model: ScriptModel { // A refresh keeps the chips, and where the row is scrolled to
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
                    onClicked: root.reveal(modelData.entity)
                }
            }
        }

        ColumnLayout {
            id: attention
            objectName: "homeAttention"
            Layout.fillWidth: true
            Layout.margins: Appearance.sizes.panelPageMargin
            Layout.bottomMargin: 0
            spacing: Appearance.sizes.panelBlockSpacing
            // From its sections' own state: a child's visible reads false while this column is hidden
            visible: attention.children.some(child => child.showing === true)

            Repeater {
                model: root.attentionSections
                HomeSection {
                    required property var modelData
                    section: modelData
                    active: root.shown
                    onScreen: root.up
                }
            }
        }

        PopupFlickable {
            id: flick
            objectName: "homePage"
            Layout.fillWidth: true
            Layout.fillHeight: true
            contentWidth: width
            contentHeight: column.y + column.implicitHeight + Appearance.sizes.panelPageMargin

            ArrivingNote {
                id: callError
                x: Appearance.sizes.panelPageMargin
                y: Appearance.sizes.panelPageMargin
                width: column.width
                gap: Appearance.sizes.panelBlockSpacing
                note: Translation.said(HomeAssistant.callError) || null
                PopupCallout {
                    objectName: "homeCallError"
                    icon: "error"
                    error: true
                    text: String(callError.held)
                }
            }
            ColumnLayout {
                id: column
                x: Appearance.sizes.panelPageMargin
                y: Appearance.sizes.panelPageMargin + callError.height
                width: flick.width - 2 * Appearance.sizes.panelPageMargin
                spacing: Appearance.sizes.panelBlockSpacing

                HomeState {}
                PopupCallout {
                    objectName: "homeNoSections"
                    visible: HomeAssistant.sections.length === 0
                    icon: "info"
                    text: Translation.tr("Nothing to show yet: list the entities in homeAssistant.sections, in fork.json")
                }

                ColumnLayout {
                    id: page
                    Layout.fillWidth: true
                    spacing: Appearance.sizes.panelBlockSpacing
                    visible: root.pageSections.length > 0
                    Repeater {
                        model: root.pageSections
                        HomeSection {
                            required property var modelData
                            section: modelData
                            active: root.shown
                            onScreen: root.up
                            trends: true
                            onMenuAsked: (anchor, title, entries) => menu.openAt(anchor, title, entries)
                        }
                    }
                }

                PopupSection {
                    showIconsInCompact: true
                    visible: ForkConfig.options.bar.homeAssistant.dashboardPath.length > 0
                    PopupRow {
                        icon: "open_in_new"
                        label: Translation.tr("Open in Home Assistant")
                        tappable: true
                        onTapped: {
                            GlobalStates.sidebarLeftOpen = false;
                            HomeAssistant.openDashboard();
                        }
                    }
                }
            }
        }
    }

    ItemMenu {
        id: menu
        objectName: "homeMenu"
        parentShown: root.shown
        onShownChanged: {
            if (menu.shown)
                LeftSidebar.openMenu = menu;
            else if (LeftSidebar.openMenu === menu)
                LeftSidebar.openMenu = null;
        }
    }
}
