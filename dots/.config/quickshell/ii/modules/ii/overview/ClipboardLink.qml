pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell.Widgets

// A copied link: its site and its address in parts, to read, or what its site says it leads to once it has (`card`,
// Cliphist.cardOf), whole and at once. A video or a song is its picture over its title; a post, its author over it.
Item {
    id: root
    property var link: null // Cliphist.content's `link`
    property var card: null
    property string favicon // The site whose icon may be asked for, as its row does; "" for none
    property real room: 0 // What shows of it at once, which a picture fills

    readonly property bool tall: root.card?.tall ?? false
    readonly property string site: (root.link?.site ?? "").replace(/^www\./, "")
    readonly property var parts: {
        const link = root.link;
        if (!link || root.card)
            return [];
        return [[Translation.tr("User"), link.user], [Translation.tr("Path"), link.path.join(" › ")], ...link.parameters,
            ["", link.more > 0 ? Translation.tr("and %1 more").arg(Translation.number(link.more, 0)) : ""], [Translation.tr("Section"), link.section]]
            .filter((part, at) => part[1] !== "" || at > 1 && part[0] !== "" && at < link.parameters.length + 2);
    }
    implicitHeight: root.tall ? root.room : page.implicitHeight

    component Who: RowLayout { // The site's icon, or its author's picture, and a name
        id: who
        property string name
        property string under
        property string picture
        spacing: Appearance.sizes.groupRowIconGap
        ClippingRectangle {
            implicitWidth: Appearance.sizes.launcherLeadingSize
            implicitHeight: Appearance.sizes.launcherLeadingSize
            radius: Tokens.shape.full
            color: Tokens.color.surfaceContainerHigh
            MaterialSymbol {
                visible: face.status !== Image.Ready && icon.item?.status !== Image.Ready
                anchors.centerIn: parent
                text: "link"
                iconSize: Appearance.font.pixelSize.hugeass
                color: Tokens.color.onSurfaceVariant
            }
            Loader {
                id: icon
                active: root.favicon !== ""
                visible: face.status !== Image.Ready
                anchors.centerIn: parent
                sourceComponent: Favicon {
                    size: Appearance.sizes.rowIconSlot
                    url: root.favicon
                }
            }
            Image {
                id: face
                anchors.fill: parent
                source: who.picture
                sourceSize: Qt.size(width * Screen.devicePixelRatio, height * Screen.devicePixelRatio)
                fillMode: Image.PreserveAspectCrop
                mipmap: true
                asynchronous: true
                cache: false
            }
        }
        ColumnLayout {
            spacing: 0
            StyledText {
                Layout.fillWidth: true
                text: who.name
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.normal
                color: Tokens.color.onSurface
            }
            StyledText {
                Layout.fillWidth: true
                visible: text !== ""
                text: who.under
                elide: Text.ElideRight
                font.pixelSize: Appearance.font.pixelSize.summary
                color: Tokens.color.subtext
            }
        }
    }

    ColumnLayout {
        id: page
        objectName: "previewLink"
        width: root.width
        height: root.tall ? root.room : implicitHeight
        spacing: Tokens.space.inset.medium

        Who {
            visible: !root.tall
            name: root.card?.by || root.site
            under: !root.card ? Translation.tr("Opens in your browser") : root.card.under || (root.card.by ? root.site : "")
            picture: root.card?.picture ?? ""
        }

        Item { // The picture: a wide one fills its room, a cover is whole
            id: frame
            visible: root.tall
            Layout.fillWidth: true
            Layout.fillHeight: true
            ClippingRectangle {
                anchors.centerIn: parent
                readonly property bool wide: shot.implicitWidth > 1.2 * shot.implicitHeight
                width: wide ? frame.width : Math.min(frame.width, frame.height * shot.implicitWidth / Math.max(1, shot.implicitHeight))
                height: frame.height
                radius: Tokens.shape.small
                color: "transparent"
                Image {
                    id: shot
                    objectName: "previewShot"
                    anchors.fill: parent
                    source: root.tall ? root.card.picture : ""
                    sourceSize: Qt.size(root.width * Screen.devicePixelRatio, root.room * Screen.devicePixelRatio) // No larger than it can show: a small file can be a huge picture
                    fillMode: Image.PreserveAspectCrop
                    mipmap: true
                    asynchronous: true
                    cache: false
                }
            }
            MaterialSymbol {
                visible: shot.status === Image.Null || shot.status === Image.Error
                anchors.centerIn: parent
                text: "link"
                iconSize: Appearance.sizes.iconButtonExtraLargeIcon
                color: Tokens.color.onSurfaceVariant
            }
        }

        StyledText {
            visible: text !== ""
            Layout.fillWidth: true
            text: root.card?.title ?? ""
            wrapMode: Text.Wrap
            maximumLineCount: root.tall ? 2 : 5
            elide: Text.ElideRight
            font.pixelSize: Appearance.font.pixelSize.large
            font.weight: Font.Medium
            color: Tokens.color.onSurface
        }
        StyledText { // A post's
            visible: text !== ""
            Layout.fillWidth: true
            text: root.card?.text ?? ""
            wrapMode: Text.Wrap
            lineHeight: Appearance.font.readingLineHeight
            font.pixelSize: root.card?.title ? Appearance.font.pixelSize.normal : Appearance.font.pixelSize.large
            color: Tokens.color.onSurface
        }

        Who {
            visible: root.tall
            name: root.site
            under: root.card?.by ?? ""
        }

        GridLayout {
            visible: root.parts.length > 0
            columns: 2
            columnSpacing: Appearance.sizes.sectionTitleGap
            rowSpacing: Appearance.sizes.sectionItemSpacing
            Repeater {
                model: 2 * root.parts.length
                StyledText {
                    required property int index
                    readonly property bool isName: index % 2 === 0
                    objectName: "previewPart"
                    Layout.fillWidth: !isName
                    Layout.maximumWidth: isName ? root.width / 3 : -1
                    Layout.alignment: Qt.AlignTop
                    text: root.parts[index >> 1]?.[index % 2] ?? ""
                    wrapMode: isName ? Text.NoWrap : Text.Wrap
                    elide: isName ? Text.ElideRight : Text.ElideNone
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: isName ? Tokens.color.subtext : Tokens.color.onSurface
                }
            }
        }
    }
}
