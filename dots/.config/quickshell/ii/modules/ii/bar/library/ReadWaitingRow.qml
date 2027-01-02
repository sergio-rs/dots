import qs.services
import QtQuick

// The books and manga that wait for an answer (WaitingRow), in the Reading card and the Read tab.
WaitingRow {
    id: root
    signal opened(var item)
    items: ReadRequests.on ? ReadRequests.answers.need : []
    waits: item => ReadRequests.inHand(item) === null
    undoing: item => ReadRequests.inHand(item)?.state === "undoing"
    titleOf: item => ReadRequestWords.title(item)
    row: ReadRequestRow {
        id: request
        onTapped: if (!ReadRequests.justPressed(request.modelData)) root.opened(request.modelData)
    }
}
