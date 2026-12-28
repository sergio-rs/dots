import qs.services
import qs.modules.common.widgets

// A calendar's add button, before its month's arrows, while there is a calendar to write to
PopupButton {
    objectName: "newEvent"
    visible: GoogleCalendar.enabled && GoogleCalendar.writable.length > 0
    variant: "icon"
    symbol: "add"
    tip: EventDraft.resumesNew ? Translation.tr("Go on with the new event") : Translation.tr("New event")
}
