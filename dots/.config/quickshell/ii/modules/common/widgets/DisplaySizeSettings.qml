import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// How large everything is on the laptop's own screen, as Android's "Display size" (DisplaySize), for the settings app's
// Interface page. A size picked is on trial until "Keep this size?" is answered, and goes back by itself, as one could
// leave the buttons out of reach.
ContentSection {
    id: root
    title: Translation.tr("Display size")
    keywords: Translation.tr("scale, zoom, resolution, larger text")

    readonly property var screen: DisplaySize.screen
    readonly property bool answers: DisplaySize.loaded && !["absent", "old"].includes(DisplaySize.problem)
    readonly property var problems: ({
        "absent": Translation.tr("Hyprland doesn't answer, so the size can't be read or changed"),
        "old": Translation.tr("Hyprland's files are older than this window. Run dots update"),
        "refused": Translation.tr("Hyprland didn't take that size, so it's back to the one before. Another display program may be setting it"),
        "overlap": Translation.tr("At that size the screen would lie over another, so it's back to the one before. Move them apart first, for example with nwg-displays"),
        "unsaved": Translation.tr("The size couldn't be saved, so it's back to the one before")
    })

    function sizeText(size) {
        return Translation.tr("%1%").arg(DisplaySize.percent(size));
    }

    component Note: StyledText {
        Layout.fillWidth: true
        Layout.preferredWidth: 0 // Wraps in the page's width rather than widening it
        wrapMode: Text.WordWrap
        color: Tokens.color.onSurfaceVariant
        font.pixelSize: Appearance.font.pixelSize.summary
    }

    NoticeBox {
        objectName: "displaySizeProblem"
        visible: DisplaySize.problem !== ""
        Layout.fillWidth: true
        Layout.preferredWidth: 0
        error: true
        materialIcon: "error"
        text: root.problems[DisplaySize.problem] ?? ""
    }

    ColumnLayout {
        visible: DisplaySize.screen !== null
        Layout.fillWidth: true
        spacing: Appearance.sizes.iconTextSpacing

        RowLayout {
            Layout.fillWidth: true
            spacing: Appearance.sizes.iconTextSpacing
            MaterialSymbol {
                text: "laptop_windows"
                iconSize: Appearance.font.pixelSize.huge
                color: Tokens.color.onSurfaceVariant
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                StyledText {
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                    color: Tokens.color.onSurface
                    text: Translation.tr("Built-in screen")
                }
                StyledText {
                    objectName: "displaySizeNow"
                    Layout.fillWidth: true
                    elide: Text.ElideRight
                    color: Tokens.color.onSurfaceVariant
                    font.pixelSize: Appearance.font.pixelSize.summary
                    text: root.screen ? `${root.screen.name} · ${root.screen.width} × ${root.screen.height} · ${root.sizeText(root.screen.size)}` : ""
                }
            }
        }
        ConfigSelectionArray {
            id: choice
            // Texts, so that a new answer that says the same makes no new buttons
            readonly property string sizes: root.screen?.offered.filter(size => size !== root.screen.own || size === root.screen.chosen).join(" ") ?? ""
            readonly property string configured: root.screen?.own ? Translation.tr("As configured (%1)").arg(root.sizeText(root.screen.own)) : Translation.tr("As configured")
            visible: !DisplaySize.screen?.fixed
            wraps: true
            currentValue: root.screen?.chosen ?? 0
            options: [{ displayName: choice.configured, value: 0 }, ...choice.sizes.split(" ").filter(size => size !== "").map(size => ({
                displayName: root.sizeText(Number(size)),
                value: Number(size)
            }))]
            onSelected: size => {
                if (size !== choice.currentValue || size === 0 && root.screen.kept)
                    DisplaySize.choose(size || null);
            }
        }
        Note {
            objectName: "displaySizeNote"
            visible: text !== ""
            text: root.screen?.fixed
                ? Translation.tr("Its size is set in Hyprland's config: its rule turns it off or mirrors another, or more than one rule is for it. The README says how to have it here")
                : root.screen?.kept && !root.screen.chosen
                ? Translation.tr("%1 doesn't fit with the screens as they are now, so this one is as configured. It goes back to %1 when it can").arg(root.sizeText(root.screen.kept))
                : root.screen?.cramped ? Translation.tr("Smaller sizes would make this screen lie over another. Move them apart first, for example with nwg-displays") : ""
        }
    }

    Note {
        objectName: "displaySizeNote"
        visible: root.answers
        text: Translation.tr("An external screen's size is a rule in Hyprland's config (see the README)")
    }

    property WindowDialog question: WindowDialog {
        id: dialog
        objectName: "displaySizeQuestion"
        parent: root.Window.contentItem
        anchors.fill: parent
        z: 9999
        radius: Tokens.shape.none // Over the whole window
        show: DisplaySize.trial !== null
        onDismiss: DisplaySize.undo()

        property Item cameFrom: null
        onShowChanged: {
            if (dialog.show) {
                dialog.instant = KeyNav.shown;
                dialog.cameFrom = root.Window.activeFocusItem;
                goBack.forceActiveFocus(); // The answer that can't leave anyone stuck
            } else {
                dialog.cameFrom?.forceActiveFocus();
            }
        }

        WindowDialogTitle {
            Layout.fillWidth: true
            text: Translation.tr("Keep this size?")
        }
        WindowDialogParagraph {
            Layout.fillWidth: true
            text: DisplaySize.trial ? Translation.tr("The screen is at %1. It goes back to the size before in %2 s").arg(root.sizeText(root.screen.size))
                .arg(DisplaySize.trial.left) : ""
        }
        WindowDialogButtonRow {
            Layout.fillWidth: true
            Item {
                Layout.fillWidth: true
            }
            PopupButton {
                id: goBack
                objectName: "displaySizeUndo"
                variant: "outlined"
                label: Translation.tr("Go back")
                onClicked: DisplaySize.undo()
            }
            PopupButton {
                objectName: "displaySizeKeep"
                variant: "filled"
                label: Translation.tr("Keep")
                enabled: DisplaySize.trial?.sure ?? false // Not before the screen is seen to have it
                onClicked: DisplaySize.keep()
            }
        }
    }
}
