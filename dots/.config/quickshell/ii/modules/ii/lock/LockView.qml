import QtQuick
import QtQuick.Effects
import Quickshell
import Quickshell.Hyprland
import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.panels.lock
import qs.modules.ii.background

// A screen's lock: the desktop's wallpaper where the desktop has it, blurred and zoomed as the lock comes, and what's on
// it (LockSurface). The wallpaper is there from the first frame, as it hides all that's under it.
Item {
    id: root
    required property LockContext shared
    required property real shown // 0 the bare wallpaper, 1 all of the lock
    required property real zoomed
    readonly property ShellScreen screen: Quickshell.screens.find(screen => screen.name === root.Screen.name) ?? null
    readonly property bool blurs: Config.options.lock.blur.enable
    property QtObject backdrop: null // How bright the wallpaper is (LockBackdrop), once that's known

    // A still of it, for what fades once it's gone (LockVeil): as it's all there, and with what was typed as that's
    // checked. A finger can open it at any time: with a reader, also after a wrong password, each minute, and as
    // less is typed, so that it never shows more than the field does. And as what's under the clock changes, with what
    // that says then (`said`): a still that says anything else never shows (Lock)
    signal still(result: var, said: var)
    readonly property var said: easing.running ? null : surface.said
    onSaidChanged: root.pose()
    readonly property bool posing: root.shown === 1 && root.screen !== null
    onPosingChanged: root.pose()
    Connections {
        target: root.shared
        function onCheckingChanged() {
            if (root.shared.checking || root.shared.hasFingerprints)
                root.pose();
        }
        function onPasswordChanged() {
            const less = root.shared.password.length < root.typed;
            root.typed = root.shared.password.length;
            if (less && root.shared.hasFingerprints)
                root.pose();
        }
    }
    Connections {
        target: root.shared.hasFingerprints ? DateTime : null
        function onTimeChanged() {
            root.pose();
        }
    }
    // One at a time: while the screens are off none is drawn, and a night's worth would all be at the wake
    property bool taking: false
    property bool changed: false // Since the one being taken was asked for
    property int typed: 0 // By the last change of the password
    function pose() {
        root.changed = root.taking;
        if (root.taking || !root.posing || root.said === null || !GlobalStates.screenLocked)
            return;
        const said = root.said;
        root.taking = root.grabToImage(result => {
            root.taking = false;
            if (root.changed) // It may show what is no longer so, or say what it doesn't show
                root.pose();
            else
                root.still(result, said);
        });
    }

    WallpaperPlace {
        id: place
        screen: root.screen
    }

    Item {
        anchors.fill: parent
        scale: root.blurs ? 1 + (Config.options.lock.blur.extraZoom - 1) * root.zoomed : 1

        WallpaperPicture {
            id: picture
            opacity: 1
            path: place.path
            screenSize: Qt.size(root.width, root.height)
            pixelRatio: Math.round((place.monitor?.scale ?? 1) * 120) / 120 // Wayland's scales are 120ths, and Hyprland tells two decimals
            workspaceFraction: place.workspaceFraction
            sidebarFraction: place.sidebarFraction
            uncovered: false
        }
        // Blurred at half its size, which looks the same and takes a quarter of the memory
        ShaderEffectSource {
            id: small
            visible: false
            width: picture.width / 2
            height: picture.height / 2
            sourceItem: root.blurs ? picture : null
            textureSize: Qt.size(Math.ceil(small.width), Math.ceil(small.height))
        }
        MultiEffect {
            x: picture.x
            y: picture.y
            width: small.width
            height: small.height
            scale: 2
            transformOrigin: Item.TopLeft
            visible: root.blurs
            opacity: root.shown
            source: small
            autoPaddingEnabled: false
            blurEnabled: root.blurs
            blurMax: 64
            blur: Math.min(1, Config.options.lock.blur.radius / 100)
            blurMultiplier: Math.max(0, Config.options.lock.blur.radius / 100 - 1)
        }
        Rectangle {
            objectName: "lockScrim"
            anchors.fill: picture
            // As it always was, and more only over a wallpaper on which the words wouldn't read
            readonly property real least: root.blurs ? 0.3 : 0
            readonly property real most: root.backdrop?.scrim(least, surface.written.map(part => root.onPicture(part))) ?? least
            property real eased: most // As a part that needs more comes or goes
            Behavior on eased {
                NumberAnimation { // FadeIn's, the part's own
                    id: easing
                    duration: Tokens.motion.standard.fastEffects.duration
                    easing.type: Tokens.motion.standard.fastEffects.type
                    easing.bezierCurve: Tokens.motion.standard.fastEffects.bezierCurve
                }
            }
            visible: eased > 0
            opacity: root.shown
            color: ColorUtils.applyAlpha(Tokens.color.surface, eased)
        }
    }

    // A part of the screen as the part of the wallpaper under it, zoomed: its place and size in fractions of the picture's
    function onPicture(part) {
        const zoom = root.blurs ? Config.options.lock.blur.extraZoom : 1;
        const x = root.width / 2 + (part.x - root.width / 2) / zoom - picture.x;
        const y = root.height / 2 + (part.y - root.height / 2) / zoom - picture.y;
        return Qt.rect(x / picture.width, y / picture.height, part.width / zoom / picture.width, part.height / zoom / picture.height);
    }

    LockSurface {
        id: surface
        anchors.fill: parent
        shared: root.shared
        opacity: root.shown
    }
}
