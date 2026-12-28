import qs
import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import Qt5Compat.GraphicalEffects

// A picture from Home Assistant on the Home tab: a camera's latest still or a robot's map. homeserver.py ha-still saves
// it into $XDG_RUNTIME_DIR, as an Image can't send the token, every `interval` ms while it's `active` and can be seen, and
// never otherwise: a request under way as it goes ends.
// Its slot keeps its shape (`aspect`), so nothing moves as it loads; a plain tile with the entity's icon stands in
// until the first frame and on an error. The first frame fades in as a cover does; the next ones replace it in place.
// A tap opens Home Assistant's dashboard, when one is set.
// With a `live` camera its video plays over the still while the card is `onScreen` (HomeLive), and the still isn't
// fetched meanwhile. Off the screen nothing of it is left. Its last still stays while no new one can be had.
Item {
    id: root
    required property string entity
    property string icon: "image"
    property bool active: false
    property string live: "" // The camera whose video plays, if any
    property bool onScreen: false // Its surface is up, or still on its way out
    property int interval: 10 * 1000
    property real aspect: 16 / 9
    property int fillMode: Image.PreserveAspectCrop
    property bool failed: false
    property bool shown: false // Once a frame is in, until an error
    property string path: ""
    property int frame: 0 // Asked of the Image with each new still, as the file keeps its name

    Layout.fillWidth: true
    implicitHeight: root.width / root.aspect

    readonly property Flickable page: {
        let item = root.parent;
        while (item && !(item instanceof Flickable))
            item = item.parent;
        return item;
    }
    readonly property bool scrolledTo: {
        if (!root.page)
            return true;
        let top = -root.page.contentY; // Added up rather than mapped (mapToItem), which nothing asks again as the layout moves it
        for (let item = root; item && item !== root.page.contentItem; item = item.parent)
            top += item.y;
        return top < root.page.height && top + root.height > 0;
    }
    readonly property bool seen: root.visible && root.width > 0 && root.scrolledTo && !GlobalStates.screenLocked
        && HomeAssistant.enabled && !Fixture.active
    readonly property bool asks: root.active && root.seen
    onAsksChanged: {
        if (root.asks || !fetcher.running)
            return;
        fetcher.dropped = true;
        fetcher.running = false;
    }
    readonly property bool plays: root.live.length > 0 && root.onScreen && root.seen
    readonly property bool playing: live.item?.playing ?? false
    onPlaysChanged: if (root.plays) live.active = true

    Timer {
        id: refresh
        running: root.asks && !root.playing
        repeat: true
        triggeredOnStart: true
        interval: root.interval
        onTriggered: {
            if (fetcher.running)
                return;
            fetcher.command = HomeAssistant.script(["ha-still", HomeAssistant.settings.url, root.entity]);
            fetcher.running = true;
        }
    }
    Process {
        id: fetcher
        stdout: StdioCollector {
            onStreamFinished: {
                if (fetcher.dropped)
                    return;
                let answer = {};
                try {
                    answer = JSON.parse(text);
                } catch (e) {}
                if (answer.state !== "ok") {
                    root.failed = true;
                    root.shown = root.shown && root.live.length > 0;
                    return;
                }
                root.path = answer.path;
                root.frame += 1;
            }
        }
        property bool dropped: false // Told to end, as nobody sees it
        onExited: {
            const again = fetcher.dropped && refresh.running;
            fetcher.dropped = false;
            if (again)
                fetcher.running = true;
        }
    }

    Rectangle {
        anchors.fill: parent
        visible: picture.opacity < 1
        radius: Tokens.shape.medium
        color: Tokens.color.surfaceContainerHighest
        MaterialSymbol {
            anchors.centerIn: parent
            text: root.failed ? "hide_image" : root.icon
            iconSize: Appearance.font.pixelSize.larger
            color: Tokens.color.subtext
        }
    }
    Image {
        id: picture
        objectName: "homeStillPicture"
        anchors.fill: parent
        asynchronous: true
        retainWhileLoading: true
        cache: false
        source: root.path.length > 0 ? `file://${root.path}?${root.frame}` : ""
        sourceSize.width: root.width * ((QsWindow.window as QsWindow)?.devicePixelRatio ?? 1)
        fillMode: root.fillMode
        // The stand-in's icon changes only once a frame is in, or a saved one can't be read
        onStatusChanged: {
            if (picture.status === Image.Ready) {
                root.failed = false;
                root.shown = true;
            } else if (picture.status === Image.Error) {
                root.failed = true;
                root.shown = false;
            }
        }
        opacity: root.shown ? 1 : 0
        visible: picture.opacity > 0
        Behavior on opacity {
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
        layer.enabled: true
        layer.effect: OpacityMask {
            maskSource: Rectangle {
                width: picture.width
                height: picture.height
                radius: Tokens.shape.medium
            }
        }
    }
    Loader {
        id: live
        objectName: "homeStillLive"
        anchors.fill: parent
        active: false
        sourceComponent: HomeLive {
            entity: root.live
            wanted: root.plays
            onGone: live.active = false
            pixels: 2 * Math.ceil(root.width * ((QsWindow.window as QsWindow)?.devicePixelRatio ?? 1) / 2)
        }
    }
    StateSurface { // The state layer: a tap opens Home Assistant
        anchors.fill: parent
        radius: Tokens.shape.medium
        hovered: open.containsMouse
        pressed: open.pressed
    }
    MouseArea {
        id: open
        objectName: "homeStillOpen"
        Accessible.role: Accessible.Button
        Accessible.name: Translation.tr("Open Home Assistant")
        Accessible.onPressAction: if (open.enabled) open.clicked(null)
        anchors.fill: parent
        enabled: ForkConfig.options.bar.homeAssistant.dashboardPath.length > 0
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: {
            GlobalStates.sidebarLeftOpen = false;
            HomeAssistant.openDashboard();
        }
    }
}
