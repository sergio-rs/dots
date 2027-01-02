pragma ComponentBehavior: Bound
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar
import qs.modules.ii.bar.homeserver
import qs.modules.ii.bar.music
import qs.services
import QtQuick
import Quickshell
import QtQuick.Layouts

// Their Navidrome playlists, and one opened in place. Their own can be made here and edited: Edit renames it, drags a
// song to another place, takes one out, and deletes the playlist after asking; Done saves it all in one go. A
// smart playlist (one the server fills from a rule, as "Todas las canciones") plays but says it can't be changed.
// An opened playlist's header is a way back, its name and count (PopupHeading) and Edit, as an opened album's; under
// it Play and Shuffle, then the filter's chips (SongFilter, `songFilter`, until another playlist opens) and how its
// songs are ordered (SongSort), which the tab's search also narrows as it's typed (`filter`).
// The list orders by when each changed, by name or by size, under their favourites (Music.favouritesList), always first
// as YT Music's Liked music is; three or more drafts of one ("Set 143 A", "Set 143 B"…) fold into one row, which a tap
// unfolds (PlaylistGroups), and a row says how long ago its playlist changed, and New, "3 new" or Changed until they
// open one that came or changed since they last did (Music.playlistMark). A playlist's menu (a right click on its
// row, or ⋮ once open) downloads it as files (Music.download) to the folder its entry names, the user's Downloads at
// first, and "Download to…" picks another in the system's folder dialog, kept from then on (DownloadNotes, above the page,
// says how it goes); one downloaded to the folder says whether that is up to date.
ColumnLayout {
    id: root
    // The one open (Music.playlist). Closed, it stays while this page slides away from it (`stays`, the tab's), until follow()
    property var playlist: null
    property var stays: () => false
    function follow() {
        if (Music.playlist !== null || !root.stays())
            root.playlist = Music.playlist;
    }
    Connections {
        target: Music
        function onPlaylistChanged() { root.follow(); }
    }
    Component.onCompleted: root.follow()
    property bool editing: false
    property bool naming: false // The new playlist's name field
    property list<string> namingSongs: [] // What the new playlist starts with (a song's menu, "New playlist…")
    property bool confirming: false // Delete asked once
    property bool deleted: false // Delete answered yes, the server yet to say
    property SongSelection selection: null
    property string filter // The tab's search, while a playlist is open
    property var songFilter: ({}) // What its chips narrow it to (SongFilter)
    property bool discarding: false // Leaving an edit with changes asked once
    readonly property string words: root.filter.trim()
    // The open playlist's songs with the words typed in their title or artist: what the chips count
    readonly property var typed: {
        const words = root.words.toLowerCase();
        return (root.playlist?.songs ?? []).filter(song => words.length === 0
            || ((song.title ?? "") + " " + (song.artist ?? "")).toLowerCase().includes(words));
    }
    // And as they show: narrowed by the chips, then ordered
    readonly property var shown: sort.sorted(SongFilter.apply(root.songFilter, root.typed))
    // How the open one's songs stand while it has none to show, and how many are to come: what the list says of it (the
    // favourites' only once they are read), so its actions are in place before its songs are
    readonly property LoadState opening: root.playlist?.favourites ? Music.starred : Music.opened
    readonly property bool unread: root.playlist !== null && !root.playlist.songs
    readonly property real expected: root.playlist?.songs?.length ?? (root.playlist?.favourites ? Infinity : root.playlist?.songCount ?? 0)
    property string listOrder: "recent" // The list's: "recent", "name" or "size"
    property var openGroups: ({}) // The groups unfolded (PlaylistGroups), key → true, until the shell restarts
    readonly property var listed: [Music.favouritesList, ...PlaylistGroups.rows(Music.playlists, root.listOrder, root.openGroups)]
    // Each row as it now is, by id: the list's model keeps the first object it was given for an id
    readonly property var listedById: {
        const rows = {};
        for (const row of root.listed)
            rows[row.id] = row;
        return rows;
    }
    function toggleGroup(key) {
        const open = Object.assign({}, root.openGroups);
        open[key] = !open[key];
        root.openGroups = open;
    }
    // When a playlist last changed, in calendar days here: "changed today", "changed 3 days ago"; nothing past two weeks
    function changedAgo(changed) {
        if (!changed)
            return "";
        const day = date => new Date(date.getFullYear(), date.getMonth(), date.getDate()).getTime();
        const days = Math.round((day(DateTime.clock.date ?? new Date()) - day(new Date(changed))) / 86400000); // Round: a day can be 23 or 25 hours
        return days <= 0 ? Translation.tr("changed today") : days === 1 ? Translation.tr("changed yesterday")
            : days <= 13 ? Translation.tr("changed %1 days ago").arg(days) : "";
    }
    // What a playlist's row says of it since they last opened it: "New", "3 new" (songs more than then) or "Changed"
    function markText(playlist) {
        const mark = Music.playlistMark(playlist);
        return !mark ? "" : mark.kind === "new" ? Translation.tr("New", "playlist") : mark.added > 0 ? Translation.tr("%1 new").arg(mark.added) : Translation.tr("Changed");
    }
    function iconOf(playlist) {
        return playlist?.favourites ? "favorite" : playlist?.readonly ? "auto_awesome" : "queue_music";
    }
    // A playlist's entries to download it: to the folder downloads go to, or to one picked now; or stop its download.
    // None while another's runs or the folder dialog is open
    function downloadEntries(playlist) {
        if (!playlist || playlist.favourites || Music.choosingFolder)
            return [];
        if (Music.pulling)
            return Music.pulling.id === playlist.id ? [{icon: "close", text: Translation.tr("Stop downloading"), action: () => Music.stopDownload()}] : [];
        return [{icon: "download", text: Translation.tr("Download"), note: Translation.tr("To %1").arg(Music.shortFolder(Music.downloadFolder)),
                action: () => Music.download(playlist)},
            {icon: "folder_open", text: Translation.tr("Download to…"), note: Translation.tr("Pick a folder, kept for next time"),
                action: () => Music.chooseDownloadFolder(playlist)}];
    }
    signal songMenuRequested(var song, Item from)
    signal menuRequested(Item from, string title, var entries) // A menu of its own (Order, ⋮), which the tab opens
    spacing: Appearance.sizes.panelBlockSpacing

    onPlaylistChanged: {
        if (!root.playlist && root.deleted && root.visible) // Not behind the requests it was opened from
            Qt.callLater(KeyNav.focus, newRow.plate, !KeyNav.shown); // Later: the row shows once the playlist has gone
        root.deleted = false;
        if ((root.playlist?.id ?? "") !== root.openId) { // Another playlist, not this one written again
            root.editing = false;
            root.confirming = false;
            root.discarding = false;
            root.songFilter = ({});
            sort.reset();
        }
        root.openId = root.playlist?.id ?? "";
    }
    property string openId: ""
    // Qt leaves the focus on a control behind another page, whose keys would still change the draft: what shows around it has it
    onVisibleChanged: {
        if (root.visible || !root.editing || !KeyNav.within(root.Window.activeFocusItem, root))
            return;
        let around = root.parent;
        while (around && !around.visible)
            around = around.parent;
        around?.forceActiveFocus();
    }

    function startNaming(songs) {
        root.namingSongs = songs;
        root.naming = true;
        newName.text = "";
        newName.forceActiveFocus();
    }
    function startEditing() {
        draft.clear();
        for (const song of root.playlist.songs ?? [])
            draft.append({ song: song });
        draft.playlistId = root.playlist.id;
        draft.before = (root.playlist.songs ?? []).map(song => song.id);
        nameField.text = root.playlist.name;
        root.confirming = false;
        root.editing = true;
    }
    // The focus goes with the question and back: onto Cancel, so that Enter held on the row can't also delete
    function askDelete() {
        root.confirming = true;
        KeyNav.focus(deleteCancel, !KeyNav.shown);
    }
    function answerDelete(yes) {
        root.confirming = false;
        if (!yes) {
            KeyNav.focus(deleteRow.plate, !KeyNav.shown);
            return;
        }
        Music.deletePlaylist(root.playlist.id);
        root.editing = false;
        // Delete has gone with the question: the way back has the focus until the server answers, then the list
        root.deleted = true;
        KeyNav.focus(backButton, !KeyNav.shown);
    }
    function hasChanges() { // A function, as a binding wouldn't see the draft's moves
        return nameField.text.trim() !== root.playlist?.name || JSON.stringify(root.draftIds()) !== JSON.stringify(draft.before);
    }
    function draftIds() {
        const songs = [];
        for (let i = 0; i < draft.count; i++)
            songs.push(draft.get(i).song.id);
        return songs;
    }
    function finishEditing() {
        Music.savePlaylist(root.playlist.id, nameField.text.trim() || root.playlist.name, root.draftIds(), draft.before);
        root.editing = false;
    }
    // Leaving an edit: at once when nothing changed, else after asking in a row's place, the focus on Keep editing
    function leaveEditing() {
        if (!root.hasChanges()) {
            root.editing = false;
            return;
        }
        root.discarding = true;
        KeyNav.focus(keepEditing, !KeyNav.shown);
    }
    function answerDiscard(yes) {
        root.discarding = false;
        if (yes)
            root.editing = false;
        else
            KeyNav.focus(backButton, !KeyNav.shown);
    }

    PageStep {
        id: playlistStep
        page: root
        shown: root.visible && Music.section === "playlists" // Not while it fades out for another section
        open: Music.playlist !== null
        place: root.playlist?.id
        back: () => Music.closePlaylist()
        reopen: id => root.listedById[id] || Music.playlists.some(playlist => playlist.id === id) ? Music.openPlaylist(id) : false
    }
    PageStep { // Left with nothing changed; else its question stays up
        id: editStep
        page: root
        shown: playlistStep.shown
        open: root.editing
        place: root.playlist?.id
        back: () => root.leaveEditing()
        reopen: id => root.playlist?.id === id && !root.unread ? root.startEditing() : false
    }

    ListModel {
        id: draft
        property string playlistId
        property var before: []
    }

    component NameField: ToolbarTextField { // One height and fill with the search above
        Layout.fillWidth: true
        Layout.fillHeight: false
        implicitHeight: Appearance.sizes.dialogButtonHeight
        colBackground: Tokens.color.surfaceContainerHigh
    }

    MusicState {
        id: state
        source: root.playlist ? null : Music.listing
        Layout.fillWidth: true
    }

    PopupChipRow {
        choosing: true
        visible: state.ready && !root.playlist && Music.playlists.length > 1
        PopupChip {
            objectName: "order-recent"
            label: Translation.tr("Recent")
            toggled: root.listOrder === "recent"
            onClicked: root.listOrder = "recent"
        }
        PopupChip {
            objectName: "order-name"
            label: Translation.tr("Name")
            toggled: root.listOrder === "name"
            onClicked: root.listOrder = "name"
        }
        PopupChip {
            objectName: "order-size"
            label: Translation.tr("Size")
            toggled: root.listOrder === "size"
            onClicked: root.listOrder = "size"
        }
    }

    // The list of playlists, one group with "New playlist" its first row; the name field, a field and no row, stands
    // apart from it as the search does, and the list's first row is then the group's top
    ColumnLayout {
        visible: state.ready && !root.playlist
        Layout.fillWidth: true
        Layout.fillHeight: true
        spacing: Tokens.space.connectedGap
        PopupRow {
            id: newRow
            visible: !root.naming
            segmented: true
            first: true
            last: false // Their favourites always follow
            tappable: true
            sidePadding: Appearance.sizes.groupRowSidePadding
            showChevron: false
            label: Translation.tr("New playlist")
            onTapped: root.startNaming([])
            leading: CoverTile {
                icon: "add"
            }
        }
        NameField {
            id: newName
            visible: root.naming
            Layout.bottomMargin: Appearance.sizes.sectionTitleGap - parent.spacing
            placeholderText: Translation.tr("Name the playlist, then press Enter")
            onAccepted: {
                if (text.trim().length > 0)
                    Music.createPlaylist(text.trim(), root.namingSongs);
                root.naming = false;
            }
            Keys.onEscapePressed: root.naming = false
        }
        PopupListView {
            id: playlistList
            objectName: "playlistList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: ScriptModel {
                values: root.listed
                objectProp: "id"
            }
            // A playlist's row, or a group's (PlaylistGroups), which a tap unfolds or folds and which says Changed while
            // a member has news for them
            delegate: PopupRow {
                id: listed
                required property var modelData
                required property int index
                readonly property var row: root.listedById[listed.modelData.id] ?? listed.modelData
                readonly property bool group: !!listed.row.group
                width: ListView.view.width
                segmented: true
                first: listed.index === 0 && root.naming
                last: listed.index === listed.ListView.view.count - 1
                tappable: true
                sidePadding: Appearance.sizes.groupRowSidePadding
                label: listed.row.name
                // The songs, their length (a group's, their count together), when it changed, then what else is so of it;
                // without the length, or the count, where that doesn't fit beside a tag in the narrow sidebar
                readonly property var about: listed.group ? [Translation.tr("%1 playlists").arg(listed.row.members.length), Music.songCount(listed.row.songCount),
                        root.changedAgo(listed.row.changed)]
                    : listed.row.favourites && !Music.favouritesLoaded ? [" "] // Not read yet: no count, its line's room kept
                    : [Music.songCount(listed.row.songCount), Music.length(listed.row.duration), root.changedAgo(listed.row.changed),
                    !listed.row.favourites && listed.row.readonly ? Translation.tr("fills itself") : "",
                    !Music.downloaded[listed.row.id] ? "" : Music.downloadCurrent(listed.row.id) ? Translation.tr("downloaded")
                        : Translation.tr("download out of date")]
                subtitle: listed.about.filter(part => !!part).join(" · ")
                subtitleShort: listed.about.filter((part, at) => !!part && at !== 1).join(" · ")
                tag: !listed.group ? root.markText(listed.row)
                    : listed.row.members.some(member => Music.playlistMark(member) !== null) ? Translation.tr("Changed") : ""
                tagColor: Tokens.color.primary
                chevron: !listed.group ? "" : listed.row.open ? "expand_less" : "expand_more"
                onTapped: listed.group ? root.toggleGroup(listed.row.key) : Music.openPlaylist(listed.row.id)
                onMenuRequested: {
                    const entries = listed.group ? [] : root.downloadEntries(listed.row);
                    if (entries.length > 0)
                        root.menuRequested(listed, listed.row.name, entries);
                }
                leading: CoverTile {
                    cover: listed.row.cover ?? ""
                    icon: listed.group ? "folder" : root.iconOf(listed.row)
                }
            }
        }
    }

    // One playlist, opened, as YT Music on a Pixel has one: a way back, then its cover, name and what it holds, then
    // its actions round the big Play (Edit, Shuffle, Order, ⋮), and its songs; editing, the name field and Done instead
    component RoundButton: PopupButton { // Android's tonal icon button, a row's height
        variant: "icon"
        symbolFilled: true
        implicitHeight: Appearance.sizes.groupRowHeight
        tint: Tokens.color.onSurfaceVariant
    }
    ColumnLayout {
        visible: root.playlist !== null
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionTitleGap
        RowLayout {
            Layout.fillWidth: true
            spacing: Appearance.sizes.sectionItemSpacing
            PopupButton {
                id: backButton
                variant: "icon"
                symbol: root.editing ? "close" : "arrow_back"
                tint: Tokens.color.onSurfaceVariant
                tip: root.editing ? Translation.tr("Leave without saving") : Translation.tr("Back to the playlists")
                onClicked: (root.editing ? editStep : playlistStep).leave(false)
            }
            StyledText {
                visible: !root.editing
                Layout.fillWidth: true
                font.pixelSize: Appearance.font.pixelSize.small
                color: Tokens.color.onSurfaceVariant
                text: Translation.tr("Playlists")
            }
            NameField {
                id: nameField
                visible: root.editing
                onAccepted: root.finishEditing()
            }
            PopupButton {
                visible: root.editing
                symbol: "check"
                label: Translation.tr("Done")
                variant: "filled"
                onClicked: root.finishEditing()
            }
        }
        RowLayout { // Its cover, name and what it holds
            visible: !root.editing
            Layout.fillWidth: true
            spacing: Appearance.sizes.popupMargin
            CoverTile {
                size: Appearance.sizes.shelfCoverWidth + 2 * Tokens.space.inset.medium // A shelf cell's
                cover: root.playlist?.cover ?? ""
                icon: root.iconOf(root.playlist)
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignBottom
                spacing: Appearance.sizes.captionMetaGap
                StyledText {
                    objectName: "playlistName"
                    Layout.fillWidth: true
                    font.pixelSize: Appearance.font.pixelSize.large
                    font.weight: Font.Medium
                    wrapMode: Text.Wrap
                    maximumLineCount: 2
                    elide: Text.ElideRight
                    text: root.playlist?.name ?? ""
                }
                StyledText {
                    Layout.fillWidth: true
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.subtext
                    text: root.unread && root.playlist.favourites ? "" : [Music.songCount(root.expected),
                        root.playlist?.duration ? Music.length(root.playlist.duration) : ""].filter(part => !!part).join(" · ")
                }
                StyledText {
                    visible: !!root.playlist?.readonly
                    Layout.fillWidth: true
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.subtext
                    wrapMode: Text.Wrap
                    text: root.playlist?.favourites ? Translation.tr("Starred on the server, so they show in your other music apps too.")
                        : Translation.tr("The server fills this playlist from a rule, so it can't be changed here.")
                }
                StyledText {
                    objectName: "playlistDownload"
                    visible: !!Music.downloaded[root.playlist?.id ?? ""]
                    Layout.fillWidth: true
                    font.pixelSize: Appearance.font.pixelSize.smallie
                    color: Tokens.color.subtext
                    wrapMode: Text.Wrap
                    text: Translation.tr("In %1: %2").arg(Music.shortFolder(Music.downloadFolder + "/" + (Music.downloaded[root.playlist?.id ?? ""]?.folder ?? "")))
                        .arg(Music.downloadNote(root.playlist?.id ?? ""))
                }
            }
        }
        RowLayout { // Its actions round the big Play, as YT Music's
            visible: !root.editing && !(root.selection?.active ?? false) && !!root.playlist
            Layout.alignment: Qt.AlignHCenter
            spacing: Appearance.sizes.sectionTitleGap
            RoundButton {
                objectName: "editPlaylist"
                visible: !(root.playlist?.readonly ?? true)
                enabled: !root.unread
                symbol: "edit"
                tip: Translation.tr("Edit")
                onClicked: root.startEditing()
            }
            RoundButton {
                objectName: "shufflePlaylist"
                visible: root.expected > 1
                enabled: root.shown.length > 1
                symbol: "shuffle"
                tip: Translation.tr("Shuffle")
                onClicked: {
                    const songs = [...root.shown];
                    for (let i = songs.length - 1; i > 0; i--) {
                        const j = Math.floor(Math.random() * (i + 1));
                        [songs[i], songs[j]] = [songs[j], songs[i]];
                    }
                    Music.playSongs(songs, 0, root.playlist.name, {kind: "playlist", id: root.playlist.id});
                }
            }
            PopupButton { // The big Play, M3's medium filled icon button
                objectName: "playPlaylist"
                visible: root.expected > 0
                enabled: root.shown.length > 0
                variant: "filled"
                size: "medium"
                symbol: "play_arrow"
                symbolFilled: true
                tip: Translation.tr("Play")
                onClicked: Music.playSongs(root.shown, 0, root.playlist.name, {kind: "playlist", id: root.playlist.id})
            }
            RoundButton {
                id: orderButton
                objectName: "orderPlaylist"
                visible: root.expected > 1
                enabled: !root.unread
                symbol: "swap_vert"
                tip: Translation.tr("Order")
                onClicked: root.menuRequested(orderButton, Translation.tr("Order"), sort.entries())
            }
            RoundButton {
                id: moreButton
                objectName: "morePlaylist"
                visible: !(root.playlist?.readonly ?? true) || root.downloadEntries(root.playlist).length > 0
                enabled: !root.unread
                symbol: "more_vert"
                tip: Translation.tr("More")
                onClicked: root.menuRequested(moreButton, root.playlist.name, [
                    ...(root.playlist.readonly ? [] : [
                        {icon: "edit", text: Translation.tr("Rename, reorder or take songs out"), action: () => root.startEditing()},
                        {icon: "delete", text: Translation.tr("Delete playlist…"), action: () => {
                            root.startEditing();
                            root.askDelete();
                        }}]),
                    ...root.downloadEntries(root.playlist)
                ])
            }
        }
        PopupRow {
            visible: root.editing && root.discarding
            segmented: true
            first: true
            last: true
            sidePadding: Appearance.sizes.groupRowSidePadding
            icon: "edit_off"
            label: Translation.tr("Leave without saving?")
            subtitle: Translation.tr("Your changes to it go.")
            trailing: RowLayout {
                spacing: Appearance.sizes.sectionItemSpacing
                PopupButton {
                    objectName: "discardYes"
                    label: Translation.tr("Leave")
                    onClicked: root.answerDiscard(true)
                }
                PopupButton {
                    id: keepEditing
                    objectName: "discardNo"
                    label: Translation.tr("Keep editing")
                    onClicked: root.answerDiscard(false)
                }
            }
        }
    }
    // As far from the actions above as from the list, or the line, below (DESIGN.md, a chip row's gaps)
    SongFilterChips {
        objectName: "playlistFilters"
        visible: !root.editing && root.expected > 0
        filter: root.songFilter
        enabled: !root.unread
        songs: root.unread ? null : root.typed
        onPicked: filter => root.songFilter = filter
        onMenuRequested: (from, title, entries) => root.menuRequested(from, title, entries)
    }
    SortLine {
        id: sortLine
        sort: sort
        shown: root.shown.length
        total: root.playlist?.songs?.length ?? 0
        visible: root.playlist !== null && !root.editing && (sort.by !== "own" || sortLine.shown !== sortLine.total) // Its own order, nothing narrowed: the hero counts it
        Layout.fillWidth: true
        onOrderRequested: from => root.menuRequested(from, Translation.tr("Order"), sort.entries())
    }
    SongSort {
        id: sort
    }
    PopupListView {
        id: songs
        visible: root.playlist !== null && !root.editing
        Layout.fillWidth: true
        Layout.fillHeight: true
        animateAppearance: false // Its rows change with each letter typed and the order picked
        model: SongRows { songs: root.shown }
        delegate: MediaPageRow {
            id: slot
            required property var modelData
            twoLine: true
            sourceComponent: SongRow {
                id: row
                song: slot.modelData
                selection: root.selection
                scope: "playlist " + (root.playlist?.id ?? "")
                rows: root.shown
                place: slot.index
                onPlayed: Music.playSongs(root.shown, slot.index, root.playlist.name, {kind: "playlist", id: root.playlist.id})
                onMenuRequested: root.songMenuRequested(slot.modelData, row)
            }
        }
        PopupSection {
            width: parent.width
            visible: root.unread && Music.state === "ok" && (stateRows.loading || stateRows.failed)
            PopupStateRows {
                id: stateRows
                source: root.opening
                room: Math.max(1, Math.min(root.playlist?.songCount ?? 0, 6))
                twoLine: true
                errorText: Translation.tr("Couldn't read this playlist: %1").arg(root.opening.error)
            }
        }
        PopupCallout {
            width: parent.width
            visible: root.playlist?.songs?.length === 0
            icon: root.playlist?.favourites ? "favorite" : "queue_music"
            text: root.playlist?.favourites ? Translation.tr("None yet. Right-click a song and pick Add to Liked songs.")
                : Translation.tr("Empty. Right-click a song and pick Add to playlist.")
        }
        PopupRow { // Nothing shows: one muted row (DESIGN.md's one state), in words true of what is typed and what is picked, and a way to clear the chips
            id: nothingShown
            objectName: "filteredOut"
            readonly property bool narrowed: SongFilter.active(root.songFilter)
            width: parent.width
            visible: (root.playlist?.songs?.length ?? 0) > 0 && root.shown.length === 0
            segmented: true
            first: true
            last: true
            sidePadding: Appearance.sizes.groupRowSidePadding
            muted: true
            labelLines: 2 // Whole beside its button in the narrow sidebar
            icon: nothingShown.narrowed ? "filter_alt_off" : "search_off"
            label: !nothingShown.narrowed ? Translation.tr("No song in it has “%1”").arg(root.words)
                : root.words.length === 0 ? Translation.tr("No song in it matches the filters")
                : Translation.tr("No song in it has “%1” and matches the filters").arg(root.words)
            trailing: PopupButton {
                objectName: "clearFilters"
                visible: nothingShown.narrowed
                label: Translation.tr("Clear filters")
                onClicked: root.songFilter = ({})
            }
        }
    }

    // Editing: drag a song by its handle, or move the one the keys are on with Ctrl and an arrow; take one out with ⊖
    StyledText {
        visible: root.editing && draft.count > 1
        Layout.fillWidth: true
        Layout.bottomMargin: Appearance.sizes.sectionTitleGap - root.spacing // The list's, as a heading
        font.pixelSize: Appearance.font.pixelSize.smallie
        color: Tokens.color.subtext
        wrapMode: Text.Wrap
        text: Translation.tr("Drag a song to move it, or press Ctrl+arrow")
    }
    PopupListView {
        id: editor
        visible: root.editing
        animateAppearance: false // A song taken out goes at once
        Layout.fillWidth: true
        Layout.fillHeight: true
        model: draft
        // The focus stays on the song. At once, as an action from the keyboard doesn't animate
        property bool cut: false
        Keys.onPressed: event => {
            const step = event.key === Qt.Key_Up ? -1 : event.key === Qt.Key_Down ? 1 : 0;
            const focused = root.Window.activeFocusItem; // The song, or its ⊖: a list gives the focus to the whole row as it moves
            const from = KeyNav.listOf(focused)?.row.index ?? -1;
            if (step === 0 || from < 0 || (event.modifiers & ~Qt.KeypadModifier) !== Qt.ControlModifier)
                return;
            event.accepted = true;
            const to = from + step;
            if (to < 0 || to >= draft.count)
                return;
            editor.cut = true;
            draft.move(from, to, 1);
            editor.forceLayout();
            editor.cut = false;
            KeyNav.focus(focused);
        }
        moveDisplaced: Transition {
            enabled: !editor.cut
            NumberAnimation {
                properties: "y"
                duration: Tokens.motion.moveSmall.duration
                easing.type: Tokens.motion.moveSmall.type
                easing.bezierCurve: Tokens.motion.moveSmall.bezierCurve
            }
        }
        delegate: PopupRow {
            id: editRow
            required property var song
            required property int index
            // Held by its handle, it lifts off the list and rides the pointer where it was grabbed, while the rest
            // slide aside (moveDisplaced); let go, it eases into its place on moveSmall as the lift fades, as the
            // Pixel's lists reorder
            property bool held: false
            property bool settling: false
            property real grabY: 0 // Where on the row the handle was grabbed
            property real pointerY: 0 // The pointer, in the list's content
            // Kept within the list, whose clip would swallow it past either end
            property real drift: editRow.held ? Math.max(0, Math.min(editRow.pointerY - editRow.grabY, editor.contentHeight - editRow.height)) - editRow.y : 0
            Behavior on drift {
                enabled: editRow.settling
                animation: Tokens.motion.moveSmall.numberAnimation.createObject(this)
            }
            property real lift: editRow.held ? 1 : 0
            Behavior on lift {
                animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this)
            }
            transform: Translate {
                y: editRow.drift
            }
            z: editRow.lift > 0 ? 2 : 1 // Over the rest, which a ListView puts at 1
            roundness: editRow.held ? 1 : 0 // Round all over while it's off the list
            width: ListView.view.width
            segmented: true
            first: editRow.index === 0 // Bound to its place, so the ends stay right as a drag moves it
            last: editRow.index === editor.count - 1
            sidePadding: Appearance.sizes.groupRowSidePadding
            label: editRow.song.title
            subtitle: editRow.song.artist
            keyStop: true
            spokenAfter: Translation.tr("%1 of %2").arg(editRow.index + 1).arg(draft.count)
            leading: [
                MaterialSymbol {
                    anchors.verticalCenter: parent.verticalCenter
                    text: "drag_indicator"
                    iconSize: Appearance.font.pixelSize.larger
                    color: Tokens.color.subtext
                    MouseArea {
                        anchors.fill: parent
                        anchors.margins: -Appearance.sizes.sectionItemSpacing
                        cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                        preventStealing: true
                        onPressed: mouse => {
                            const at = mapToItem(editor.contentItem, mouse.x, mouse.y);
                            editRow.settling = false;
                            editRow.pointerY = at.y;
                            editRow.grabY = at.y - editRow.y - editRow.drift; // Where it's drawn, if still settling
                            editRow.held = true;
                        }
                        onPositionChanged: mouse => {
                            const at = mapToItem(editor.contentItem, mouse.x, mouse.y);
                            editRow.pointerY = at.y;
                            const to = editor.indexAt(editor.width / 2, at.y);
                            if (to >= 0 && to !== editRow.index)
                                draft.move(editRow.index, to, 1);
                        }
                        onReleased: editRow.letGo()
                        onCanceled: editRow.letGo()
                    }
                },
                CoverTile {
                    cover: editRow.song.cover
                }
            ]
            function letGo() {
                editRow.settling = true; // Before held drops, so the drift eases home
                editRow.held = false;
            }
            StyledRectangularShadow {
                target: editRow
                radius: Tokens.shape.largeIncreased
                opacity: editRow.lift
                visible: opacity > 0
                z: -2
            }
            Rectangle { // M3's dragged state layer over the row's fill
                anchors.fill: parent
                z: -0.9
                topLeftRadius: editRow.segmentTopRadius
                topRightRadius: editRow.segmentTopRadius
                bottomLeftRadius: editRow.segmentBottomRadius
                bottomRightRadius: editRow.segmentBottomRadius
                color: Tokens.color.onSurface
                opacity: Tokens.state.drag * editRow.lift
                visible: opacity > 0
            }
            trailing: PopupButton {
                variant: "icon"
                symbol: "do_not_disturb_on"
                tint: Tokens.color.onSurfaceVariant
                tip: Translation.tr("Take it out of the playlist")
                onClicked: draft.remove(editRow.index, 1)
            }
        }
    }
    // Deleting is a row of a group of its own, and asking once more takes its place (as the Home card's "Feed now?")
    PopupRow {
        id: deleteRow
        objectName: "deletePlaylist"
        visible: root.editing && !root.confirming
        segmented: true
        first: true
        last: true
        tappable: true
        showChevron: false
        sidePadding: Appearance.sizes.groupRowSidePadding
        icon: "delete"
        label: Translation.tr("Delete playlist")
        onTapped: root.askDelete()
    }
    PopupRow {
        visible: root.editing && root.confirming
        segmented: true
        first: true
        last: true
        sidePadding: Appearance.sizes.groupRowSidePadding
        icon: "delete"
        label: Translation.tr("Delete it?")
        subtitle: Translation.tr("Its songs stay in your library.")
        trailing: RowLayout {
            spacing: Appearance.sizes.sectionItemSpacing
            PopupButton { // Not primary: Done in the header is the card's one
                objectName: "deleteYes"
                label: Translation.tr("Delete")
                onClicked: root.answerDelete(true)
            }
            PopupButton {
                id: deleteCancel
                objectName: "deleteCancel"
                label: Translation.tr("Cancel")
                onClicked: root.answerDelete(false)
            }
        }
    }
}
