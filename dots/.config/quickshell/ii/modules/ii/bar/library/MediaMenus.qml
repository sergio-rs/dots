pragma Singleton

import qs.services
import QtQuick
import Quickshell

// What a book's, a film's or a photo's menu (ItemMenu) offers, in the Reading, Watching and Photos cards and in the left
// sidebar's Read, Watch and Photos: carry on first, then what can be done in place, then off the list. `leave` runs
// what takes you elsewhere (the reader, a web app, the sidebar) once what the menu came from is out of the way; `open`
// opens the item's page, for a cover whose own click carries on instead (ContinueRow); the card's menus
// end with "Open in sidebar", last, as the sidebar has the whole list, but for Photos', where Immich comes after it.
Singleton {
    id: root
    // Kavita's collections, each adding the series to it, or saying it's in it already
    function collections(seriesId) {
        return Library.collections.map(collection => {
            const holds = collection.seriesIds.includes(seriesId);
            return {icon: holds ? "check" : "collections_bookmark", text: collection.title, note: holds ? Translation.tr("In it") : "",
                action: holds ? null : () => Library.book("collect", seriesId, collection.id)};
        });
    }
    function page(open) {
        return open ? [{icon: "info", text: Translation.tr("Open its page"), action: open}] : [];
    }
    function book(item, onDeck, leave, inCard, open) {
        const later = Library.later.includes(item.seriesId);
        // A search result carries no progress of its own; its series in the list does.
        const read = (item.progress ?? Library.seriesById.get(item.seriesId)?.progress ?? 0) >= 1;
        const entries = [];
        if (onDeck)
            entries.push({icon: "menu_book", text: Translation.tr("Continue reading"), note: item.subtitle ?? "", action: () => Reader.read(item, leave)}, ...root.page(open));
        entries.push(read ? {icon: "remove_done", text: Translation.tr("Mark as unread"), action: () => Library.book("unread", item.seriesId)}
            : {icon: "done_all", text: Translation.tr("Mark as read"), action: () => Library.book("read", item.seriesId)});
        entries.push(later ? {icon: "bookmark_remove", text: Translation.tr("Remove from Read later"), action: () => Library.book("not-later", item.seriesId)}
            : {icon: "bookmark_add", text: Translation.tr("Read later"), action: () => Library.book("later", item.seriesId)});
        if (Library.collections.length > 0)
            entries.push({icon: "collections_bookmark", text: Translation.tr("Add to collection"), submenu: root.collections(item.seriesId)});
        if (onDeck)
            entries.push({icon: "playlist_remove", text: Translation.tr("Remove from Continue reading"), action: () => Library.book("off-deck", item.seriesId)});
        if (inCard) {
            entries.push({separator: true});
            entries.push({icon: "left_panel_open", text: Translation.tr("Open in sidebar"), action: () => leave(() => LeftSidebar.open("read"))});
        }
        return entries;
    }

    function video(item, continuing, leave, inCard, open) {
        const entries = [{icon: "play_arrow", text: Translation.tr("Play"), note: item.subtitle ?? "", action: () => leave(() => Library.play(item))}, ...root.page(open),
            item.played === true ? {icon: "remove_done", text: Translation.tr("Mark as unwatched"), action: () => Library.video("unwatched", item.itemId)}
                : {icon: "done_all", text: Translation.tr("Mark as watched"), action: () => Library.video("watched", item.itemId)}];
        if (continuing)
            entries.push({icon: "playlist_remove", text: Translation.tr("Remove from Continue watching"), action: () => Library.video("forget", item.itemId)});
        if (inCard) {
            entries.push({separator: true});
            entries.push({icon: "left_panel_open", text: Translation.tr("Open in sidebar"), action: () => leave(() => LeftSidebar.open("watch"))});
        }
        return entries;
    }

    // A memory, photo or album: what a click does first (`open`: full screen, or an album's page), and Immich's web client
    // last; a photo (not a video) is also marked a favourite (the one write to Immich), copied or saved into Pictures in
    // place, as in the Photos card's viewer
    function photo(url, leave, inCard, picture, open) {
        const entries = open ? [{icon: "open_in_full", text: Translation.tr("Open"), action: open}] : [];
        if (picture && !picture.video) {
            entries.push(picture.favorite ? {icon: "heart_minus", text: Translation.tr("Remove from favourites"), action: () => Immich.favourite(picture.id, false)}
                : {icon: "favorite", text: Translation.tr("Favourite"), action: () => Immich.favourite(picture.id, true)});
            entries.push({icon: "content_copy", text: Translation.tr("Copy"), action: () => Immich.copy(picture.id)});
            entries.push({icon: "download", text: Translation.tr("Save to Pictures"), action: () => Immich.save(picture.id)});
        }
        if (entries.length > 0)
            entries.push({separator: true});
        if (inCard)
            entries.push({icon: "left_panel_open", text: Translation.tr("Open in sidebar"), action: () => leave(() => LeftSidebar.open("photos"))});
        entries.push({icon: "open_in_new", text: Translation.tr("Open in Immich"), action: () => leave(() => Library.openUrl(url))});
        return entries;
    }
}
