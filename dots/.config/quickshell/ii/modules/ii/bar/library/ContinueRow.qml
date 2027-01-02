import qs.services
import qs.modules.common.functions
import qs.modules.ii.library
import QtQuick

// What you were in the middle of, as covers, in the cards and the sidebar's tabs: a press carries on with it, as its
// page's Continue reading or Play does, and its page is in its menu. Under its name, where you are.
CoverRow {
    id: root
    property bool video: false
    property var entries: [] // Library's continueReading, or its resume or nextUp
    required property var leave // As MediaMenus'

    function where(item) {
        return root.video && item.left > 0 ? RequestWords.joined([item.episode, MediaKinds.minutesLeft(item.left)]) : item.subtitle;
    }

    key: root.video ? "itemId" : "seriesId"
    icon: root.video ? MediaKinds.watchIcon : MediaKinds.readIcon
    items: root.entries.map(item => {
        const where = root.where(item);
        return Object.assign({}, item, {subtitle: where, said: StringUtils.spoken([root.video ? Translation.tr("Play") : Translation.tr("Continue reading"), item.title, where])});
    })
    busyOn: item => {
        const starting = root.video ? Library.starting : Reader.starting;
        return starting.length > 0 && starting === (root.video ? item.itemId : Reader.bookOf(item));
    }
    onActivated: item => {
        if (root.video)
            Library.play(item, go => root.visible ? root.leave(go) : go()); // Out of sight by then, it has nothing to leave
        else
            Reader.read(item, root.leave);
    }
}
