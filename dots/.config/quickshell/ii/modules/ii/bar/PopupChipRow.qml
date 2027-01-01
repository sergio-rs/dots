import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts

// Chips (PopupChip) on one line. Wider than the row, they scroll sideways under a drag or the wheel (a vertical wheel
// moves them across, and passes on at either end), clipped at the row's own edges, with no scrollbar, fading out on
// each side that has more chips past it (EdgeFade, a mask, so it needs no colour of what it sits on). When they fit,
// it's a plain row with no fade. It asks for no width of its own, so many chips scroll
// rather than widen what holds them.
Item {
    id: root
    default property alias chips: row.data
    Layout.fillWidth: true
    implicitWidth: 0
    implicitHeight: row.implicitHeight
    // One stop for Tab, on the chosen chip or else the first; Left and Right move along them (KeyNav.chipKeys)
    property Item stop: null
    property bool choosing: false // Its chips pick what shows: the arrows choose as they go, but for an input or a menu chip, which they only land on
    function restop() {
        const chips = KeyNav.under(row, item => item.toggled !== undefined && item.down !== undefined);
        root.stop = chips.find(chip => chip.toggled) ?? chips[0] ?? null;
    }
    // A chip that goes while the focus is on it (an input chip, removed) hands it to the row's stop, with no ring
    // if a click removed it
    function leftBy(chip) {
        root.restop();
        if (root.stop && root.stop !== chip)
            KeyNav.focus(root.stop, !KeyNav.shown);
    }
    // Brings a chip into view at once, whole (the chosen one of a row that opens scrolled, as a long series' season),
    // and keeps it there as the row takes its width: scrolled by as little as shows it whole from where the row was as
    // it was asked (`from`), so a chip already in view leaves the row where it is
    property Item revealed: null
    property real from: 0
    property bool revealing: false
    function reveal(chip) {
        root.revealed = chip;
        root.from = flickable.contentX;
        root.keepRevealed();
    }
    function keepRevealed() {
        const chip = root.revealed;
        const end = Math.max(0, flickable.contentWidth - flickable.width);
        root.revealing = true;
        if (chip) {
            const x = chip.mapToItem(row, 0, 0).x;
            flickable.contentX = Math.max(0, Math.min(end, x, Math.max(root.from, x + chip.width - flickable.width)));
        } else {
            flickable.contentX = Math.min(flickable.contentX, end);
        }
        root.revealing = false;
    }
    Connections { // Chosen as it is revealed it widens by its check, and the chip left narrows, with the row as wide as it was
        target: root.revealed
        function onXChanged() {
            root.keepRevealed();
        }
        function onWidthChanged() {
            root.keepRevealed();
        }
    }
    Keys.onPressed: event => KeyNav.chipKeys(event, row, root.choosing)
    // Tab from a chip the arrows moved to goes on from the row's stop: Qt's own order loses its place on a
    // control that takes no Tab.  Shortcuts, as a focused control hands Tab to Qt before a Keys handler sees it.
    readonly property bool offStop: !!root.stop && !root.stop.activeFocus && KeyNav.within(root.Window.activeFocusItem, row)
    Shortcut {
        sequences: ["Tab"]
        enabled: root.offStop
        onActivated: KeyNav.tabOn(root.stop, true)
    }
    Shortcut {
        sequences: ["Shift+Tab"]
        enabled: root.offStop
        onActivated: KeyNav.tabOn(root.stop, false)
    }

    Flickable {
        id: flickable
        anchors.fill: parent
        contentWidth: row.implicitWidth
        contentHeight: row.implicitHeight
        flickableDirection: Flickable.HorizontalFlick
        boundsBehavior: Flickable.StopAtBounds
        interactive: flickable.contentWidth > flickable.width
        onWidthChanged: root.keepRevealed()
        onContentWidthChanged: root.keepRevealed()
        onContentXChanged: if (!root.revealing) root.revealed = null // A drag or the wheel: it stays where it's taken
        clip: flickable.interactive
        layer.enabled: flickable.interactive // As the clip: off while the chips fit, so a focus ring can reach past the row
        layer.effect: EdgeFade {
            target: flickable
            vertical: false
        }

        function scrollBy(delta: real): bool {
            const x = Math.max(0, Math.min(flickable.contentWidth - flickable.width, flickable.contentX + delta));
            const moved = x !== flickable.contentX;
            flickable.contentX = x;
            return moved;
        }

        Row {
            id: row
            spacing: ButtonVariants.chipSize.between
        }

        WheelHandler {
            enabled: flickable.interactive
            onWheel: event => event.accepted = flickable.scrollBy(-(Math.abs(event.angleDelta.y) > Math.abs(event.angleDelta.x) ? event.angleDelta.y : event.angleDelta.x))
        }
    }
}
