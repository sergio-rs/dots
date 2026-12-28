import qs
import QtQuick

// A pill's card, made the first time it opens and kept from then on: every card made with the bar, on every screen, was
// about a third of the shell's memory. It sits in its pill round the card (`BarCard { id: popup; MusicPopup { hoverTarget: root } }`),
// and the pill opens it through made(), or reads `card`, null until then.
// The pointer resting on the pill a moment (settle) starts making it a slice at a time, so the shell keeps drawing, and
// once it has rested as long as a card waits to open (PopupFrame's openTimer) what is left is made at once. Leaving
// before that drops it, so a sweep along the bar makes none. From then on the card opens and closes itself.
Loader {
    id: root
    default property Component content
    property bool hoverOpens: true // The card's own, which it can't be asked before it's made
    readonly property PopupFrame card: root.item
    sourceComponent: root.content
    active: false
    asynchronous: true

    // The card, made now if it isn't yet: for a click, or a row of another card
    function made() {
        settle.stop();
        rest.stop();
        root.asynchronous = false; // Being made, it is finished here
        root.active = true;
        return root.card;
    }
    // Closes it and, made or not, keeps it closed until the pointer leaves (PopupFrame.forceClose)
    function forceClose(now) {
        root.suppressed = root.hovering;
        root.card?.forceClose(now);
    }

    // What keeps a hover from opening a card, as PopupFrame has it
    readonly property bool hovering: root.parent?.containsMouse ?? false
    readonly property int panelsUp: GlobalStates.panelsUp
    property bool suppressed: false
    onHoveringChanged: if (!root.hovering) root.suppressed = false
    onPanelsUpChanged: root.suppressed = root.hovering
    readonly property bool wanted: root.hoverOpens && root.hovering && !root.suppressed && root.panelsUp === 0
    onWantedChanged: {
        if (!root.wanted) {
            settle.stop();
            rest.stop();
            if (root.status === Loader.Loading)
                root.active = false;
        } else if (!root.card) {
            settle.restart();
            rest.restart();
        }
    }
    Timer {
        id: settle
        interval: 50 // Longer than a sweep is over one pill
        onTriggered: root.active = true
    }
    Timer {
        id: rest
        interval: 150 // PopupFrame's openTimer
        onTriggered: {
            const card = root.made();
            if (!card.open) // Beside an open card, or just after one, it has opened by itself
                card.openRested();
        }
    }

    Component.onCompleted: GlobalStates.barCards = GlobalStates.barCards.concat([root])
    Component.onDestruction: GlobalStates.barCards = GlobalStates.barCards.filter(card => card !== root)
}
