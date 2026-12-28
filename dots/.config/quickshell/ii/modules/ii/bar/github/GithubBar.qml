pragma ComponentBehavior: Bound

import qs.modules.common.functions
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts

// GitHub, while pull requests are open: the code icon and how many (your own open ones and those waiting on your
// review, the card's rows), with a dot on the icon: red while checks on one of yours fail, the count with it, and an
// amber ring while they run. With none, the bar hides it. Hovering opens its card; a click opens the left sidebar on GitHub (a
// second click closes it), or pins the card when cards open on a click. A right click refreshes.
BarPill {
    id: root
    what: "GitHub"
    reading: StringUtils.spoken([root.count, ({ failing: Translation.tr("Checks failing"), running: Translation.tr("Checks running") })[root.checks]])
    objectName: "githubBar"
    readonly property bool shown: ForkConfig.options.bar.github.enable && Github.count > 0
    // The checks on your own pull requests (not a draft's): one failing outweighs one running
    property string checks: "passing"
    Binding on checks {
        when: Github.count > 0
        value: Github.ownFailing ? "failing" : Github.ownRunning ? "running" : "passing"
        restoreMode: Binding.RestoreNone
    }
    implicitWidth: rowLayout.pillWidth
    implicitHeight: rowLayout.pillHeight
    // A count that gains a digit eases the pill's width, as the other pills' figures do
    clip: true
    property real easedWidth: implicitWidth
    Layout.preferredWidth: easedWidth
    Behavior on easedWidth {
        animation: Tokens.motion.resize.numberAnimation.createObject(this)
    }
    hoverEnabled: !Config.options.bar.tooltips.clickToShow

    // What the pill shows, kept while the bar fades it out with nothing left
    property int count: 0
    Binding on count {
        when: Github.count > 0
        value: Github.count
        restoreMode: Binding.RestoreNone
    }

    altAction: () => Github.refresh()
    onClicked: {
        if (Config.options.bar.tooltips.clickToShow)
            popup.made().togglePin();
        else
            LeftSidebar.toggle("github");
    }

    PillRow {
        id: rowLayout
        anchors.centerIn: parent
        spacing: Appearance.sizes.iconTextSpacingCompact

        RowIcon {
            objectName: "github:icon"
            slotted: false
            icon: "code"
            textItem: countText
            Layout.alignment: Qt.AlignCenter

            Rectangle { // end-4's ping dot (LeftSidebarButton.qml), on the icon's corner, as the vault's
                id: statusDot
                objectName: "github:dot"
                readonly property color dotColor: ({ failing: Tokens.color.error, running: Tokens.color.warning })[root.checks] ?? "transparent"
                opacity: dotColor.a > 0 ? 1 : 0
                visible: opacity > 0
                anchors {
                    bottom: parent.bottom
                    right: parent.right
                    bottomMargin: -Appearance.sizes.pingDotOutset
                    rightMargin: -Appearance.sizes.pingDotOutset
                }
                implicitWidth: Appearance.sizes.pingDotSize
                implicitHeight: Appearance.sizes.pingDotSize
                radius: Tokens.shape.full
                color: ring ? "transparent" : dotColor.a > 0 ? dotColor : color
                border.width: ring ? 2 : 0
                border.color: Tokens.color.warning
                property bool ring: false // Told from failing by its shape too, and kept as it fades out
                Binding on ring {
                    when: root.checks !== "passing"
                    value: root.checks === "running"
                    restoreMode: Binding.RestoreNone
                }

                Behavior on opacity {
                    animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
                }
                Behavior on color {
                    enabled: statusDot.opacity > 0
                    animation: Tokens.motion.standard.fastEffects.colorAnimation.createObject(this)
                }
            }
        }
        CounterText {
            id: countText
            objectName: "github:count"
            Layout.alignment: Qt.AlignCenter
            font.pixelSize: Appearance.font.pixelSize.small
            color: root.checks === "failing" ? Tokens.color.error : Tokens.color.onSurfaceVariant
            text: root.count > 99 ? "99+" : String(root.count)
        }
    }

    BarCard {
        id: popup
        GithubPopup {
            hoverTarget: root
        }
    }
}
