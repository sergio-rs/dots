import qs.modules.common
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Layouts
import Quickshell

// What a calendar event's row opens under it (its `below`): when it runs and where, up to four lines of its notes, then
// Join (its video call), Directions (its place in Google Maps) and Calendar (its page), each only when it has one, and,
// where it can be changed (the calendars' day lists), Edit and Delete, which asks first in the actions' place. Shared by
// the Today card and the calendars' day lists.
ColumnLayout {
    id: root
    required property var event // { span, location, notes, meet, url, item }
    property bool editable: false
    readonly property var deletion: root.editable && EventDraft.deletion?.id === root.event.item?.id ? EventDraft.deletion : null
    signal editing() // Its form is asked for
    signal leaving() // One of its links opens: the card or the sidebar it's in gets out of the way
    Layout.fillWidth: true
    spacing: 0

    // What only its app does (a call, a route, the event's page) opens there; only a web address
    function openLink(url) {
        if (!/^https:\/\//.test(url ?? ""))
            return;
        root.leaving();
        Quickshell.execDetached(["xdg-open", url]);
    }

    // While it asks whether to delete it, the question alone: a short list still shows its answers whole
    StyledText { // When it runs (across midnight, the day it ends or starts) and where
        objectName: "eventWhen"
        visible: root.deletion === null
        Layout.fillWidth: true
        Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
        text: [root.event.span ?? "", root.event.location ?? ""].filter(part => part.length > 0).join(" · ")
        wrapMode: Text.Wrap
        maximumLineCount: 2
        elide: Text.ElideRight
        color: Tokens.color.subtext
        font.pixelSize: Appearance.font.pixelSize.small
    }
    StyledText {
        objectName: "eventNotes"
        visible: root.deletion === null && (root.event.notes ?? "").length > 0
        Layout.fillWidth: true
        Layout.bottomMargin: Appearance.sizes.sectionItemSpacing
        text: root.event.notes ?? ""
        wrapMode: Text.Wrap
        maximumLineCount: 4
        elide: Text.ElideRight
        color: Tokens.color.subtext
        font.pixelSize: Appearance.font.pixelSize.small
    }
    ColumnLayout { // Whether to delete it, Cancel first; a series says which of its times
        objectName: "deleteQuestion"
        visible: root.deletion !== null
        Layout.fillWidth: true
        spacing: Appearance.sizes.sectionItemSpacing
        PopupCallout {
            visible: text.length > 0
            icon: "sync_problem"
            text: root.deletion?.notice ?? ""
        }
        PopupCallout {
            visible: text.length > 0
            icon: "error"
            error: true
            text: root.deletion?.failure ?? ""
        }
        StyledText {
            Layout.fillWidth: true
            text: root.deletion?.step === "deleting" ? Translation.tr("Deleting…")
                : root.deletion?.item.repeats ? Translation.tr("It repeats. Delete which ones?") : Translation.tr("Delete this event?")
            wrapMode: Text.Wrap
            color: Tokens.color.onSurface
            font.pixelSize: Appearance.font.pixelSize.small
        }
        PopupRowActions {
            id: answers
            spacing: Appearance.sizes.sectionItemSpacing // Filled ones side by side
            readonly property bool asking: root.deletion?.step === "asking"
            actions: [{ name: "keepEvent", label: Translation.tr("Cancel"), enabled: answers.asking, run: () => EventDraft.cancelDelete() }].concat(
                root.deletion?.item.repeats ? [
                    { name: "deleteOne", label: Translation.tr("This one"), variant: "destructive", enabled: answers.asking, run: () => EventDraft.confirmDelete("one") },
                    { name: "deleteAll", label: Translation.tr("All of them"), variant: "destructive", enabled: answers.asking, run: () => EventDraft.confirmDelete("all") }
                ] : [{ name: "deleteEvent", label: Translation.tr("Yes, delete"), variant: "destructive", enabled: answers.asking, run: () => EventDraft.confirmDelete("") }])
        }
    }
    PopupRowActions {
        objectName: "eventActions"
        visible: root.deletion === null
        actions: [
            root.event.meet ? { name: "join", label: Translation.tr("Join"), run: () => root.openLink(root.event.meet) } : null,
            root.event.location ? { name: "directions", label: Translation.tr("Directions"),
                run: () => root.openLink("https://www.google.com/maps/search/?api=1&query=" + encodeURIComponent(root.event.location)) } : null,
            /^https:\/\//.test(root.event.url ?? "") ? { name: "calendar", label: Translation.tr("Calendar"),
                run: () => root.openLink(root.event.url) } : null,
            root.editable ? { name: "edit", label: Translation.tr("Edit"), run: () => root.editing() } : null,
            root.editable ? { name: "delete", label: Translation.tr("Delete"), run: () => EventDraft.askDelete(root.event.item) } : null
        ].filter(action => action !== null)
    }
}
