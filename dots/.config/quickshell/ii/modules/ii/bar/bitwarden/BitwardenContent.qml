pragma ComponentBehavior: Bound

import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.library

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// The Bitwarden popup's content: the master password while the vault is locked; once it's open,
// the items on the left (a search, the folders, favourites then recently used) and the one picked
// on the right, all of it on show, or the new-login form or a login's new password in its place. The keyboard stays
// in the search: ↑↓ pick, Enter copies the password and closes (Shift+Enter copies and stays), Ctrl+U the
// username, Ctrl+T the code, Ctrl+E gives the login a new password, Ctrl+N starts a new login, Escape clears the
// search, then closes.
ColumnLayout {
    id: root
    signal closeRequested(done: bool) // Done: it has copied what the window under it wants. Else by Escape
    // Typed in or clicked on: it mustn't close under the pointer leaving any more.
    signal engaged()

    // The screen it opens on, which the split fits: narrower on a 1920 px laptop than at 2560.
    property real screenWidth: 1920
    property real screenHeight: 1080
    readonly property real splitWidth: Math.round(Math.min(720, Math.max(560, root.screenWidth * 0.32)))
    readonly property real splitHeight: Math.round(Math.min(440, Math.max(300, root.screenHeight * 0.42)))
    readonly property real listWidth: Math.round(root.splitWidth * 0.42)

    property alias query: searchField.text
    readonly property alias form: form
    readonly property alias edit: edit
    property string folder: "" // A folder's id, or "" for all of them
    // The login picked, by id so it stays picked as the list reorders; "" for the first one.
    property string selectedId: ""
    property bool creating: false
    // A login's new password on show (Bitwarden.draft's). While it isn't saved, the card opens on its login and a callout
    // opens it.
    property bool editing: false
    // The form or a new password: either takes the page switch's room
    readonly property bool inForm: root.creating || root.editing
    // "vault" (the split below), "generator" or "send".
    property string page: "vault"
    // A secure note being made a login: its notes are asked for, then fill the form.
    property string converting: ""
    // A note made a login, which may go now: { id, name }.
    property var noteToDelete: null

    function host(uri) {
        const match = /^[a-z]+:\/\/([^\/:?#]+)/i.exec(uri);
        return match ? match[1].replace(/^www\./, "") : uri;
    }
    // Every word in its name, username, folder, an address or its host ("metrics", "beszel",
    // "tail1234"), those whose name or host starts with the first word first. With no words:
    // favourites, then the recently used, then the rest by name; recently used as of when it opened
    // (recentAtOpen), so a copy doesn't move the rows under the pointer or the next key.
    property var recentAtOpen: ({})
    readonly property string favourites: "*favourites" // `folder`'s value for the Favourites chip: no folder's id
    readonly property var shown: {
        const words = root.query.trim().toLowerCase().split(/\s+/).filter(word => word.length > 0);
        const inFolder = Bitwarden.items.filter(item => root.folder === root.favourites ? item.favorite : root.folder.length === 0 || item.folderId === root.folder);
        const byName = (a, b) => a.name.toLowerCase().localeCompare(b.name.toLowerCase());
        if (words.length === 0) {
            const recent = root.recentAtOpen;
            return inFolder.slice().sort((a, b) => (b.favorite - a.favorite) || ((recent[b.id] ?? 0) - (recent[a.id] ?? 0)) || byName(a, b));
        }
        const rank = item => item.name.toLowerCase().startsWith(words[0]) ? 0 : item.uris.some(uri => root.host(uri).startsWith(words[0])) ? 1 : 2;
        return inFolder.filter(item => {
            const text = [item.name, item.username, item.folder].concat(item.uris, item.uris.map(root.host)).join(" ").toLowerCase();
            return words.every(word => text.includes(word));
        }).sort((a, b) => rank(a) - rank(b) || byName(a, b));
    }
    readonly property var current: root.shown.find(item => item.id === root.selectedId) ?? root.shown[0] ?? null
    readonly property string currentId: root.current?.id ?? ""
    readonly property int index: root.shown.findIndex(item => item.id === root.currentId)
    function pick(at) {
        if (at < 0 || at >= root.shown.length)
            return;
        root.selectedId = root.shown[at].id;
        Bitwarden.touch();
    }

    // The clock for the code's ring and "synced 4 min ago", only while it's on show.
    property real now: Date.now()
    readonly property int totpWindow: Math.floor(root.now / 30000)
    readonly property int totpLeft: 30 - Math.floor(root.now / 1000) % 30
    Timer {
        interval: 1000
        repeat: true
        running: root.visible && Bitwarden.status === "unlocked"
        triggeredOnStart: true
        onTriggered: root.now = Date.now()
    }

    // A new login on show: what was revealed of the last one is forgotten, and its code asked for.
    onCurrentIdChanged: {
        Bitwarden.hide();
        root.askTotp();
    }
    onTotpWindowChanged: root.askTotp()
    // Closed, nothing revealed stays behind for the next open; opened, the code is asked for at once.
    onVisibleChanged: {
        if (root.visible) {
            root.recentAtOpen = Bitwarden.recent;
            root.reopenDraft();
            root.askTotp();
        } else {
            root.closeOnCopy = "";
            root.stopEditing();
            Bitwarden.hide();
        }
    }
    Component.onDestruction: Bitwarden.hide()
    function askTotp() {
        if (root.current?.hasTotp && root.visible)
            Bitwarden.getTotp(root.current.id);
    }
    // Another search or folder is another list, read from its top; a sync is the same one, and stays where it is
    function otherList() {
        root.selectedId = "";
        Qt.callLater(list.positionViewAtBeginning); // Later: once the rows are the new list's
    }
    onQueryChanged: root.otherList()
    onFolderChanged: root.otherList()

    spacing: Appearance.sizes.panelBlockSpacing

    function focusField() {
        if (Bitwarden.status === "locked")
            passwordField.forceActiveFocus();
        else if (Bitwarden.status === "unlocked" && root.creating)
            form.focusFirst();
        else if (Bitwarden.status === "unlocked" && root.editing)
            edit.focusField();
        else if (Bitwarden.status === "unlocked")
            searchField.focusField();
    }
    Component.onCompleted: {
        root.recentAtOpen = Bitwarden.recent;
        root.reopenDraft();
        Qt.callLater(root.focusField);
        root.askTotp();
    }
    Connections {
        target: Bitwarden
        function onStatusChanged() {
            root.query = "";
            root.folder = "";
            root.page = "vault";
            root.creating = false;
            root.stopEditing();
            root.converting = "";
            root.noteToDelete = null;
            form.reset();
            root.reopenDraft();
            Qt.callLater(root.focusField);
        }
        function onPasswordSaved(id) {
            root.editing = false;
            root.selectedId = id;
            searchField.focusField();
        }
        // Enter's copy has arrived: the popup has done its job.
        function onCopiedChanged() {
            if (root.closeOnCopy.length === 0 || Bitwarden.copied !== root.closeOnCopy)
                return;
            root.closeOnCopy = "";
            root.closeRequested(true);
        }
        function onLastErrorChanged() {
            if (Bitwarden.lastError.length > 0)
                root.closeOnCopy = "";
        }
        function onCreated(id) {
            root.creating = false;
            root.noteToDelete = form.convertingFrom;
            form.reset();
            root.query = "";
            root.folder = "";
            root.selectedId = id;
            searchField.focusField();
        }
        function onDeleted(id) {
            if (root.noteToDelete?.id === id)
                root.noteToDelete = null;
        }
        function onRevealedChanged() {
            if (root.converting.length === 0 || Bitwarden.revealed.id !== root.converting || Bitwarden.revealed.notes === undefined)
                return;
            const note = Bitwarden.items.find(item => item.id === root.converting);
            root.converting = "";
            if (note)
                root.convert(note, Bitwarden.revealed.notes);
        }
    }

    // A login's new password: its draft, or, while another login's is unsaved, that one, which is never dropped unasked.
    function startEditing(item) {
        if (item?.type !== "login")
            return;
        Bitwarden.beginDraft(item.id, item.name);
        root.editDraft();
    }
    // The draft's page, its field with the keys: only from Ctrl+E, the edit button and the callout's button.
    function editDraft() {
        root.engaged();
        root.pickDraftLogin();
        root.editing = true;
        Bitwarden.touch();
        edit.focusField();
    }
    // The draft's login picked, back in the list if a search or a folder hid it.
    function pickDraftLogin() {
        const id = Bitwarden.draft.id;
        if (!root.shown.some(item => item.id === id)) {
            root.query = "";
            root.folder = "";
        }
        root.selectedId = id;
        root.page = "vault";
        root.creating = false;
    }
    // Opened, or unlocked, with a new password not saved yet: its login picked, the keys in the search as ever (a name
    // typed to search mustn't end up in the password), and the callout saying so.
    function reopenDraft() {
        if (Bitwarden.status === "unlocked" && Bitwarden.draft.state !== "")
            root.pickDraftLogin();
    }
    // Back to the login; a draft nothing was typed in holds nothing to keep.
    function stopEditing() {
        if (!root.editing)
            return;
        root.editing = false;
        if (Bitwarden.draft.state === "editing" && Bitwarden.draft.password.length === 0)
            Bitwarden.discardDraft();
    }

    function startCreating() {
        root.stopEditing();
        form.prefillUri = root.query.includes(".") && !root.query.includes(" ") ? "https://" + root.query.trim() : "";
        form.reset();
        root.page = "vault";
        root.creating = true;
        root.engaged();
        form.focusFirst();
    }
    // What a note's text says, as the form's prefill: "user: …", "password: …" (or usuario,
    // contraseña) and its first address. The user checks it before saving.
    function parseNote(text) {
        const field = pattern => (pattern.exec(text)?.[1] ?? "").trim();
        return {
            "username": field(/^\s*(?:user(?:name)?|usuario|login|e-?mail)\s*[:=]\s*(.+)$/im),
            "password": field(/^\s*(?:pass(?:word)?|contraseña|clave|pwd)\s*[:=]\s*(.+)$/im),
            "uri": (/https?:\/\/[^\s<>"']+/i.exec(text)?.[0] ?? "")
        };
    }
    function startConverting(note) {
        root.engaged();
        root.noteToDelete = null;
        if (Bitwarden.revealed.id === note.id && Bitwarden.revealed.notes !== undefined) {
            root.convert(note, Bitwarden.revealed.notes);
            return;
        }
        root.converting = note.id;
        Bitwarden.reveal(note.id, "notes");
    }
    function convert(note, text) {
        form.prefill(Object.assign({
            "name": note.name,
            "notes": text,
            "folderId": note.folderId
        }, root.parseNote(text)), {
            "id": note.id,
            "name": note.name
        });
        root.creating = true;
        form.focusFirst();
    }

    function stopCreating() {
        root.creating = false;
        searchField.focusField();
    }

    // Forward opens either form again as its button does, never what the vault gave: the new login's blank, a new
    // password as its draft kept it, masked, and not once that draft is saved or discarded. Locking, or another of
    // the card's tabs, forgets it.
    readonly property bool formsShown: root.visible && Bitwarden.status === "unlocked" && root.page === "vault"
    PageStep {
        id: editStep
        page: root
        shown: root.formsShown
        open: root.editing
        place: ({ id: Bitwarden.draft.id, empty: Bitwarden.draft.state === "editing" && Bitwarden.draft.password.length === 0 })
        back: () => {
            root.stopEditing();
            searchField.focusField();
        }
        reopen: left => {
            const item = Bitwarden.items.find(item => item.id === left.id);
            return item && (left.empty || Bitwarden.draft.id === left.id) ? root.startEditing(item) : false;
        }
    }
    PageStep { // It stays while something is typed in it, which Cancel and Escape throw away
        id: createStep
        page: root
        shown: root.formsShown
        open: root.creating
        back: () => {
            if (form.blank)
                form.cancel();
        }
        reopen: () => root.startCreating()
    }

    // The copy the popup closes on once it has arrived, as "id:field": Enter's.
    property string closeOnCopy: ""

    // The search's keys, true when one was handled.
    function key(key, modifiers) {
        const ctrl = (modifiers & Qt.ControlModifier) !== 0;
        if (key === Qt.Key_Down)
            root.pick(root.index + 1);
        else if (key === Qt.Key_Up)
            root.pick(root.index - 1);
        else if (key === Qt.Key_Return || key === Qt.Key_Enter) {
            if (root.current?.hasPassword) {
                root.closeOnCopy = (modifiers & Qt.ShiftModifier) !== 0 ? "" : root.current.id + ":password";
                Bitwarden.copy(root.current.id, "password");
            }
        } else if (ctrl && key === Qt.Key_U) {
            if (root.current?.username.length > 0)
                Bitwarden.copy(root.current.id, "username");
        } else if (ctrl && key === Qt.Key_T) {
            if (root.current?.hasTotp)
                Bitwarden.copy(root.current.id, "totp");
        } else if (ctrl && key === Qt.Key_E)
            root.startEditing(root.current);
        else if (ctrl && key === Qt.Key_N)
            root.startCreating();
        else if (key === Qt.Key_Escape) {
            if (root.query.length > 0 || root.folder.length > 0) {
                root.query = "";
                root.folder = "";
            } else
                root.closeRequested(false);
        } else
            return false;
        return true;
    }

    // What a copy put on the clipboard: "send:…" and "generated:…" are a link and a generated password.
    function copiedText() {
        const [id, field] = Bitwarden.copied.split(":");
        const what = id === "send" ? Translation.tr("Link copied") : id === "generated" ? Translation.tr("Copied")
            : field === "username" ? Translation.tr("Username copied") : field === "totp" ? Translation.tr("Code copied") : Translation.tr("Password copied");
        return Bitwarden.clipboardClearTime > 0 ? Translation.tr("%1 · leaves the clipboard in %2 s").arg(what).arg(Math.round(Bitwarden.clipboardClearTime / 1000)) : what;
    }
    function statusText() {
        if (Bitwarden.copied.length > 0 && Bitwarden.lastError.length === 0 && Bitwarden.busy.length === 0)
            return root.copiedText();
        switch (Bitwarden.status) {
        case "missing":
            return Translation.tr("The bw CLI isn't installed");
        case "unauthenticated":
            return Translation.tr("Not logged in: run bw login in a terminal");
        case "unknown":
            return Translation.tr("Checking...");
        }
        switch (Bitwarden.busy) {
        case "unlocking":
            return Translation.tr("Unlocking...");
        case "loading":
            return Translation.tr("Reading the vault...");
        case "syncing":
            return Translation.tr("Syncing...");
        case "saving":
            return Translation.tr("Saving...");
        }
        if (Bitwarden.status !== "unlocked")
            return Translation.tr("Locked");
        if (listState.failed)
            return listState.errorText;
        return Bitwarden.items.length === 1 ? Translation.tr("1 item") : Translation.tr("%1 items").arg(Bitwarden.items.length);
    }
    function syncText() {
        if (Bitwarden.syncing)
            return Translation.tr("Syncing...");
        if (Bitwarden.syncFailed)
            return Bitwarden.lastSync > 0 ? Translation.tr("Sync failed · last %1").arg(root.ago(Bitwarden.lastSync)) : Translation.tr("Sync failed");
        if (Bitwarden.lastSync <= 0)
            return Translation.tr("Not synced yet");
        return Translation.tr("Synced %1").arg(root.ago(Bitwarden.lastSync));
    }
    function ago(time) {
        const seconds = Math.max(0, Math.round((root.now - time) / 1000));
        if (seconds < 60)
            return Translation.tr("just now");
        if (seconds < 3600)
            return Translation.tr("%1 min ago").arg(Math.floor(seconds / 60));
        return Translation.tr("%1 h ago").arg(Math.floor(seconds / 3600));
    }

    PopupHeader {
        // What follows the header is popupMargin under it, as in every card: not a block's gap
        Layout.bottomMargin: Appearance.sizes.popupMargin - Appearance.sizes.panelBlockSpacing
        icon: "shield_lock"
        title: "Bitwarden"
        subtitle: root.statusText()
        tone: Bitwarden.lastError.length > 0 ? "error" : Bitwarden.copied.length > 0 ? "ok" : "neutral"
    }

    PopupCallout {
        visible: Bitwarden.lastError.length > 0
        icon: "error"
        error: true
        text: Bitwarden.lastError
    }

    PopupCallout { // bw serve didn't start: it works, slower
        objectName: "slowNotice"
        visible: Bitwarden.status === "unlocked" && Bitwarden.serveFailed
        icon: "info"
        text: Translation.tr("bw serve didn't start: each action takes a few seconds")
    }

    PopupCallout { // A new password not saved yet, its page closed: kept through a lock, and once unlocked a button opens it
        objectName: "draftKept"
        visible: Bitwarden.draft.password.length > 0 && (Bitwarden.status === "locked" || Bitwarden.status === "unlocked" && !root.editing)
        icon: "password"
        text: Bitwarden.status === "locked" ? Translation.tr("A new password for “%1” isn't saved yet. Unlocking brings it back.").arg(Bitwarden.draft.name)
            : Translation.tr("A new password for “%1” isn't saved yet.").arg(Bitwarden.draft.name)
        PopupButton {
            objectName: "draftOpen"
            visible: Bitwarden.status === "unlocked"
            label: Translation.tr("Open it")
            onClicked: root.editDraft()
        }
    }

    RowLayout { // Locked: the master password
        visible: Bitwarden.status === "locked"
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing

        MaterialTextField {
            id: passwordField
            objectName: "masterPassword"
            Layout.fillWidth: true
            placeholderText: Translation.tr("Master password")
            echoMode: TextInput.Password
            wrapMode: TextEdit.NoWrap
            enabled: !Bitwarden.unlocking
            Keys.onEscapePressed: root.closeRequested(false)
            onPressed: root.engaged()
            onTextEdited: root.engaged()
            onAccepted: unlockButton.clicked()
        }
        PopupButton {
            id: unlockButton
            variant: "filled"
            enabled: passwordField.text.length > 0 && !Bitwarden.unlocking
            symbol: "lock_open"
            label: Translation.tr("Unlock")
            onClicked: {
                Bitwarden.unlock(passwordField.text);
                passwordField.text = "";
            }
        }
    }

    PopupButtonGroup { // Unlocked: the vault, the generator or Send, each a page of its own
        id: pages
        objectName: "vaultPages"
        visible: Bitwarden.status === "unlocked" && !root.inForm
        Layout.fillWidth: true
        current: root.page
        onPicked: key => {
            root.page = key;
            root.engaged();
            Bitwarden.touch();
            if (key === "vault")
                Qt.callLater(root.focusField);
        }
        options: [
            { key: "vault", label: Translation.tr("Vault"), icon: "shield_lock" },
            { key: "generator", label: Translation.tr("Generator"), icon: "casino" },
            { key: "send", label: Translation.tr("Send"), icon: "send" }
        ]
    }

    readonly property alias generator: generator
    // The generator and Send at the vault's size, so the card is one size whichever page shows; what is taller scrolls
    StyledFlickable {
        visible: Bitwarden.status === "unlocked" && root.page === "generator" && !root.inForm
        Layout.preferredWidth: root.splitWidth + 2 * Appearance.sizes.popupRowInset
        Layout.preferredHeight: root.splitHeight
        Layout.leftMargin: -Appearance.sizes.popupRowInset // Its rows' plates reach popupRowInset past the content edge
        Layout.rightMargin: -Appearance.sizes.popupRowInset
        clip: true
        contentHeight: generator.implicitHeight
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: StyledScrollBar {}
        BitwardenGenerator {
            id: generator
            x: Appearance.sizes.popupRowInset
            width: root.splitWidth
        }
    }

    BitwardenSend {
        visible: Bitwarden.status === "unlocked" && root.page === "send" && !root.inForm
        Layout.preferredWidth: root.splitWidth
        Layout.preferredHeight: root.splitHeight
    }

    RowLayout { // Unlocked: the logins, and the one picked
        visible: Bitwarden.status === "unlocked" && (root.page === "vault" || root.inForm)
        Layout.preferredWidth: root.splitWidth
        // (the form takes the page switch's room too, so the card is the same size with it as without)
        Layout.preferredHeight: root.splitHeight + (root.inForm ? pages.implicitHeight + root.spacing : 0)
        spacing: Appearance.sizes.popupMargin // The divider is an edge: each column's content as far from it as from the card's

        ColumnLayout {
            Layout.preferredWidth: root.listWidth
            Layout.maximumWidth: root.listWidth
            Layout.fillHeight: true
            spacing: Appearance.sizes.sectionTitleGap // The search, the folders and the list are one section

            MediaSearchField {
                id: searchField
                placeholderText: Translation.tr("Search name, user or site")
                onTextChanged: Bitwarden.touch()
                onEdited: root.engaged()
                onAccepted: root.key(Qt.Key_Return, Qt.NoModifier)
                onKeyPressed: event => {
                    if (root.key(event.key, event.modifiers))
                        event.accepted = true;
                }
            }
            RowLayout { // What narrows the list: all, the favourites or a folder; and, while a search is typed, how many match
                Layout.fillWidth: true
                spacing: Appearance.sizes.settingsRowGap
                PopupChipRow {
                    Repeater {
                        model: KeyedRows { // A sync keeps the chips, and where their row is scrolled to
                            rows: [{
                                    "id": "",
                                    "name": Translation.tr("All"),
                                    "symbol": ""
                                }, {
                                    "id": root.favourites,
                                    "name": Translation.tr("Favourites"),
                                    "symbol": "star"
                                }].concat(Bitwarden.folders)
                            objectProp: "id"
                        }
                        delegate: PopupChip {
                            required property var modelData
                            label: modelData.name
                            symbol: modelData.symbol ?? ""
                            toggled: root.folder === modelData.id
                            onClicked: {
                                root.engaged();
                                root.folder = modelData.id;
                                searchField.focusField();
                            }
                        }
                    }
                }
                StyledText {
                    objectName: "listNote"
                    visible: text.length > 0
                    text: root.query.trim().length === 0 || root.shown.length === 0 ? ""
                        : root.shown.length === 1 ? Translation.tr("1 match") : Translation.tr("%1 matches").arg(root.shown.length)
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.subtext
                }
            }
            Item { // The list, with no heading: favourites first, then the recently used, says itself
                Layout.fillWidth: true
                Layout.fillHeight: true
                PagePlaceholder {
                    objectName: "listEmpty"
                    instant: true // It comes and goes with each key
                    shown: root.shown.length === 0 && !listState.loading && !listState.failed
                    // Why it is empty: the vault is, the search matches nothing, or nothing is a favourite or in the folder
                    readonly property string why: Bitwarden.items.length === 0 ? "vault" : root.query.trim().length > 0 ? "search"
                        : root.folder === root.favourites ? "favourites" : "folder"
                    icon: ({ "vault": "shield_lock", "search": "search_off", "favourites": "star" })[why] ?? "folder_open"
                    title: ({ "vault": Translation.tr("Nothing in the vault"), "search": Translation.tr("Nothing matches"),
                        "favourites": Translation.tr("No favourites yet") })[why] ?? Translation.tr("Nothing in this folder")
                    description: ({ "vault": Translation.tr("Ctrl+N adds a login"), "search": Translation.tr("Try a name, a user or a site"),
                        "favourites": Translation.tr("An item's star keeps it here") })[why] ?? ""
                    descriptionHorizontalAlignment: Text.AlignHCenter
                }
                PopupSection { // Until the vault is read, just unlocked, or if it can't be; the callout above says why
                    objectName: "listUnread"
                    visible: listState.loading || listState.failed
                    anchors {
                        left: parent.left
                        right: parent.right
                        top: parent.top
                    }
                    segmented: false
                    PopupStateRows {
                        id: listState
                        source: Bitwarden.reading
                        twoLine: true
                        loadingText: Translation.tr("Reading the vault...")
                        errorText: Translation.tr("Couldn't read the vault")
                    }
                }
                ListView { // Its rows' plates reach popupRowInset past the column's edges, their text on them
                    id: list
                    objectName: "items"
                    anchors.fill: parent
                    anchors.leftMargin: -Appearance.sizes.popupRowInset
                    anchors.rightMargin: -Appearance.sizes.popupRowInset
                    clip: true
                    spacing: Appearance.sizes.subsectionSpacing
                    layer.enabled: true // Fades toward an edge with more past it, as StyledListView does
                    layer.effect: EdgeFade {
                        target: list
                    }
                    boundsBehavior: Flickable.StopAtBounds
                    ScrollBar.vertical: StyledScrollBar {}
                    model: KeyedRows { // A sync keeps the rows, and where the list is scrolled to
                        rows: root.shown
                        objectProp: "id"
                    }
                    currentIndex: root.index
                    highlightFollowsCurrentItem: false
                    onCurrentIndexChanged: list.positionViewAtIndex(list.currentIndex, ListView.Contain)

                    delegate: PopupRow {
                        id: row
                        required property var modelData
                        required property int index
                        width: ListView.view.width
                        sidePadding: Appearance.sizes.popupRowInset
                        tappable: true
                        showChevron: false
                        selected: row.modelData.id === root.currentId && !root.creating
                        label: row.modelData.name
                        subtitle: row.modelData.type === "login"
                            ? [row.modelData.username, row.modelData.uris.length > 0 ? root.host(row.modelData.uris[0]) : ""].filter(part => part.length > 0).join(" · ")
                            : ({ "note": Translation.tr("Secure note"), "card": row.modelData.brand || Translation.tr("Card"),
                                "identity": Translation.tr("Identity") })[row.modelData.type] ?? Translation.tr("SSH key")
                        leading: BitwardenTile {
                            name: row.modelData.name
                            type: row.modelData.type
                            size: Appearance.sizes.rowButtonSize
                        }
                        trailing: Row {
                            spacing: Appearance.sizes.settingsRowGap
                            MaterialSymbol {
                                anchors.verticalCenter: parent.verticalCenter
                                visible: row.modelData.favorite
                                text: "star"
                                fill: 1
                                iconSize: Appearance.font.pixelSize.normal
                                color: Tokens.color.tertiary
                            }
                            MaterialSymbol {
                                anchors.verticalCenter: parent.verticalCenter
                                visible: row.modelData.hasTotp
                                text: "pin"
                                iconSize: Appearance.font.pixelSize.normal
                                color: row.metaColor
                            }
                            PopupButton { // Its password in one click, on the row under the pointer and the one picked; a check while something of it is on the clipboard
                                id: rowCopy
                                objectName: "rowCopy"
                                readonly property bool copied: Bitwarden.copied.startsWith(row.modelData.id + ":")
                                anchors.verticalCenter: parent.verticalCenter
                                // Its room kept on every row, so the marks beside it stay put
                                opacity: rowCopy.copied || (row.modelData.hasPassword && (row.selected || row.hovered || rowCopy.hovered)) ? 1 : 0
                                variant: "icon"
                                focusPolicy: Qt.NoFocus // The keyboard stays in the search, where Enter is this
                                symbol: rowCopy.copied ? "check" : "content_copy"
                                tip: Translation.tr("Copy the password")
                                enabled: row.modelData.hasPassword
                                onClicked: {
                                    root.engaged();
                                    Bitwarden.copy(row.modelData.id, "password");
                                }
                            }
                        }
                        onTapped: {
                            root.engaged();
                            root.selectedId = row.modelData.id;
                            Bitwarden.touch();
                            root.creating = false;
                            root.stopEditing();
                            searchField.focusField();
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.preferredWidth: 1
            Layout.fillHeight: true
            color: Tokens.color.outlineVariant
            opacity: 0.5
        }

        StyledFlickable { // As wide as the list: its fields' plates reach popupRowInset past the column, their text on its edge
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.leftMargin: -Appearance.sizes.popupRowInset
            Layout.rightMargin: -Appearance.sizes.popupRowInset
            clip: true
            contentHeight: (root.creating ? form.implicitHeight : root.editing ? edit.implicitHeight : detail.implicitHeight) + Appearance.sizes.sectionItemSpacing
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: StyledScrollBar {}

            BitwardenDetail {
                id: detail
                visible: !root.inForm && root.current !== null
                x: Appearance.sizes.popupRowInset
                width: parent.width - 2 * Appearance.sizes.popupRowInset
                item: root.current ?? {
                    "id": "",
                    "type": "login",
                    "name": "",
                    "brand": "",
                    "username": "",
                    "uris": [],
                    "folderId": "",
                    "folder": "",
                    "favorite": false,
                    "hasPassword": false,
                    "hasTotp": false,
                    "hasNotes": false
                }
                now: root.now
                totpLeft: root.totpLeft
                onConvertRequested: root.startConverting(root.current)
                onEditRequested: root.startEditing(root.current)
            }
            Item { // As tall as the pane, for the placeholder to sit in its middle
                visible: !root.inForm && root.current === null
                width: parent.width
                height: parent.parent.height
                PagePlaceholder {
                    objectName: "detailEmpty"
                    instant: true // It comes and goes with each key
                    shown: !root.inForm && root.current === null && !listState.loading && !listState.failed
                    icon: "key"
                    title: Translation.tr("No item selected")
                    description: Translation.tr("Ctrl+N opens the new login form")
                    descriptionHorizontalAlignment: Text.AlignHCenter
                }
            }
            BitwardenForm {
                id: form
                visible: root.creating
                x: Appearance.sizes.popupRowInset
                width: parent.width - 2 * Appearance.sizes.popupRowInset
                onCancelled: root.stopCreating()
                onEscaped: form.blank ? createStep.leave(true) : form.cancel()
            }
            BitwardenEdit {
                id: edit
                visible: root.editing
                x: Appearance.sizes.popupRowInset
                width: parent.width - 2 * Appearance.sizes.popupRowInset
                onBack: editStep.leave(true)
            }
        }
    }

    PopupCallout { // A note made a login: delete it now?
        objectName: "deleteNote"
        visible: Bitwarden.status === "unlocked" && root.noteToDelete !== null
        icon: "delete"
        text: Translation.tr("Saved as a login. Delete the note “%1”? It goes to the vault's trash.").arg(root.noteToDelete?.name ?? "")
        PopupButton {
            label: Translation.tr("Keep it")
            onClicked: root.noteToDelete = null
        }
        PopupButton {
            variant: "filled"
            symbol: "delete"
            label: Translation.tr("Delete the note")
            onClicked: Bitwarden.deleteItem(root.noteToDelete.id)
        }
    }

    RowLayout { // Unlocked: its state along the bottom, and the vault's own buttons
        visible: Bitwarden.status === "unlocked"
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionSpacing
        RowLayout {
            spacing: Appearance.sizes.iconTextSpacingCompact
            MaterialSymbol {
                text: "lock_clock"
                iconSize: Appearance.font.pixelSize.normal
                color: Tokens.color.subtext
            }
            StyledText {
                visible: Bitwarden.lockTimeout > 0
                text: Translation.tr("Locks after %1 min idle").arg(Math.round(Bitwarden.lockTimeout / 60000))
                font.pixelSize: Appearance.font.pixelSize.smallie
                color: Tokens.color.subtext
            }
        }
        Item {
            Layout.fillWidth: true
        }
        StyledText {
            text: root.syncText()
            font.pixelSize: Appearance.font.pixelSize.smallie
            color: Bitwarden.syncFailed ? Tokens.color.error : Tokens.color.subtext
        }
        PopupButton {
            objectName: "syncButton"
            variant: "icon"
            enabled: Bitwarden.busy.length === 0
            symbol: "sync"
            tip: Translation.tr("Sync with the server")
            onClicked: {
                root.engaged();
                Bitwarden.touch();
                Bitwarden.sync();
            }
        }
        PopupButton {
            objectName: "newLoginButton"
            variant: "icon"
            symbol: "add"
            tip: Translation.tr("New login (Ctrl+N)")
            onClicked: root.startCreating()
        }
        PopupButton {
            objectName: "lockButton"
            variant: "icon"
            symbol: "lock"
            tip: Translation.tr("Lock the vault")
            onClicked: {
                root.engaged(); // The card shrinks to the locked page, from under the pointer
                Bitwarden.lock();
            }
        }
    }
}
