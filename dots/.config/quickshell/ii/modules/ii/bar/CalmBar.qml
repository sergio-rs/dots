import qs.modules.ii.bar.bitwarden
import qs.modules.ii.bar.github
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.island
import qs.modules.ii.bar.music
import qs.modules.ii.bar.updates
import qs.modules.ii.bar.weather
import QtQuick
import QtQuick.Layouts
import Quickshell
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets

// The bar's content: a few groups and a few figures, in islands, the workspaces at the left. At
// the left the workspaces, then what opens the left sidebar (reading, watching, the music and the home, in its tabs'
// order) and the homeserver, a group each. On the bar's middle the island: what is live, one page at a time (the song
// playing, Home Assistant's attention items, the day's next item, the memory and CPU). At the right, this PC: GitHub (one
// pill, only while pull requests are open), the apps (their tray icons, capture, the vault), the day (the date, the time
// and the weather), and the system in the corner, as the Pixel's: the updates while any wait, then the status icons.
// Under the groups, what end-4's bar (BarContent, gone from this fork) had: its background, a scroll on either half for
// brightness and volume, and a click on an empty half for that side's sidebar.
Item {
    id: root

    property var screen: root.QsWindow.window?.screen
    // Where the groups at the left end, and where those at the right begin: the island stays between them.
    readonly property real leftGroupsEnd: serverGroup.visible ? serverGroup.x + serverGroup.width : tabsGroup.x + tabsGroup.width
    readonly property real rightGroupsLeft: githubGroup.visible ? githubGroup.x : appsGroup.x

    readonly property alias keys: barKeys
    BarKeys {
        id: barKeys
    }

    Component.onCompleted: {
        if (Fixture.active)
            Qt.callLater(Fixture.start);
    }

    // The background: square under end-4's Hug corners, inset and round with a shadow under his Float
    // ones.
    Loader {
        active: Config.options.bar.showBackground && Config.options.bar.cornerStyle === 1 && Config.options.bar.floatStyleShadow
        anchors.fill: barBackground
        sourceComponent: StyledRectangularShadow {
            anchors.fill: undefined // The loader's anchors act on this
            target: barBackground
        }
    }
    Rectangle {
        id: barBackground
        objectName: "barBackground"
        anchors {
            fill: parent
            margins: Config.options.bar.cornerStyle === 1 ? Appearance.sizes.hyprlandGapsOut : 0
        }
        color: Config.options.bar.showBackground ? Tokens.seeThrough.surface : "transparent"
        radius: Config.options.bar.cornerStyle === 1 ? Tokens.shape.large : Tokens.shape.none
        border.width: Config.options.bar.cornerStyle === 1 ? 1 : 0
        border.color: Tokens.seeThrough.panelEdge
    }

    FocusedScrollMouseArea {
        id: leftSide
        anchors {
            top: parent.top
            left: parent.left
        }
        width: parent.width / 2
        height: parent.height
        onScrollDown: Brightness.decreaseBrightness()
        onScrollUp: Brightness.increaseBrightness()
        onMovedAway: GlobalStates.osdBrightnessOpen = false
        onPressed: event => {
            if (event.button === Qt.LeftButton)
                GlobalStates.sidebarLeftOpen = !GlobalStates.sidebarLeftOpen;
        }

        ScrollHint {
            // Hyprland puts the pointer at the corner of what a focus grab gives the keyboard to (BarKeys)
            property real pointerX: leftSide.hovered && !barKeys.holding ? leftSide.mouseX : Infinity
            onPointerXChanged: reveal = pointerX < (reveal ? childrenRect.width : Appearance.sizes.hyprlandGapsOut)
            icon: Hyprsunset.gamma === 100 ? "light_mode" : "wb_twilight"
            tooltipText: Translation.tr("Scroll to change brightness")
            side: "left"
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    FocusedScrollMouseArea {
        id: rightSide
        anchors {
            bottom: parent.bottom
            right: parent.right
        }
        width: parent.width / 2
        height: parent.height
        onScrollDown: Audio.decrementVolume()
        onScrollUp: Audio.incrementVolume()
        onMovedAway: GlobalStates.osdVolumeOpen = false
        onPressed: event => {
            if (event.button === Qt.LeftButton)
                GlobalStates.sidebarRightOpen = !GlobalStates.sidebarRightOpen;
        }

        ScrollHint {
            property real pointerX: rightSide.hovered ? rightSide.width - rightSide.mouseX : Infinity
            onPointerXChanged: reveal = pointerX < (reveal ? childrenRect.width : Appearance.sizes.hyprlandGapsOut)
            icon: "volume_up"
            tooltipText: Translation.tr("Scroll to change volume")
            side: "right"
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
        }
    }

    // The workspaces first, their occupied pill round, so concentric at both ends.
    BarGroup {
        id: workspacesGroup
        x: Tokens.shape.screen
        y: Math.round((root.height - height) / 2)
        startPadding: concentricInset(workspacesWidget.workspaceButtonWidth)
        endPadding: startPadding

        Workspaces {
            id: workspacesWidget
            Layout.fillHeight: true
            MouseArea {
                anchors.fill: parent
                acceptedButtons: Qt.RightButton
                cursorShape: undefined // The workspace buttons' hand, not this MouseArea's arrow
                onPressed: GlobalStates.overviewOpen = !GlobalStates.overviewOpen
            }
        }
    }

    // What opens the left sidebar, a pill per tab in the tab strip's order (LeftSidebar.allTabs), each icon with its own
    // card. A tab with no pill here shows none. Each pill's own condition, as a hidden group hides its pills too.
    BarGroup {
        id: tabsGroup
        x: workspacesGroup.x + workspacesGroup.width + Appearance.sizes.barGroupSpacing
        y: Math.round((root.height - height) / 2)
        // Each tab's pill and when it shows
        readonly property var pills: ({
            "read": { pill: readingPill, on: ForkConfig.options.library.read && ForkConfig.options.library.kavitaUrl.length > 0 },
            "watch": { pill: watchingPill, on: LeftSidebar.tabOn.watch },
            "music": { pill: musicPill, on: true },
            "photos": { pill: photosPill, on: LeftSidebar.tabOn.photos },
            "documents": { pill: documentsPill, on: LeftSidebar.tabOn.documents },
            "home": { pill: homePill, on: HomeAssistant.enabled }
        })

        Repeater {
            model: LeftSidebar.allTabs
            delegate: Loader {
                required property string modelData
                readonly property var entry: tabsGroup.pills[modelData]
                Layout.alignment: Qt.AlignCenter
                Layout.preferredWidth: item ? item.Layout.preferredWidth : -1 // A pill's own eased width (WatchingBar)
                active: entry !== undefined
                visible: active && entry.on
                sourceComponent: entry?.pill ?? null
            }
        }
    }

    Component {
        id: readingPill
        ReadingBar {}
    }
    Component {
        id: watchingPill
        WatchingBar {}
    }
    Component {
        id: musicPill
        MusicBar {}
    }
    Component {
        id: photosPill
        PhotosBar {}
    }
    Component {
        id: documentsPill
        DocumentsBar {}
    }
    Component {
        id: homePill
        HomeBar {}
    }

    // The homeserver, alone.
    BarGroup {
        id: serverGroup
        x: tabsGroup.x + tabsGroup.width + Appearance.sizes.barGroupSpacing
        y: Math.round((root.height - height) / 2)
        visible: ForkConfig.options.bar.homeserver.enable

        HomeserverBar {
            Layout.alignment: Qt.AlignCenter
        }
    }

    // The island on the bar's middle, what is live one page at a time; between the groups at either end where the bar
    // is short, and the room between them the most it may take. Its last page, the memory and CPU, is always there unless
    // turned off, so it fades out, as GitHub does, with nothing live only then, and where the bar is too short for its
    // icon (a longer one elides its texts).
    BarGroup {
        id: islandGroup
        readonly property real gap: Appearance.sizes.barGroupSpacing
        readonly property real room: root.rightGroupsLeft - root.leftGroupsEnd - gap * 2
        shown: island.pages.length > 0 && room >= island.minWidth + islandGroup.startPadding + islandGroup.endPadding
        x: Math.round(Math.max(root.leftGroupsEnd + gap, Math.min((root.width - width) / 2, root.rightGroupsLeft - gap - width)))
        y: Math.round((root.height - height) / 2)

        LiveIsland {
            id: island
            Layout.alignment: Qt.AlignCenter
            maxWidth: islandGroup.room - islandGroup.startPadding - islandGroup.endPadding
        }
    }

    // GitHub, one pill at the left of the apps: hidden while no pull request is open.
    BarGroup {
        id: githubGroup
        shown: githubBar.shown
        x: appsGroup.x - Appearance.sizes.barGroupSpacing - width
        y: Math.round((root.height - height) / 2)
        transformOrigin: Item.Right

        GithubBar {
            id: githubBar
            Layout.alignment: Qt.AlignCenter
        }
    }

    // The apps: those running in the background, by their tray icons (a click brings one up, a right click opens its
    // menu), then this PC's own tools, capture, the vault and the Actions menu. The tray's icons come and go at the
    // group's left end, so the tools stay where they are.
    BarGroup {
        id: appsGroup
        x: dayGroup.x - Appearance.sizes.barGroupSpacing - width
        y: Math.round((root.height - height) / 2)

        SysTray {
            onBar: true
            Layout.alignment: Qt.AlignCenter
            Layout.leftMargin: Appearance.sizes.rowPadding // A pill's own insets, which bare icons don't have
            Layout.rightMargin: Appearance.sizes.rowPadding
            visible: hasItems
            showSeparator: false
            invertSide: Config?.options.bar.bottom
        }
        CaptureBar {
            Layout.alignment: Qt.AlignCenter
        }
        BitwardenBar {
            Layout.alignment: Qt.AlignCenter
            visible: ForkConfig.options.bar.bitwarden.enable
        }
        ActionsBar {
            Layout.alignment: Qt.AlignCenter
            showResources: true
        }
    }

    // The day, before the system: the date and the time, which open the day, then the weather, each with its own card.
    BarGroup {
        id: dayGroup
        x: systemGroup.x - Appearance.sizes.barGroupSpacing - width
        y: Math.round((root.height - height) / 2)
        Item {
            Layout.alignment: Qt.AlignCenter
            implicitWidth: clockWidget.implicitWidth
            implicitHeight: clockWidget.implicitHeight

            ClockWidget {
                id: clockWidget
                objectName: "clockWidget"
                anchors.fill: parent
                showDate: true
            }
        }
        WeatherBar {
            Layout.alignment: Qt.AlignCenter
            visible: Config.options.bar.weather.enable
        }
    }

    // The system: its updates while any wait, then end-4's indicators with the battery at their end, in the bar's
    // corner as the Pixel's status icons are: the corner the right sidebar, its quick settings, opens from. The updates
    // come and go at the group's left end, their room easing with them, so the indicators stay where they are.
    BarGroup {
        id: systemGroup
        x: root.width - Tokens.shape.screen - width
        y: Math.round((root.height - height) / 2)
        readonly property real statusInset: concentricInset(statusPill.startHeight)
        startPadding: statusInset + (roundEndInset - itemInset - statusInset) * updatesBar.share
        endPadding: concentricInset(statusPill.endHeight)
        UpdatesBar {
            id: updatesBar
            Layout.alignment: Qt.AlignCenter
            Layout.rightMargin: -systemGroup.columnSpacing * (1 - share)
        }
        StatusPill {
            id: statusPill
            Layout.alignment: Qt.AlignCenter
        }
    }
}
