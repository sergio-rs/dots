pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell

// The page being read (Reader), or the two of its spread where both fit: whole, or as wide as there's room for and
// scrolled (`wide`, and a strip too tall to read whole). Right goes on and left goes back in every volume, as everywhere
// else; one read right to left only has the first page of a spread on the right. The pages near it are kept decoded, so a
// turn is there at once, with no motion: it's done hundreds of times a sitting. In their place, what there is to say: that
// the volume is on its way, why it isn't, or that it's read.
FocusScope {
    id: root
    property bool twoPages: false // Whether a spread may show, where there's room
    property bool wide: false
    property bool middle: false // A click on the middle is tapped() rather than a turn
    property bool restful: false // Nothing has moved for a while: the pointer goes
    signal dismissed()
    signal closed() // Read to its end
    signal tapped()
    signal widened() // W
    readonly property bool two: root.twoPages && !root.wide && root.width > root.height * root.aspect(Math.min(1, Reader.pages - 1)) * 1.6
    readonly property var shown: Reader.spread(Reader.page, root.two)
    readonly property bool showing: Reader.ready && !Reader.ended // Pages, not words
    readonly property bool scrolls: flick.contentHeight > flick.height + 1
    property var pictures: ({}) // Pages that have theirs, as keys
    readonly property bool drawn: root.shown.every(page => Reader.bad[page] || root.pictures[page])
    readonly property var near: { // The pages held decoded: the ones shown first, as they're drawn first
        const from = Math.max(0, root.shown[0] - 2);
        const to = Math.min(Reader.pages, root.shown[root.shown.length - 1] + 5);
        return root.showing ? Array.from({length: to - from}, (_, i) => from + i) : [];
    }

    function aspect(page) { // Width over height
        const size = Reader.chapter?.sizes[page];
        return size?.[1] > 0 ? size[0] / size[1] : 0.7;
    }
    // How high a page is drawn in a room, one height for both of its spread: as tall as it, less where that is wider than it
    function heightIn(room, page) {
        const spread = Reader.spread(page, root.two);
        const together = spread.reduce((sum, page) => sum + root.aspect(page), 0);
        const strip = spread.length === 1 && together < 0.5;
        return Math.round(root.wide || strip ? Math.min(room.width, strip ? Appearance.sizes.sidebarWidthExtended : Appearance.sizes.readerWidth) / together
            : Math.min(room.height, room.width / together));
    }

    function scrollTo(y, smooth) {
        flick.smoothScroll = smooth;
        flick.scrollTargetY = Math.max(0, Math.min(y, flick.contentHeight - flick.height));
        flick.contentY = flick.scrollTargetY;
        flick.smoothScroll = true;
    }
    // Down the page, then on to the next; and back: from the keys, so at once
    function forward() {
        if (root.showing && flick.scrollTargetY < flick.contentHeight - flick.height - 1)
            root.scrollTo(flick.scrollTargetY + flick.height * 0.85, false);
        else
            Reader.next(root.two);
    }
    function back() {
        if (root.showing && flick.scrollTargetY > 1)
            root.scrollTo(flick.scrollTargetY - flick.height * 0.85, false);
        else
            Reader.previous(root.two);
    }
    // The keys of the reader, for whoever holds it, so a button of its bar that has the focus passes them on
    function key(event) {
        if (event.modifiers & ~(Qt.ShiftModifier | Qt.KeypadModifier))
            return;
        const act = {
            [Qt.Key_Left]: () => Reader.previous(root.two), [Qt.Key_Right]: () => Reader.next(root.two),
            [Qt.Key_Down]: root.forward, [Qt.Key_PageDown]: root.forward, [Qt.Key_Up]: root.back, [Qt.Key_PageUp]: root.back,
            [Qt.Key_Space]: () => event.modifiers & Qt.ShiftModifier ? root.back() : root.forward(),
            [Qt.Key_Home]: () => Reader.goTo(0), [Qt.Key_End]: () => Reader.goTo(Reader.pages - 1),
            [Qt.Key_Return]: () => { if (Reader.ended) Reader.nextVolume(); },
            [Qt.Key_F]: () => Reader.windowed ? Reader.dock() : Reader.popOut(),
            [Qt.Key_W]: root.widened, [Qt.Key_Escape]: root.dismissed
        }[event.key];
        if (!act)
            return;
        event.accepted = true;
        act();
    }
    // A mouse's wheel turns a page a notch. A touchpad's swipe, up, down or across, turns one however far it goes, and
    // where the page scrolls it scrolls it, a swipe begun at its end turning; it's over once its steps pause.
    property point swiped: Qt.point(0, 0)
    property bool swipeSpent: false
    property real notches: 0
    function wheel(angle, pixels) {
        if (pixels.x === 0 && pixels.y === 0) {
            const step = angle.y || angle.x;
            root.notches = root.notches * step < 0 ? step : root.notches + step; // A fine wheel's small steps add up to one
            if (Math.abs(root.notches) < 120)
                return;
            const down = root.notches < 0;
            root.notches = 0;
            if (root.scrolls && (down ? flick.scrollTargetY < flick.contentHeight - flick.height - 1 : flick.scrollTargetY > 1))
                return root.scrollTo(flick.scrollTargetY + (down ? 1 : -1) * flick.height / 4, true);
            return down ? Reader.next(root.two) : Reader.previous(root.two);
        }
        if (!swipe.running) {
            root.swiped = Qt.point(0, 0);
            root.swipeSpent = false;
        }
        swipe.restart();
        const across = Math.abs(pixels.x) > Math.abs(pixels.y);
        if (root.scrolls && !across) {
            const from = flick.contentY;
            root.scrollTo(from - pixels.y, false);
            if (flick.contentY !== from)
                root.swipeSpent = true;
        }
        root.swiped = Qt.point(root.swiped.x + pixels.x, root.swiped.y + pixels.y);
        const far = across ? root.swiped.x : root.swiped.y;
        if (root.swipeSpent || Math.abs(far) < Appearance.sizes.readerSwipe)
            return;
        root.swipeSpent = true;
        if (far < 0) // The page goes with the fingers: to the left or up, the next one comes
            Reader.next(root.two);
        else
            Reader.previous(root.two);
    }
    Timer {
        id: swipe
        interval: 150 // Longer than a touchpad's steps are apart, shorter than two swipes
    }
    Connections {
        target: Reader
        function onPageChanged() {
            root.scrollTo(0, false); // A turn is there at once
        }
    }

    // The size the pages are decoded for follows the room once it has settled, not each step of a window being resized
    readonly property size room: Qt.size(root.width, root.height)
    property size decodeFor: Qt.size(0, 0)
    onRoomChanged: {
        if (root.decodeFor.width > 0 && root.decodeFor.height > 0)
            settle.restart();
        else // Its first size is the one
            root.decodeFor = root.room;
    }
    Timer {
        id: settle
        interval: Tokens.motion.standard.defaultEffects.duration
        onTriggered: root.decodeFor = root.room
    }
    Binding { // Left there for the next place it's drawn in
        target: Reader
        property: "drawnHeight"
        when: root.showing && root.drawn
        value: root.heightIn(root.decodeFor, Reader.page)
        restoreMode: Binding.RestoreNone
    }

    StyledFlickable {
        id: flick
        objectName: "readerFlick"
        anchors.fill: parent
        contentWidth: width
        contentHeight: root.showing ? Math.max(height, root.heightIn(root.room, Reader.page)) : height
        edgeFade: root.scrolls
        interactive: false // The wheel and the keys scroll it; a drag would fight the click that turns
        clip: root.scrolls

        Item {
            id: sheet
            readonly property real wide: root.shown.reduce((sum, page) => sum + Math.round(height * root.aspect(page)), 0)
            x: Math.round((flick.width - wide) / 2)
            y: Math.round((flick.contentHeight - height) / 2)
            width: wide
            height: root.heightIn(root.room, Reader.page)

            Repeater {
                id: slots
                model: ScriptModel {
                    values: root.near
                }
                delegate: Item {
                    id: slot
                    required property int modelData
                    readonly property int place: root.shown.indexOf(slot.modelData)
                    property bool drawn: false
                    onDrawnChanged: root.pictures = Object.assign({}, root.pictures, {[slot.modelData]: true})
                    Component.onCompleted: {
                        if (root.pictures[slot.modelData])
                            root.pictures = Object.assign({}, root.pictures, {[slot.modelData]: slot.drawn});
                    }
                    readonly property url file: Reader.here[slot.modelData] ? `file://${Reader.folder}/${slot.modelData}` : ""
                    function pixels(height) { // Whole ones, and never more than the picture has
                        return Math.min(Math.round(height * Screen.devicePixelRatio), Reader.chapter?.sizes[slot.modelData]?.[1] || 4096);
                    }
                    objectName: "readerPage" + slot.modelData
                    visible: slot.place >= 0
                    height: sheet.height
                    width: Math.round(height * root.aspect(slot.modelData))
                    x: root.shown.length === 2 && (slot.place === 0) === Reader.rtl ? sheet.width - width : 0

                    Rectangle { // The page's soft tile, as a cover's, while its picture comes
                        anchors.fill: parent
                        visible: !slot.drawn
                        color: Tokens.seeThrough.surfaceContainer
                    }
                    Image { // As it was drawn where the reader has just come from, decoded already, until this size is
                        id: before
                        property real from: 0
                        Component.onCompleted: if (slot.place >= 0) before.from = Reader.drawnHeight
                        anchors.fill: parent
                        asynchronous: true
                        fillMode: Image.PreserveAspectFit
                        sourceSize.height: slot.pixels(before.from)
                        source: before.from > 0 ? slot.file : ""
                        onStatusChanged: if (before.status === Image.Ready) slot.drawn = true
                    }
                    Image {
                        id: page
                        property bool wanted: false
                        readonly property bool turn: slot.place >= 0 || root.drawn // The ones shown are decoded before those near them
                        onTurnChanged: if (page.turn) page.wanted = true
                        Component.onCompleted: if (page.turn) page.wanted = true
                        anchors.fill: parent
                        asynchronous: true
                        retainWhileLoading: true
                        fillMode: Image.PreserveAspectFit // Kavita doesn't always know a page's size
                        // Decoded at the size it shows, so lettering and screentone are scaled once, well
                        sourceSize.height: slot.pixels(root.heightIn(root.decodeFor, slot.modelData))
                        source: page.wanted && root.decodeFor.height > 0 ? slot.file : ""
                        onStatusChanged: {
                            if (page.status === Image.Error)
                                Reader.broken(slot.modelData);
                            if (page.status !== Image.Ready)
                                return;
                            slot.drawn = true;
                            before.from = 0;
                        }
                    }
                    MaterialSymbol {
                        anchors.centerIn: parent
                        visible: Reader.bad[slot.modelData] === true
                        text: "broken_image"
                        iconSize: Appearance.font.pixelSize.hugeass
                        color: Tokens.color.subtext
                        StyledText {
                            objectName: "badPage"
                            anchors.top: parent.bottom
                            anchors.horizontalCenter: parent.horizontalCenter
                            color: Tokens.color.subtext
                            text: Translation.tr("Kavita can't give this page")
                        }
                    }
                }
            }
        }
    }

    MouseArea { // The right side goes on, the left one back
        id: sides
        objectName: "readerSides"
        anchors.fill: parent
        hoverEnabled: true
        acceptedButtons: Qt.LeftButton | Qt.BackButton | Qt.ForwardButton
        function side(x) { // -1 the left, 1 the right, 0 the middle
            const at = x / sides.width;
            return at < (root.middle ? 0.35 : 0.5) ? -1 : at >= (root.middle ? 0.65 : 0.5) ? 1 : 0;
        }
        cursorShape: root.restful ? Qt.BlankCursor : root.showing && sides.side(sides.mouseX) !== 0 ? Qt.PointingHandCursor : Qt.ArrowCursor
        onClicked: event => {
            root.forceActiveFocus();
            if (event.button === Qt.BackButton)
                return Reader.previous(root.two);
            if (event.button === Qt.ForwardButton)
                return Reader.next(root.two);
            if (!root.showing)
                return;
            sides.act(sides.side(event.x));
        }
        function act(side) {
            if (side === 0)
                root.tapped();
            else if (side > 0)
                Reader.next(root.two);
            else
                Reader.previous(root.two);
        }
        onWheel: wheel => root.wheel(wheel.angleDelta, wheel.pixelDelta)
        Row { // Its sides to a screen reader, a button each
            Repeater {
                model: [{side: -1, name: Translation.tr("Previous page")}, {side: 0, name: Translation.tr("Show or hide the controls")}, {side: 1, name: Translation.tr("Next page")}]
                delegate: Item {
                    required property var modelData
                    visible: root.showing && (modelData.side !== 0 || root.middle)
                    width: sides.width * (!root.middle ? 0.5 : modelData.side === 0 ? 0.3 : 0.35)
                    height: sides.height
                    Accessible.role: Accessible.Button
                    Accessible.name: modelData.name
                    Accessible.onPressAction: sides.act(modelData.side)
                }
            }
        }
    }

    ColumnLayout { // On its way: the volume, or the page it's on. A page that comes at once shows no sign of it
        id: coming
        objectName: "readerComing"
        readonly property bool waiting: Reader.open && !Reader.ended && (Reader.ready ? !root.drawn : Reader.volume.status !== "error")
        property bool late: false
        property bool slow: false
        onWaitingChanged: {
            coming.late = false;
            coming.slow = false;
        }
        Timer {
            running: coming.waiting && !coming.late
            interval: Tokens.motion.standard.slowEffects.duration
            onTriggered: coming.late = true
        }
        Timer { // As long as a volume Kavita has unpacked already ever takes
            running: coming.waiting && !Reader.ready && !coming.slow
            interval: 3000
            onTriggered: coming.slow = true
        }
        anchors.centerIn: parent
        width: Math.min(implicitWidth, parent.width - 2 * Tokens.space.groupGap)
        visible: coming.waiting && coming.late
        spacing: Tokens.space.groupGap
        LoadingIndicator {
            Layout.alignment: Qt.AlignHCenter
        }
        StyledText {
            objectName: "readerSlow"
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.Wrap
            opacity: coming.slow ? 1 : 0 // Its room is held, so the indicator stays put
            color: Tokens.color.subtext
            text: Translation.tr("Kavita is unpacking the volume")
            Behavior on opacity {
                animation: Tokens.motion.standard.defaultEffects.numberAnimation.createObject(this)
            }
        }
    }
    PagePlaceholder {
        objectName: "readerError"
        shown: Reader.open && Reader.volume.status === "error"
        instant: true
        icon: ({not_configured: "key", rejected: "lock"})[Reader.volume.errorKind] ?? "cloud_off"
        title: ({not_configured: Translation.tr("Kavita isn't set up"), rejected: Translation.tr("Kavita refused its key")})[Reader.volume.errorKind] ?? Translation.tr("Can't reach Kavita")
        description: Reader.volume.errorKind === "not_configured" ? ForkConfig.setUp("Kavita")
            : Reader.volume.errorKind === "unreachable" ? Reader.volume.error : "" // "no answer from …", or that it hasn't the volume
        descriptionHorizontalAlignment: Text.AlignHCenter
        action: Component {
            RowLayout {
                spacing: Tokens.space.inset.small
                PopupButton {
                    objectName: "readerRetry"
                    symbol: "refresh"
                    label: Translation.tr("Try again")
                    onClicked: Reader.retry()
                }
                PopupButton {
                    objectName: "readerWeb"
                    symbol: "open_in_new"
                    label: Translation.tr("Open in Kavita")
                    onClicked: Reader.openInKavita()
                }
            }
        }
    }
    PagePlaceholder { // Past the last page: it's read, and what comes next
        objectName: "readerEnd"
        shown: Reader.ready && Reader.ended
        instant: true // A turn as any other
        icon: "done_all"
        title: Translation.tr("%1 is read").arg(Reader.chapter?.subtitle || Reader.title)
        action: Component {
            RowLayout {
                spacing: Tokens.space.inset.small
                PopupButton {
                    objectName: "nextVolume"
                    visible: Reader.chapter?.next > 0
                    variant: "filled"
                    symbol: "menu_book"
                    label: Translation.tr("Read the next one")
                    onClicked: Reader.nextVolume()
                }
                PopupButton {
                    objectName: "readerClose"
                    label: Translation.tr("Close")
                    onClicked: root.closed()
                }
            }
        }
    }

    NoticeBox { // Another device has gone on in it meanwhile: nothing here is written over that until one is picked
        id: notice
        objectName: "readerElsewhere"
        visible: Reader.ready && Reader.elsewhere >= 0
        anchors.top: parent.top
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.margins: Tokens.space.groupGap
        width: Math.min(parent.width - 2 * Tokens.space.groupGap, Appearance.sizes.sidebarWidth)
        materialIcon: "devices"
        text: Reader.elsewhere >= Reader.pages ? Translation.tr("Another device has read it to the end") : Translation.tr("Another device is on page %1").arg(Reader.elsewhere + 1)
        PopupButton {
            objectName: "readerFollow"
            variant: "filled"
            label: Translation.tr("Go to page %1").arg(Math.min(Reader.elsewhere, Reader.pages - 1) + 1)
            onClicked: Reader.follow()
        }
        PopupButton {
            objectName: "readerStay"
            variant: "text"
            tint: notice.contentColor
            label: Translation.tr("Stay here")
            onClicked: Reader.stay()
        }
    }
}
