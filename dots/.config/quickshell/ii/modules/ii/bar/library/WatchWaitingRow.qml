import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts

// Seerr's requests that wait for a yes (WaitingRow), in the Watching card and the Watch tab.
WaitingRow {
    id: root
    signal opened(var item)
    items: Library.requests.state === "ok" ? Library.requests.items : []
    key: "id"
    waits: item => item.status === "pending"
    row: PopupRow {
        id: request
        required property var modelData
        readonly property bool waiting: request.modelData.status === "pending"
        objectName: "waitingRequest"
        icon: "movie_filter"
        dotColor: request.modelData.status === "failed" ? Tokens.color.error : "transparent"
        label: request.modelData.title
        subtitle: RequestWords.joined([request.modelData.year, RequestWords.kind(request.modelData)])
        tappable: true
        showChevron: false
        onTapped: root.opened(request.modelData)
        trailing: Item { // The buttons keep their room once answered, the answer in it, so nothing moves
            implicitWidth: buttons.implicitWidth
            implicitHeight: buttons.implicitHeight
            RowLayout {
                id: buttons
                opacity: request.waiting ? 1 : 0
                enabled: request.waiting
                spacing: Appearance.sizes.iconTextSpacingCompact
                PopupButton {
                    objectName: "decline"
                    label: Translation.tr("Decline")
                    onClicked: Library.answerRequest("decline", request.modelData.id)
                }
                PopupButton {
                    objectName: "approve"
                    label: Translation.tr("Approve")
                    variant: "filled"
                    onClicked: Library.answerRequest("approve", request.modelData.id)
                }
            }
            StyledText {
                objectName: "answer"
                visible: !request.waiting
                anchors.right: parent.right
                anchors.verticalCenter: parent.verticalCenter
                text: ({declined: Translation.tr("Declined"), failed: Translation.tr("Failed")})[request.modelData.status] ?? Translation.tr("Approved")
                font.pixelSize: Appearance.font.pixelSize.small
                color: request.metaColor
            }
        }
    }
}
