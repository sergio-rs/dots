// pragma NativeMethodBehavior: AcceptThisObject
import qs
import qs.services
import qs.modules.common
import qs.modules.common.models
import qs.modules.common.widgets
import qs.modules.common.functions
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets
import Quickshell.Hyprland

RippleButton {
    id: root
    focusPolicy: Qt.NoFocus // The search field keeps the keys
    property LauncherSearchResult entry
    property string query
    property bool entryShown: entry?.shown ?? true
    property string itemType: entry?.type ?? Translation.tr("App")
    property string itemName: entry?.name ?? ""
    Accessible.name: StringUtils.spoken([root.itemName, root.subtitle])
    property var iconType: entry?.iconType
    property string iconName: entry?.iconName ?? ""
    property var itemExecute: entry?.execute
    property var fontType: switch(entry?.fontType) {
        case LauncherSearchResult.FontType.Monospace:
            return "monospace"
        case LauncherSearchResult.FontType.Normal:
            return "main"
        default:
            return "main"
    }
    property string itemClickActionName: entry?.verb ?? Translation.tr("Open")
    property string bigText: entry?.iconType === LauncherSearchResult.IconType.Text ? entry?.iconName ?? "" : ""
    // An app whose icon can't be found (no Icon=, a name the theme lacks, a file that is gone) shows the app symbol
    // in the circle a symbol row has, not the theme's missing-image glyph
    readonly property bool iconFound: Quickshell.iconPath(root.iconName, true).length > 0
    property string materialSymbol: entry.iconType === LauncherSearchResult.IconType.Material ? entry?.iconName ?? "" : "apps"

    visible: root.entryShown
    required property real horizontalMargin // The row's container in from the list's sides
    property bool current: false // The one Enter opens
    readonly property bool previewed: root.entry?.previewed ?? false
    readonly property bool selected: root.current || root.hovered && !root.previewed // Beside a preview, the one it shows
    signal chosen // A click on one that is previewed: a second one opens it
    // The Pixel's search results: each row a container of a group (a segmented PopupRow's), its ends round
    property bool first: true
    property bool last: true
    readonly property bool hasActions: !root.previewed && (root.entry?.actions ?? []).length > 0 // The preview has them
    readonly property bool twoLines: root.subtitle !== ""
    // Its kind under its name, unless its group's heading says it, or it is an app
    readonly property string subtitle: !(root.entry?.isApp ?? false) && root.itemType !== (root.entry?.section ?? "") ? root.itemType : ""

    // M3's list item at the desktop's compact density: 48 for one line, 64 for two
    implicitHeight: root.twoLines ? Appearance.sizes.listRowTwoLineHeight : Appearance.sizes.listRowHeight
    implicitWidth: rowLayout.implicitWidth + root.horizontalMargin * 2 + Appearance.sizes.groupRowSidePadding * 2
    property color colForeground: selected ? Tokens.color.onSecondaryContainer : Tokens.color.onSurface

    readonly property string highlightPrefix: `<u><font color="${Tokens.color.primary}">`
    readonly property string highlightSuffix: `</font></u>`
    // The words typed, where they are in the name whole; else its letters in their order, which is close to how the
    // fuzzy search matches but not the same
    function highlightContent(content, query) {
        if (!query || content == query || fontType === "monospace")
            return StringUtils.escapeHtml(content);
        const name = StringUtils.fold(content), typed = StringUtils.fold(query), words = typed.split(/\s+/).filter(word => word);
        const marked = Array(content.length).fill(false);
        if (words.every(word => name.includes(word))) {
            words.forEach(word => marked.fill(true, name.indexOf(word), name.indexOf(word) + word.length));
        } else {
            let at = 0;
            for (let i = 0; i < content.length && at < typed.length; i++)
                marked[i] = name[i] === typed[at] && ++at > 0;
        }
        let result = "";
        for (let i = 0, end; i < content.length; i = end) { // A run of letters at a time
            for (end = i + 1; end < content.length && marked[end] === marked[i]; end++) {}
            const run = StringUtils.escapeHtml(content.slice(i, end));
            result += marked[i] ? root.highlightPrefix + run + root.highlightSuffix : run;
        }
        return result;
    }
    property string displayContent: highlightContent(root.itemName, root.query)

    // A group's ends round, the corners between its rows small (PopupRow's); the selected one keeps them, in the
    // selected fill
    readonly property real topRadius: root.first ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
    readonly property real bottomRadius: root.last ? Tokens.shape.largeIncreased : Tokens.shape.extraSmall
    background: StateSurface {
        anchors.fill: root
        anchors.leftMargin: root.horizontalMargin
        anchors.rightMargin: root.horizontalMargin
        restColor: Tokens.color.surfaceContainerHigh
        selected: root.selected
        hovered: root.hovered
        pressed: root.down // Enter opens it and closes the overview at once, with no layer to fade in
        instant: !root.hovered && !root.down // The keys move the selection at once; the pointer's hover and press fade
        topLeftRadius: root.topRadius
        topRightRadius: root.topRadius
        bottomLeftRadius: root.bottomRadius
        bottomRightRadius: root.bottomRadius
    }

    onClicked: {
        if (root.previewed && !root.current)
            return root.chosen();
        if (!root.entry.stays)
            GlobalStates.overviewOpen = false
        root.itemExecute()
    }
    function act(does) { // A key that does what one of its actions does; false if it has none
        const action = root.entry.actions.find(action => action.does === does);
        action?.execute();
        return !!action;
    }

    RowLayout {
        id: rowLayout
        // The Pixel's row: its leading slot and text 16 in, 12 between them; an action button 4 in from the end
        spacing: Appearance.sizes.groupRowIconGap
        anchors.fill: parent
        anchors.leftMargin: root.horizontalMargin + Appearance.sizes.groupRowSidePadding
        anchors.rightMargin: root.horizontalMargin + (root.hasActions ? (Appearance.sizes.listRowHeight - ButtonVariants.sizes.small.height) / 2 : Appearance.sizes.groupRowSidePadding)

        // Icon
        Loader {
            id: iconLoader
            visible: sourceComponent !== null
            Layout.preferredWidth: Appearance.sizes.launcherLeadingSize
            Layout.preferredHeight: Appearance.sizes.launcherLeadingSize
            active: true
            sourceComponent: switch(root.iconType) {
                case LauncherSearchResult.IconType.Material:
                    return materialSymbolComponent
                case LauncherSearchResult.IconType.Text:
                    return bigTextComponent
                case LauncherSearchResult.IconType.System:
                    return root.iconFound ? iconImageComponent : materialSymbolComponent
                case LauncherSearchResult.IconType.Site:
                    return siteComponent
                case LauncherSearchResult.IconType.Copied:
                    return copiedComponent
                case LauncherSearchResult.IconType.None:
                    return null
                default:
                    return null
            }
        }

        Component {
            id: iconImageComponent
            Item {
                IconImage {
                    anchors.centerIn: parent
                    source: Quickshell.iconPath(root.iconName)
                    implicitSize: Appearance.sizes.launcherAppIconSize
                }
            }
        }

        Component {
            id: materialSymbolComponent
            SymbolCircle {
                symbol: root.materialSymbol
            }
        }

        component SymbolCircle: Rectangle { // The Pixel's symbol in a circle
            property alias symbol: glyph.text
            property alias symbolShown: glyph.visible
            radius: Tokens.shape.full
            color: root.selected ? Tokens.color.surfaceContainerLowest : Tokens.color.surfaceContainer
            MaterialSymbol {
                id: glyph
                anchors.centerIn: parent
                iconSize: Appearance.font.pixelSize.hugeass
                color: root.selected ? Tokens.color.onSurface : Tokens.color.onSurfaceVariant
            }
        }

        Component { // A link's site, by its icon once there is one
            id: siteComponent
            SymbolCircle {
                symbol: "link"
                symbolShown: site.status !== Image.Ready
                Favicon {
                    id: site
                    anchors.centerIn: parent
                    size: Appearance.sizes.rowIconSlot
                    url: root.iconName
                }
            }
        }

        Component {
            id: copiedComponent
            CliphistImage {
                entry: root.iconName
                crop: true
                maxWidth: Appearance.sizes.launcherLeadingSize
                maxHeight: Appearance.sizes.launcherLeadingSize
                radius: Tokens.shape.small
            }
        }

        Component {
            id: bigTextComponent
            StyledText {
                text: root.bigText
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
                font.pixelSize: Appearance.font.pixelSize.huge
                color: root.colForeground
            }
        }

        // Main text
        ColumnLayout {
            id: contentColumn
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignVCenter
            spacing: 0
            StyledText { // Item name/content
                Layout.fillWidth: true
                id: nameText
                textFormat: Text.StyledText // RichText also works, but StyledText ensures elide work
                font.pixelSize: Appearance.font.pixelSize.normal
                font.family: Appearance.font.family[root.fontType]
                color: root.colForeground
                horizontalAlignment: Text.AlignLeft
                elide: Text.ElideRight
                text: root.selected ? StringUtils.escapeHtml(root.itemName) : root.displayContent
            }
            StyledText { // Its second line, the Pixel's 14 px summary
                Layout.fillWidth: true
                visible: root.twoLines
                font.pixelSize: Appearance.font.pixelSize.summary
                color: root.selected ? Tokens.color.onSecondaryContainer : Tokens.color.subtext
                elide: Text.ElideRight
                text: root.subtitle
            }
        }

        // Action text
        StyledText {
            Layout.fillWidth: false
            visible: root.selected && !root.previewed
            id: clickAction
            font.pixelSize: Appearance.font.pixelSize.summary
            color: Tokens.color.onSecondaryContainer
            horizontalAlignment: Text.AlignRight
            text: root.itemClickActionName
        }

        MaterialSymbol {
            visible: text !== ""
            text: root.entry?.mark ?? ""
            iconSize: Appearance.font.pixelSize.larger
            color: root.selected ? Tokens.color.onSecondaryContainer : Tokens.color.subtext
        }

        RowLayout {
            visible: root.hasActions
            spacing: Appearance.sizes.sectionItemSpacing
            Repeater {
                model: (root.entry.actions ?? []).slice(0, 4)
                delegate: PopupButton {
                    required property var modelData
                    readonly property bool material: modelData.iconType === LauncherSearchResult.IconType.Material || !modelData.iconName
                    readonly property bool found: material || Quickshell.iconPath(modelData.iconName, true).length > 0
                    variant: "icon"
                    size: "small"
                    symbol: material ? (modelData.iconName || "video_settings") : found ? "" : "apps"
                    image: material || !found ? "" : modelData.iconName
                    tint: root.colForeground
                    tip: modelData.name
                    focusPolicy: Qt.NoFocus // The search field keeps the keys
                    onClicked: modelData.execute()
                }
            }
        }

    }
}
