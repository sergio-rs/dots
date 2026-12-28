import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets

// How large everything is on each screen, as Android's "Display size" (DisplaySize), for the settings app's Interface
// page: a row a screen, with the sizes that fit it. A size picked is on trial until "Keep this size?" is answered, and
// goes back by itself, as one could leave the buttons out of reach.
ContentSection {
    id: root
    title: Translation.tr("Display size")

    readonly property var waiting: DisplaySize.trial ? DisplaySize.screens.find(screen => screen.name === DisplaySize.trial.name) ?? null : null
    // Only their names, so that a new answer about the same screens makes no new rows
    readonly property string names: DisplaySize.screens.map(screen => screen.name).join("\n")
    readonly property var problems: ({
        "absent": Translation.tr("Hyprland doesn't answer, so the size can't be read or changed"),
        "old": Translation.tr("Hyprland's files are older than this window. Run dots update"),
        "refused": Translation.tr("Hyprland didn't take that size, so it's back to the one before. Another display program may be setting it"),
        "overlap": Translation.tr("At that size the screen would lie over another, so it's back to the one before. Move them apart first, for example with nwg-displays"),
        "unsaved": Translation.tr("The size couldn't be saved, so it's back to the one before")
    })

    function nameOf(screen) {
        return /^(eDP|LVDS|DSI)/.test(screen.name) ? Translation.tr("Built-in screen") : screen.model || screen.name;
    }
    function sizeText(size) {
        return Translation.tr("%1%").arg(DisplaySize.percent(size));
    }

    StyledText {
        Layout.fillWidth: true
        Layout.preferredWidth: 0 // Wraps in the page's width rather than widening it
        visible: DisplaySize.problem !== "absent" && DisplaySize.problem !== "old"
        wrapMode: Text.WordWrap
        color: Tokens.color.onSurfaceVariant
        font.pixelSize: Appearance.font.pixelSize.summary
        text: Translation.tr("Makes everything on a screen larger or smaller. Automatic goes by how dense the screen is")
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

    Repeater {
        visible: false // It would be a row with nothing in it: the group draws a container for each visible one
        model: root.names === "" ? [] : root.names.split("\n")
        delegate: ColumnLayout {
            id: row
            required property string modelData
            readonly property var screen: DisplaySize.screens.find(screen => screen.name === row.modelData) ?? null
            readonly property string sizes: row.screen ? row.screen.offered.join(" ") : ""

            Layout.fillWidth: true
            spacing: Appearance.sizes.iconTextSpacing

            RowLayout {
                Layout.fillWidth: true
                spacing: Appearance.sizes.iconTextSpacing
                MaterialSymbol {
                    text: /^(eDP|LVDS|DSI)/.test(row.modelData) ? "laptop_windows" : "desktop_windows"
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
                        text: row.screen ? root.nameOf(row.screen) : ""
                    }
                    StyledText {
                        objectName: "displaySizeNow"
                        Layout.fillWidth: true
                        elide: Text.ElideRight
                        color: Tokens.color.onSurfaceVariant
                        font.pixelSize: Appearance.font.pixelSize.summary
                        text: row.screen ? `${row.modelData} · ${row.screen.width} × ${row.screen.height} · ${root.sizeText(row.screen.size)}` : ""
                    }
                }
            }
            ConfigSelectionArray {
                visible: !row.screen?.locked
                wraps: true
                about: row.screen ? root.nameOf(row.screen) : ""
                currentValue: row.screen ? DisplaySize.current(row.screen) : null
                options: [{ displayName: Translation.tr("Automatic", "size"), value: "auto" }, ...(row.sizes === "" ? [] : row.sizes.split(" ")).map(size => ({
                    displayName: root.sizeText(Number(size)),
                    value: Number(size)
                }))]
                onSelected: size => {
                    if (size !== DisplaySize.current(row.screen))
                        DisplaySize.choose(row.modelData, size);
                }
            }
            StyledText {
                objectName: "displaySizeNote"
                Layout.fillWidth: true
                Layout.preferredWidth: 0
                visible: text !== ""
                wrapMode: Text.WordWrap
                color: Tokens.color.onSurfaceVariant
                font.pixelSize: Appearance.font.pixelSize.summary
                text: row.screen?.locked
                    ? Translation.tr("Its size is set in Hyprland's config: one of its rules has a color profile (icc) or a modeline that couldn't be taken back. With a single rule for the screen, by its connector (%1), it can be set here").arg(row.modelData)
                    : row.screen?.apart
                    ? Translation.tr("This screen no longer touches another, so the pointer can't leave it. Move them together, for example with nwg-displays")
                    : row.screen?.cramped ? Translation.tr("Smaller sizes would make this screen lie over another. Move them apart first, for example with nwg-displays") : ""
            }
        }
    }

    property WindowDialog question: WindowDialog {
        id: dialog
        objectName: "displaySizeQuestion"
        parent: root.Window.contentItem
        anchors.fill: parent
        z: 9999
        radius: Tokens.shape.none // Over the whole window
        show: root.waiting !== null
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
            text: root.waiting ? Translation.tr("%1 is at %2. It goes back to the size before in %3 s").arg(root.nameOf(root.waiting))
                .arg(root.sizeText(root.waiting.size)).arg(DisplaySize.trial.left) : ""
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
