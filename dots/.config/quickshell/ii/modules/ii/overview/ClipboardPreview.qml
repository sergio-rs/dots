import qs
import qs.modules.common
import qs.modules.common.models
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// The clipboard's selected entry whole, beside its list: what it holds, the few facts there are, and what can be done to
// it. What it says at once is from its row; its content comes a moment later (Cliphist.show) into room kept for it, so
// nothing moves. It takes no keys, as the search field keeps them: SearchWidget scrolls it and acts.
Rectangle {
    id: root
    property LauncherSearchResult result: null
    signal opened
    signal acted(string does)

    readonly property string key: root.result?.key ?? "" // The same once it is pinned, so it isn't read again
    readonly property string entry: root.result?.rawValue ?? ""
    readonly property var about: Cliphist.about(root.entry) ?? null
    readonly property var content: Cliphist.content
    readonly property string kind: !root.about || root.content?.text === undefined ? root.about?.kind ?? "" : root.content.link ? "link" : "text" // The row goes by a line cut short
    readonly property bool several: (root.content?.count ?? 0) > 1
    onKeyChanged: Qt.callLater(root.read) // Once for the steps the list takes to a new answer
    Component.onDestruction: Cliphist.show("")
    function read() {
        view.contentY = 0;
        Cliphist.show(root.entry);
    }
    function scroll(by) {
        view.contentY = Math.max(0, Math.min(view.contentHeight - view.height, view.contentY + by * view.height / 2));
    }

    // A link opens in the browser, and the launcher closes as it does for a copy; false for anything else
    function open() {
        if (root.kind !== "link")
            return false;
        Cliphist.open(root.entry);
        GlobalStates.overviewOpen = false;
        return true;
    }

    readonly property string language: root.content?.language ?? ""
    readonly property var link: root.content?.link ?? null
    readonly property var card: root.link?.known ? Cliphist.cardOf(root.key) : null
    readonly property string words: root.link || root.content?.color || root.language ? "" : root.content?.text ?? (root.several ? root.content.files.join("\n") : "")
    // What there is of it past what shows
    readonly property string more: root.several && root.content.count > root.content.files.length ? Translation.tr("and %1 more").arg(Translation.number(root.content.count - root.content.files.length, 0))
        : root.content?.cut ? Translation.tr("Only the first %1 characters are shown").arg(Translation.number(root.content.cut, 0)) : ""
    // Why there is nothing of it to show
    readonly property string problem: root.content?.unread || picture.failed ? Translation.tr("Couldn't read it")
        : root.content?.binary ? Translation.tr("This is neither text nor an image") : ""
    readonly property var facts: {
        const count = (one, many, number) => number === 1 ? one : many.arg(Translation.number(number, 0));
        const characters = root.content?.characters === undefined ? "" : count(Translation.tr("1 character"), Translation.tr("%1 characters"), root.content.characters);
        switch (root.kind) {
        case "image": return [[Translation.tr("Type"), `${Translation.tr("Image")} · ${root.about.format}`], [Translation.tr("Size"), root.about.size]];
        case "link": return [[Translation.tr("Type"), Translation.tr("Link")], root.link?.known ? [Translation.tr("Address"), root.about.label.replace(/^www\./, "")] : [Translation.tr("Length"), characters]];
        case "file": return [[Translation.tr("Type"), root.about.symbol === "file_copy" ? root.about.label : Translation.tr("File")],
            [Translation.tr("Folder"), !root.content?.files ? "" : root.content.folder || Translation.tr("Several")]];
        }
        if (root.content?.binary)
            return [[Translation.tr("Type"), Translation.tr("Other data")], [Translation.tr("Size"), Translation.tr("%1 bytes").arg(Translation.number(root.content.binary, 0))]];
        if (root.content?.text === undefined) // What a text is, its row doesn't know
            return [[Translation.tr("Type"), ""], [Translation.tr("Length"), ""]];
        return [[Translation.tr("Type"), root.content.color ? Translation.tr("Color") : root.language ? Translation.tr("Code") : Translation.tr("Text")],
            [Translation.tr("Length"), root.content.color ? characters : [root.language ? count(Translation.tr("1 line"), Translation.tr("%1 lines"), root.content.lines)
                : count(Translation.tr("1 word"), Translation.tr("%1 words"), root.content.words), characters].join(" · ")]];
    }

    color: Tokens.color.surfaceContainerHigh
    radius: Tokens.shape.largeIncreased

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: Tokens.space.inset.medium
        spacing: Tokens.space.inset.medium

        Rectangle { // What it holds
            id: well
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: Tokens.color.surfaceContainer
            radius: Tokens.nested(root.radius, Tokens.space.inset.medium)

            CliphistImage {
                id: picture
                objectName: "previewPicture"
                visible: root.kind === "image"
                anchors.centerIn: parent
                entry: root.kind === "image" ? root.entry : ""
                maxWidth: well.width - 2 * Tokens.space.inset.medium
                maxHeight: well.height - 2 * Tokens.space.inset.medium
            }

            StyledFlickable {
                id: view
                objectName: "previewText"
                visible: root.words !== "" || root.language !== "" || !!root.link
                readonly property real room: height - 2 * Tokens.space.inset.medium
                anchors.fill: parent
                smoothScroll: false
                clip: true
                contentHeight: page.implicitHeight + 2 * Tokens.space.inset.medium
                Column {
                    id: page
                    x: Tokens.space.inset.medium
                    y: Tokens.space.inset.medium
                    width: view.width - 2 * x
                    spacing: Appearance.sizes.sectionTitleGap
                    StyledText { // A short one, where it fits, is larger
                        id: large
                        visible: false
                        width: parent.width
                        text: !root.several && root.words.length <= 200 ? root.words : ""
                        wrapMode: Text.Wrap
                        font.pixelSize: Appearance.font.pixelSize.title
                    }
                    StyledText {
                        objectName: "previewWords"
                        visible: root.words !== ""
                        width: parent.width
                        text: root.words
                        wrapMode: Text.Wrap
                        verticalAlignment: Text.AlignTop
                        font.pixelSize: large.text !== "" && large.implicitHeight <= view.room ? Appearance.font.pixelSize.title : Appearance.font.pixelSize.small
                        color: Tokens.color.onSurface
                    }
                    Loader {
                        active: root.language !== ""
                        visible: active
                        width: parent.width
                        sourceComponent: CodeView {
                            text: root.content?.text ?? ""
                            language: root.language
                            viewTop: view.contentY - page.y
                            viewHeight: view.height
                        }
                    }
                    Loader {
                        active: !!root.link
                        visible: active
                        width: parent.width
                        sourceComponent: ClipboardLink {
                            link: root.link
                            card: root.card
                            favicon: root.about?.site ?? ""
                            room: view.room
                        }
                    }
                    StyledText {
                        visible: root.more !== ""
                        width: parent.width
                        text: root.more
                        wrapMode: Text.Wrap
                        font.pixelSize: Appearance.font.pixelSize.smallie
                        color: Tokens.color.subtext
                    }
                }
            }

            ClipboardColor {
                visible: !!root.content?.color
                anchors.fill: parent
                anchors.margins: Tokens.space.inset.medium
                ways: root.content?.color ?? null
                text: root.content?.color ? root.content.text.trim() : ""
                onCopied: text => {
                    GlobalStates.overviewOpen = false;
                    Quickshell.clipboardText = text;
                }
            }

            ColumnLayout { // A file, by its picture if it is one
                id: file
                objectName: "previewFile"
                visible: root.kind === "file" && !root.several && !!root.content?.files
                readonly property bool pictured: !!root.content?.picture
                anchors.centerIn: parent
                width: parent.width - 2 * Tokens.space.inset.medium
                height: pictured ? parent.height - 2 * Tokens.space.inset.medium : implicitHeight
                spacing: Tokens.space.imageLabelGap
                Item {
                    Layout.fillWidth: true
                    Layout.fillHeight: file.pictured
                    implicitHeight: placeholder.implicitHeight
                    Image { // Whole, and never larger than it is
                        id: thumbnail
                        objectName: "previewThumbnail"
                        readonly property real ratio: (QsWindow.window as QsWindow)?.devicePixelRatio ?? 1
                        readonly property real fit: Math.min(1, parent.width / Math.max(1, implicitWidth), parent.height / Math.max(1, implicitHeight))
                        anchors.centerIn: parent
                        width: implicitWidth * fit
                        height: implicitHeight * fit
                        source: file.pictured ? `file://${root.content.picture}` : ""
                        sourceSize: Qt.size(Math.round(parent.width * ratio), Math.round(parent.height * ratio))
                        autoTransform: true // A phone's photo lies on its side, and says so
                        asynchronous: true
                        cache: false
                    }
                    MaterialSymbol {
                        id: placeholder
                        visible: thumbnail.status === Image.Null || thumbnail.status === Image.Error
                        anchors.centerIn: parent
                        text: root.about?.symbol ?? ""
                        iconSize: Appearance.sizes.iconButtonExtraLargeIcon
                        color: Tokens.color.onSurfaceVariant
                    }
                }
                StyledText {
                    Layout.fillWidth: true
                    text: root.content?.files?.[0] ?? ""
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap
                    maximumLineCount: 3
                    elide: Text.ElideRight
                    font.pixelSize: Appearance.font.pixelSize.large
                    font.weight: Font.Medium
                    color: Tokens.color.onSurface
                }
                StyledText {
                    Layout.fillWidth: true
                    visible: root.content?.gone ?? false
                    text: Translation.tr("It is no longer there")
                    horizontalAlignment: Text.AlignHCenter
                    color: Tokens.color.subtext
                }
            }

            PopupCallout {
                visible: root.problem !== ""
                anchors { // Where the text starts
                    top: parent.top
                    left: parent.left
                    right: parent.right
                    margins: Tokens.space.inset.medium
                }
                text: root.problem
            }
        }

        Repeater { // Always two, so what holds the content is one size for every entry
            model: 2
            RowLayout {
                id: fact
                required property int index
                objectName: "previewFact"
                readonly property string label: root.facts[index][0]
                readonly property string value: root.facts[index][1]
                Layout.leftMargin: Appearance.sizes.iconTextSpacingCompact
                Layout.rightMargin: Appearance.sizes.iconTextSpacingCompact
                Layout.topMargin: index > 0 ? Appearance.sizes.iconTextSpacingCompact - parent.spacing : 0
                spacing: Appearance.sizes.sectionTitleGap
                StyledText {
                    text: fact.label
                    font.pixelSize: Appearance.font.pixelSize.summary
                    color: Tokens.color.subtext
                }
                StyledText {
                    Layout.fillWidth: true
                    text: fact.value
                    horizontalAlignment: Text.AlignRight
                    elide: Text.ElideMiddle
                    font.pixelSize: Appearance.font.pixelSize.summary
                    color: Tokens.color.onSurface
                }
            }
        }

        RowLayout {
            spacing: Appearance.sizes.sectionItemSpacing
            PopupButton {
                variant: "filled"
                symbol: "keyboard_return"
                label: root.result?.verb ?? ""
                focusPolicy: Qt.NoFocus // The search field keeps the keys
                onClicked: root.opened()
            }
            Item {
                Layout.fillWidth: true
            }
            PopupButton {
                objectName: "previewOpen"
                visible: root.kind === "link"
                variant: "icon"
                size: "small"
                symbol: "open_in_new"
                tip: Translation.tr("Open (Ctrl+O)")
                focusPolicy: Qt.NoFocus
                onClicked: root.open()
            }
            Repeater {
                model: 3
                PopupButton {
                    required property int index
                    readonly property var act: root.result?.actions[index] ?? null
                    visible: act?.does !== "copy" || Cliphist.pastes // Else the first button copies
                    variant: "icon"
                    size: "small"
                    symbol: act?.iconName ?? ""
                    tip: act?.name ?? ""
                    focusPolicy: Qt.NoFocus
                    onClicked: root.acted(act.does)
                }
            }
        }
    }
}
