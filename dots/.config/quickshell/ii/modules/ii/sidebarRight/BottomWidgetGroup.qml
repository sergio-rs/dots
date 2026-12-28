pragma ComponentBehavior: Bound
import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import qs.modules.ii.sidebarRight.calendar
import qs.modules.ii.sidebarRight.todo
import qs.modules.ii.sidebarRight.pomodoro
import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    radius: Tokens.shape.largeIncreased // The notification groups' outer corner, the other box on the panel
    color: Tokens.seeThrough.surfaceContainerLow
    clip: true
    // The calendar with the day's events under it is taller than the other pages: the box grows to its height then.
    // Its foot stays where it is, and so do the rail and the page, pinned to it: only the top edge moves.
    readonly property real restHeight: 350
    // The tasks' rows are the Pixel's two-line list items: the box grows to show two more of them and a group's gap
    readonly property real tasksHeight: root.restHeight + 2 * Appearance.sizes.listRowTwoLineHeight + Appearance.sizes.panelBlockSpacing
    readonly property real pageHeight: Math.max(root.restHeight, tabStack.item?.eventsShown ? tabStack.item.implicitHeight : 0,
        tabStack.item?.tasksBox ? root.tasksHeight : 0) // From the page shown, so the box moves under the next page's fade in
    // The height the sidebar has for it, which moves as notifications come and go, the box and its page with it (SidebarRightContent)
    property real room: Infinity
    readonly property real expandedHeight: Math.min(root.room, root.pageHeight)
    readonly property real foldedHeight: collapsedBottomWidgetGroupRow.implicitHeight
    property real easedPageHeight: root.pageHeight
    Behavior on easedPageHeight {
        enabled: !root.atOnce
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    property real opened: root.collapsed ? 0 : 1 // Of the way from its one row to its page
    Behavior on opened {
        enabled: !root.atOnce
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    implicitHeight: root.foldedHeight + root.opened * (Math.min(root.room, root.easedPageHeight) - root.foldedHeight)
    // The tab kept across restarts, as an index into the tabs that show
    readonly property int selectedTab: Math.max(0, Math.min(Persistent.states.sidebar.bottomGroup.tab, root.tabs.length - 1))
    readonly property string currentWidget: root.tabs[root.selectedTab].widget
    property bool fromKeys: false // While a key changes the tab, folds the box or opens it: that shows at once (DESIGN.md, "Motion")
    readonly property bool atOnce: root.fromKeys || GlobalStates.sidebarRightSlide.progress < 1 // Or as the sidebar slides in, its room only then known
    // Whether a month fits beside the sliders and tiles. Where it doesn't, the box is folded each time the sidebar
    // opens, whatever was kept, and opened from there it takes their place
    property bool fits: true
    readonly property bool collapsed: root.fits ? Persistent.states.sidebar.bottomGroup.collapsed : !GlobalStates.sidebarRightToolsAsked
    property var tabs: [
        {
            "type": "calendar",
            "name": Translation.tr("Calendar"),
            "icon": "calendar_month",
            "widget": "calendar/CalendarWidget.qml"
        },
        {
            "type": "todo",
            "name": Translation.tr("To Do"),
            "icon": "done_outline",
            "widget": "todo/VikunjaBoard.qml"
        },
        {
            "type": "timer",
            "name": Translation.tr("Timer"),
            "icon": "schedule",
            "widget": "pomodoro/PomodoroWidget.qml"
        },
    ].filter(tab => tab.type !== "todo" || Vikunja.enabled)

    function setCollapsed(state, fromKeys) {
        root.fromKeys = fromKeys ?? false;
        if (root.fits)
            Persistent.states.sidebar.bottomGroup.collapsed = state;
        else
            GlobalStates.sidebarRightToolsAsked = !state;
        root.fromKeys = false;
    }

    function showTab(index) { // From the keys: at once
        root.fromKeys = true;
        Persistent.states.sidebar.bottomGroup.tab = index;
        root.fromKeys = false;
    }

    Keys.onPressed: event => {
        if ((event.key === Qt.Key_PageDown || event.key === Qt.Key_PageUp) && event.modifiers === Qt.ControlModifier) {
            root.showTab(Math.max(0, Math.min(root.selectedTab + (event.key === Qt.Key_PageDown ? 1 : -1), root.tabs.length - 1)));
            event.accepted = true;
        }
    }

    // The thing when collapsed
    RowLayout {
        id: collapsedBottomWidgetGroupRow
        opacity: collapsed ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { // One row giving way to the other, whoever changes the state: out quick, then in (FadeThrough's)
            id: collapsedBottomWidgetGroupRowFadeBehavior
            enabled: !root.fromKeys
            SequentialAnimation {
                PauseAnimation {
                    duration: collapsedBottomWidgetGroupRowFadeBehavior.targetValue > 0 ? Tokens.motion.fadeThroughOut.duration : 0
                }
                NumberAnimation {
                    duration: collapsedBottomWidgetGroupRowFadeBehavior.targetValue > 0 ? Tokens.motion.fadeThroughIn.duration : Tokens.motion.fadeThroughOut.duration
                    easing.type: Tokens.motion.fadeThroughIn.type
                    easing.bezierCurve: Tokens.motion.fadeThroughIn.bezierCurve
                }
            }
        }

        spacing: Appearance.sizes.groupRowIconGap

        PopupButton {
            variant: "icon"
            symbol: "keyboard_arrow_up"
            tip: Translation.tr("Expand")
            Layout.margins: Appearance.sizes.rowPadding
            Layout.rightMargin: 0
            onClicked: root.setCollapsed(false, !pointerClick)
        }

        StyledText {
            property int remainingTasks: Vikunja.list.filter(task => !task.done).length
            Layout.margins: Appearance.sizes.rowPadding
            Layout.leftMargin: 0
            text: Vikunja.enabled && Vikunja.load.has ? `${DateTime.collapsedCalendarFormat}   •   ${remainingTasks === 1 ? Translation.tr("1 task") : Translation.tr("%1 tasks").arg(remainingTasks)}` : DateTime.collapsedCalendarFormat
            font.pixelSize: Appearance.font.pixelSize.large
            color: Tokens.color.onSurface
        }
    }

    // The thing when expanded
    RowLayout {
        id: bottomWidgetGroupRow

        opacity: collapsed ? 0 : 1
        visible: opacity > 0
        Behavior on opacity { // One row giving way to the other, whoever changes the state: out quick, then in (FadeThrough's)
            id: bottomWidgetGroupRowFadeBehavior
            enabled: !root.fromKeys
            SequentialAnimation {
                PauseAnimation {
                    duration: bottomWidgetGroupRowFadeBehavior.targetValue > 0 ? Tokens.motion.fadeThroughOut.duration : 0
                }
                NumberAnimation {
                    duration: bottomWidgetGroupRowFadeBehavior.targetValue > 0 ? Tokens.motion.fadeThroughIn.duration : Tokens.motion.fadeThroughOut.duration
                    easing.type: Tokens.motion.fadeThroughIn.type
                    easing.bezierCurve: Tokens.motion.fadeThroughIn.bezierCurve
                }
            }
        }

        anchors.fill: parent
        // implicitHeight: tabStack.implicitHeight
        spacing: Tokens.space.groupGap

        // Navigation rail
        Item {
            Layout.fillHeight: true
            Layout.fillWidth: false
            Layout.leftMargin: Tokens.space.groupGap // The box's one inset, which the to-do's board keeps on its other sides
            Layout.topMargin: Tokens.space.groupGap
            implicitWidth: tabBar.implicitWidth
            // Navigation rail buttons
            NavigationRailTabArray {
                id: tabBar
                anchors.bottom: parent.bottom
                anchors.bottomMargin: (root.restHeight - parent.Layout.topMargin - tabBar.height) / 2 // Centred in the box at rest
                anchors.left: parent.left
                currentIndex: root.selectedTab
                instant: root.fromKeys
                expanded: false
                onStepped: index => root.showTab(index)
                Repeater {
                    model: root.tabs
                    NavigationRailButton {
                        required property int index
                        required property var modelData
                        showToggledHighlight: false
                        toggled: root.selectedTab == index
                        buttonText: modelData.name
                        buttonIcon: modelData.icon
                        onPressed: Persistent.states.sidebar.bottomGroup.tab = index
                    }
                }
            }
            // Collapse button
            PopupButton {
                variant: "icon"
                symbol: "keyboard_arrow_down"
                tip: Translation.tr("Collapse")
                anchors.horizontalCenter: tabBar.horizontalCenter // Over the rail's buttons
                anchors.top: parent.top
                onClicked: root.setCollapsed(true, !pointerClick)
            }
        }

        // Content area
        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true
            // implicitHeight: tabStack.implicitHeight

            Loader {
                id: tabStack
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: root.expandedHeight // At its end size at once, which the box's growing edge uncovers

                Component.onCompleted: {
                    tabStack.source = root.currentWidget;
                }

                Connections {
                    target: root
                    function onCurrentWidgetChanged() {
                        if (root.fromKeys) {
                            tabChange.stop();
                            tabStack.opacity = 1;
                            tabChange.swap();
                        } else {
                            tabChange.restart();
                        }
                    }
                }
            }
        }
    }

    // One tool giving way to the next in the same place after a click (from the keys it is there at once, above)
    FadeThrough {
        id: tabChange
        target: tabStack
        onSwap: tabStack.source = root.currentWidget
    }
}
