pragma ComponentBehavior: Bound

import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.library
import qs.modules.ii.library
import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io

// The left sidebar's Docs tab, Paperless-ngx's: a search over its documents' text, the files on their way to it
// (Adding), what waits in its inbox (To review, whatever its inbox tag is called) with Open and Reviewed under each,
// then every document newest added first, under a From chip that picks a company and chips of its types, the next
// page coming in as the end of the list comes near. A file dropped on the tab, or picked with Add a file…, goes to
// Paperless. A document opens its page in the tab (DocumentPage), under a back heading that returns to the list where
// it was, as Escape does; DocumentReader brings its pages while it is open. Edit opens the document's form over it
// (DocumentForm), and that the names to pick from (DocumentPicker), each a page with its way back. Paperless is asked as the tab shows
// (Documents.refreshStale, Documents.list), never while its page is only built.
Item {
    id: root
    objectName: "documentsTab"
    readonly property bool shown: GlobalStates.sidebarLeftOpen && LeftSidebar.tab === "documents"
    readonly property bool up: GlobalStates.sidebarLeftSlide.shown && LeftSidebar.tab === "documents" // Shown, or still sliding away
    readonly property bool filtered: Documents.allType !== 0 || Documents.allFrom !== 0
    // All documents: the pages fetched, or until the first comes, unfiltered, the latest the inbox's answer brought
    readonly property var listed: Documents.all.has ? Documents.all.value ?? [] : root.filtered ? [] : Documents.latest
    readonly property bool hasAny: Documents.waiting.length > 0 || root.listed.length > 0
    readonly property var from: Documents.correspondents.find(item => item.id === Documents.allFrom) ?? null
    // The results asked for, and whether they show: typing swaps the lists and the results at once, fading only the
    // next in (FadeThrough's cut), and clearing the field lets the search go as the lists come back.
    readonly property var head: flick.headerItem // The list's: the search, To review, and what stands over All documents
    readonly property bool searchWanted: (root.head?.search.text ?? "").trim().length > 0
    property bool searching: false
    property string words: ""
    // Documents searches for one set of words at a time, the card's too: only an answer to these shows
    readonly property bool answered: root.searching && Documents.query === root.words
    readonly property var found: root.answered ? Documents.found : []
    // What shows in place of the results: on its way, nothing found, or why it failed (Documents.searchSays)
    readonly property var searchSaid: !root.answered ? Documents.searchSays.searching
        : root.found.length > 0 ? null : Documents.searchSays[Documents.searchState] ?? Documents.searchSays.unreachable
    // A file sent to Paperless by its step (Documents.adding): its icon, whether it waits, what it says (a refusal's or
    // failure's own reason over it), and whether a tap opens the document it became
    readonly property var steps: ({
        uploading: {icon: "upload", busy: true, says: Translation.tr("Uploading…"), muted: false, opens: false},
        reading: {icon: "document_scanner", busy: true, says: Translation.tr("Paperless is reading it…"), muted: false, opens: false},
        added: {icon: "check_circle", busy: false, says: Translation.tr("Added · waiting in To review"), muted: false, opens: true},
        refused: {icon: "block", busy: false, says: Translation.tr("Paperless refused it"), muted: true, opens: false},
        failed: {icon: "error", busy: false, says: Translation.tr("It didn't reach Paperless"), muted: true, opens: false}
    })
    readonly property bool listingMore: !root.searching && Documents.listing && Documents.all.has && Documents.allPage > 0 // The next page is on its way
    property string picking: "" // The file picker's request this tab is waiting on
    property bool documentOpen: false
    property var opened: null // The row it was opened from, shown until its page's answer comes
    property int openedAt: 0 // Its turn (Documents.next): an edit since is over what the row said
    property Item openedFrom: null
    property bool editing: false // Its form is open over it
    property bool choosing: false // And over that, the names to pick a `chosenOf` from: "correspondent", "type" or "tags"
    property string chosenOf: ""

    function openDocument(item, at) { // at: the row's turn, if it isn't one of now
        menu.close();
        root.openedFrom = root.Window.activeFocusItem;
        root.opened = item;
        root.openedAt = at ?? Documents.next();
        Documents.openPage(item.id);
        DocumentReader.open(item.id);
        documentPage.show();
        root.documentOpen = true;
        root.land(KeyNav.shown);
        KeyNav.focus(documentPage.item.reader, !KeyNav.shown); // Its pages have the keys: they scroll, zoom and go across
    }
    function land(atOnce) { // The page asked for is there at once, from a key
        if (atOnce)
            pages.show(pages.current, true);
    }
    function closeDocument(atOnce) {
        if (!root.documentOpen)
            return;
        root.choosing = false;
        root.editing = false;
        root.documentOpen = false;
        root.land(atOnce);
        Documents.closePage();
        DocumentReader.close();
        if (root.openedFrom?.visible) {
            if (KeyNav.shown)
                KeyNav.focus(root.openedFrom);
            else // Not shown: the list stays where it was
                root.openedFrom.forceActiveFocus();
        }
        root.openedFrom = null;
    }
    PageStep {
        id: documentStep
        page: root
        open: root.documentOpen
        place: root.opened
        back: atOnce => root.closeDocument(atOnce)
        reopen: item => root.openDocument(item, root.openedAt) // The row back left, and so its turn
    }
    // What is typed or picked in the form is DocumentDraft's, so every way out of it but Save and Cancel keeps it
    function edit() {
        DocumentDraft.ask(false);
        formPage.show();
        root.editing = true;
        root.land(KeyNav.shown);
    }
    function closeForm(atOnce) {
        root.choosing = false;
        root.editing = false;
        root.land(atOnce);
        const button = documentPage.item.editButton;
        KeyNav.focus(button?.enabled ? button : documentPage.item.reader, !KeyNav.shown);
    }
    function pick(name) {
        root.chosenOf = name;
        pickerPage.show();
        root.choosing = true;
        root.land(KeyNav.shown);
    }
    function closePicker(atOnce) {
        root.choosing = false;
        root.land(atOnce);
        formPage.item.focusRow(root.chosenOf);
    }
    PageStep {
        id: formStep
        page: root
        open: root.editing
        back: atOnce => root.closeForm(atOnce)
        reopen: () => root.edit()
    }
    PageStep {
        id: pickerStep
        page: root
        open: root.choosing
        place: root.chosenOf
        back: atOnce => root.closePicker(atOnce)
        reopen: name => Documents.page.has && root.pick(name) // It picks for the document, which may still be on its way
    }
    Connections { // Another Paperless: this page, and the one forward would open, are of the last
        target: Documents
        function onUrlChanged() {
            root.closeDocument(true);
            documentStep.trail?.elsewhere();
        }
    }
    function stepOut() {
        if (root.choosing && pickerPage.item.clearWords())
            return;
        (root.choosing ? pickerStep : root.editing ? formStep : documentStep).leave(true);
    }
    function ask() {
        Documents.refreshStale();
        Documents.list(Documents.allType, Documents.allFrom);
        if (root.searching && Documents.query !== root.words) // The card searched for others meanwhile
            Documents.search(root.words);
    }
    function takeQuery() {
        if (!root.shown || Library.query.length === 0)
            return;
        root.head.search.text = Library.query;
        Library.query = "";
        root.closeDocument(true); // The words' results are on the tab's own page
    }
    // Files dropped or picked: those Paperless reads go to it, shown in Adding on the list
    function add(files) {
        const paths = Documents.addablePaths(files);
        paths.forEach(path => Documents.add(path));
        if (paths.length > 0)
            root.closeDocument(false);
    }
    function pickFiles() {
        root.picking = `documents-${Date.now()}`;
        ShellPicker.open(JSON.stringify({id: root.picking, mode: "files", prompt: Translation.tr("Add to Paperless"), icon: "upload_file",
            start: FileUtils.trimFileProtocol(Directories.downloads), extensions: Documents.addable, multiple: true}));
    }
    Connections {
        target: ShellPicker
        function onAnswered(id, choice) {
            if (id !== root.picking)
                return;
            root.picking = "";
            if (choice?.fallback === undefined)
                return root.add(choice ?? []);
            // A folder the shell's picker can't list (a "#" in its path): the desktop's own dialog opens there
            dialog.command = ["kdialog", "--title", Translation.tr("Add to Paperless"), "--getopenfilename", `${choice.fallback.replace(/\/+$/, "")}/`,
                Documents.addable.map(extension => `*.${extension}`).join(" "), "--multiple", "--separate-output"];
            dialog.running = true;
        }
    }
    Process {
        id: dialog
        stdout: StdioCollector {
            onStreamFinished: root.add(text.split("\n").filter(path => path.length > 0))
        }
    }
    Connections {
        target: Library
        function onQueryChanged() {
            root.takeQuery();
        }
    }

    onShownChanged: {
        if (!root.shown)
            return;
        root.ask();
        root.takeQuery();
    }
    onUpChanged: {
        if (root.up)
            return;
        Documents.forgetEnded(); // Adding's files that ended were seen
        root.closeDocument(true); // It opens on the tab's own page
    }
    Component.onCompleted: if (root.shown) {
        root.ask();
        root.takeQuery();
    }
    onSearchWantedChanged: searchChange.cut()
    FadeThrough {
        id: searchChange
        target: root.head?.views ?? null
        onSwap: {
            root.searching = root.searchWanted;
            if (root.searching)
                return;
            root.words = "";
            Documents.search("");
        }
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && root.documentOpen && !menu.shown
        onActivated: root.stepOut()
    }

    ItemMenu {
        id: menu
        objectName: "itemMenu"
        parentShown: root.shown
        onShownChanged: {
            if (menu.shown)
                LeftSidebar.openMenu = menu;
            else if (LeftSidebar.openMenu === menu)
                LeftSidebar.openMenu = null;
        }
    }
    EndlessScroll {
        flickable: flick
        hasMore: root.shown && !root.searching && Documents.all.has && Documents.allMore
        loading: Documents.listing
        failed: Documents.moreFailed
        onMore: Documents.moreList()
    }

    SharedAxisPages {
        id: pages
        anchors.fill: parent
        current: !root.documentOpen ? 0 : !root.editing ? 1 : !root.choosing ? 2 : 3

        Item { // The list on its own, as its flickable's fade (a layer effect) is a sibling SharedAxisPages would count as a page
            height: pages.height
            PopupListView {
                id: flick
                objectName: "documentsFlick"
                readonly property bool keyGroup: true // Its rows are one stop for Tab, the header's sections their own (KeyNav.group)
                anchors.fill: parent
                animateAppearance: false // Its rows change with each chip picked
                keyNavigationEnabled: false
                currentIndex: -1
                onMovementStarted: menu.close()

                header: Item {
                    width: flick.width
                    implicitHeight: column.y + column.implicitHeight
                    readonly property alias search: searchField
                    readonly property alias views: views
                    ColumnLayout {
                        id: column
                        x: Appearance.sizes.panelPageMargin
                        y: Appearance.sizes.panelPageMargin
                        width: parent.width - 2 * Appearance.sizes.panelPageMargin
                        spacing: Appearance.sizes.panelBlockSpacing

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: Appearance.sizes.sectionSpacing
                            MediaSearchField {
                                id: searchField
                                objectName: "documentsSearch"
                                placeholderText: Translation.tr("Search documents")
                                onTextChanged: {
                                    if (text.trim().length === 0)
                                        return;
                                    root.words = text.trim();
                                    Documents.search(root.words);
                                }
                            }
                            PopupButton {
                                objectName: "addFile"
                                variant: "icon"
                                symbol: "upload_file"
                                tip: Translation.tr("Add a file…")
                                onClicked: root.pickFiles()
                            }
                        }

                        PopupSection {
                            objectName: "adding"
                            visible: Documents.adding.length > 0
                            label: Translation.tr("Adding")
                            Repeater {
                                model: ScriptModel {
                                    values: Documents.adding
                                    objectProp: "key"
                                }
                                delegate: PopupRow {
                                    id: addingRow
                                    required property var modelData
                                    readonly property var step: root.steps[modelData.step] ?? root.steps.failed
                                    objectName: "adding-" + modelData.key
                                    icon: addingRow.step.icon
                                    busy: addingRow.step.busy
                                    muted: addingRow.step.muted
                                    label: modelData.name
                                    subtitle: modelData.reason.length > 0 ? Translation.said(modelData.reason) : addingRow.step.says
                                    subtitleLines: 2
                                    tappable: addingRow.step.opens
                                    onTapped: root.openDocument({id: modelData.id, title: modelData.name})
                                }
                            }
                        }

                        ColumnLayout { // What shows under the search: its results, or the lists (FadeThrough between them)
                            id: views
                            Layout.fillWidth: true
                            spacing: Appearance.sizes.panelBlockSpacing

                            PopupSection {
                                objectName: "found"
                                visible: root.searching
                                posterColumn: true
                                label: Translation.tr("Documents")
                                note: root.found.length > 0 ? String(Documents.foundCount) : ""
                                Repeater {
                                    model: ScriptModel {
                                        values: root.found
                                        objectProp: "id"
                                    }
                                    delegate: DocumentRow {
                                        subtitle: (modelData.highlights ?? "").length > 0 ? modelData.highlights : Documents.facts(modelData)
                                    }
                                }
                                PopupRow {
                                    objectName: "searchSaid"
                                    visible: root.searchSaid !== null
                                    busy: root.searchSaid?.busy ?? false
                                    icon: root.searchSaid?.icon ?? ""
                                    label: root.searchSaid?.text ?? ""
                                    subtitle: root.searchSaid?.run ?? ""
                                    muted: true
                                }
                            }

                            // What stops Paperless, over what was kept, which stays
                            PopupCallout {
                                objectName: "documentsState"
                                readonly property var trouble: Documents.trouble(Documents.state, Translation.said(Documents.error))
                                visible: !root.searching && Documents.state.length > 0 && Documents.state !== "ok"
                                error: trouble.error
                                icon: trouble.icon
                                text: trouble.text
                                PopupButton { // Where nothing kept shows under it
                                    objectName: "tryAgain"
                                    visible: parent.trouble.error && Documents.waiting.length === 0 && root.listed.length === 0
                                    symbol: "refresh"
                                    label: Translation.tr("Try again")
                                    busy: Documents.asking
                                    onClicked: {
                                        Documents.refresh();
                                        Documents.list(Documents.allType, Documents.allFrom);
                                    }
                                }
                            }

                            PopupSection {
                                objectName: "toReview"
                                visible: !root.searching && (Documents.state === "" || Documents.state === "ok" || Documents.waiting.length > 0)
                                label: Translation.tr("To review")
                                note: Documents.waiting.length > 0 ? String(Documents.waitingCount) : ""
                                posterColumn: true
                                Repeater { // Until the first answer: the rows to come, at their height
                                    model: Documents.state === "" && Documents.waiting.length === 0 ? 3 : 0
                                    delegate: PopupRow {
                                        required property int index
                                        muted: true
                                        busy: index === 0
                                        label: index === 0 ? Translation.tr("Loading…") : ""
                                        subtitle: " "
                                    }
                                }
                                PopupRow {
                                    objectName: "nothingToReview"
                                    visible: Documents.state === "ok" && Documents.waiting.length === 0
                                    muted: true
                                    icon: "done_all"
                                    label: Translation.tr("Nothing to review")
                                }
                                Repeater {
                                    model: ScriptModel {
                                        values: Documents.waiting
                                        objectProp: "id"
                                    }
                                    delegate: DocumentRow {
                                        id: waitingRow
                                        below: PopupRowActions {
                                            actions: [{label: Translation.tr("Open"), name: "open", enabled: Documents.opening === 0 && Documents.saving === 0, // One download at a time
                                                run: () => Documents.open(waitingRow.modelData.id)},
                                                {label: Translation.tr("Reviewed"), name: "reviewed", run: () => Documents.reviewed(waitingRow.modelData.id)}]
                                        }
                                    }
                                }
                            }

                            PopupSection {
                                objectName: "allDocuments"
                                visible: !root.searching && (root.listed.length > 0 || Documents.state === "" || Documents.state === "ok")
                                label: Translation.tr("All documents")
                                note: Documents.all.has ? String(Documents.allCount) : root.filtered || Documents.count === 0 ? "" : String(Documents.count)
                                posterColumn: true

                                PopupChipRow {
                                    objectName: "documentChips"
                                    visible: Documents.types.length > 0 || Documents.correspondents.length > 0
                                    choosing: true
                                    Layout.bottomMargin: Appearance.sizes.sectionTitleGap
                                    PopupChip { // First, so the narrow sidebar never leaves it past the edge
                                        id: fromChip
                                        objectName: "typeFrom"
                                        menu: true
                                        label: root.from?.name ?? Translation.tr("From")
                                        toggled: root.from !== null
                                        onClicked: menu.openAt(fromChip, Translation.tr("From"), [{
                                                icon: Documents.allFrom === 0 ? "check" : "", text: Translation.tr("Anyone"),
                                                action: () => Documents.list(Documents.allType, 0)
                                            }].concat(Documents.correspondents.map(item => ({
                                                icon: Documents.allFrom === item.id ? "check" : "", text: item.name, note: String(item.count),
                                                action: () => Documents.list(Documents.allType, item.id)
                                            }))))
                                    }
                                    PopupChip {
                                        objectName: "typeAll"
                                        label: Translation.tr("All")
                                        toggled: Documents.allType === 0
                                        onClicked: Documents.list(0, Documents.allFrom)
                                    }
                                    Repeater {
                                        model: ScriptModel {
                                            values: Documents.types
                                            objectProp: "id"
                                        }
                                        delegate: PopupChip {
                                            required property var modelData
                                            objectName: "type-" + modelData.id
                                            label: modelData.name
                                            toggled: Documents.allType === modelData.id
                                            onClicked: Documents.list(toggled ? 0 : modelData.id, Documents.allFrom)
                                        }
                                    }
                                }
                                PopupStateRows {
                                    id: allState
                                    source: Documents.all
                                    retry: () => Documents.list(Documents.allType, Documents.allFrom)
                                    visible: root.listed.length === 0 && (allState.loading || allState.empty || allState.failed)
                                    room: 6
                                    twoLine: true
                                    emptyIcon: "description"
                                    emptyText: Translation.tr("No documents here")
                                    errorText: [Translation.tr("Can't reach Paperless"), Documents.all.error].join(": ")
                                }
                                Item { // The documents themselves are the list's rows, right under this: the section heads them
                                    objectName: "documentsGroup"
                                    visible: root.listed.length > 0
                                    readonly property list<Item> popupOwnSegments: [this]
                                }
                            }
                        }
                    }
                }
                model: ScriptModel {
                    values: root.searching ? [] : root.listed
                    objectProp: "id"
                }
                delegate: MediaPageRow {
                    id: slot
                    required property var modelData
                    transform: Translate { x: Appearance.sizes.panelPageMargin } // The list puts its rows' own x back at 0
                    width: flick.width - 2 * Appearance.sizes.panelPageMargin
                    opacity: root.head?.views.opacity ?? 1 // They come and go with the sections over them
                    twoLine: true
                    last: slot.index === flick.count - 1 && !root.listingMore
                    sourceComponent: DocumentRow {
                        modelData: slot.modelData
                        posterSlot: true
                    }
                }
                footer: Item {
                    width: flick.width
                    implicitHeight: Appearance.sizes.panelPageMargin + (root.listingMore ? flick.spacing + more.implicitHeight : 0)
                    PopupRow { // The next page on its way
                        id: more
                        objectName: "moreDocuments"
                        x: Appearance.sizes.panelPageMargin
                        y: flick.spacing
                        width: parent.width - 2 * Appearance.sizes.panelPageMargin
                        visible: root.listingMore
                        segmented: true
                        last: true
                        posterSlot: true
                        sidePadding: Appearance.sizes.groupRowSidePadding
                        muted: true
                        busy: true
                        label: Translation.tr("Loading…")
                    }
                }
            }
        }

        SidebarItemPage {
            id: documentPage
            objectName: "documentPage"
            open: root.documentOpen
            height: pages.height
            title: Documents.page.value?.title ?? Documents.edited(root.opened, root.openedAt)?.title ?? "" // An added file's name, until its page comes
            note: Translation.tr("Document")
            onBack: documentStep.leave(KeyNav.shown)
            view: Component {
                DocumentPage {
                    room: documentPage.room
                    document: Object.assign({inbox: Documents.waiting.some(doc => doc.id === root.opened?.id)}, Documents.edited(root.opened, root.openedAt), Documents.page.value ?? {})
                    onEdit: root.edit()
                }
            }
        }
        SidebarItemPage {
            id: formPage
            objectName: "documentFormPage"
            open: root.editing
            height: pages.height
            title: Translation.tr("Edit document")
            onBack: formStep.leave(KeyNav.shown)
            view: Component {
                DocumentForm {
                    document: Documents.page.value ?? null
                    onPick: name => root.pick(name)
                    onSaved: {
                        DocumentDraft.save(document);
                        root.closeForm(KeyNav.shown);
                    }
                    onCancelled: {
                        DocumentDraft.cancel(document.id);
                        root.closeForm(KeyNav.shown);
                    }
                }
            }
        }
        SidebarItemPage {
            id: pickerPage
            objectName: "documentPickerPage"
            open: root.choosing
            height: pages.height
            title: pickerPage.item?.words.title ?? ""
            onBack: pickerStep.leave(KeyNav.shown)
            view: Component {
                DocumentPicker {
                    name: root.chosenOf
                    room: pickerPage.room
                    document: Documents.page.value ?? null
                    onDone: pickerStep.leave(KeyNav.shown)
                }
            }
        }
    }

    DropArea { // A file manager's files: those Paperless reads go to it
        id: dropArea
        objectName: "documentsDrop"
        anchors.fill: parent
        keys: ["text/uri-list"]
        onEntered: drag => drag.accepted = Documents.addablePaths(drag.urls).length > 0
        onDropped: drop => {
            root.add(drop.urls);
            drop.accept();
        }
    }
    Rectangle { // Where the files go, over the list while they're held above it
        objectName: "dropTarget"
        anchors.fill: parent
        anchors.margins: Appearance.sizes.panelPageMargin
        radius: Tokens.shape.extraLarge
        color: Tokens.color.surfaceContainerHigh
        border.width: 2
        border.color: Tokens.color.primary
        opacity: dropArea.containsDrag ? 1 : 0
        visible: opacity > 0
        Behavior on opacity {
            animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
        }
        ColumnLayout {
            anchors.centerIn: parent
            width: parent.width - 2 * Appearance.sizes.panelPageMargin
            spacing: Appearance.sizes.sectionSpacing
            MaterialSymbol {
                Layout.alignment: Qt.AlignHCenter
                text: "upload_file"
                iconSize: Appearance.sizes.iconButtonExtraLargeIcon
                color: Tokens.color.primary
            }
            StyledText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                text: Translation.tr("Drop to add to Paperless")
                font.pixelSize: Appearance.font.pixelSize.larger
                color: Tokens.color.onSurface
            }
            StyledText {
                Layout.fillWidth: true
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.Wrap
                text: Translation.tr("PDFs and images · they wait in To review")
                color: Tokens.color.subtext
            }
        }
    }

    component DocumentRow: PopupRow {
        required property var modelData
        objectName: "document-" + modelData.id
        poster: modelData.cover?.length > 0 ? "file://" + modelData.cover : ""
        icon: "description"
        label: modelData.title
        subtitle: Documents.facts(modelData)
        tappable: true
        showChevron: false
        onTapped: root.openDocument(modelData)
    }
}
