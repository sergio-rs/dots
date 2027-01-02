import qs.modules.common
import qs.services
import QtQuick
import Quickshell
import Quickshell.Hyprland
import Quickshell.Io
pragma Singleton
pragma ComponentBehavior: Bound

Singleton {
    id: root
    property bool barOpen: true
    // Number of bar popups (PopupFrame) currently open, e.g. the clock's calendar. Used to
    // keep an auto-hiding bar visible while one of its own popups is still open below it.
    property int openBarPopupCount: 0
    // The PopupFrame (bar popup) currently considered "active", i.e. actually visible. Used to
    // make bar popups mutually exclusive: when a new one opens for real, it force-closes
    // whatever popup this still points to, instead of letting both linger simultaneously during
    // the old one's closing grace period (which briefly left two overlapping popup windows with
    // unstable stacking order when moving the mouse quickly between two adjacent bar widgets).
    property QtObject activeBarPopup: null
    // Every bar popup, held from JavaScript. A popup is a LazyLoader, and nothing on the JavaScript
    // side refers to it except through its content's `root`: left to itself the garbage collector
    // frees what its QML declares (functions, var and block-bodied properties) while the object
    // lives on, so the content's later `root.fn()` fails with "is not a function".
    property var barPopups: []
    // Every BarCard, a pill's card made or not, for the demo to open one by name (DemoProbe)
    property var barCards: []
    // The pages with a way back that are open (PageStep), in any panel, in the order they opened
    property var openPages: []
    // One trail for all the bar's cards, as a card's detail is another card in its place
    readonly property PageTrail cardPages: PageTrail {
        where: root.activeBarPopup
    }
    // How many panels are up: each closes the bar popups and keeps a hover from opening one (PopupFrame, BarCard)
    readonly property int panelsUp: [root.sidebarLeftOpen, root.sidebarRightOpen, root.overviewOpen, root.sessionOpen,
        root.regionSelectorOpen, root.wallpaperSelectorOpen, root.screenLocked].filter(up => up).length
    // When the last bar popup closed (ms since the epoch): for a short while after, hovering
    // another widget opens its popup at once, as while one is still open.
    property real barPopupClosedAt: 0
    // The bar window the pointer is on, if any: a card open from it stays while the pointer moves along it, between its
    // widgets, as a menu bar's menu does, and goes once the pointer leaves that bar (PopupFrame)
    property QtObject hoveredBar: null
    // The bar that has the keyboard, or lent it to a card of its own (BarKeys), null while none does
    property QtObject barKeys: null
    signal barKeysAsked()
    function keysOf(window) { // Those of this bar, null while they are on no bar or on another screen's
        return window && root.barKeys?.window === window ? root.barKeys : null;
    }
    function toggleBarKeys() {
        if (root.barKeys) {
            root.barKeys.close();
            return;
        }
        if (root.screenLocked || root.sessionOpen || root.regionSelectorOpen)
            return;
        root.barOpen = true;
        root.barKeysAsked();
    }
    // Tooltips up, and when the last one went (ms since the epoch): one shown while another is up or a moment after
    // shows at once (StyledToolTipContent).
    property int tooltipsShown: 0
    property real tooltipHiddenAt: 0
    property bool crosshairOpen: false
    property bool sidebarLeftOpen: false
    property bool sidebarRightOpen: false
    // Their slides: `shown` until one has slid out of sight, when its pages go back to how they open (never as it leaves)
    readonly property SidebarSlide sidebarLeftSlide: SidebarSlide {
        open: root.sidebarLeftOpen
    }
    readonly property SidebarSlide sidebarRightSlide: SidebarSlide {
        open: root.sidebarRightOpen
        onShownChanged: root.sidebarRightToolsAsked = root.sidebarRightToolsAsked && root.sidebarRightOpen
    }
    // The right sidebar's tools opened on a screen too short for them beside the tiles, until it closes (BottomWidgetGroup)
    property bool sidebarRightToolsAsked: false
    // Until when (ms since the epoch) a brightness or volume change came from the right sidebar's sliders or
    // its mute, which are their own feedback, as the Pixel's shade's are: the OSD shows none of those. Each calls quietOsd
    // before it sets a value; the half second covers Pipewire reporting a volume back after the drag that set it.
    property real osdQuietUntil: 0
    function quietOsd() {
        osdQuietUntil = Date.now() + 500;
    }
    property bool osdBrightnessOpen: false
    property bool osdVolumeOpen: false
    property bool oskOpen: false
    property bool overlayOpen: false
    property bool overviewOpen: false
    property bool regionSelectorOpen: false
    property bool searchOpen: false
    property bool screenLocked: false
    property bool screenLockContainsCharacters: false
    property bool screenUnlockFailed: false
    property bool screenTranslatorOpen: false
    property bool sessionOpen: false
    property bool superDown: false
    property bool superReleaseMightTrigger: true
    property bool wallpaperSelectorOpen: false
    property bool workspaceShowNumbers: false

    onSidebarRightOpenChanged: {
        if (GlobalStates.sidebarRightOpen) {
            Notifications.timeoutAll();
            Notifications.markAllRead();
        }
    }

    GlobalShortcut {
        name: "workspaceNumber"
        description: "Hold to show workspace numbers, release to show icons"

        onPressed: {
            root.superDown = true
        }
        onReleased: {
            root.superDown = false
        }
    }
}