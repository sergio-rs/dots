pragma ComponentBehavior: Bound

import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// One request's page, a book's or a manga's, in the left sidebar's Read tab or the Reading card, under a back heading: its
// cover, how it stands, what can be done about it and the way to it in the library's requests service; then, for a copy
// that waits for a yes, the others to choose from, why it was held, what the file is, its pictures and its first words; for
// one not found, why and since when. Only what the service says (ReadRequestWords): it gives no steps and no times to come.
// All in a list's header, so it scrolls as one within the room it has.
GroupedList {
    id: root
    required property QtObject host // As ReadingBookPage's
    required property real room
    required property string request // The row's key
    readonly property var known: ReadRequests.find(root.request)
    property var item: root.known
    onKnownChanged: if (root.known !== null) root.item = root.known // Gone from the lists, it stays what it was, and says so
    Component.onCompleted: {
        root.item = root.known; // No binding from here: it would empty with the lists
        ReadRequests.watchers++;
    }
    Component.onDestruction: ReadRequests.watchers--
    readonly property bool held: root.item?.state === "held"
    readonly property var copies: root.held ? ReadRequests.takeable(root.item) : []
    readonly property var copy: root.held ? ReadRequests.copyOf(root.item) : null
    readonly property var refused: root.held ? root.item.choices.filter(copy => copy.refused) : []
    readonly property string who: root.item ? ReadRequestWords.who(root.item) : ""
    readonly property bool tried: root.item?.state === "notfound" && root.item.tried.length > 0
    readonly property string answer: root.item ? ReadRequestWords.answer(root.item) : ""
    implicitHeight: root.room > 0 ? Math.min(root.contentHeight, root.room) : root.contentHeight
    interactive: root.contentHeight > root.height

    header: Item {
        width: root.width
        implicitHeight: column.implicitHeight
        ColumnLayout {
            id: column
            width: parent.width
            spacing: Appearance.sizes.panelBlockSpacing

            MediaItemHead {
                objectName: "requestHead"
                Layout.fillWidth: true
                visible: root.item !== null
                cover: root.item?.cover ?? ""
                icon: root.item?.kind === "manga" ? "auto_stories" : "book"
                headline: root.item ? ReadRequestWords.headline(root.item) : ""
                facts: root.item ? RequestWords.joined([ReadRequestWords.kind(root.item), root.item.state === "asked" && root.item.kind === "manga" ? Translation.tr("The whole series")
                    : root.item.volume !== null ? Translation.tr("Volume %1").arg(root.item.volume) : "", root.item.author]) : ""
                ReadRequestActions {
                    item: root.known
                    copy: root.copy
                }
                PopupButton {
                    objectName: "openThere"
                    visible: root.known !== null && ReadRequests.on
                    variant: "icon"
                    symbol: "open_in_new"
                    tip: Translation.tr("Open in the library's requests")
                    onClicked: root.host.leave(() => Library.openUrl(`${ReadRequests.url}/#requests/${encodeURIComponent(root.request)}`))
                }
            }

            PopupCallout { // What came of an answer
                objectName: "answer"
                visible: text.length > 0
                icon: root.item && ReadRequestWords.troubled(root.item) ? "error" : "schedule"
                error: root.item !== null && ReadRequestWords.troubled(root.item)
                busy: root.item !== null && ReadRequests.inHand(root.item)?.state === "sending"
                text: root.answer
            }
            PopupSection {
                visible: root.known === null || ReadRequests.doubtful
                PopupRow {
                    objectName: "requestGone"
                    visible: root.known === null
                    busy: !ReadRequests.load.has && ReadRequests.load.errorKind.length === 0
                    icon: "search_off"
                    label: busy ? Translation.tr("Loading") : Translation.tr("It isn't among the requests any more")
                    muted: true
                }
                ReadRequestsProblem {}
            }

            PopupSection {
                visible: root.who.length > 0 || root.tried
                PopupRow {
                    objectName: "requestWho"
                    visible: root.who.length > 0
                    icon: root.item?.by.length > 0 ? "person" : "autorenew"
                    label: root.who
                    labelLines: 2
                }
                PopupRow {
                    objectName: "requestTried"
                    visible: root.tried
                    icon: "schedule"
                    label: root.tried ? Translation.tr("Last looked for %1").arg(RequestWords.moment(root.item.tried)) : ""
                }
            }

            PopupSection {
                visible: missed.count > 0
                label: Translation.tr("Why it wasn't found")
                Repeater {
                    id: missed
                    model: ScriptModel {
                        values: root.item?.state === "notfound" ? ReadRequestWords.why(root.item) : []
                    }
                    delegate: Reason {}
                }
            }

            PopupSection {
                visible: root.copies.length > 1
                segmented: false // Chips, no rows
                label: Translation.tr("Copies to choose from")
                note: String(root.copies.length)
                PopupChipRow {
                    choosing: true
                    Repeater {
                        model: ScriptModel {
                            values: root.copies.map((copy, at) => ({md5: copy.md5, at, copy}))
                            objectProp: "md5"
                        }
                        delegate: PopupChip {
                            required property var modelData
                            objectName: "copyChip"
                            label: Translation.tr("Copy %1 of %2").arg(modelData.at + 1).arg(root.copies.length)
                            toggled: root.copy?.md5 === modelData.md5
                            onClicked: ReadRequests.pick(root.item, modelData.copy)
                        }
                    }
                }
            }
            PopupSection {
                visible: reasons.count > 0
                label: Translation.tr("Why it waits for you")
                Repeater {
                    id: reasons
                    model: ScriptModel {
                        values: root.copy ? ReadRequestWords.reasons(root.copy) : []
                    }
                    delegate: Reason {}
                }
            }
            PopupSection {
                visible: root.held
                label: Translation.tr("The copy")
                PopupRow {
                    objectName: "copyFacts"
                    visible: root.copy !== null
                    icon: "description"
                    label: root.copy?.title || root.item?.title || ""
                    labelLines: 3
                    subtitle: root.copy ? ReadRequestWords.copy(root.copy) : ""
                    subtitleLines: 4
                }
                PopupRow {
                    objectName: "refusedCopies"
                    visible: root.refused.length > 0
                    icon: "block"
                    label: root.refused.length === 1 ? Translation.tr("1 copy was refused") : Translation.tr("%1 copies were refused").arg(root.refused.length)
                    subtitle: [...new Set([].concat(...root.refused.map(ReadRequestWords.reasons)))].join(" · ")
                    subtitleLines: 4
                    muted: true
                }
            }
            GridLayout { // What it looks like: none shows where the service has none, or keeps them from who asks
                visible: looks.count > looks.missing
                columns: 3
                columnSpacing: Appearance.sizes.iconTextSpacing
                rowSpacing: Appearance.sizes.iconTextSpacing
                Layout.fillWidth: true
                Repeater {
                    id: looks
                    property int missing: 0
                    model: ScriptModel {
                        values: root.copy && root.copy.file && ReadRequests.on ? Array.from({length: Math.min(root.copy.look, 9)}, (_, at) => `${ReadRequests.url}/looks/${root.copy.file}/${at + 1}.webp`) : []
                    }
                    delegate: Image {
                        id: look
                        required property string modelData
                        readonly property bool failed: look.status === Image.Error
                        objectName: "look"
                        onFailedChanged: looks.missing += look.failed ? 1 : -1
                        Component.onDestruction: if (look.failed) looks.missing--
                        visible: !look.failed
                        Layout.preferredWidth: (column.width - 2 * Appearance.sizes.iconTextSpacing) / 3
                        Layout.preferredHeight: Layout.preferredWidth * 3 / 2
                        asynchronous: true
                        source: look.modelData
                        sourceSize.width: 2 * Layout.preferredWidth
                        fillMode: Image.PreserveAspectFit
                        verticalAlignment: Image.AlignTop
                        Accessible.role: Accessible.Graphic
                        Accessible.name: Translation.tr("What the copy looks like")
                        Rectangle { // Its room until it comes
                            anchors.fill: parent
                            visible: look.status !== Image.Ready
                            radius: Tokens.shape.medium
                            color: Tokens.seeThrough.surfaceContainer
                        }
                    }
                }
            }
            PopupSection {
                visible: firstWords.text.length > 0
                segmented: false
                label: Translation.tr("How it starts")
                StyledText {
                    id: firstWords
                    objectName: "firstWords"
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: root.copy?.text ?? ""
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: Tokens.color.onSurfaceVariant
                }
            }
        }
    }

    component Reason: PopupRow {
        required property string modelData
        objectName: "reason"
        icon: "info"
        label: modelData
        labelLines: 4
    }
}
