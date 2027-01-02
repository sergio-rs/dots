pragma ComponentBehavior: Bound
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.common.functions
import qs.modules.ii.bar
import qs.modules.ii.bar.library
import qs.modules.ii.bar.music
import QtQuick
import QtQuick.Layouts

// The left sidebar's Music tab (HomeSidebarContent loads it): a search box, then Playlists, Albums, Songs or DJ sets
// (Music.section), and the shell's player pinned at the bottom
// (CoverPlayer, as on the music card), the lists scrolling above it, with the room it leaves as it folds to a row with
// nothing playing. The player's where-from chip opens Up next
// (UpNextPage) in the lists' place, until its back arrow or a search. A row over the playlists opens what was asked for
// (MusicRequestsPage), with an address of its service set: a page of its own, which comes in on the shared axis over the
// search, the sections and the lists (`lists`), all but the player. A right click on a song or a set, or a set's ⋮,
// opens the shared item menu (ItemMenu) beside it.
Item {
    id: root
    readonly property bool shown: GlobalStates.sidebarLeftOpen && LeftSidebar.tab === "music"
    readonly property bool up: GlobalStates.sidebarLeftSlide.shown && LeftSidebar.tab === "music" // Shown, or still sliding away
    Component.onCompleted: { // Made ahead of time, it waits for the tab to show
        if (root.shown)
            Music.load();
        MprisController.watch(root, root.shown);
        root.watchRequests(root.shown);
    }
    Component.onDestruction: {
        MprisController.watch(root, false);
        root.watchRequests(false);
    }
    onShownChanged: {
        MprisController.watch(root, root.shown); // A paused song stays while the player here shows
        root.watchRequests(root.shown);
        if (root.shown)
            Music.load();
    }
    onUpChanged: {
        if (root.up)
            return;
        selection.clear();
        Music.change = null;
        Music.writeError = "";
        root.closeRequests(true); // It opens on the tab's own lists
    }
    property bool watchesRequests: false // Counted among those that show them: the row or the page
    function watchRequests(shown) {
        if (root.watchesRequests === shown)
            return;
        root.watchesRequests = shown;
        MusicRequests.watchers += shown ? 1 : -1;
    }

    // The songs picked in the list shown (SongSelection), acted on from the selection bar in the chips' place. Picking
    // belongs to one list, so it ends as the list goes: another section, a playlist opened or left, the search, editing.
    SongSelection {
        id: selection
    }
    Connections {
        target: Music
        function onSectionChanged() { selection.clear(); }
        function onPlaylistChanged() { // Picks in a playlist end as it closes or another opens; the other lists' stay
            if (selection.scope.startsWith("playlist ") && selection.scope !== "playlist " + Music.playlist?.id)
                selection.clear();
        }
    }
    Connections { // Songs' picks belong to the songs as filtered
        target: songs
        function onFilterChanged() { selection.clear(); }
    }
    Connections { // An album's picks to that album
        target: albums
        function onOpenedChanged() { selection.clear(); }
    }
    // An open playlist (not being edited) takes the search as its filter, rather than searching the library
    readonly property bool filtering: Music.section === "playlists" && playlists.playlist !== null && !playlists.editing
    onFilteringChanged: if (!root.filtering) search.text = ""
    property bool upNextOpen: false
    onUpNextOpenChanged: if (root.upNextOpen) selection.clear()
    PageStep {
        id: upNextStep
        page: root
        open: root.upNextOpen
        back: () => root.upNextOpen = false
        reopen: () => root.upNextOpen = true
    }
    // The requests' page (MusicRequests), and a playlist opened from it, over it: back from that is the page again
    property bool requestsOpen: false
    property string playlistOver
    property Item requestsFrom: null // The row the keys opened it from, theirs again as it closes
    readonly property bool requestsShown: root.showsRequests()
    function showsRequests() { // Asked too as what it depends on changes, before the property has
        return root.requestsOpen && !root.upNextOpen && !(Music.section === "playlists" && Music.playlist !== null && Music.playlist.id === root.playlistOver);
    }
    // The lists' page slides away from a playlist or Up next, back to the requests under it: it goes as it is, and what
    // it shows changes once it has gone (settleLists)
    function listsLeave() {
        return root.showsRequests() && lists.visible;
    }
    function settleLists() {
        playlists.follow();
        if (pages.currentIndex !== pages.wanted)
            pageChange.change(true);
    }
    onRequestsShownChanged: if (!root.requestsShown) root.settleLists() // Called back on their way out
    function openRequests() {
        menu.close();
        root.requestsFrom = KeyNav.shown ? root.Window.activeFocusItem : null;
        root.playlistOver = "";
        root.upNextOpen = false;
        root.requestsOpen = true;
        MusicRequests.refreshStale();
        if (KeyNav.shown)
            KeyNav.focus(requestsPage.focusStop);
    }
    // From the keys (Escape), and as the tab goes, at once: an action from the keyboard doesn't animate
    function closeRequests(atOnce) {
        if (!root.requestsOpen)
            return;
        root.requestsOpen = false;
        if (atOnce)
            axis.show(axis.current, true);
        if (KeyNav.shown && root.requestsFrom?.visible)
            KeyNav.focus(root.requestsFrom);
        root.requestsFrom = null;
    }
    PageStep {
        id: requestsStep
        page: root
        open: root.requestsOpen
        place: "requests"
        back: atOnce => root.closeRequests(atOnce)
        reopen: () => root.openRequests()
    }
    Connections {
        target: MusicRequests
        function onOnChanged() {
            if (!MusicRequests.on)
                root.closeRequests(true);
        }
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && root.requestsShown && !menu.shown // An open menu takes Escape first
        onActivated: {
            if (!requestsPage.clear())
                requestsStep.leave(true);
        }
    }
    readonly property bool deeper: root.upNextOpen || root.requestsOpen && pages.currentIndex === upNext.StackLayout.index || Music.section === "playlists" && playlists.playlist !== null || Music.section === "albums" && albums.album !== null
    readonly property bool inOwnPlaylist: Music.playlist !== null && !Music.playlist.readonly && selection.scope === "playlist " + Music.playlist.id
    Shortcut {
        sequences: [StandardKey.SelectAll]
        enabled: root.shown && selection.active
        onActivated: selection.all()
    }
    Shortcut {
        sequences: ["Escape"]
        enabled: root.shown && selection.active
        onActivated: selection.clear()
    }
    // The picked songs' menu of playlists to add them to, beside the button that asked
    function addSelection(from) {
        const ids = selection.songs.map(song => song.id);
        menu.openAt(from, Music.songCount(ids.length), root.playlistMenu(ids).map(entry => ({
            icon: entry.icon, text: entry.text, action: () => {
                entry.action();
                selection.clear();
            }})));
    }
    function playlistMenu(ids) {
        const others = Music.ownPlaylists.filter(playlist => playlist.id !== Music.playlist?.id || Music.section !== "playlists" || root.upNextOpen);
        return [...others.map(playlist => ({icon: "queue_music", text: playlist.name, action: () => Music.addToPlaylist(playlist.id, ids)})),
            {icon: "add", text: Translation.tr("New playlist…"), action: () => root.newPlaylist(ids)}];
    }
    function newPlaylist(ids) { // Named in the playlists, starting with these songs
        root.upNextOpen = false;
        root.requestsOpen = false;
        Music.section = "playlists";
        if (Music.playlist)
            Music.closePlaylist();
        playlists.startNaming(ids);
    }

    function songMenu(song, from) {
        const favourite = Music.isFavourite(song);
        const entries = [
            {icon: "playlist_play", text: Translation.tr("Play next"), action: () => Music.playNext(song)},
            {icon: "queue_music", text: Translation.tr("Add to queue"), action: () => Music.addToQueue(song)},
            {icon: "playlist_add", text: Translation.tr("Add to playlist"), submenu: root.playlistMenu([song.id])},
            {icon: favourite ? "heart_minus" : "heart_plus", text: favourite ? Translation.tr("Remove from Liked songs") : Translation.tr("Add to Liked songs"),
                action: () => Music.star([song.id], !favourite)}
        ];
        if (Music.playlist && !Music.playlist.readonly && from.scope === "playlist " + Music.playlist.id)
            entries.push({icon: "playlist_remove", text: Translation.tr("Remove from this playlist"), action: () => Music.removeFromPlaylist(Music.playlist.id, [song.id])});
        if (from.picking)
            entries.push({icon: "check_box", text: from.picked ? Translation.tr("Unselect") : Translation.tr("Select"),
                action: () => from.selection.toggle(from.scope, from.rows, from.place)});
        menu.openAt(from, [song.title, song.artist].filter(part => !!part).join(" · "), entries);
    }
    function setMenu(set, from) {
        const entries = [{icon: "play_arrow", text: Translation.tr("Play from the start"), action: () => Music.playSet(set, 0)}];
        if (ForkConfig.options.library.navidromeUrl.length > 0)
            entries.push({icon: "playlist_add", text: Translation.tr("Save as playlist"), action: () => Music.saveSet(set, Translation.tr("Set %1").arg(Music.setName(set)))});
        menu.openAt(from, Music.setName(set), entries);
    }

    ColumnLayout { // The tab's page, and the player as far below it as it is above the tab's bottom edge
        anchors.fill: parent
        spacing: Appearance.sizes.panelPageMargin
        SharedAxisPages {
            id: axis
            objectName: "musicPages"
            Layout.fillWidth: true
            Layout.fillHeight: true
            current: root.requestsShown ? 1 : 0
            atOnce: KeyNav.drives(root)
            // The lists' page is under the requests, and over them with a playlist opened from them or Up next
            goesBack: (from, to) => to === 0 ? !root.requestsOpen : pages.currentIndex === upNext.StackLayout.index || playlists.playlist !== null

            Item {
                id: lists
                objectName: "musicLists"
                height: axis.height
                onVisibleChanged: if (!lists.visible) root.settleLists()
                ColumnLayout {
                    id: column
                    anchors.fill: parent
                    anchors.margins: Appearance.sizes.panelPageMargin
                    anchors.bottomMargin: 0
                    spacing: Appearance.sizes.panelBlockSpacing
                    // The gap the layout adds for the note opens with it: whatever is above the note gives the rest back
                    readonly property real noteGap: change.visible ? column.spacing * (change.room - 1) : 0

                    MediaSearchField {
                        id: search
                        objectName: "musicSearch"
                        Layout.bottomMargin: selection.active ? 0 : column.noteGap
                        placeholderText: root.filtering ? Translation.tr("Filter %1").arg(playlists.playlist.name) : Translation.tr("Search songs, albums, artists")
                        onTextChanged: {
                            selection.clear();
                            if (search.text.length > 0)
                                root.upNextOpen = false;
                            if (!root.filtering)
                                Music.search(search.text);
                        }
                    }

                    // Songs picked: what can be done with them, in the chips' place, Escape or ✕ to leave
                    RowLayout {
                        objectName: "selectionBar"
                        Layout.bottomMargin: column.noteGap
                        visible: selection.active
                        Layout.fillWidth: true
                        spacing: Appearance.sizes.sectionItemSpacing
                        PopupButton {
                            variant: "icon"
                            symbol: "close"
                            tint: Tokens.color.onSurfaceVariant
                            tip: Translation.tr("Leave the selection")
                            onClicked: selection.clear()
                        }
                        PopupHeading {
                            Layout.fillWidth: true
                            label: Translation.tr("%1 selected").arg(selection.count)
                        }
                        PopupButton {
                            variant: "icon"
                            symbol: "select_all"
                            tint: Tokens.color.onSurfaceVariant
                            tip: Translation.tr("Select all")
                            onClicked: selection.all()
                        }
                        PopupButton {
                            variant: "icon"
                            symbol: "playlist_play"
                            tint: Tokens.color.onSurfaceVariant
                            tip: Translation.tr("Play next")
                            onClicked: {
                                Music.playNextAll(selection.songs);
                                selection.clear();
                            }
                        }
                        PopupButton {
                            variant: "icon"
                            symbol: "queue_music"
                            tint: Tokens.color.onSurfaceVariant
                            tip: Translation.tr("Add to queue")
                            onClicked: {
                                Music.addAllToQueue(selection.songs);
                                selection.clear();
                            }
                        }
                        PopupButton { // Unstars when every song picked is a favourite already, as in the favourites
                            id: favouriteSelection
                            objectName: "favouriteSelection"
                            readonly property bool unstars: selection.songs.every(song => Music.isFavourite(song))
                            variant: "icon"
                            symbol: favouriteSelection.unstars ? "heart_minus" : "heart_plus"
                            tint: Tokens.color.onSurfaceVariant
                            tip: favouriteSelection.unstars ? Translation.tr("Remove from Liked songs") : Translation.tr("Add to Liked songs")
                            onClicked: {
                                Music.star(selection.songs.map(song => song.id), !favouriteSelection.unstars);
                                selection.clear();
                            }
                        }
                        PopupButton { // In their own playlist Remove takes the primary place, and adding elsewhere is this
                            id: addElsewhere
                            visible: root.inOwnPlaylist
                            variant: "icon"
                            symbol: "playlist_add"
                            tint: Tokens.color.onSurfaceVariant
                            tip: Translation.tr("Add to another playlist")
                            onClicked: root.addSelection(addElsewhere)
                        }
                        PopupButton {
                            id: selectionAction
                            objectName: "selectionAction"
                            variant: "filled"
                            symbol: root.inOwnPlaylist ? "playlist_remove" : "playlist_add"
                            label: root.inOwnPlaylist ? Translation.tr("Remove") : Translation.tr("Add to…")
                            onClicked: {
                                if (!root.inOwnPlaylist)
                                    return root.addSelection(selectionAction);
                                Music.removeFromPlaylist(Music.playlist.id, selection.songs.map(song => song.id));
                                selection.clear();
                            }
                        }
                    }

                    // The last change to a playlist made here, in words, with its Undo (or why it wasn't saved)
                    ArrivingNote {
                        id: change
                        note: Music.writeError.length > 0 ? {error: true, icon: "error", text: Translation.tr("Not saved: %1").arg(Translation.said(Music.writeError))}
                            : Music.change === null ? null
                            : {icon: Music.change.icon ?? "check_circle", text: [Music.change.text, Music.change.detail].filter(part => !!part).join(". "),
                                undoes: !!Music.change.previous}
                        PopupCallout {
                            objectName: "playlistChange"
                            icon: change.held.icon ?? ""
                            error: change.held.error === true
                            text: change.held.text ?? ""
                            PopupButton {
                                objectName: "undoChange"
                                visible: change.held.undoes === true
                                label: Translation.tr("Undo")
                                onClicked: Music.undo()
                            }
                        }
                    }

                    // The tab's four parts, as Android's connected buttons; gone a level down (a playlist or an album open), where
                    // the way back is. A search keeps them where they are, none picked, and a tap on one leaves it for that part
                    PopupButtonGroup {
                        objectName: "sections"
                        visible: !selection.active && !root.deeper
                        Layout.fillWidth: true
                        current: search.text.length > 0 ? "" : Music.section
                        options: [
                            { key: "playlists", label: Translation.tr("Playlists"), icon: "queue_music", name: "section-playlists" },
                            { key: "albums", label: Translation.tr("Albums"), icon: "album", name: "section-albums" },
                            { key: "songs", label: Translation.tr("Songs"), icon: "music_note", name: "section-songs" },
                            { key: "sets", label: Translation.tr("DJ sets"), icon: "graphic_eq", name: "section-sets" }
                        ]
                        onPicked: key => {
                            Music.section = key; // First, so the search gives way to that part, not to the last one
                            search.text = "";
                        }
                    }

                    StackLayout { // Its lists' plates reach popupRowInset past the content edge, their text on it (DESIGN.md)
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        id: pages
                        // The page asked for, and the one shown: it changes once the last has faded out (FadeThrough)
                        readonly property int wanted: root.upNextOpen ? upNext.StackLayout.index : search.text.length > 0 && !root.filtering ? 4
                            : ["playlists", "albums", "songs", "sets"].indexOf(Music.section)
                        onWantedChanged: {
                            if (root.listsLeave())
                                return;
                            if (pages.wanted === 4 || pages.currentIndex === 4) // Typing swaps at once
                                pageChange.cut();
                            else // And so does what changes behind the requests, or as the lists slide in over them
                                pageChange.change(!lists.visible || axis.sliding || KeyNav.drives(pages));
                        }
                        Component.onCompleted: pages.currentIndex = pages.wanted
                        FadeThrough {
                            id: pageChange
                            target: pages
                            onSwap: pages.currentIndex = pages.wanted
                        }
                        ColumnLayout {
                            spacing: 0
                            PopupSection {
                                Layout.bottomMargin: Appearance.sizes.panelBlockSpacing
                                visible: MusicRequests.on && playlists.playlist === null
                                PopupRow {
                                    objectName: "requestsRow"
                                    label: Translation.tr("Requests")
                                    subtitle: MusicRequests.load.has ? MusicRequestWords.summary()
                                        : MusicRequests.load.status === "error" ? Translation.tr("Can't reach them now") : Translation.tr("Loading")
                                    subtitleLines: 2
                                    tappable: true
                                    onTapped: root.openRequests()
                                    leading: CoverTile {
                                        icon: "bookmark_manager"
                                    }
                                }
                            }
                            DownloadNotes {}
                            PlaylistsPage {
                                id: playlists
                                objectName: "page-playlists"
                                stays: root.listsLeave
                                selection: selection
                                onMenuRequested: (from, title, entries) => menu.openAt(from, title, entries)
                                filter: root.filtering ? search.text : ""
                                onEditingChanged: if (editing) selection.clear()
                                onSongFilterChanged: selection.clear() // Its chips' list is another list
                                onSongMenuRequested: (song, from) => root.songMenu(song, from)
                            }
                        }
                        AlbumsPage {
                            id: albums
                            objectName: "page-albums"
                            selection: selection
                            onMenuRequested: (from, title, entries) => menu.openAt(from, title, entries)
                            onSongMenuRequested: (song, from) => root.songMenu(song, from)
                        }
                        SongsPage {
                            id: songs
                            objectName: "page-songs"
                            selection: selection
                            onMenuRequested: (from, title, entries) => menu.openAt(from, title, entries)
                            onSongMenuRequested: (song, from) => root.songMenu(song, from)
                        }
                        SetsPage {
                            objectName: "page-sets"
                            menuAnchor: menu.shown ? menu.anchorItem : null
                            onMenuRequested: (set, from) => root.setMenu(set, from)
                        }
                        SearchPage {
                            objectName: "page-search"
                            selection: selection
                            words: search.text
                            onSongMenuRequested: (song, from) => root.songMenu(song, from)
                            onOpenRequested: opened => { // An album opens its page; an artist narrows Songs to them
                                if (opened.kind === "album")
                                    albums.opened = opened.id;
                                else
                                    songs.filter = SongFilter.picked({}, "artist", { id: opened.id, name: opened.name });
                                Music.section = opened.kind === "album" ? "albums" : "songs";
                                search.text = "";
                            }
                        }
                        UpNextPage {
                            id: upNext
                            objectName: "page-upNext"
                            onBack: upNextStep.leave(false)
                            onSaveRequested: songIds => root.newPlaylist(songIds)
                            onSongMenuRequested: (song, from) => root.songMenu(song, from)
                        }
                    }
                }
            }
            MusicRequestsPage {
                id: requestsPage
                objectName: "requestsPage"
                open: root.requestsOpen
                marginBelow: 0 // The player's is under it
                height: axis.height
                ahead: root.shown && MusicRequests.on
                onBack: requestsStep.leave(KeyNav.shown)
                onOpenedPlaylist: id => {
                    search.text = ""; // Which would filter it
                    root.playlistOver = id;
                    Music.openPlaylist(id);
                    Music.section = "playlists";
                }
            }
        }

        CoverPlayer {
            objectName: "musicTabPlayer"
            Layout.fillWidth: true
            Layout.margins: Appearance.sizes.panelPageMargin
            Layout.topMargin: 0
            player: MprisController.activePlayer
            queueChip: true
            keyPinned: true
            onQueueRequested: root.upNextOpen = true
        }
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
}
