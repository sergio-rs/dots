import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import Quickshell.Services.UPower
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.common.panels.lock
import qs.modules.ii.bar as Bar
import Quickshell
import Quickshell.Services.SystemTray

MouseArea {
    id: root
    required property LockContext shared // Every screen's surface has the same one
    readonly property bool requirePasswordToPower: Config.options.lock.security.requirePasswordToPower

    // Force focus on entry
    function forceFieldFocus() {
        passwordField.forceActiveFocus();
    }
    Connections {
        target: root.shared
        function onFocusWanted() {
            forceFieldFocus();
        }
    }
    hoverEnabled: true
    acceptedButtons: Qt.LeftButton
    onPressed: mouse => {
        forceFieldFocus();
    }
    onPositionChanged: mouse => {
        forceFieldFocus();
    }

    // The keys are its own from its first frame, while it fades in (LockView)
    Component.onCompleted: forceFieldFocus()

    // Key presses
    property bool ctrlHeld: false
    Keys.onPressed: event => {
        root.shared.keyPressed();
        if (event.key === Qt.Key_Control) {
            root.ctrlHeld = true;
        }
        if (event.key === Qt.Key_Escape) { // Esc to clear
            root.shared.password = "";
        }
        forceFieldFocus();
    }
    Keys.onReleased: event => {
        if (event.key === Qt.Key_Control) {
            root.ctrlHeld = false;
        }
        forceFieldFocus();
    }

    // What the sizes of all but the clock are multiplied by: the clock's own is a share of the height
    readonly property real unit: Appearance.sizes.lockUnit(root.width, root.height)

    // The Pixel's lock clock, the time large and the date and the weather on a line under it, centred across the screen
    // (rather than the Pixel's top left, for a monitor). Its place is the screen's alone: nothing that comes or goes moves it
    StyledText {
        id: lockTime
        objectName: "lockTime"
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.round(root.height * Appearance.sizes.lockClockBaselineShare - lockTime.baselineOffset)
        text: DateTime.time
        color: Tokens.color.primaryFixed
        axes: Appearance.font.variableAxes.lockClock
        font {
            family: Appearance.font.family.main
            pixelSize: Math.round(root.height * Appearance.sizes.lockClockSizeShare) // The Pixel's large clock, to the screen
        }
    }
    Row { // Not a layout: one lays out again as it's placed by its own text
        id: dateLine
        readonly property real foot: dateLine.y + lockDate.y + lockDate.baselineOffset
        anchors.horizontalCenter: parent.horizontalCenter
        y: Math.round(lockTime.y + lockTime.baselineOffset + Appearance.sizes.lockDateGap * root.unit - (lockDate.y + lockDate.baselineOffset - AlignUtils.capHeight(lockDate.font)))
        spacing: Math.round(Appearance.sizes.lockClockDateGap * root.unit)

        StyledText {
            id: lockDate
            objectName: "lockDate"
            anchors.verticalCenter: parent.verticalCenter
            text: DateTime.formatted("ddd, d MMM")
            color: Tokens.color.onSurface
            font.pixelSize: Math.round(Appearance.font.pixelSize.huge * root.unit) // M3's title large, a step up for the large clock
        }
        Row {
            anchors.verticalCenter: parent.verticalCenter
            readonly property bool hasReading: Config.options.bar.weather.enable && !!Weather.data.lastRefresh
            visible: hasReading
            spacing: Math.round(Appearance.sizes.iconTextSpacingCompact * root.unit)

            MaterialSymbol {
                anchors.verticalCenter: parent.verticalCenter
                fill: 1
                text: parent.hasReading ? Icons.getWeatherIcon(Weather.data.wCode) ?? "cloud" : "cloud"
                iconSize: lockDate.font.pixelSize * 1.3 // As a status icon stands to its text
                color: Tokens.color.onSurface
            }
            StyledText {
                anchors.verticalCenter: parent.verticalCenter
                text: parent.hasReading ? Weather.data.temp : ""
                color: Tokens.color.onSurface
                font.pixelSize: lockDate.font.pixelSize
            }
        }
    }

    // What else it says (LockGlance), between the clock and the toolbars. By its address, not as a type: one that doesn't
    // compile leaves this empty and the lock whole. In the background, and only once the lock is all in: made with it, it
    // held up the first frame, which the keys come with, and made as it came, the first one cut the fade short.
    Loader {
        id: glance
        objectName: "lockGlance"
        anchors {
            top: parent.top
            topMargin: Math.round(dateLine.foot)
            bottom: mainIsland.top
            horizontalCenter: parent.horizontalCenter
        }
        width: Math.round(Appearance.sizes.lockPlayerWidth * root.unit)
        active: root.opacity === 1
        asynchronous: true
        source: "LockGlance.qml"
        Binding {
            target: glance.item
            property: "unit"
            value: root.unit
        }
    }
    // What it shows, or null while that changes, for the still that fades as the lock opens (LockView)
    readonly property var said: glance.item?.moving ? null : glance.item?.said ?? ""
    // Where there are words on the wallpaper itself, small ones: the date, what's under it, and the foot
    readonly property list<rect> written: [
        Qt.rect(dateLine.x, dateLine.y, dateLine.width, dateLine.height),
        ...(glance.item?.written ?? []).map(part => Qt.rect(glance.x + part.x, glance.y + part.y, part.width, part.height)),
        Qt.rect(indication.x, indication.y, indication.visible ? indication.width : 0, indication.height)
    ].filter(part => part.width > 0)

    // The Pixel's indication line at the foot: the battery while it charges, or once it runs low
    StyledText {
        id: indication
        objectName: "lockIndication"
        anchors {
            horizontalCenter: parent.horizontalCenter
            bottom: parent.bottom
            bottomMargin: Math.round(Appearance.sizes.lockIndicationMargin * root.unit)
        }
        height: Math.round(Appearance.sizes.lockIndicationHeight * root.unit)
        visible: Battery.available && (Battery.isPluggedIn || Battery.isLow)
        readonly property string percent: Translation.tr("%1%").arg(Math.round(Battery.percentage * 100))
        text: Battery.isCharging ? Translation.tr("%1 • Charging").arg(percent)
            : Battery.isPluggedIn ? Translation.tr("%1 • Charged").arg(percent)
            : Translation.tr("%1 • Battery low").arg(percent)
        color: Battery.isLow && !Battery.isPluggedIn ? Tokens.color.error : Tokens.color.onSurface
        font.pixelSize: Math.round(Appearance.font.pixelSize.small * root.unit)
    }

    // Main toolbar: password box
    Toolbar {
        id: mainIsland
        unit: root.unit
        anchors {
            horizontalCenter: parent.horizontalCenter
            bottom: indication.visible ? indication.top : parent.bottom
            bottomMargin: Math.round(Appearance.sizes.lockToolbarMargin * root.unit)
        }

        // Fingerprint
        Loader {
            Layout.leftMargin: Math.round(Appearance.sizes.rowPadding * root.unit)
            Layout.rightMargin: Math.round(Appearance.sizes.sectionSpacing * root.unit)
            Layout.alignment: Qt.AlignVCenter
            active: root.shared.hasFingerprints
            visible: active

            sourceComponent: MaterialSymbol {
                id: fingerprintIcon
                fill: 1
                text: "fingerprint"
                iconSize: Math.round(Appearance.font.pixelSize.hugeass * root.unit)
                color: Tokens.color.onSurfaceVariant
            }
        }

        ToolbarTextField {
            id: passwordField
            unit: root.unit
            Layout.rightMargin: -Layout.leftMargin
            placeholderText: GlobalStates.screenUnlockFailed ? Translation.tr("Incorrect password") : Translation.tr("Enter password")

            // Style
            clip: true
            font.pixelSize: Math.round(Appearance.font.pixelSize.small * root.unit)
            selectedTextColor: materialShapeChars ? "transparent" : Tokens.color.onSecondaryContainer
            selectionColor: materialShapeChars ? "transparent" : Tokens.color.secondaryContainer

            // The password is the lock's, not this field's: what's typed here shows on every screen, and what
            // empties it (a wrong one, Esc, ten seconds alone) empties them all
            echoMode: TextInput.Password
            inputMethodHints: Qt.ImhSensitiveData
            Binding {
                target: passwordField
                property: "text"
                value: root.shared.password
            }
            onTextChanged: root.shared.password = passwordField.text
            Keys.onPressed: root.shared.keyPressed()

            // Closed while it's checked, so what PAM is asked stays what was typed
            enabled: !root.shared.checking
            onAccepted: root.shared.check(root.ctrlHeld)

            layer.enabled: true
            layer.effect: OpacityMask {
                maskSource: Rectangle {
                    width: passwordField.width - Math.round(8 * root.unit)
                    height: passwordField.height
                    radius: height / 2
                }
            }

            // Shake when wrong password
            ErrorShakeAnimation {
                id: wrongPasswordShakeAnim
                target: passwordField
                unit: root.unit
            }
            Connections {
                target: GlobalStates
                function onScreenUnlockFailedChanged() {
                    if (GlobalStates.screenUnlockFailed) wrongPasswordShakeAnim.restart();
                }
            }

            // We're drawing dots manually
            property bool materialShapeChars: Config.options.lock.materialShapeChars
            color: ColorUtils.transparentize(Tokens.color.onSurfaceVariant, materialShapeChars ? 1 : 0)
            Loader {
                active: passwordField.materialShapeChars
                anchors {
                    fill: parent
                    leftMargin: passwordField.padding
                    rightMargin: passwordField.padding
                }
                sourceComponent: PasswordChars {
                    unit: root.unit
                    length: root.shared.password.length
                    selectionStart: passwordField.selectionStart
                    selectionEnd: passwordField.selectionEnd
                    cursorPosition: passwordField.cursorPosition
                }
            }
        }

        PopupButton {
            id: confirmButton
            unit: root.unit
            Accessible.name: root.shared.goal === LockContext.Goal.PowerOff ? Translation.tr("Shutdown")
                : root.shared.goal === LockContext.Goal.Restart ? Translation.tr("Reboot") : Translation.tr("Unlock")
            variant: "filled"
            size: "toolbar"
            enabled: !root.shared.checking
            busy: root.shared.checking
            animateSymbolChange: false // Ctrl swaps the glyph: a key's change doesn't animate
            symbol: {
                switch (root.shared.goal) {
                case LockContext.Goal.PowerOff:
                    return "power_settings_new";
                case LockContext.Goal.Restart:
                    return "restart_alt";
                default:
                    return root.ctrlHeld ? "coffee" : "arrow_right_alt";
                }
            }
            onClicked: root.shared.check()
        }
    }

    // Left toolbar
    Toolbar {
        id: leftIsland
        unit: root.unit
        anchors {
            right: mainIsland.left
            top: mainIsland.top
            bottom: mainIsland.bottom
            rightMargin: Math.round(Appearance.sizes.lockToolbarGap * root.unit)
        }
        // Username
        IconAndTextPair {
            Layout.leftMargin: Math.round(Appearance.sizes.lockToolbarItemInset * root.unit)
            icon: "account_circle"
            text: SystemInfo.username
        }

        // Keyboard layout (Xkb)
        Loader {
            Layout.rightMargin: Math.round(Appearance.sizes.lockToolbarItemInset * root.unit)
            Layout.fillHeight: true

            active: true
            visible: active

            sourceComponent: Row {
                spacing: Math.round(Appearance.sizes.iconTextSpacing * root.unit)

                MaterialSymbol {
                    id: keyboardIcon
                    anchors.verticalCenter: parent.verticalCenter
                    fill: 1
                    text: "keyboard_alt"
                    iconSize: Math.round(Appearance.font.pixelSize.huge * root.unit)
                    color: Tokens.color.onSurfaceVariant
                }
                Loader {
                    anchors.verticalCenter: parent.verticalCenter
                    sourceComponent: StyledText {
                        text: HyprlandXkb.currentLayoutCode
                        font.pixelSize: Math.round(Appearance.font.pixelSize.small * root.unit)
                        color: Tokens.color.onSurfaceVariant
                    }
                }
            }
        }

        // Keyboard layout (Fcitx)
        Bar.SysTray {
            unit: root.unit
            Layout.rightMargin: Math.round(Appearance.sizes.rowPadding * root.unit)
            Layout.alignment: Qt.AlignVCenter
            showSeparator: false
            showOverflowMenu: false
            pinnedItems: SystemTray.items.values.filter(i => i.id == "Fcitx")
            visible: pinnedItems.length > 0
        }
    }

    // Right toolbar
    Toolbar {
        id: rightIsland
        unit: root.unit
        anchors {
            left: mainIsland.right
            top: mainIsland.top
            bottom: mainIsland.bottom
            leftMargin: Math.round(Appearance.sizes.lockToolbarGap * root.unit)
        }

        PopupButton {
            id: sleepButton
            unit: root.unit
            Accessible.name: Translation.tr("Sleep")
            variant: "icon"
            size: "toolbar"
            onClicked: Session.suspend()
            symbol: "dark_mode"
        }

        PasswordGuardedIconToolbarButton {
            id: powerButton
            Accessible.name: Translation.tr("Shutdown")
            symbol: "power_settings_new"
            goal: LockContext.Goal.PowerOff
        }

        PasswordGuardedIconToolbarButton {
            id: rebootButton
            Accessible.name: Translation.tr("Reboot")
            symbol: "restart_alt"
            goal: LockContext.Goal.Restart
        }
    }

    component PasswordGuardedIconToolbarButton: PopupButton {
        id: guardedBtn
        unit: root.unit
        variant: "icon"
        size: "toolbar"
        required property int goal

        toggled: root.shared.goal === guardedBtn.goal

        // At once; or, if it takes the password, picked for when it is in, and a second click goes back to unlocking
        onClicked: {
            if (!root.requirePasswordToPower) {
                root.shared.powerAllowed(guardedBtn.goal);
            } else if (guardedBtn.toggled) {
                root.shared.goal = LockContext.Goal.Unlock;
            } else {
                root.shared.goal = guardedBtn.goal;
                root.shared.focusWanted();
            }
        }
    }

    component IconAndTextPair: Row {
        id: pair
        required property string icon
        required property string text
        property color color: Tokens.color.onSurfaceVariant

        spacing: Math.round(Appearance.sizes.iconTextSpacingCompact * root.unit)
        Layout.fillHeight: true
        Layout.leftMargin: Math.round(Appearance.sizes.rowPadding * root.unit)
        Layout.rightMargin: Math.round(Appearance.sizes.rowPadding * root.unit)

        MaterialSymbol {
            anchors.verticalCenter: parent.verticalCenter
            fill: 1
            text: pair.icon
            iconSize: Math.round(Appearance.font.pixelSize.huge * root.unit)
            animateChange: true
            color: pair.color
        }
        StyledText {
            anchors.verticalCenter: parent.verticalCenter
            text: pair.text
            font.pixelSize: Math.round(Appearance.font.pixelSize.small * root.unit)
            color: pair.color
        }
    }
}
