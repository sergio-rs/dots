pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar

import QtQuick
import QtQuick.Layouts

// The web vault's generator: a password (length and character classes) or a passphrase (words,
// separator, capitalised, with a number), made by bw's own generator. What it made is held only while
// this is on show, and Copy puts it on the clipboard marked sensitive.
ColumnLayout {
    id: root
    spacing: Appearance.sizes.panelBlockSpacing

    property string mode: "password"
    property int length: 20
    property bool upper: true
    property bool lower: true
    property bool digits: true
    property bool symbols: true
    property int words: 4
    property string separator: "-"
    property bool capitalize: false
    property bool number: false
    readonly property var options: ({
            "mode": root.mode,
            "length": root.length,
            "upper": root.upper,
            "lower": root.lower,
            "digits": root.digits,
            "symbols": root.symbols,
            "words": root.words,
            "separator": root.separator,
            "capitalize": root.capitalize,
            "number": root.number
        })

    property bool made: false // Its options come while it is being made, before the page it sits on has hidden it
    function regenerate() {
        if (root.made && root.visible && Bitwarden.status === "unlocked")
            Bitwarden.generateWith(root.options);
    }
    onOptionsChanged: root.regenerate()
    onVisibleChanged: root.visible ? root.regenerate() : Bitwarden.clearGenerated()
    Component.onCompleted: {
        root.made = true;
        root.regenerate();
    }
    Component.onDestruction: Bitwarden.clearGenerated()

    BitwardenChoice {
        currentValue: root.mode
        onSelected: newValue => root.mode = newValue
        options: [
            {
                "displayName": Translation.tr("Password"),
                "icon": "password",
                "value": "password"
            },
            {
                "displayName": Translation.tr("Passphrase"),
                "icon": "format_quote",
                "value": "passphrase"
            }
        ]
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        StyledText {
            objectName: "generated"
            Layout.fillWidth: true
            Layout.minimumHeight: Appearance.font.pixelSize.large * 2
            verticalAlignment: Text.AlignVCenter
            wrapMode: Text.WrapAnywhere
            font.family: Appearance.font.family.monospace
            font.pixelSize: Appearance.font.pixelSize.large
            text: Bitwarden.generatedValue
        }
        PopupButton {
            variant: "icon"
            symbol: "refresh"
            tip: Translation.tr("Generate another")
            onClicked: root.regenerate()
        }
        PopupButton {
            variant: "icon"
            enabled: Bitwarden.generatedValue.length > 0
            symbol: Bitwarden.copied === "generated:text" ? "check" : "content_copy"
            tip: Translation.tr("Copy it")
            onClicked: Bitwarden.copyText(Bitwarden.generatedValue, "generated:text")
        }
    }

    // An option: a control row, a click anywhere on it flips its switch
    component Toggle: PopupRow {
        id: toggle
        property bool on
        tappable: true
        showChevron: false
        trailing: StyledSwitch {
            checkable: false
            row: toggle.plate
            hoverEnabled: false
            checked: toggle.on
            onClicked: toggle.tapped()
        }
    }

    ColumnLayout { // Its options, rows on the content edge as the home card's switches, their plates popupRowInset past it
        readonly property real popupRowInset: Appearance.sizes.popupRowInset
        readonly property real popupRowOutdent: Appearance.sizes.popupRowInset
        Layout.fillWidth: true
        spacing: 0
        ConfigSpinBox {
            visible: root.mode === "password"
            Layout.leftMargin: 0
            Layout.rightMargin: 0
            text: Translation.tr("Length")
            icon: "straighten"
            from: 5
            to: 128
            stepSize: 1
            value: root.length
            onValueChanged: root.length = value
        }
        Toggle {
            visible: root.mode === "password"
            icon: "match_case"
            label: Translation.tr("Uppercase (A-Z)")
            on: root.upper
            onTapped: root.upper = !root.upper
        }
        Toggle {
            visible: root.mode === "password"
            icon: "text_fields"
            label: Translation.tr("Lowercase (a-z)")
            on: root.lower
            onTapped: root.lower = !root.lower
        }
        Toggle {
            visible: root.mode === "password"
            icon: "123"
            label: Translation.tr("Numbers (0-9)")
            on: root.digits
            onTapped: root.digits = !root.digits
        }
        Toggle {
            visible: root.mode === "password"
            icon: "tag"
            label: Translation.tr("Symbols (!@#)")
            on: root.symbols
            onTapped: root.symbols = !root.symbols
        }

        ConfigSpinBox {
            visible: root.mode === "passphrase"
            Layout.leftMargin: 0
            Layout.rightMargin: 0
            text: Translation.tr("Words")
            icon: "format_list_numbered"
            from: 3
            to: 20
            stepSize: 1
            value: root.words
            onValueChanged: root.words = value
        }
        PopupSection {
            visible: root.mode === "passphrase"
            Layout.topMargin: Appearance.sizes.settingsRowVerticalPadding // As far from the rows round it as their text is from their edge
            Layout.bottomMargin: Appearance.sizes.settingsRowVerticalPadding
            label: Translation.tr("Separator")
            BitwardenChoice {
                currentValue: root.separator
                onSelected: newValue => root.separator = newValue
                options: [
                    {
                        "displayName": "-",
                        "value": "-"
                    },
                    {
                        "displayName": ".",
                        "value": "."
                    },
                    {
                        "displayName": "_",
                        "value": "_"
                    },
                    {
                        "displayName": Translation.tr("Space"),
                        "value": " "
                    }
                ]
            }
        }
        Toggle {
            visible: root.mode === "passphrase"
            icon: "title"
            label: Translation.tr("Capitalise")
            on: root.capitalize
            onTapped: root.capitalize = !root.capitalize
        }
        Toggle {
            visible: root.mode === "passphrase"
            icon: "pin"
            label: Translation.tr("Include a number")
            on: root.number
            onTapped: root.number = !root.number
        }
    }
}
