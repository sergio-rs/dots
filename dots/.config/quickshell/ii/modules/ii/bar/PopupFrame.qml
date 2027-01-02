import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Wayland

// The fork's bar popup: one popup open at a time (GlobalStates.barPopups),
// pinning, its entrance and its styles. Every bar popup uses it, end-4's restyled ones included.
LazyLoader {
    id: root

    property Item hoverTarget
    default property Item contentItem
    property real popupBackgroundMargin: 0
    // Pinned (a left click on its widget: togglePin) it stays open without the pointer on it, takes
    // the keyboard, and a click outside it, Escape, another bar popup or a panel opening sends
    // `dismissed`, which unpins it, as the sidebars close.
    // Card: sections in inset groups. Compact: a dense list. Glance: the popup's main figure, large.
    enum Style { Card, Compact, Glance }
    property int style: PopupFrame.Card
    // The popup's key in fork.json's bar.popupStyle (ForkConfig), which can override `style`.
    property string name
    readonly property int resolvedStyle: PopupStyle.resolve(root.name, root.style)

    property bool pinned: false
    property bool focusable: root.pinned
    signal dismissed()
    onDismissed: root.pinned = false
    // While set, a click outside the popup sends outsidePressed instead of dismissed, and the popup stays
    // (a menu open in it closes; the popup stays pinned only if it was pinned before the menu opened).
    property bool keepOnOutsidePress: false
    signal outsidePressed()
    // The focus grab keeps the bar (its persistent windows) in itself while a popup has the keyboard, so a click
    // on the bar would reach the bar and never send outsidePressed. While set, the grab holds them no more.
    property list<var> heldPersistent: []
    function holdPersistent(hold) {
        if (hold === root.heldPersistent.length > 0)
            return;
        if (hold) {
            root.heldPersistent = GlobalFocusGrab.persistent;
            GlobalFocusGrab.persistent = [];
            return;
        }
        GlobalFocusGrab.persistent = [...root.heldPersistent.filter(w => w), ...GlobalFocusGrab.persistent.filter(w => !root.heldPersistent.includes(w))];
        root.heldPersistent = [];
    }
    onKeepOnOutsidePressChanged: root.holdPersistent(root.keepOnOutsidePress)
    // A click on its widget pins it; a second one closes it, and it stays closed until the pointer leaves.
    function togglePin() {
        if (root.pinned) {
            root.forceClose();
            return;
        }
        if (!root.active) {
            root.entrance = true;
            root.takeoverPopup = null;
        }
        root.cameFrom = null; // From its own pill, even while it's still leaving a card's place
        root.pinned = true;
    }
    // Pinned again on its way out (a click, a menu, a detail opened from another card), it comes back; unpinned with
    // nothing else holding it open, it fades out.
    onPinnedChanged: {
        if (root.pinned && root.leaving) {
            root.comeBack();
            root.claim();
        } else if (!root.pinned && !root.open) {
            root.fadeOut();
        }
    }

    // Whether the card grows out of its widget as it comes (a cold open), or crossfades in place (a warm switch from
    // another popup: the new card growing while the last one fades reads as the text jumping). Settled before the
    // window is made, never while it's up.
    property bool entrance: true

    // Whether the popup should be open right now, ignoring the closing grace period below.
    // True while hovering the trigger OR the popup's own content, so interactive popups
    // (e.g. a calendar with nav buttons) don't vanish while the cursor crosses the small
    // shadow/margin gap between the bar and the popup's actual hit-test region.
    // Read from the window rather than copied out of it: a window closed under the pointer never
    // reports the hover ending, so a copy stayed true and the popup ignored every later hover.
    readonly property bool popupHovered: root.item?.hovered ?? false
    // False for a popup its widget opens only by a tap on a row of another popup (the day's task board).
    property bool hoverOpens: true
    readonly property bool hovering: (root.hoverTarget?.containsMouse ?? false) || root.popupHovered
    // A panel up (a sidebar, the overview, the session screen, the region selector) closes every bar popup and
    // keeps them closed. Closed by a click or a panel under the pointer, a popup stays closed until the pointer
    // leaves it. A panel mapping takes the pointer from the bar and gives it back on the next move, which reads as
    // the pointer leaving and coming back, so as the panel goes, the popup under the pointer is held closed again.
    // Each panel that opens closes it, the second as the first: a popup pinned by a click while one panel is up
    // goes when the next one opens.
    readonly property int panelsUp: GlobalStates.panelsUp
    readonly property bool panelUp: root.panelsUp > 0
    property int panelsSeen: 0
    property bool suppressed: false
    onHoveringChanged: if (!root.hovering) root.suppressed = false
    onPanelsUpChanged: {
        if (root.panelsUp > root.panelsSeen) {
            if (root.leaving) { // Mid-switch: the card it was handing over to just closed, so it goes now
                root.leaveTimer.stop();
                root.leaving = false;
                root.hidden = false;
            }
            if (root.active)
                root.forceClose();
        }
        root.panelsSeen = root.panelsUp;
        root.suppressed = root.hovering;
    }
    readonly property bool wantsOpen: root.hoverOpens && root.hovering && !root.suppressed && !root.panelUp

    // The real backing state for `active`, only cleared after a short delay so a brief gap
    // in hover (e.g. crossing that margin) doesn't immediately tear the popup down.
    property bool open: false
    active: root.open || root.pinned || root.leaving

    // A warm switch crossfades in place: this card fades in at its own place and size once it is first
    // drawn, while takeoverPopup, the last one, fades out (covered). Nothing moves or resizes between them.
    property PopupFrame takeoverPopup: null

    // Content that changes while the popup is open (a part arriving, another day picked): the card
    // eases to its new height (Tokens.motion.resize), and a PopupSection that
    // appears fades in, rather than the card jumping a row's height in one frame. On the top bar only,
    // where the card grows down from a fixed top.
    property bool animateChanges: false
    property bool changesAtOnce: false // For now it takes the height at once, as its content does (an action from the keyboard)
    // A page of its own open in the card (a "See all"): Escape asks to go back to it (backRequested) rather than close
    property bool canGoBack: false
    signal backRequested()
    // The card that opened this one in its place (a row's detail: the day's task board): it heads
    // this one with the way back to it (PopupBackHeading) and the view's name (title), and Escape and the mouse's back
    // button go there. Opened from its own pill, it has nowhere to go back to and shows none.
    property PopupFrame cameFrom: null
    property string title
    readonly property bool headed: root.cameFrom !== null
    // It stays through a See all page in the card, where it goes back to the list first (back): entering a page
    // moves neither it nor what is under it
    readonly property bool showsHeading: root.headed
    readonly property real headingRoom: root.showsHeading ? (root.item?.headingHeight ?? 0) + (root.item?.headingGap ?? 0) : 0
    function openFrom(from) {
        root.takeoverPopup = from;
        root.cameFrom = from;
        root.entrance = false;
        root.pinned = true;
    }
    // The card up, not one another card is taking the place of, which stays until that one has drawn
    readonly property bool isCurrent: GlobalStates.activeBarPopup === root && !root.leaving
    property PageStep detailStep: PageStep {
        trail: GlobalStates.cardPages
        outermost: true
        open: root.headed && root.isCurrent
        place: root.cameFrom
        back: () => root.goBack()
        reopen: from => root.openFrom(from)
    }
    function goBack() {
        const from = root.cameFrom;
        if (!from)
            return;
        from.takeoverPopup = root;
        from.entrance = false;
        from.pinned = true;
    }
    // Escape and the arrow: a page in the card first, then the card it came from. The mouse's back button takes the
    // same steps by the cards' trail
    function back(closes) {
        if (root.canGoBack)
            root.backRequested();
        else if (root.headed)
            root.detailStep.leave(false);
        else if (closes) {
            const keys = GlobalStates.keysOf(root.QsWindow?.window);
            keys?.takeBack();
            root.forceClose(keys !== null); // At once, as what the keys do
        }
    }
    // Opened from the bar's keys (BarKeys): it is there at once, with the keys on its first control, or on the card itself
    // where it has none
    readonly property bool fromKeys: root.focusable && GlobalStates.keysOf(root.QsWindow?.window) !== null
    property bool instant: root.fromKeys
    function focusFirst() {
        const own = root.item.ownItem; // Not the content it is fading out as it takes another card's place
        if (KeyNav.within(own.nextItemInFocusChain(true), own))
            KeyNav.tabOn(own, true);
        else
            KeyNav.focus(root.item.keyItem);
    }
    // The most height a card's content can take and still fit on the screen beside the bar, 0 until the bar's window
    // is known: a card that can outgrow it (a long list) scrolls inside it.
    readonly property var barScreen: root.QsWindow?.window?.screen ?? null // Its bar's screen
    readonly property real maxContentHeight: {
        const screen = root.QsWindow?.window?.screen;
        if (!screen)
            return 0;
        // A window's gap under the bar and above the screen's other edge, as a tiled window's 
        return screen.height - Appearance.sizes.barReservedHeight - 2 * Appearance.sizes.hyprlandGapsOut
            - 2 * Appearance.sizes.popupMargin - root.headingRoom;
    }
    // A card that opens in another's place (a row's detail, the way back) comes up under the pointer that asked for
    // it, and the second press of a double click would land on whatever it put there: a pull request, opened in the
    // browser; the weather's row, straight back in. So it takes no press that begins within a double click's time of
    // the last one on the card it replaced. One that replaced a card nobody had just pressed (from its pill, a hover
    // along the bar, Escape) takes them all.
    property real pressedAt: 0
    property Timer deaf: Timer {}
    // Taken over: still shown, under the card that took over, until that card has drawn its first
    // frame (covered), so no frame goes empty; then hidden, fading out as that card fades in, and its
    // window goes once the fade is done, so Hyprland's exit (layersOut) plays on nothing.
    property bool leaving: false
    property bool hidden: false
    property Timer leaveTimer: Timer {
        interval: 300 // In case nothing covers it: it fades out then, rather than going whole in one frame
        onTriggered: {
            if (root.leaving && !root.hidden) {
                root.covered();
                return;
            }
            root.leaving = false;
            root.hidden = false;
        }
    }
    // Taken over while it held the focus grab, it holds it until the card that takes over is on screen and covers it
    // (or it stops leaving): that card's window has no surface before then, and Hyprland ends a grab left with none,
    // which closed every card as a click outside does (a pinned card's row opening its detail).
    property bool passesGrab: false
    onLeavingChanged: if (!root.leaving) root.passesGrab = false
    function handOff(now) {
        root.letGo = false;
        root.passesGrab = root.focusable;
        root.leaving = true;
        root.leaveTimer.interval = 300;
        root.leaveTimer.restart();
        root.forceClose();
        if (now)
            root.covered();
    }
    function covered() {
        if (!root.leaving)
            return;
        root.passesGrab = false;
        root.hidden = true;
        root.leaveTimer.interval = root.leaveMotion.duration + 60;
        root.leaveTimer.restart();
    }
    // False for a card its owner holds open by its own `active` (the tray's overflow), which goes when that lets go.
    property bool fadesOut: true
    property bool atOnce: false // While forceClose(true) runs
    // A card let go fades on the exit token, which Reduce motion keeps; one taken over keeps its crossfade's half.
    property bool letGo: false
    readonly property QtObject leaveMotion: root.letGo ? Tokens.motion.exit : Tokens.motion.popupSwitchExit
    // Let go with nothing taking over (the pointer gone, a second click, Escape, a panel), it fades out where it is
    // before its window goes.
    function fadeOut() {
        if (!root.item || root.leaving || root.atOnce || !root.fadesOut)
            return;
        root.letGo = true;
        root.leaving = true;
        root.covered();
    }
    // Asked for again on its way out: it turns round from where it is. Called once open or pinned again, so the
    // window stays.
    function comeBack() {
        root.reclaim(); // Its content lent to the card that took over, a moment ago
        root.leaveTimer.stop();
        root.hidden = false; // While letGo still says how it went, for the way back
        root.leaving = false;
        root.letGo = false;
    }

    // The bar auto-hides based on its own hover region, which doesn't extend into this
    // separate popup window. Tell it a popup is open so it doesn't hide out from under us
    // while the popup (anchored to the bar) is still visible.
    // A focusable one counts while it's shown, as its owner opens it, not hovering.
    readonly property bool counted: root.focusable ? root.active : root.open
    onCountedChanged: GlobalStates.openBarPopupCount += root.counted ? 1 : -1
    Component.onDestruction: {
        if (root.counted)
            GlobalStates.openBarPopupCount -= 1;
        GlobalStates.barPopups = GlobalStates.barPopups.filter(popup => popup !== root);
        root.holdPersistent(false);
    }

    // Keep bar popups mutually exclusive. Tied to `active` (not `open`/`wantsOpen`) since
    // `active` is what a consumer might override externally (e.g. SysTray's overflow menu,
    // which is click-toggled, not hover-driven) - only a popup that's genuinely visible should
    // participate in this, never one merely being hovered without actually opening.
    // The last card stays whole until this one has drawn (its window's first frame covers it then: takeoverPopup), so
    // no frame shows neither; one already drawn covers it at once. A last card that never drew (passed over on a quick
    // sweep) goes at once, unseen, and the card it was waiting to cover waits for this one instead.
    function claim() {
        const previous = GlobalStates.activeBarPopup;
        GlobalStates.activeBarPopup = root;
        if (!previous || previous === root)
            return;
        // Never longer than the double click's time, should the clock have stepped back since that press
        const rest = Math.min(previous.pressedAt - Date.now(), 0) + Qt.styleHints.mouseDoubleClickInterval;
        if (rest > 0) {
            root.deaf.interval = rest;
            root.deaf.restart();
        }
        if (root.item?.shown === true) {
            previous.handOff(true);
            return;
        }
        const under = previous.item?.shown === true ? previous : previous.takeoverPopup;
        if (under !== previous) {
            previous.takeoverPopup = null;
            previous.handOff(true);
        } else {
            previous.handOff(false);
        }
        root.takeoverPopup = under !== root && under?.leaving ? under : null;
        root.takeoverPopup?.leaveTimer.restart();
    }
    onActiveChanged: {
        if (root.active) {
            root.claim();
        } else {
            root.cameFrom = null; // Gone, it opens next from its pill, or from a card that says so again
            if (GlobalStates.activeBarPopup === root) {
                GlobalStates.activeBarPopup = null;
                GlobalStates.barPopupClosedAt = Date.now();
            }
        }
    }

    // Closes it, fading out; `now` for a card left for an action that mustn't see it, as a capture of the screen.
    function forceClose(now) {
        root.atOnce = now === true;
        closeTimer.stop();
        root.fadeOut();
        root.open = false;
        root.suppressed = root.hovering;
        root.dismissed();
        if (root.atOnce && root.letGo)
            root.comeBack();
        root.atOnce = false;
    }

    onWantsOpenChanged: updateOpenState()
    property Connections barHover: Connections { // Named, as the default property takes only the content
        target: GlobalStates
        function onHoveredBarChanged() {
            if (GlobalStates.hoveredBar !== root.hoverTarget?.QsWindow?.window && root.open && !root.wantsOpen)
                root.closeTimer.restart(); // Off the bar: it goes after the usual delay
        }
    }
    Component.onCompleted: {
        GlobalStates.barPopups = GlobalStates.barPopups.concat([root]);
        root.park();
        root.updateOpenState();
    }

    // A pointer sweeping across the bar opens nothing: a popup opens once the pointer has rested
    // on its widget (openTimer), except while bar popups are warm, one open or one closed within
    // the last 300 ms, when moving to the next widget switches at once.
    function updateOpenState() {
        if (!root.wantsOpen) {
            root.openTimer.stop();
            root.closeTimer.restart();
            return;
        }
        root.closeTimer.stop();
        if (root.open) return;
        if (root.leaving) { // Back before its window went: it shows again where it is
            root.open = true;
            root.comeBack();
            root.claim();
            return;
        }
        if (GlobalStates.activeBarPopup !== null || Date.now() - GlobalStates.barPopupClosedAt < 300) {
            const previous = GlobalStates.activeBarPopup;
            root.takeoverPopup = previous && previous !== root ? previous : null;
            root.entrance = false;
            root.open = true;
        } else {
            root.openTimer.restart();
        }
    }

    property Timer openTimer: Timer {
        interval: 150
        onTriggered: root.openRested()
    }
    // Opens cold, the pointer having rested on its widget: this timer's time, or BarCard's while the card was made
    function openRested() {
        root.openTimer.stop();
        root.entrance = true;
        root.takeoverPopup = null;
        root.open = root.wantsOpen;
    }

    // How long the pointer can be off its widget and the popup before it closes.
    readonly property int closeDelay: 200
    // Unpinned, it stays while the pointer is on it and closes once the pointer has been off it for closeDelay,
    // as a popup opened by hovering does.
    function unpin() {
        if (!root.pinned)
            return;
        root.open = true;
        root.pinned = false;
        root.updateOpenState();
    }

    // Declared via a named property (not a bare child) because this component overrides
    // `default property` to `contentItem`, which only accepts Items.
    property Timer closeTimer: Timer {
        interval: root.closeDelay
        onTriggered: {
            if (root.open && !root.pinned && GlobalStates.activeBarPopup === root && GlobalStates.hoveredBar !== null
                    && GlobalStates.hoveredBar === root.hoverTarget?.QsWindow?.window)
                return; // On its way along the bar to the next widget: it stays until another takes over or the pointer leaves the bar
            if (root.open && !root.pinned)
                root.fadeOut();
            root.open = false;
        }
    }

    // Closed, the content waits here, unseen, in the bar's window: a layout outside any window is
    // never laid out, so a wrapping line would report a stale height, and the popup would map at
    // that size and grow a frame later.
    property Item parking: Item {
        parent: root.hoverTarget
        visible: false
        readonly property int popupStyle: root.resolvedStyle
    }
    onItemChanged: root.park()
    function park() {
        if (!root.item && root.contentItem && root.contentItem.parent?.objectName !== "lentLayer")
            root.contentItem.parent = root.parking;
    }
    // Its content back from a card it was lent to (below): into its own card if it has one, else parked.
    function reclaim() {
        if (!root.contentItem || root.contentItem.parent?.objectName !== "lentLayer")
            return;
        if (root.item)
            root.item.takeContent();
        else
            root.contentItem.parent = root.parking;
    }
    // Taken over by a card that started where it was, with its content (a switch along the bar): it goes at once,
    // unseen under that card.
    function vanish() {
        if (!root.leaving || root.open || root.pinned)
            return;
        root.leaveTimer.stop();
        root.letGo = false;
        root.hidden = false;
        root.leaving = false;
    }

    component: PanelWindow {
        id: popupWindow
        color: "transparent"
        readonly property alias hovered: popupHover.hovered
        readonly property alias keyItem: card
        readonly property alias ownItem: ownLayer
        readonly property bool takesKeys: root.fromKeys && popupWindow.shown && root.isCurrent
        onTakesKeysChanged: {
            if (!popupWindow.takesKeys)
                return;
            GlobalStates.barKeys.lend("card", root.hoverTarget);
            root.focusFirst();
        }

        anchors.left: true
        anchors.right: true
        anchors.top: !Config.options.bar.bottom
        anchors.bottom: Config.options.bar.bottom

        Component.onCompleted: {
            DemoProbe.add("quickshell:popupSwitch", popupWindow); // One card is up at a time
            popupWindow.cardHeight = popupBackground.implicitHeight;
            popupWindow.holdTakeoverHeight();
            // Content still lent to another card (it was on its way out there) comes back as this one shows
            popupWindow.ownsContent = root.contentItem?.parent?.objectName !== "lentLayer";
            GlobalFocusGrab.addUngrabbed(popupWindow); // As well: it is out of the grab before the launcher looks who had the keyboard
            if (popupWindow.grabbing)
                GlobalFocusGrab.addDismissable(popupWindow);
        }
        // Once its first frame is up: the last popup, under it, can go.
        property bool shown: false
        FrameAnimation {
            running: !popupWindow.shown && popupWindow.backingWindowVisible
            onTriggered: {
                if (currentFrame < 2) // One drawn and on screen
                    return;
                const from = root.takeoverPopup;
                if (from?.item?.shown && from.leaving && !from.hidden && from.item.framesBegun < 1)
                    return; // Its content stays in it until it has the picture to show in its place
                if (!root.entrance && from?.item?.shown && from.item.carriable && from.leaving
                        && !from.hidden && !root.leaving && GlobalStates.activeBarPopup === root && from.barScreen === root.barScreen)
                    popupWindow.carry(from);
                popupWindow.ownsContent = true;
                popupWindow.shown = true;
                if (!popupWindow.carried)
                    from?.covered();
            }
        }

        // The frames this window itself has begun since it was taken over (lentPicture) or took over (carry). A
        // FrameAnimation ticks whichever window draws, so with the shell busy, as it is making a card, its count ran
        // ahead of them and a frame showed an empty card
        property int framesBegun: 0
        Connections {
            target: popupBackground.Window.window
            enabled: lentPicture.visible || popupWindow.vanishing !== null
            function onAfterAnimating() {
                popupWindow.framesBegun++;
            }
        }

        // A card switched to along the bar starts where the last one is, as big, with its
        // content, and moves and resizes to its own place (Tokens.motion.move) while that content fades out
        // (popupSwitchExit) and its own fades in (popupSwitchEnter), each shifting 30 px the way the card goes: one
        // card travelling along the bar, as a menu bar's, rather than one going and another coming. Its window spans
        // the bar's width, so neither moves nor resizes under a card that's up (hyprland-layer-resize-stretches);
        // only the card takes the pointer (mask).
        readonly property real slide: Tokens.motion.axisShift
        property bool carried: false
        property bool ownsContent: false // Until onCompleted: content lent to the card it takes over comes at its carry
        property real fromX
        property real fromWidth
        property real fromHeight
        property real travel: 1
        property real takeoverHeight: 0 // The tallest the card taken over can be, held from before this one maps
        function holdTakeoverHeight() {
            const from = root.takeoverPopup?.item;
            if (!popupWindow.shown && from && root.takeoverPopup.barScreen === root.barScreen)
                popupWindow.takeoverHeight = Math.max(from.cardBackground.height, from.ownHeight);
        }
        Connections {
            target: root
            function onTakeoverPopupChanged() {
                popupWindow.holdTakeoverHeight();
            }
        }
        readonly property Item cardBackground: popupBackground
        // Carried from or to only once it has grown in, with its content fitting the card (a longer one scrolls, and a
        // carry would lose its edge fade and clip). Else the next card crossfades in its own place
        readonly property bool carriable: card.opacity === 1 && grow.xScale === 1 && !cardScroll.overflows
        // Taken over: it stops where it is, under the card that takes it over, until it goes
        function hold() {
            travelAnimation.stop();
            resize.stop();
            if (popupWindow.vanishing) {
                popupWindow.vanishing.vanish();
                popupWindow.vanishing = null;
                popupWindow.carried = false;
            }
        }
        readonly property real ownHeight: popupWindow.easesChanges ? popupWindow.cardHeight : popupBackground.implicitHeight
        // A whole pixel: half the difference of a widget and a card of odd and even widths put the card, and every line
        // of text in it, between two pixels
        readonly property real homeX: Math.round(popupWindow.homeLeft + Appearance.sizes.elevationMargin)
        // What this card shows, its own content and any it is still fading out, as another card takes it over
        function layers() {
            const result = [];
            if (root.contentItem?.parent === cardScroll.contentItem)
                result.push({ content: root.contentItem, owner: root, x: 0, y: cardScroll.y - cardScroll.contentY, width: cardScroll.contentItem.width,
                    height: cardScroll.contentItem.height, opacity: ownLayer.opacity, shift: ownLayer.shift,
                    heading: root.showsHeading ? root.title : "" });
            for (const layer of lentLayers.children)
                if (layer.content?.parent === layer)
                    result.push({ content: layer.content, owner: layer.owner, x: layer.baseX, y: layer.y, width: layer.width,
                        height: layer.height, opacity: layer.opacity, shift: layer.shift, heading: layer.heading });
            return result;
        }
        function carry(from) {
            from.item.hold();
            const fromCard = from.item.cardBackground;
            popupWindow.fromX = fromCard.x;
            popupWindow.fromWidth = fromCard.width;
            popupWindow.fromHeight = fromCard.height;
            // Into a card's detail its content comes from the right and back from it from the left, as a page's does
            // (SharedAxisPages); along the bar, the way the card goes
            const way = root.cameFrom === from ? 1 : from.cameFrom === root ? -1
                : popupWindow.homeX + popupBackground.implicitWidth / 2 >= fromCard.x + fromCard.width / 2 ? 1 : -1;
            let own = null;
            popupWindow.way = way;
            for (const layer of from.item.layers()) {
                if (layer.content === root.contentItem) {
                    own = layer;
                    continue;
                }
                const lent = lentLayer.createObject(lentLayers, { owner: layer.owner, content: layer.content, baseX: layer.x,
                    y: layer.y, width: layer.width, height: layer.height, opacity: layer.opacity, shift: layer.shift,
                    heading: layer.heading });
                layer.content.parent = lent;
            }
            popupWindow.carried = true;
            ownFade.from = own ? own.opacity : 0;
            ownSlide.from = own ? own.shift : way * popupWindow.slide;
            ownLayer.opacity = ownFade.from;
            // Clear, it waits in its own place and steps aside only as it sets off (ownSlide): the card's edge cuts
            // what is past it, and a click there on the card's first frame went nowhere
            ownLayer.shift = own ? own.shift : 0;
            popupWindow.travel = 0;
            popupWindow.framesBegun = 0;
            popupWindow.vanishing = from;
        }
        function takeContent() {
            popupWindow.ownsContent = true;
            root.contentItem.parent = cardScroll.contentItem;
        }
        NumberAnimation {
            id: travelAnimation
            target: popupWindow
            property: "travel"
            to: 1
            duration: Tokens.motion.move.duration
            easing.type: Tokens.motion.move.type
            easing.bezierCurve: Tokens.motion.move.bezierCurve
        }
        NumberAnimation {
            id: ownFade
            target: ownLayer
            property: "opacity"
            to: 1
            duration: Tokens.motion.popupSwitchEnter.duration
            easing.type: Tokens.motion.popupSwitchEnter.type
            easing.bezierCurve: Tokens.motion.popupSwitchEnter.bezierCurve
        }
        NumberAnimation {
            id: ownSlide
            target: ownLayer
            property: "shift"
            to: 0
            duration: Tokens.motion.move.duration
            easing.type: Tokens.motion.move.type
            easing.bezierCurve: Tokens.motion.move.bezierCurve
        }
        // This card covers the last one exactly, with its content, for two frames: then the last goes, and this one sets
        // off. So no frame shows neither, and none shows the last one emptied of its content beside this one.
        property PopupFrame vanishing: null
        property int way: 1
        FrameAnimation {
            running: popupWindow.vanishing !== null
            onTriggered: {
                if (popupWindow.framesBegun < 2) // The second begins once the first is on screen
                    return;
                popupWindow.vanishing.vanish();
                popupWindow.vanishing = null;
                popupWindow.carried = false; // Its come-back crossfade is back, should it be taken over and come back
                for (const layer of lentLayers.children)
                    if (layer.objectName === "lentLayer")
                        layer.leave(-popupWindow.way * popupWindow.slide);
                ownFade.restart();
                ownSlide.restart();
                travelAnimation.restart();
            }
        }
        Component.onDestruction: {
            popupWindow.vanishing?.covered(); // Gone before the last one went: it fades out as without a carry
            GlobalFocusGrab.removeDismissable(popupWindow);
            for (const layer of lentLayers.children)
                if (layer.content?.parent === layer)
                    layer.owner.reclaim();
        }
        component LentLayer: Item {
            id: lent
            objectName: "lentLayer"
            property PopupFrame owner
            property Item content
            property real baseX
            property real shift
            property string heading // A detail's way back, which goes with its content
            x: lent.baseX + lent.shift
            PopupBackHeading {
                visible: lent.heading !== ""
                x: popupBackground.margin
                y: popupBackground.margin - lent.y
                width: lent.width - 2 * popupBackground.margin
                label: lent.heading
            }
            function leave(to) {
                lentSlide.to = to;
                lentSlide.restart();
                lentFade.restart();
            }
            NumberAnimation {
                id: lentFade
                target: lent
                property: "opacity"
                to: 0
                duration: Tokens.motion.popupSwitchExit.duration
                easing.type: Tokens.motion.popupSwitchExit.type
                easing.bezierCurve: Tokens.motion.popupSwitchExit.bezierCurve
                onFinished: {
                    if (lent.content?.parent === lent)
                        lent.owner.reclaim();
                    lent.destroy();
                }
            }
            NumberAnimation {
                id: lentSlide
                target: lent
                property: "shift"
                duration: Tokens.motion.move.duration
                easing.type: Tokens.motion.move.type
                easing.bezierCurve: Tokens.motion.move.bezierCurve
            }
        }
        Component {
            id: lentLayer
            LentLayer {}
        }
        // The card's height while animateChanges eases it; the window keeps the tallest height the card has had
        // while shown, so it grows at most once a change, not every frame, even while the content eases its own height
        // (a Home section folding) and the card follows it frame by frame, and never shrinks under a card that's up:
        // Hyprland draws a shown layer's last frame stretched over its new size, which squashed a card folding a long
        // list for a frame. The mask keeps the pointer to the card.
        readonly property real headingHeight: backHeading.implicitHeight // The way back's, over a detail (headingRoom)
        readonly property Item headingButton: backHeading.button // What a page opened in the detail gives the keyboard
        readonly property real headingGap: backHeading.gapBelow
        readonly property bool easesChanges: root.animateChanges && !Config.options.bar.bottom
        property real cardHeight
        property real heldHeight
        Connections {
            target: popupBackground
            enabled: popupWindow.easesChanges
            function onImplicitHeightChanged() {
                if (popupWindow.shown)
                    popupWindow.heldHeight = Math.max(popupWindow.heldHeight, popupWindow.cardHeight, popupBackground.implicitHeight);
                if (!popupWindow.shown || root.changesAtOnce) {
                    resize.stop();
                    popupWindow.cardHeight = popupBackground.implicitHeight;
                    return;
                }
                resize.from = popupWindow.cardHeight;
                resize.to = popupBackground.implicitHeight;
                resize.restart();
            }
        }
        NumberAnimation {
            id: resize
            target: popupWindow
            property: "cardHeight"
            duration: Tokens.motion.resize.duration
            easing.type: Tokens.motion.resize.type
            easing.bezierCurve: Tokens.motion.resize.bezierCurve
        }

        implicitWidth: root.barScreen?.width ?? 0
        implicitHeight: Math.max(popupBackground.implicitHeight, popupWindow.heldHeight, popupWindow.takeoverHeight)
            + Appearance.sizes.elevationMargin * 2 + root.popupBackgroundMargin

        // The card's own place and size, not `item: popupBackground`: a Region maps its item through the card's
        // grow (95% on a cold open) and is rebuilt only when the item's own geometry changes, never as the grow
        // ends, so the card's last 5% from its widget (a tall card's bottom row) took no pointer.
        mask: Region {
            x: popupBackground.x
            y: popupBackground.y
            width: Math.ceil(popupBackground.width) // Whole pixels, and never short of the card
            height: Math.ceil(popupBackground.height)
        }

        // Never assign exclusiveZone here: Quickshell resets exclusionMode to Normal as soon as
        // exclusiveZone is assigned (even to 0), which would make this popup respect other
        // panels' (e.g. a pinned sidebar's) exclusive zones and shift its anchor origin off the
        // real screen edge, landing the popup in the wrong spot. This popup never needs to
        // reserve its own space, so exclusiveZone should simply never be touched.
        exclusionMode: ExclusionMode.Ignore
        // The card's edge as far from the bar as a tiled window's and a sidebar's, the window's shadow margin above it
        readonly property real barGap: Appearance.sizes.barReservedHeight + Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin
        readonly property real homeLeft: {
            const centered = root.QsWindow?.mapFromItem(
                root.hoverTarget,
                (root.hoverTarget.width - popupBackground.implicitWidth) / 2, 0
            ).x;
            const screenWidth = root.QsWindow?.window?.screen?.width;
            if (screenWidth === undefined) return centered;
            // A card under a widget near the screen's edge keeps a tiled window's gap from it (the window's
            // shadow margin reaching past the edge); one in the middle stays centred under its widget
            return Math.max(
                Appearance.sizes.hyprlandGapsOut - Appearance.sizes.elevationMargin,
                Math.min(centered, screenWidth - popupBackground.implicitWidth - Appearance.sizes.elevationMargin - Appearance.sizes.hyprlandGapsOut)
            );
        }
        margins {
            top: popupWindow.barGap
            bottom: popupWindow.barGap
        }
        // Hyprland doesn't animate quickshell:popupSwitch (hypr/custom/rules.lua): the card comes and goes by itself.
        WlrLayershell.namespace: "quickshell:popupSwitch"
        WlrLayershell.layer: WlrLayer.Overlay
        // Without this, the surface never accepts keyboard input at all - clicks on things
        // inside it work, but a focused TextField never receives typed keys. OnDemand (used by
        // every other focusable panel in this codebase, e.g. the sidebars) only takes focus when
        // something inside actually requests it, so it doesn't steal focus from other windows.
        // Only while the cursor is on the popup, though: Hyprland hands the pointer to any layer
        // that maps with keyboard interactivity, wherever the cursor is. A popup opened by hovering
        // its bar widget would take the pointer from the bar the moment it mapped, the bar would
        // see the hover end and close it, and the bar would get the pointer back and reopen it -
        // forever, for as long as the cursor stayed still on the widget.
        // A focusable one doesn't close on hover, so it can have the keyboard all the time it's open.
        // Closed with a panel up, whatever closed it, it keeps it until its fade ends: Hyprland still has it down as the
        // last thing focused, and as its window goes, if that no longer takes the keyboard, looks for something else to
        // focus and ends the panel's focus grab, which closed a sidebar at once, as a click outside does. With no panel
        // up, it has it only while the pointer is on it, on its way out too. Closed back to the bar's keys (BarKeys), it
        // keeps it too: with no window under it, that search would end the bar's grab.
        WlrLayershell.keyboardFocus: root.focusable || root.popupHovered || root.letGo && root.panelUp || !root.active && GlobalStates.barKeys ? WlrKeyboardFocus.OnDemand : WlrKeyboardFocus.None

        readonly property bool grabbing: root.focusable || root.passesGrab
        onGrabbingChanged: popupWindow.grabbing ? GlobalFocusGrab.addDismissable(popupWindow) : GlobalFocusGrab.removeDismissable(popupWindow)
        Connections {
            target: GlobalFocusGrab
            enabled: root.focusable
            function onDismissed() {
                if (!root.keepOnOutsidePress) {
                    root.dismissed();
                    return;
                }
                root.outsidePressed();
                Qt.callLater(() => {
                    if (popupWindow?.grabbing)
                        GlobalFocusGrab.addDismissable(popupWindow);
                });
            }
        }

        Item {
            id: card
            objectName: "popupCard"
            anchors.fill: parent
            focus: true
            Keys.onEscapePressed: root.back(true)
            // What had the focus has gone (a button whose work is done): the card takes it, so Escape and Tab go on
            readonly property bool astray: card.Window.active && card.Window.activeFocusItem === card.Window.contentItem
            onAstrayChanged: if (card.astray) card.forceActiveFocus()
            readonly property PageTrail pageTrail: root.isCurrent ? GlobalStates.cardPages : null
            PageButtons {
                trail: GlobalStates.cardPages
            }
            PointerWatch { // A press says the pointer drives again: the keyboard's focus ring goes
                onPressed: root.pressedAt = Date.now()
            }

            // Where its widget is, in this window, pulled onto the card's nearest edge (the window spans the bar, so
            // the card's own): a cold open grows from there.
            readonly property point origin: {
                const widget = root.QsWindow?.mapFromItem(root.hoverTarget, root.hoverTarget.width / 2, root.hoverTarget.height / 2) ?? Qt.point(0, 0);
                return Qt.point(Math.max(popupBackground.x, Math.min(widget.x, popupBackground.x + popupBackground.width)),
                    popupWindow.anchors.top ? popupBackground.y : popupBackground.y + popupBackground.height);
            }
            transform: Scale {
                id: grow
                origin.x: card.origin.x
                origin.y: card.origin.y
            }
            // A cold open waits unseen for its first frame, then grows out of its widget from 95% as it fades in. A
            // warm switch waits the same way, then fades in (popupSwitchEnter) while the card it took over fades out
            // (popupSwitchExit). Let go, it fades out (leaveMotion), finishing its grow if it was still growing, and
            // comes back on a cold open's timing.
            states: [
                State {
                    name: "gone"
                    when: root.hidden
                    PropertyChanges { target: card; opacity: 0 }
                },
                State {
                    name: "growing"
                    when: root.entrance && !popupWindow.shown
                    PropertyChanges { target: card; opacity: 0 }
                    PropertyChanges { target: grow; xScale: 0.95; yScale: 0.95 }
                },
                State {
                    name: "waiting"
                    when: !root.entrance && !popupWindow.shown
                    PropertyChanges { target: card; opacity: 0 }
                }
            ]
            transitions: [
                Transition {
                    from: "growing"
                    to: ""
                    enabled: !root.instant
                    NumberAnimation {
                        target: card
                        property: "opacity"
                        duration: Tokens.motion.standard.defaultEffects.duration
                        easing.type: Tokens.motion.standard.defaultEffects.type
                        easing.bezierCurve: Tokens.motion.standard.defaultEffects.bezierCurve
                    }
                    NumberAnimation {
                        target: grow
                        properties: "xScale,yScale"
                        duration: Tokens.motion.enter.duration
                        easing.type: Tokens.motion.enter.type
                        easing.bezierCurve: Tokens.motion.enter.bezierCurve
                    }
                },
                Transition { // A card let go coming back, on a cold open's timing; one taken over crossfades, below
                    from: "gone"
                    to: ""
                    enabled: root.letGo
                    NumberAnimation {
                        target: card
                        property: "opacity"
                        duration: Tokens.motion.standard.defaultEffects.duration
                        easing.type: Tokens.motion.standard.defaultEffects.type
                        easing.bezierCurve: Tokens.motion.standard.defaultEffects.bezierCurve
                    }
                    NumberAnimation {
                        target: grow
                        properties: "xScale,yScale"
                        duration: Tokens.motion.enter.duration
                        easing.type: Tokens.motion.enter.type
                        easing.bezierCurve: Tokens.motion.enter.bezierCurve
                    }
                },
                Transition {
                    to: ""
                    enabled: !popupWindow.carried && !root.instant // Carried, it is the last card at once, its content fading in
                    NumberAnimation {
                        property: "opacity"
                        duration: Tokens.motion.popupSwitchEnter.duration
                        easing.type: Tokens.motion.popupSwitchEnter.type
                        easing.bezierCurve: Tokens.motion.popupSwitchEnter.bezierCurve
                    }
                },
                Transition {
                    to: "gone"
                    NumberAnimation {
                        target: card
                        property: "opacity"
                        duration: root.leaveMotion.duration
                        easing.type: root.leaveMotion.type
                        easing.bezierCurve: root.leaveMotion.bezierCurve
                    }
                    NumberAnimation {
                        target: grow
                        properties: "xScale,yScale"
                        duration: root.leaveMotion.duration
                        easing.type: root.leaveMotion.type
                        easing.bezierCurve: root.leaveMotion.bezierCurve
                    }
                }
            ]

            StyledRectangularShadow {
                target: popupBackground
            }

            Rectangle {
                id: popupBackground
                objectName: "popupBackground" // What bin/dots demo capture finds as the card
                readonly property int popupStyle: root.resolvedStyle
                readonly property bool panelInsetsContent: true // PopupStyle.insetsContent
                // On screen: what appears in it now arrived after it (PopupStyle.settled).
                readonly property bool popupSettled: popupWindow.easesChanges && popupWindow.shown
                readonly property real margin: Appearance.sizes.popupMargin
                x: popupWindow.fromX + (popupWindow.homeX - popupWindow.fromX) * popupWindow.travel
                y: popupWindow.anchors.top ? Appearance.sizes.elevationMargin : popupWindow.height - Appearance.sizes.elevationMargin - height
                width: popupWindow.fromWidth + (implicitWidth - popupWindow.fromWidth) * popupWindow.travel
                height: popupWindow.fromHeight + (popupWindow.ownHeight - popupWindow.fromHeight) * popupWindow.travel
                // As wide as its content is, not as wide as its content asks to be: a card that gives its column a width
                // (Appearance.sizes.popupColumnWidth) keeps it whatever its texts say, and they elide in it. A column
                // with no width of its own is as wide as it asks, and so as its widest text.
                implicitWidth: Math.max(root.contentItem.width, root.showsHeading ? backHeading.implicitWidth : 0) + margin * 2
                // Never taller than its own screen leaves under the bar: past that its content scrolls (cardScroll)
                readonly property real fullHeight: root.contentItem.implicitHeight + margin * 2 + root.headingRoom
                implicitHeight: root.maxContentHeight > 0 ? Math.min(fullHeight, root.maxContentHeight + margin * 2 + root.headingRoom) : fullHeight
                clip: resize.running || travelAnimation.running || ownSlide.running || lentLayers.children.length > 0
                color: Tokens.color.surfaceContainer
                radius: Tokens.shape.extraLarge // The Pixel's surfaces' (the shade's cards, a dialog), M3's extra large

                Item { // Content the card is fading out as it takes over from another, under its own
                    id: lentLayers
                    anchors.fill: parent
                }
                MouseArea { // That content takes no click or hover
                    anchors.fill: parent
                    visible: lentLayers.children.length > 0
                    hoverEnabled: true
                    acceptedButtons: Qt.AllButtons
                }
                // Its own content, at the size the card will have, as the card around it travels or eases its height
                // (animateChanges) and clips it: the content is in its final place from the first frame of a resize,
                // however it is anchored. At the card's eased height, content centred in it sat half the change too
                // high and slid back.
                Item {
                    id: ownLayer
                    objectName: "cardContent"
                    property real shift: 0
                    x: ownLayer.shift
                    width: popupBackground.implicitWidth
                    height: popupBackground.implicitHeight
                    PopupBackHeading { // A detail's, coming and going with its content
                        id: backHeading
                        objectName: "backHeading"
                        visible: root.showsHeading
                        x: popupBackground.margin
                        y: popupBackground.margin
                        width: ownLayer.width - 2 * popupBackground.margin
                        label: root.title
                        onBack: root.back(false)
                    }
                    PopupFlickable { // Under the way back, when there is one: the content keeps its own margins
                        id: cardScroll
                        objectName: "cardScroll"
                        readonly property bool overflows: popupBackground.fullHeight - popupBackground.implicitHeight > 0.5
                        anchors.fill: parent
                        anchors.topMargin: root.headingRoom
                        contentWidth: width
                        contentHeight: cardScroll.overflows ? popupBackground.fullHeight - root.headingRoom : height
                        interactive: cardScroll.overflows
                        clip: cardScroll.overflows // Only then, so what fits draws as it did, nothing cut at the card's edge
                        layer.enabled: cardScroll.overflows
                    }
                }
                // Its content as it was last drawn, while another card has it (a carry): that card draws it a frame or
                // more after it leaves this one, and this one stays under it until then, so it would show emptied
                ShaderEffectSource {
                    id: lentPicture
                    objectName: "lentPicture"
                    anchors.fill: ownLayer
                    sourceItem: ownLayer
                    opacity: ownLayer.opacity // A picture is drawn whole, whatever its source's own
                    visible: root.leaving && !root.hidden
                    hideSource: visible
                    live: root.contentItem?.parent?.objectName !== "lentLayer"
                    onVisibleChanged: popupWindow.framesBegun = 0
                }
                Binding {
                    target: root.contentItem
                    property: "parent"
                    value: cardScroll.contentItem
                    when: popupWindow.ownsContent
                    restoreMode: Binding.RestoreNone // Closed, park() has put it back in the bar's window
                }
                MouseArea { // On its way out, or for the rest of the double click that opened it, its content takes no click, looking as it did
                    anchors.fill: parent
                    visible: root.hidden || root.deaf.running // Not just disabled: a disabled MouseArea still shows its arrow over the buttons under it
                    acceptedButtons: Qt.AllButtons
                }

                border.width: 1
                border.color: Tokens.color.cardEdge

                HoverHandler { // A card let go comes back with the pointer on it; one taken over doesn't
                    id: popupHover
                    enabled: !root.hidden || root.letGo
                }
            }
        }
    }
}
