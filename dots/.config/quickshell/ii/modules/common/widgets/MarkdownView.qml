pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts
import Quickshell

// A text someone else wrote in Markdown (functions/Markdown), at a sidebar's sizes: its first `lines`, fading where they
// are cut, until more is asked for, and then a step more each time, as a long one is hundreds of blocks. It fetches and
// opens nothing: a picture is a link, and a link that may be opened is the caller's to open (linkActivated).
ColumnLayout {
    id: root
    property string text
    property int lines: 12
    property real pixelSize: Appearance.font.pixelSize.small
    property int weight: Font.Normal
    property color color: Tokens.color.onSurface
    property bool compact: false // Closer lines and blocks, for a card among others (a notification)
    property string numberLinks // Where a "#12" in it leads, with the number put after it; none and it's letters
    property bool copies: false // It may hold commands to run: each has a box of its own (Markdown.withCommands) with Copy in it
    signal linkActivated(string link)

    readonly property var content: root.copies ? Markdown.withCommands(Markdown.read(root.text)) : Markdown.read(root.text)
    readonly property int step: 40 // Blocks more each time
    property int asked: 0 // Times more was asked for
    onTextChanged: root.asked = 0
    readonly property int held: Math.min(root.content.blocks.length, root.lines + root.asked * root.step)
    readonly property int heldText: 200 * (root.lines + root.asked * root.step) // Letters of each block: one alone can be the whole text
    readonly property bool unheld: root.held < root.content.blocks.length
        || root.content.blocks.slice(0, root.held).some(block => (block.cells ?? [block.text ?? ""]).some(text => text.length > root.heldText))
    readonly property real lineHeight: root.compact ? 1 : Appearance.font.readingLineHeight
    readonly property real lineStep: Math.ceil(line.height) * root.lineHeight // A line of text as it's drawn
    readonly property real foldedHeight: root.lines * root.lineStep
    // Cut only where it hides more than the button would take
    readonly property bool folded: root.asked === 0 && (all.implicitHeight > root.foldedHeight + 2 * root.lineStep || root.unheld)
    readonly property bool more: root.folded || root.unheld
    readonly property bool endsInButton: root.more || root.asked > 0
    readonly property var look: ({
        link: String(Tokens.color.primary), fill: String(Tokens.color.surfaceContainerHighest),
        mono: Appearance.font.family.monospace, monoSize: Appearance.font.pixelSize.smallie, symbols: Appearance.font.family.iconMaterial
    })
    Layout.fillWidth: true
    spacing: 0

    // From the block above to this one
    function gapOver(block, above) {
        if (!above || (block.kind === "row" && !block.head))
            return 0;
        if (block.near)
            return Appearance.sizes.sectionItemSpacing;
        if (block.level > 0)
            return root.compact || above.level > 0 ? Tokens.space.groupGap : block.level < 3 ? Appearance.sizes.panelBlockSpacing : Appearance.sizes.popupMargin;
        return root.compact || above.level > 0 ? Appearance.sizes.settingsRowVerticalPadding : Tokens.space.groupGap;
    }

    FontMetrics {
        id: line
        font.family: Appearance.font.family.main
        font.pixelSize: root.pixelSize
    }

    Flickable { // It never scrolls: it cuts what is folded away, and fades there
        id: view
        Layout.fillWidth: true
        interactive: false
        clip: root.folded
        implicitHeight: root.folded ? Math.min(all.implicitHeight, root.foldedHeight) : all.implicitHeight
        contentWidth: width
        contentHeight: all.implicitHeight
        layer.enabled: root.folded
        layer.effect: EdgeFade { target: view }

        Column {
            id: all
            width: view.width
            Repeater {
                model: ScriptModel { values: Array.from({length: root.held}, (_, i) => i) }
                Item {
                    id: block
                    required property int modelData
                    readonly property var made: root.content.blocks[block.modelData] ?? {kind: "text", text: "", level: 0, lead: [], near: false}
                    readonly property real gap: root.gapOver(block.made, root.content.blocks[block.modelData - 1])
                    width: all.width
                    // On whole pixels, or a marker and its words, rounded apart, are a pixel or two off each other
                    implicitHeight: block.gap + Math.round(Math.max(block.made.text === "" ? root.lineStep : 0, body.item?.height ?? 0))

                    Row {
                        id: lead
                        height: parent.height
                        Repeater {
                            model: block.made.lead
                            Lead {
                                gap: block.gap
                                height: lead.height
                            }
                        }
                    }
                    Loader {
                        id: body
                        x: lead.width
                        y: block.gap
                        width: block.width - x
                        sourceComponent: ({text: words, code: code, row: row, rule: rule})[block.made.kind]
                    }
                    Component {
                        id: words
                        Words {
                            markdown: block.made.text
                            font.pixelSize: Math.max(root.pixelSize, [0, Appearance.font.pixelSize.large, Appearance.font.pixelSize.normal][block.made.level] ?? 0)
                            strong: block.made.level > 0
                        }
                    }
                    Component {
                        id: code
                        Rectangle {
                            objectName: "markdownCode"
                            implicitHeight: Math.max(written.implicitHeight + 2 * written.y, copy.active ? copy.height + 2 * copy.inset : 0)
                            radius: Tokens.shape.small
                            color: Tokens.seeThrough.surfaceContainerHighest
                            StyledText {
                                id: written
                                x: Tokens.space.inset.medium
                                y: root.compact && !root.copies ? Tokens.space.inset.small : Tokens.space.inset.medium
                                width: parent.width - 2 * x - (copy.active ? copy.width : 0)
                                text: Markdown.breakable(block.made.text.slice(0, root.heldText))
                                wrapMode: Text.WrapAtWordBoundaryOrAnywhere
                                font.family: Appearance.font.family.monospace
                                font.pixelSize: Appearance.font.pixelSize.smallie
                                color: Tokens.color.onSurface
                            }
                            Loader {
                                id: copy
                                readonly property real inset: Appearance.sizes.sectionSpacing
                                active: root.copies
                                anchors.right: parent.right
                                anchors.top: parent.top
                                anchors.margins: inset
                                sourceComponent: PopupButton { // All of it, and as it was written, whatever of it shows
                                    id: copyButton
                                    objectName: "markdownCopy"
                                    property bool copied: false
                                    variant: "icon"
                                    symbol: copied ? "check" : "content_copy"
                                    tip: copied ? Translation.tr("Copied") : Translation.tr("Copy the command")
                                    about: block.made.text.split("\n")[0].slice(0, 80)
                                    onClicked: {
                                        Quickshell.clipboardText = block.made.text;
                                        copied = true;
                                        copiedTimer.restart();
                                    }
                                    Timer {
                                        id: copiedTimer
                                        interval: 2000
                                        onTriggered: copyButton.copied = false
                                    }
                                }
                            }
                        }
                    }
                    Component {
                        id: row
                        TableRow { made: block.made }
                    }
                    Component {
                        id: rule
                        Item {
                            implicitHeight: Tokens.space.groupGap
                            Rectangle {
                                anchors.verticalCenter: parent.verticalCenter
                                width: parent.width
                                height: 1
                                color: Tokens.color.outlineVariant
                            }
                        }
                    }
                }
            }
        }
    }
    PopupButton {
        objectName: "markdownMore"
        visible: root.endsInButton
        Layout.leftMargin: -ButtonVariants.sizes.small.padding // Its label's ink on the text's start
        variant: "text"
        opens: false
        label: root.more ? Translation.tr("Show more") : Translation.tr("Show less")
        onClicked: root.asked = root.more ? root.asked + 1 : 0
    }

    // What a block is inside of: a quote's line, or a list item's marker over the room its text hangs from
    component Lead: Item {
        id: cell
        required property var modelData
        property real gap
        readonly property bool boxed: cell.modelData.checked === true || cell.modelData.checked === false
        width: cell.modelData.quote ? Tokens.space.groupGap : Math.max(Appearance.sizes.rowIconSlot, widest.advanceWidth + Appearance.sizes.sectionSpacing)
        TextMetrics {
            id: widest
            font.family: Appearance.font.family.main
            font.pixelSize: root.pixelSize
            text: cell.modelData.list?.widest ?? ""
        }
        Rectangle {
            objectName: "markdownQuote"
            visible: cell.modelData.quote
            y: cell.modelData.first ? cell.gap : 0
            width: Appearance.sizes.trendStroke
            height: parent.height - y
            radius: width / 2
            color: Tokens.color.outline
        }
        StyledText {
            visible: !cell.boxed && !cell.modelData.quote
            y: cell.gap
            text: cell.modelData.marker ?? ""
            font.pixelSize: root.pixelSize
            color: Tokens.color.onSurfaceVariant
        }
        MaterialSymbol {
            objectName: "markdownBox"
            visible: cell.boxed
            y: cell.gap + (line.height - height) / 2
            text: cell.modelData.checked ? "check_box" : "check_box_outline_blank"
            fill: cell.modelData.checked ? 1 : 0
            iconSize: root.pixelSize
            color: cell.modelData.checked ? Tokens.color.primary : Tokens.color.onSurfaceVariant
        }
    }

    // A block's text: markup, but all of it Markdown.html's own
    component Words: StyledText {
        id: words
        property string markdown
        property bool strong: false
        objectName: "markdownWords"
        textFormat: Text.RichText
        text: Markdown.html(Markdown.runs(words.markdown.slice(0, root.heldText), root.content.refs, root.numberLinks), root.look)
        wrapMode: Text.Wrap
        lineHeight: words.strong ? 1 : root.lineHeight
        height: contentHeight // Its implicit one leaves out the last line's share of lineHeight
        verticalAlignment: Text.AlignTop
        axes: ({wdth: 100}) // Its weight is the font's, so bold can differ from it
        font.pixelSize: root.pixelSize
        font.weight: words.strong ? Font.DemiBold : root.weight
        color: root.color
        onLinkActivated: link => root.linkActivated(link)
        onHoveredLinkChanged: {
            if (words.hoveredLink.length === 0)
                return;
            tip.x = hover.mouseX;
            tip.y = hover.mouseY;
            tip.address = words.hoveredLink;
            tip.active = true;
        }
        PointingHandLinkHover { id: hover }
        Loader { // Where a link leads, as its name says little of it
            id: tip
            property string address
            active: false
            sourceComponent: StyledToolTip {
                text: tip.address
                extraVisibleCondition: words.hoveredLink.length > 0
            }
        }
    }

    // A table's row. Where its columns' longest words don't fit side by side, each row is a list of its own instead: its
    // first cell, then each other one under its column's name.
    component TableRow: Item {
        id: tableRow
        required property var made
        readonly property var table: tableRow.made.table
        readonly property real gap: Tokens.space.groupGap
        readonly property var widths: {
            const room = tableRow.width - tableRow.gap * (tableRow.table.aligns.length - 1);
            const measure = text => Math.ceil(line.advanceWidth(text) * 1.1); // Bold is wider
            const least = tableRow.table.words.map(measure);
            const want = tableRow.table.wants.map((text, i) => Math.max(0, measure(text) - least[i]));
            const spare = room - least.reduce((sum, width) => sum + width, 0);
            const wanted = want.reduce((sum, width) => sum + width, 0);
            return spare < 0 ? [] : least.map((width, i) => width + want[i] * Math.min(1, spare / Math.max(1, wanted)));
        }
        readonly property bool stacked: tableRow.widths.length === 0
        objectName: tableRow.stacked ? "markdownStackedRow" : "markdownRow"
        implicitHeight: tableRow.stacked && tableRow.made.head ? 0 : cells.implicitHeight + 2 * cells.y + 1
        visible: implicitHeight > 0

        Grid {
            id: cells
            y: Appearance.sizes.sectionSpacing
            columns: tableRow.stacked ? 1 : tableRow.table.aligns.length
            columnSpacing: tableRow.gap
            rowSpacing: Appearance.sizes.sectionItemSpacing
            Repeater {
                model: tableRow.made.cells
                Column {
                    id: cell
                    required property string modelData
                    required property int index
                    readonly property bool named: tableRow.stacked && cell.index > 0
                    visible: !cell.named || cell.modelData.length > 0
                    width: tableRow.widths[cell.index] ?? tableRow.width
                    Words {
                        visible: cell.named
                        width: parent.width
                        markdown: cell.named ? tableRow.table.heads[cell.index] : ""
                        font.pixelSize: Appearance.font.pixelSize.smallie
                        color: Tokens.color.onSurfaceVariant
                    }
                    Words {
                        width: parent.width
                        markdown: cell.modelData
                        strong: tableRow.made.head || (tableRow.stacked && cell.index === 0)
                        horizontalAlignment: tableRow.stacked ? Text.AlignLeft
                            : ({left: Text.AlignLeft, center: Text.AlignHCenter, right: Text.AlignRight})[tableRow.table.aligns[cell.index]]
                    }
                }
            }
        }
        Rectangle {
            anchors.bottom: parent.bottom
            width: parent.width
            height: 1
            color: Tokens.color.outlineVariant
        }
    }
}
