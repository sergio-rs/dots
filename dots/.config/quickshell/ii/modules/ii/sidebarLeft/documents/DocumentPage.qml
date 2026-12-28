pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell

// A document in the Docs tab, to read: its head (its title, company · type · date · pages, and Open in the desktop's
// viewer, Reviewed while it waits in To review, Edit, Save to Downloads and Open in Paperless), then its
// pages one under another, its text or its details, as the sections under the head pick. It is one list, so the head goes
// with what is read and only the pages near the view are made; DocumentReader draws them. What its row said shows at
// once, page 1 as the document's cover, and the rest as Paperless answers (Documents.page, DocumentReader.file).
Item {
    id: root
    required property var document
    required property real room // What the tab leaves it
    readonly property alias reader: reader
    signal edit()
    property Item editButton: null // Where the focus goes back to from the form
    readonly property var draft: DocumentDraft.drafts[root.document.id] ?? null // Its edit, half made or on its way
    property string section: "pages" // Its pages, or one thing in their place: "text" or "details"
    readonly property bool paged: root.section === "pages"
    readonly property var sizes: DocumentReader.file.value?.pages ?? []
    // Paperless's count until the file is here
    readonly property int pages: DocumentReader.file.has ? root.sizes.length : DocumentReader.file.status === "error" ? 0 : Math.max(1, root.document.pages ?? 1)
    readonly property bool ready: root.paged && root.sizes.length > 0
    property var shapes: ({}) // The pictures' own, height over width, for the pages of no known size
    readonly property list<real> zooms: [1, 1.25, 1.5, 2, 3] // Of the view's width
    // What stands in the pages' place: why they can't be read, in red and with Try again only where that may pass
    readonly property var trouble: {
        const file = DocumentReader.file;
        if (file.status === "error")
            return file.errorKind === "not_installed" ? {error: false, icon: "info", text: Translation.tr("Install poppler to read documents here")}
                : file.errorKind === "unsupported" ? {error: false, icon: "info", text: Translation.tr("Its pages can't be shown here: %1").arg(file.error)}
                : file.errorKind === "unreachable" && file.reason === file.errorKind ? {error: true, icon: "error", text: Translation.tr("Its pages didn't come")} // It ended with no answer
                : Documents.trouble(file.errorKind, file.error);
        return file.has && root.sizes.length === 0 ? {error: false, icon: "info", text: Translation.tr("This document has no pages")} : null;
    }
    implicitHeight: root.room

    function shape(page) { // Its height over its width, A4 until it's known
        const size = root.sizes[page];
        return size?.[0] > 0 && size[1] > 0 ? size[1] / size[0] : root.shapes[page] ?? 1.414;
    }
    function pick(section) { // The head stays where it was
        const y = Math.min(list.contentY - list.startY, list.headerItem.height);
        root.section = section;
        list.contentX = 0;
        list.forceLayout();
        root.jump(list.startY + y);
    }

    // Where the reader is: the page in the middle of the view, and the middle's place on it, down (none on the head) and across,
    // with the pages this wide: at another width the place is kept (restore), not read again
    property var place: ({page: 0, down: -1, across: 0.5, width: 0})
    function locate() {
        if (!root.paged || root.place.width !== list.wide)
            return;
        const x = list.contentX + list.width / 2, y = list.contentY + list.height / 2;
        const found = [y, y + list.spacing].map(y => list.indexAt(x, y)).find(page => page >= 0) // In the gap over a page, that one
            ?? (y < 0 ? 0 : y > list.itemAtIndex(list.count - 1)?.y ? list.count - 1 : -1);
        const slot = list.itemAtIndex(found);
        if (slot)
            root.place = {page: found, down: y < 0 ? -1 : (y - slot.y) / slot.height, across: x / slot.width, width: root.place.width};
    }
    function restore(place) { // The same place in the middle, the pages being wider or narrower now
        list.forceLayout();
        list.contentX = Math.max(0, Math.min(place.across * list.pageWidth - list.width / 2, list.contentWidth - list.width));
        if (list.resting) {
            root.jump(list.startY);
        } else if (root.paged && place.down >= 0 && place.page < list.count) {
            list.positionViewAtIndex(place.page, ListView.Beginning);
            const slot = list.itemAtIndex(place.page);
            root.jump(slot.y + place.down * slot.height - list.height / 2);
        }
        root.place = Object.assign({}, place, {width: list.pageWidth});
        list.rest();
    }
    function jump(y) { // From the keys, so at once
        list.cancelFlick();
        list.smoothScroll = false;
        list.contentY = Math.max(list.startY, Math.min(y, list.endY));
        list.smoothScroll = true;
    }
    function across(x) {
        list.contentX = Math.max(0, Math.min(list.contentX + x, list.contentWidth - list.width));
    }
    function zoomBy(steps) {
        const zoom = root.zooms[Math.max(0, Math.min(root.zooms.indexOf(list.zoom) + steps, root.zooms.length - 1))];
        if (!root.ready || zoom === list.zoom)
            return;
        list.resting = false; // The middle stays, on the head too
        list.zoom = zoom;
    }

    // The pages near the view, the nearest the middle first, are the ones drawn: asked for as they change, and no more
    // often than this while it scrolls, zooms or is resized
    Timer {
        id: settle
        interval: Tokens.motion.standard.defaultEffects.duration
        onTriggered: root.ask()
    }
    function moved() {
        root.locate();
        root.soon();
    }
    function soon() {
        if (!settle.running)
            settle.start();
    }
    function ask() {
        if (!root.ready || !(list.width > 0))
            return;
        list.forceLayout();
        root.locate();
        const near = [];
        for (let far = 0; list.itemAtIndex(root.place.page + far) || list.itemAtIndex(root.place.page - far); far++)
            near.push(...new Set([root.place.page + far, root.place.page - far].filter(page => list.itemAtIndex(page))));
        DocumentReader.want(near, Math.round(list.pageWidth * Screen.devicePixelRatio));
    }
    onReadyChanged: Qt.callLater(root.ask)
    Component.onCompleted: Qt.callLater(root.ask)

    // The keys of the page, for whichever of its parts has the focus and leaves them
    Keys.onPressed: event => {
        const line = list.mouseScrollFactor, view = list.height * 0.85;
        const zoom = {[Qt.Key_Plus]: () => root.zoomBy(1), [Qt.Key_Equal]: () => root.zoomBy(1), [Qt.Key_Minus]: () => root.zoomBy(-1),
            [Qt.Key_0]: () => root.zoomBy(-root.zooms.length)};
        const go = {[Qt.Key_Up]: () => root.jump(list.contentY - line), [Qt.Key_Down]: () => root.jump(list.contentY + line),
            [Qt.Key_PageUp]: () => root.jump(list.contentY - view), [Qt.Key_PageDown]: () => root.jump(list.contentY + view),
            [Qt.Key_Space]: () => root.jump(list.contentY + (event.modifiers & Qt.ShiftModifier ? -view : view)),
            [Qt.Key_Home]: () => {
                list.positionViewAtBeginning();
                root.jump(-Infinity);
            },
            [Qt.Key_End]: () => {
                list.positionViewAtEnd();
                root.jump(Infinity);
            }};
        if (list.contentWidth > list.width)
            Object.assign(go, {[Qt.Key_Left]: () => root.across(-line), [Qt.Key_Right]: () => root.across(line)});
        const held = event.modifiers & ~(Qt.ShiftModifier | Qt.KeypadModifier);
        const act = (root.ready && (held === 0 || held === Qt.ControlModifier) ? zoom[event.key] : undefined) ?? (held === 0 ? go[event.key] : undefined);
        if (!act)
            return;
        event.accepted = true;
        act();
    }

    PopupListView {
        id: list
        objectName: "documentList"
        property real zoom: 1
        readonly property real wide: Math.round(list.width * list.zoom)
        property real pageWidth: 0 // It, once set: the pages have their new size by the time the place is found again
        property bool resting: true // On the head: it stays there as the head grows or the sidebar is made wider
        function rest() {
            list.resting = list.contentY <= list.startY + 1;
        }
        anchors.fill: parent
        contentWidth: root.paged ? list.pageWidth : list.width
        flickableDirection: list.contentWidth > list.width ? Flickable.HorizontalAndVerticalFlick : Flickable.VerticalFlick
        spacing: Tokens.space.groupGap
        bottomMargin: bar.visible ? bar.height + 2 * Tokens.space.groupGap : 0 // The last page's foot comes clear of the bar
        cacheBuffer: Math.max(0, list.height) // A view's worth on either side is drawn before it is scrolled to
        animateAppearance: false
        keyNavigationEnabled: false
        currentIndex: -1
        onContentYChanged: {
            list.rest();
            root.moved();
        }
        onContentXChanged: root.moved()
        onStartYChanged: if (list.resting) root.jump(list.startY)
        onHeightChanged: root.moved()
        onWideChanged: {
            list.pageWidth = list.wide;
            root.restore(root.place);
        }
        model: ScriptModel { // Grows as the file says how many there are, those there already staying
            values: root.paged ? Array.from({length: root.pages}, (_, page) => page) : [root.section]
        }

        header: FocusScope {
            id: top
            x: list.contentX // Whole in the view, however far across a page is
            width: list.width
            implicitHeight: headed.implicitHeight + Appearance.sizes.panelBlockSpacing
            onActiveFocusChanged: { // Tab came back to it from a page far down
                const reason = top.Window.activeFocusItem?.focusReason;
                if (top.activeFocus && (reason === Qt.TabFocusReason || reason === Qt.BacktabFocusReason))
                    root.jump(list.startY);
            }

            ColumnLayout {
                id: headed
                width: parent.width
                spacing: Appearance.sizes.panelBlockSpacing

                MediaItemHead {
                    objectName: "documentHead"
                    Layout.fillWidth: true
                    cover: root.document.cover ?? ""
                    coverAspect: 1.414 // A4
                    icon: "description"
                    headline: root.document.title ?? ""
                    readonly property int pages: root.document.pages ?? 0
                    facts: [Documents.facts(root.document), pages === 1 ? Translation.tr("1 page")
                        : pages > 1 ? Translation.tr("%1 pages").arg(pages) : ""].filter(part => part.length > 0).join(" · ")
                    // Reviewed takes it out of the inbox at once (Documents.reviewed), and puts it back if Paperless refuses
                    standing: root.document.inbox ? Translation.tr("Waiting in To review") : ""

                    Flow { // They wrap in the narrow sidebar
                        Layout.fillWidth: true
                        spacing: Appearance.sizes.detailButtonGap
                        PopupButton {
                            objectName: "documentOpen"
                            symbol: "picture_as_pdf"
                            label: Translation.tr("Open")
                            enabled: Documents.opening === 0 && Documents.saving === 0 // One download at a time
                            onClicked: Documents.open(root.document.id)
                        }
                        PopupButton {
                            objectName: "documentReviewed"
                            visible: root.document.inbox === true
                            symbol: "check"
                            label: Translation.tr("Reviewed")
                            enabled: root.draft?.saving !== true // The edit may be of its tags
                            onClicked: Documents.reviewed(root.document.id)
                        }
                        PopupButton {
                            objectName: "documentEdit"
                            readonly property bool halfMade: root.draft?.saving === false
                            variant: halfMade ? "tonal" : "icon"
                            size: "small"
                            symbol: "edit"
                            label: halfMade ? Translation.tr("Keep editing") : ""
                            tip: halfMade ? "" : Translation.tr("Edit")
                            enabled: root.draft?.saving !== true
                            busy: !enabled
                            onClicked: root.edit()
                            Component.onCompleted: root.editButton = this
                        }
                        PopupButton {
                            objectName: "documentSave"
                            variant: "icon"
                            size: "small" // As tall as those beside it
                            symbol: "download"
                            tip: Translation.tr("Save to Downloads")
                            enabled: Documents.opening === 0 && Documents.saving === 0
                            onClicked: Documents.save(root.document.id)
                        }
                        PopupButton {
                            objectName: "documentInPaperless"
                            variant: "icon"
                            size: "small"
                            symbol: "open_in_new"
                            tip: Translation.tr("Open in Paperless")
                            onClicked: {
                                GlobalStates.sidebarLeftOpen = false;
                                Library.openUrl(root.document.url);
                            }
                        }
                    }
                }

                PopupCallout { // What was changed is as it was, and is still in the form
                    objectName: "documentRefused"
                    visible: (root.draft?.failure ?? "").length > 0
                    icon: "error"
                    error: true
                    text: root.draft?.unsure ? root.draft.failure : Translation.tr("Your changes aren't saved. %1").arg(root.draft?.failure ?? "")
                }

                PopupButtonGroup {
                    objectName: "documentSections"
                    Layout.fillWidth: true
                    options: [
                        {key: "pages", label: Translation.tr("Pages"), icon: "auto_stories", name: "sectionPages"},
                        {key: "text", label: Translation.tr("Text"), icon: "notes", name: "sectionText"},
                        {key: "details", label: Translation.tr("Details"), icon: "info", name: "sectionDetails"}
                    ]
                    current: root.section
                    onPicked: key => root.pick(key)
                }

                PopupCallout {
                    objectName: "documentProblem"
                    visible: root.paged && root.trouble !== null
                    error: root.trouble?.error ?? false
                    icon: root.trouble?.icon ?? ""
                    text: root.trouble?.text ?? ""
                    PopupButton {
                        objectName: "documentRetry"
                        visible: root.trouble?.error ?? false
                        symbol: "refresh"
                        label: Translation.tr("Try again")
                        onClicked: {
                            KeyNav.focus(reader, !KeyNav.shown); // It goes as its pages are asked for
                            DocumentReader.retry();
                        }
                    }
                }
            }
        }

        delegate: DelegateChooser {
            role: "modelData"
            // Paperless's text, as written: it's what a machine read on anyone's paper, where *, # and | are ink and not marks
            DelegateChoice {
                roleValue: "text"
                ColumnLayout {
                    id: words
                    objectName: "documentTextSection"
                    width: list.width
                    readonly property string text: Documents.page.value?.text ?? ""
                    readonly property bool some: words.text.trim().length > 0
                    spacing: Appearance.sizes.sectionTitleGap
                    PopupSection {
                        visible: !words.some
                        PopupStateRows {
                            source: Documents.page
                            count: words.some ? 1 : 0
                            room: 3
                            emptyIcon: "notes"
                            emptyText: Translation.tr("No text in this document")
                            errorText: [Translation.tr("Can't reach Paperless"), Documents.page.error].join(": ")
                        }
                    }
                    PopupButton {
                        id: copy
                        objectName: "documentCopy"
                        property bool copied: false
                        visible: words.some
                        symbol: copy.copied ? "check" : "content_copy"
                        label: copy.copied ? Translation.tr("Copied") : Translation.tr("Copy")
                        onClicked: {
                            Quickshell.clipboardText = words.text;
                            copy.copied = true;
                            copiedTimer.restart();
                        }
                        Timer {
                            id: copiedTimer
                            interval: 1500
                            onTriggered: copy.copied = false
                        }
                    }
                    StyledText {
                        objectName: "documentTextCut"
                        visible: Documents.page.value?.textCut === true
                        Layout.fillWidth: true
                        wrapMode: Text.Wrap
                        color: Tokens.color.subtext
                        text: Translation.tr("Only the first part of its text is here: the rest is in Paperless")
                    }
                    Loader {
                        Layout.fillWidth: true
                        active: words.some
                        sourceComponent: StyledTextArea {
                            id: area
                            objectName: "documentText"
                            readOnly: true
                            padding: 0
                            leftPadding: 0 // It adds its own to the sides
                            rightPadding: 0
                            wrapMode: TextEdit.Wrap
                            textFormat: TextEdit.PlainText
                            text: words.text
                            // Its own keyboard selection would keep the arrows, which scroll
                            selectByKeyboard: false
                            Keys.onPressed: event => {
                                if (event.matches(StandardKey.Copy))
                                    area.copy();
                                else if (event.matches(StandardKey.SelectAll))
                                    area.selectAll();
                                else
                                    return event.accepted = false;
                                event.accepted = true;
                            }
                        }
                    }
                }
            }
            DelegateChoice {
                roleValue: "details"
                PopupSection {
                    objectName: "documentDetails"
                    width: list.width
                    PopupStateRows {
                        source: Documents.page
                        count: Documents.page.has ? 1 : 0
                        room: 3
                        twoLine: true
                        errorText: [Translation.tr("Can't reach Paperless"), Documents.page.error].join(": ")
                    }
                    PopupRow {
                        visible: Documents.page.has
                        icon: "sell"
                        label: (root.document.tags ?? []).join(", ") || Translation.tr("No tags")
                        muted: (root.document.tags ?? []).length === 0
                        subtitle: Translation.tr("Tags")
                    }
                    PopupRow {
                        visible: Documents.page.has
                        icon: "event"
                        label: Documents.day(root.document.created)
                        subtitle: Translation.tr("Dated · added %1").arg(Documents.day(root.document.added))
                    }
                    PopupRow {
                        visible: Documents.page.has && (root.document.fileName ?? "").length > 0
                        icon: "attach_file"
                        label: root.document.fileName ?? ""
                        subtitle: Translation.tr("Original file")
                    }
                }
            }
            DelegateChoice { // A page
                Item {
                    id: slot
                    required property int modelData
                    readonly property var picture: DocumentReader.pictures[slot.modelData] ?? null
                    readonly property bool bad: DocumentReader.bad[slot.modelData] === true
                    property bool drawn: false
                    objectName: "pageSlot" + slot.modelData
                    Component.onCompleted: root.soon() // The list makes some after it stopped
                    width: list.pageWidth
                    height: Math.round(slot.width * root.shape(slot.modelData))

                    Rectangle { // The page's soft tile, as a cover's, while its picture comes
                        anchors.fill: parent
                        visible: !slot.drawn
                        color: Tokens.seeThrough.surfaceContainer
                    }
                    Image { // The document's cover is its first page, small, and here already
                        objectName: "pageCover"
                        readonly property string cover: slot.modelData === 0 ? root.document.cover ?? "" : ""
                        anchors.fill: parent
                        visible: !slot.drawn && !slot.bad
                        asynchronous: true
                        fillMode: Image.PreserveAspectFit
                        source: cover.length === 0 || cover.includes("://") ? cover : "file://" + cover
                    }
                    Image { // No fillMode: with one that keeps the shape, which the slot has already, a smaller picture is decoded enlarged
                        objectName: "pagePicture"
                        anchors.fill: parent
                        asynchronous: true
                        retainWhileLoading: true // The last width's, scaled, until this one's is decoded
                        sourceSize.width: slot.picture?.width ?? 0
                        source: slot.picture === null ? "" : slot.picture.path.startsWith("data:") ? slot.picture.path : "file://" + slot.picture.path
                        onStatusChanged: {
                            if (status === Image.Error) {
                                slot.drawn = false;
                                DocumentReader.broken(slot.modelData);
                            }
                            if (status !== Image.Ready)
                                return;
                            slot.drawn = true;
                            DocumentReader.read(slot.modelData);
                            if (!(root.sizes[slot.modelData]?.[0] > 0) && implicitWidth > 0)
                                root.shapes = Object.assign({}, root.shapes, {[slot.modelData]: implicitHeight / implicitWidth});
                        }
                    }
                    MaterialSymbol {
                        anchors.centerIn: parent
                        visible: slot.bad && !slot.drawn
                        text: "broken_image"
                        iconSize: Appearance.font.pixelSize.hugeass
                        color: Tokens.color.subtext
                        StyledText {
                            objectName: "badPage"
                            anchors.top: parent.bottom
                            anchors.horizontalCenter: parent.horizontalCenter
                            color: Tokens.color.subtext
                            text: Translation.tr("This page can't be drawn")
                        }
                    }
                }
            }
        }
    }

    Control { // What is read is one stop for Tab, after the head's buttons
        id: reader
        objectName: "documentReader"
        Accessible.role: Accessible.Document
        Accessible.name: StringUtils.spoken([Translation.tr("Document"), root.ready ? number.text : ""])
        anchors.fill: parent
        focusPolicy: Qt.TabFocus
        hoverEnabled: false
        FocusRing {
            inside: true
        }
    }
    MouseArea { // The wheel with Ctrl zooms and with Shift, or a touchpad's across, moves across; else it's the list's
        anchors.fill: parent
        acceptedButtons: Qt.NoButton
        cursorShape: undefined // Unset, so the cursor is that of what's under it
        property real notches: 0
        onWheel: wheel => {
            const {x, y} = wheel.angleDelta;
            if (wheel.modifiers & Qt.ControlModifier && root.ready) {
                notches = notches * y < 0 ? y : notches + y; // A touchpad's small steps add up to a wheel's one
                const steps = Math.trunc(notches / 120);
                notches -= steps * 120;
                root.zoomBy(steps);
            } else if (list.contentWidth > list.width && (wheel.modifiers & Qt.ShiftModifier || Math.abs(x) > Math.abs(y))) {
                const way = x || y;
                root.across(-way / list.mouseScrollDeltaThreshold * (Math.abs(way) >= list.mouseScrollDeltaThreshold ? list.mouseScrollFactor : list.touchpadScrollFactor));
            } else {
                wheel.accepted = false;
            }
        }
    }

    Toolbar { // Where it is, and its zoom
        id: bar
        objectName: "documentBar"
        visible: root.ready
        anchors.bottom: parent.bottom
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottomMargin: Tokens.space.groupGap
        StyledText {
            id: number
            objectName: "documentPlace"
            Layout.leftMargin: Tokens.space.inset.medium
            Layout.rightMargin: Tokens.space.inset.small
            Layout.preferredWidth: Math.ceil(widest.advanceWidth) // The bar keeps its width as the numbers grow
            horizontalAlignment: Text.AlignRight
            color: Tokens.color.onSurfaceVariant
            text: Translation.tr("%1 of %2").arg(root.place.page + 1).arg(root.pages)
            TextMetrics {
                id: widest
                font: number.font
                text: Translation.tr("%1 of %2").arg(root.pages).arg(root.pages)
            }
        }
        PopupButton {
            id: less
            objectName: "documentZoomOut"
            variant: "icon"
            size: "toolbar"
            symbol: "zoom_out"
            tip: Translation.tr("Zoom out")
            enabled: list.zoom > root.zooms[0]
            onClicked: root.zoomed(less, -1)
        }
        PopupButton {
            id: more
            objectName: "documentZoomIn"
            variant: "icon"
            size: "toolbar"
            symbol: "zoom_in"
            tip: Translation.tr("Zoom in")
            enabled: list.zoom < root.zooms[root.zooms.length - 1]
            onClicked: root.zoomed(more, 1)
        }
    }
    function zoomed(button, steps) {
        root.zoomBy(steps);
        if (!button.enabled) // At the end it goes off, and would take the focus with it
            KeyNav.focus(reader, !KeyNav.shown);
    }
}
