import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

GalleryPage {
    id: page
    title: "Text, progress and feedback"

    readonly property real barWidth: 200
    readonly property real textWidth: 340
    readonly property string markdownTable: "| Backup | Size | Last restore |\n|---|---:|---|\n| Photos | 214 GB | yesterday |\n| Documents | 12 GB | **never** |"
    readonly property real listWidth: 220
    readonly property real listHeight: 132
    readonly property string longText: "A title far too long for the room it has, cut at its end rather than wrapped"
    readonly property Component listRow: Rectangle {
        id: row
        required property int index
        width: ListView.view?.width ?? page.listWidth
        height: Appearance.sizes.rowButtonSize
        radius: Tokens.shape.small
        color: Tokens.color.surfaceContainerHigh
        StyledText {
            x: Appearance.sizes.rowPadding
            anchors.verticalCenter: parent.verticalCenter
            text: "Row " + (row.index + 1)
            color: Tokens.color.onSurface
        }
    }

    GallerySpecimen {
        name: "StyledProgressBar"
        note: "Material 3's linear progress: a filled part, a gap and the track; wavy for media that plays."
        GalleryState { label: "0"; StyledProgressBar { width: page.barWidth; value: 0 } }
        GalleryState { label: "Middle"; StyledProgressBar { width: page.barWidth; value: 0.45 } }
        GalleryState { label: "Full"; StyledProgressBar { width: page.barWidth; value: 1 } }
        GalleryState { label: "Wavy, 0"; StyledProgressBar { width: page.barWidth; value: 0; wavy: true } }
        GalleryState { label: "Wavy, middle, moving"; StyledProgressBar { width: page.barWidth; value: 0.45; wavy: true } }
        GalleryState { label: "Wavy, middle, paused"; StyledProgressBar { width: page.barWidth; value: 0.45; wavy: true; animateWave: false } }
        GalleryState { label: "Wavy, full"; StyledProgressBar { width: page.barWidth; value: 1; wavy: true } }
    }

    GallerySpecimen {
        name: "ClippedProgressBar"
        note: "end-4's battery: a rounded bar whose figure is cut out of the fill."
        GalleryState { label: "0"; ClippedProgressBar { valueBarWidth: 64; valueBarHeight: 24; value: 0 } }
        GalleryState { label: "Middle"; ClippedProgressBar { valueBarWidth: 64; valueBarHeight: 24; value: 0.45 } }
        GalleryState { label: "Full"; ClippedProgressBar { valueBarWidth: 64; valueBarHeight: 24; value: 1 } }
        GalleryState {
            label: "Low (error colour)"
            ClippedProgressBar { valueBarWidth: 64; valueBarHeight: 24; value: 0.12; highlightColor: Tokens.color.error }
        }
    }

    GallerySpecimen {
        name: "StyledIndeterminateProgressBar"
        note: "Material 3's linear indeterminate indicator, for a wait of no known length in a dialog (a scan)."
        GalleryState { label: "Loading"; StyledIndeterminateProgressBar { width: page.barWidth } }
        GalleryState { label: "Loading, no track"; StyledIndeterminateProgressBar { width: page.barWidth; showTrack: false } }
    }

    GallerySpecimen {
        name: "CircularProgress"
        note: "Material 3's circular progress: a primary arc on a secondaryContainer track."
        GalleryState { label: "0"; CircularProgress { value: 0 } }
        GalleryState { label: "Middle"; CircularProgress { value: 0.45 } }
        GalleryState { label: "Full"; CircularProgress { value: 1 } }
        GalleryState { label: "Filled, middle"; CircularProgress { value: 0.45; fill: true } }
    }

    GallerySpecimen {
        name: "ClippedFilledCircularProgress"
        note: "end-4's resource dial: a pie whose figure is cut out of it (the bar's CPU and RAM)."
        GalleryState { label: "0"; ClippedFilledCircularProgress { implicitSize: 20; value: 0 } }
        GalleryState { label: "Middle"; ClippedFilledCircularProgress { implicitSize: 20; value: 0.45 } }
        GalleryState { label: "Full"; ClippedFilledCircularProgress { implicitSize: 20; value: 1 } }
        GalleryState {
            label: "Warning (error colour)"
            ClippedFilledCircularProgress { implicitSize: 20; value: 0.92; colPrimary: Tokens.color.error }
        }
    }

    GallerySpecimen {
        name: "SpinnerRing"
        note: "A long wait in the background (a pill's checks, a sync): an arc the SpinnerClock turns."
        GalleryState { label: "Loading"; SpinnerRing {} }
        GalleryState { label: "Loading, small"; SpinnerRing { implicitSize: Appearance.sizes.rowIconSlot } }
    }

    GallerySpecimen {
        name: "LoadingIndicator"
        note: "Material 3 Expressive's loading indicator, for a short wait in place of what is coming."
        GalleryState { label: "Loading"; LoadingIndicator {} }
        GalleryState { label: "Loading, small"; LoadingIndicator { implicitSize: Appearance.sizes.rowButtonSize } }
    }

    GallerySpecimen {
        name: "MaterialLoadingIndicator"
        note: "The contained loading indicator, on a primaryContainer circle, for a wait over content (a screenshot)."
        GalleryState { label: "Loading"; MaterialLoadingIndicator {} }
    }

    GallerySpecimen {
        name: "WavyLine"
        note: "The wave a wavy progress bar or slider draws its played part with."
        GalleryState { label: "Moving"; WavyLine { width: page.barWidth; height: 24; running: true } }
        GalleryState { label: "Still"; WavyLine { width: page.barWidth; height: 24 } }
        GalleryState { label: "Flat"; WavyLine { width: page.barWidth; height: 24; amplitudeMultiplier: 0 } }
    }

    GallerySpecimen {
        name: "Graph"
        note: "end-4's line graph of one value over time, 0 to 1, filled under its line (the resources overlay)."
        GalleryState {
            label: "Values"
            Graph { width: page.barWidth; height: 60; values: [0.2, 0.35, 0.3, 0.6, 0.55, 0.8, 0.4, 0.5, 0.7, 0.65] }
        }
        GalleryState {
            label: "History filling up, right aligned"
            Graph {
                width: page.barWidth
                height: 60
                points: 16
                alignment: Graph.Alignment.Right
                values: [0.2, 0.35, 0.3, 0.6, 0.55, 0.8, 0.4, 0.5, 0.7, 0.65]
            }
        }
        GalleryState { label: "Empty"; Graph { width: page.barWidth; height: 60; values: [] } }
    }

    GallerySpecimen {
        name: "StyledText"
        note: "Every text in the shell: the main font (the numbers font for a figure), at one of the three type steps."
        GalleryState {
            label: "17, a title (large, Medium)"
            StyledText { text: "Panel title"; font.pixelSize: Appearance.font.pixelSize.large; font.weight: Font.Medium; color: Tokens.color.onSurface }
        }
        GalleryState {
            label: "15, a heading (small, Medium)"
            StyledText { text: "Section heading"; font.weight: Font.Medium; color: Tokens.color.onSurfaceVariant }
        }
        GalleryState { label: "15, body (small)"; StyledText { text: "Row text and body"; color: Tokens.color.onSurface } }
        GalleryState {
            label: "13, meta (smallie)"
            StyledText { text: "A caption or a count"; font.pixelSize: Appearance.font.pixelSize.smallie; color: Tokens.color.subtext }
        }
        GalleryState { label: "Digits only (numbers font)"; StyledText { text: "1280"; color: Tokens.color.onSurface } }
        GalleryState {
            label: "Long, elided"
            StyledText { width: page.barWidth; text: page.longText; elide: Text.ElideRight; color: Tokens.color.onSurface }
        }
        GalleryState {
            label: "Long, wrapped"
            StyledText { width: page.barWidth; text: page.longText; wrapMode: Text.Wrap; color: Tokens.color.onSurface }
        }
    }

    GallerySpecimen {
        name: "MarkdownView"
        note: "Markdown someone else wrote: a pull request, a notification, a task's notes. It fetches nothing, and its links are the caller's to open."
        GalleryState {
            label: "Headings, words, links and a picture"
            MarkdownView {
                width: page.textWidth
                numberLinks: "https://example.com/issues/"
                text: "# Heading 1\n## Heading 2\n### Heading 3\nSome **bold**, *italic*, ~~struck~~ and `code`, with #12, https://www.example.org/a/page and\n![a picture](https://example.com/a.png)"
            }
        }
        GalleryState {
            label: "Lists and boxes"
            MarkdownView { width: page.textWidth; text: "- One\n- Two\n  - Inside it\n    1. And in that\n    2. In order\n- [x] Done\n- [ ] To do" }
        }
        GalleryState {
            label: "Quote, code and a line"
            MarkdownView { width: page.textWidth; text: "> A quote\n> > in a quote\n\n```sh\nbin/dots check\n```\n---\nAfter it" }
        }
        GalleryState {
            label: "Compact, for a notification"
            MarkdownView { width: page.textWidth; compact: true; text: "Two lines of text that\nstay close together\n### Heading\nA paragraph\n\nand another\n```sh\nbin/dots check\n```" }
        }
        GalleryState { label: "Table"; MarkdownView { width: page.textWidth; text: page.markdownTable } }
        GalleryState { label: "Table with no room, each row a list"; MarkdownView { width: page.textWidth / 2; text: page.markdownTable } }
        GalleryState {
            label: "Long, folded"
            MarkdownView { width: page.textWidth; lines: 4; text: Array.from({length: 12}, (_, i) => `Line ${i + 1} of twelve`).join("\n") }
        }
    }

    GallerySpecimen {
        name: "CodeView"
        note: "Code to read, in its language's colours. Who scrolls it says what of it shows, as only those lines are numbered."
        GalleryState {
            label: "A language"
            CodeView { width: page.textWidth; viewHeight: height; language: "Python"; text: "def area(radius):\n    # Of a circle\n    return 3.14159 * radius ** 2\n\nprint(area(2))" }
        }
        GalleryState {
            label: "None known, and a line longer than it"
            CodeView { width: page.textWidth; viewHeight: height; text: page.longText + "\nend" }
        }
    }

    GallerySpecimen {
        name: "MaterialSymbol"
        note: "A Material Symbols Rounded glyph: outlined, or filled with `fill`."
        GalleryState { label: "Outlined, 15"; MaterialSymbol { text: "favorite"; color: Tokens.color.onSurfaceVariant } }
        GalleryState { label: "Filled, 15"; MaterialSymbol { text: "favorite"; fill: 1; color: Tokens.color.onSurfaceVariant } }
        GalleryState {
            label: "Row icon (20)"
            MaterialSymbol { text: "music_note"; iconSize: Appearance.sizes.rowIconSlot; color: Tokens.color.onSurfaceVariant }
        }
        GalleryState {
            label: "Filled, primary, 20"
            MaterialSymbol { text: "check_circle"; fill: 1; iconSize: Appearance.sizes.rowIconSlot; color: Tokens.color.primary }
        }
    }

    GallerySpecimen {
        name: "OptionalMaterialSymbol"
        note: "A MaterialSymbol that takes no room when its icon is empty (end-4's settings rows)."
        GalleryState {
            label: "With an icon, in a row"
            RowLayout {
                spacing: Appearance.sizes.iconTextSpacing
                OptionalMaterialSymbol { icon: "tune" }
                StyledText { text: "A setting"; color: Tokens.color.onSurface }
            }
        }
        GalleryState {
            label: "Empty (takes no room)"
            RowLayout {
                spacing: Appearance.sizes.iconTextSpacing
                OptionalMaterialSymbol { icon: "" }
                StyledText { text: "A setting"; color: Tokens.color.onSurface }
            }
        }
    }

    GallerySpecimen {
        name: "CounterText"
        note: "A figure that changes while shown, each digit as wide as the font's widest, so it keeps still."
        GalleryState { label: "One digit"; CounterText { text: "5%"; color: Tokens.color.onSurface } }
        GalleryState { label: "Two digits"; CounterText { text: "42%"; color: Tokens.color.onSurface } }
        GalleryState {
            label: "Room kept (\"0h 00m\")"
            CounterText { text: "9m"; room: "0h 00m"; color: Tokens.color.onSurface }
        }
    }

    GallerySpecimen {
        name: "SqueezedAnnotationStyledText"
        note: "end-4's screen translator's label: text sized to fill a box, turned when the box is tall."
        GalleryState {
            label: "Wide box"
            SqueezedAnnotationStyledText { width: 160; height: 40; text: "Squeezed to fit"; color: Tokens.color.onSurface }
        }
        GalleryState {
            label: "Tall box (turned)"
            SqueezedAnnotationStyledText { width: 40; height: 160; text: "Squeezed to fit"; color: Tokens.color.onSurface }
        }
    }

    GallerySpecimen {
        name: "KeyboardKey"
        note: "A key of a shortcut on a tonal plate, as Android's keyboard shortcut helper draws one (the cheatsheet)."
        GalleryState { label: "Modifier"; KeyboardKey { key: "Super" } }
        GalleryState { label: "Letter"; KeyboardKey { key: "B" } }
        GalleryState {
            label: "A chord"
            Row {
                spacing: Appearance.sizes.iconTextSpacingCompact
                KeyboardKey { key: "Ctrl" }
                KeyboardKey { key: "Shift" }
                KeyboardKey { key: "K" }
            }
        }
    }

    GallerySpecimen {
        name: "ShortcutKeys"
        note: "A shortcut's keys as Hyprland binds them: its modifiers, then the keys that do the same with an \"or\" between."
        GalleryState { label: "a modifier alone"; ShortcutKeys { modmask: 64; keys: ["SUPER_L"] } }
        GalleryState { label: "a chord"; ShortcutKeys { modmask: 65; keys: ["S"] } }
        GalleryState { label: "keys that do the same"; ShortcutKeys { modmask: 64; keys: ["Return", "T"] } }
        GalleryState { label: "the arrows and the numbers, on one cap each"; ShortcutKeys { modmask: 64; keys: ["Left", "Right", "Up", "Down", "1", "2", "3", "4"] } }
    }

    GallerySpecimen {
        name: "StyledToolTip"
        note: "A tooltip in the same window as its control, shown while its parent is hovered."
        GalleryState {
            id: styledTipState
            label: "Shown (alternativeVisibleCondition)"
            Item {
                implicitWidth: page.barWidth
                implicitHeight: 64
                MaterialSymbol {
                    anchors.bottom: parent.bottom
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "info"
                    iconSize: Appearance.sizes.rowIconSlot
                    color: Tokens.color.onSurfaceVariant
                    StyledToolTip {
                        extraVisibleCondition: false
                        alternativeVisibleCondition: styledTipState.inView
                        text: "Open in sidebar"
                    }
                }
            }
        }
        GalleryState {
            label: "Hidden (extraVisibleCondition false)"
            Item {
                implicitWidth: page.barWidth
                implicitHeight: 64
                MaterialSymbol {
                    anchors.bottom: parent.bottom
                    anchors.horizontalCenter: parent.horizontalCenter
                    text: "info"
                    iconSize: Appearance.sizes.rowIconSlot
                    color: Tokens.color.onSurfaceVariant
                    StyledToolTip {
                        extraVisibleCondition: false
                        text: "Not shown"
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "StyledToolTipContent"
        note: "A tooltip's box and text, the part StyledToolTip and PopupToolTip share."
        GalleryState { label: "Shown"; StyledToolTipContent { text: "Open in sidebar"; shown: true; waits: false } }
        GalleryState {
            label: "Long (wraps at tooltipMaxWidth)"
            StyledToolTipContent { text: page.longText + ", and longer still, so it has to wrap at its maximum width"; shown: true; waits: false }
        }
    }

    GallerySpecimen {
        name: "PopupToolTip"
        note: "A tooltip in a popup window of its own, for a control at a window's edge (a tray icon, the bar's scroll hint)."
        GalleryState {
            id: popupTipState
            label: "Shown (alternativeVisibleCondition)"
            Item { // Room above the icon for its tip, which opens over it, so it doesn't cover the note
                implicitWidth: page.barWidth
                implicitHeight: Appearance.sizes.rowButtonSize + popupTip.contentItem.implicitHeight + 2 * popupTip.verticalMargin
                MaterialSymbol {
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.bottom: parent.bottom
                    anchors.bottomMargin: (Appearance.sizes.rowButtonSize - height) / 2
                    text: "info"
                    iconSize: Appearance.sizes.rowIconSlot
                    color: Tokens.color.onSurfaceVariant
                    PopupToolTip {
                        id: popupTip
                        extraVisibleCondition: false
                        alternativeVisibleCondition: popupTipState.inView
                        waits: false
                        text: "Network: connected"
                    }
                    // A popup window is placed once; it follows its icon as the gallery scrolls
                    Connections {
                        target: popupTipState.view
                        function onContentYChanged() { popupTip.updateAnchor(); }
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "FocusRing"
        note: "The keyboard's mark: 2 px of secondary outside the control's edge (or on it, `inside`), following its corners."
        GalleryState {
            label: "Outside, round"
            Item {
                implicitWidth: 128
                implicitHeight: 44
                Rectangle {
                    id: roundTarget
                    anchors.centerIn: parent
                    width: 120
                    height: 36
                    radius: Tokens.shape.full
                    color: Tokens.color.secondaryContainer
                    FocusRing {
                        targetRadius: roundTarget.height / 2
                        opacity: 1
                    }
                }
            }
        }
        GalleryState {
            label: "Inside, a row's corners"
            Rectangle {
                width: page.listWidth
                height: Appearance.sizes.groupRowHeight
                radius: Tokens.shape.largeIncreased
                color: Tokens.color.surfaceContainerHigh
                FocusRing {
                    targetRadius: Tokens.shape.largeIncreased
                    inside: true
                    opacity: 1
                }
            }
        }
        GalleryState {
            label: "Each side its own (a segment)"
            Item {
                implicitWidth: 128
                implicitHeight: 44
                Rectangle {
                    id: segmentTarget
                    anchors.centerIn: parent
                    width: 120
                    height: 36
                    topLeftRadius: Tokens.shape.full
                    bottomLeftRadius: Tokens.shape.full
                    topRightRadius: Tokens.shape.small
                    bottomRightRadius: Tokens.shape.small
                    color: Tokens.color.surfaceContainerHigh
                    FocusRing {
                        leftRadius: segmentTarget.height / 2
                        rightRadius: Tokens.shape.small
                        opacity: 1
                    }
                }
            }
        }
    }

    GallerySpecimen {
        name: "EdgeFade"
        note: "A list fades toward an edge with more past it: a mask, so it needs no colour of what it sits on. StyledListView and StyledFlickable carry it."
        GalleryState {
            label: "At the top (fades at the bottom)"
            StyledListView {
                id: fadeTop
                width: page.listWidth
                height: page.listHeight
                clip: true
                model: 12
                delegate: page.listRow
            }
        }
        GalleryState {
            label: "Scrolled (fades at both)"
            StyledListView {
                id: fadeMiddle
                width: page.listWidth
                height: page.listHeight
                clip: true
                smoothScroll: false
                model: 12
                delegate: page.listRow
                Component.onCompleted: positionViewAtIndex(5, ListView.Center)
            }
        }
    }

    GallerySpecimen {
        name: "StyledScrollBar"
        note: "end-4's thin scroll bar, shown while it is used; StyledFlickable and StyledListView carry one."
        GalleryState {
            label: "Shown (policy AlwaysOn)"
            StyledListView {
                width: page.listWidth
                height: page.listHeight
                clip: true
                model: 12
                delegate: page.listRow
                ScrollBar.vertical: StyledScrollBar { policy: ScrollBar.AlwaysOn }
            }
        }
        GalleryState {
            label: "At rest (as needed)"
            StyledListView {
                width: page.listWidth
                height: page.listHeight
                clip: true
                model: 12
                delegate: page.listRow
            }
        }
    }

    GallerySpecimen {
        name: "StyledFlickable"
        note: "A Flickable with the shell's wheel steps, eased scrolling and a StyledScrollBar."
        GalleryState {
            label: "Scrollable content"
            StyledFlickable {
                width: page.listWidth
                height: page.listHeight
                clip: true
                contentHeight: flickableText.implicitHeight
                StyledText {
                    id: flickableText
                    width: page.listWidth
                    wrapMode: Text.Wrap
                    text: page.longText + ". " + page.longText + ". " + page.longText + "."
                    color: Tokens.color.onSurface
                }
            }
        }
    }

    GallerySpecimen {
        name: "StyledListView"
        note: "end-4's ListView: rows that fade and pop in as they are added, the shell's wheel steps and its scroll bar."
        GalleryState {
            label: "Rows"
            StyledListView {
                width: page.listWidth
                height: page.listHeight
                clip: true
                model: 12
                delegate: page.listRow
            }
        }
        GalleryState {
            label: "Empty"
            StyledListView {
                width: page.listWidth
                height: page.listHeight
                model: 0
                delegate: page.listRow
            }
        }
    }
}
