import qs.services
import qs.modules.common
import qs.modules.common.widgets
import QtQuick
import QtQuick.Layouts

// Where the reader is in the volume: a slider and the page's number.
RowLayout {
    id: root
    property var shown: [Reader.page] // The pages of the spread
    opacity: Reader.ready ? 1 : 0 // Its room is held while the volume comes
    enabled: Reader.ready
    spacing: Tokens.space.groupGap

    StyledSlider {
        id: slider
        Accessible.name: Translation.tr("Page")
        objectName: "pageSlider"
        Layout.fillWidth: true
        configuration: StyledSlider.Configuration.XS
        from: 1 // Pages as a reader counts them, for a screen reader too
        to: Math.max(2, Reader.pages)
        value: slider.to > 0 ? Reader.page + 1 : 1 // Again with each change of its end, which cuts it to fit
        stepSize: 1
        focusPolicy: Qt.NoFocus // The arrows turn the page
        tooltipContent: String(Math.round(slider.value))
        onPressedChanged: if (!slider.pressed) Reader.goTo(Math.round(slider.value) - 1) // Where it's let go: the pages it passes aren't read
        onValueChanged: { // A screen reader set it, as nothing else does while it isn't held
            const page = Math.round(slider.value) - 1;
            if (Reader.ready && !slider.pressed && Reader.page < slider.to && page !== Reader.page)
                Reader.goTo(page);
        }
    }
    MaterialSymbol {
        id: waiting
        objectName: "readerOffline"
        property alias hovered: over.hovered
        visible: Reader.offline
        iconSize: Appearance.font.pixelSize.larger
        color: Tokens.color.onSurfaceVariant
        text: "cloud_off"
        HoverHandler {
            id: over
        }
        StyledToolTip {
            text: Translation.tr("Can't reach Kavita: your page is kept here and sent later")
        }
    }
    StyledText {
        id: number
        objectName: "pageNumber"
        Layout.preferredWidth: Math.ceil(widest.advanceWidth) // The slider keeps its length as the numbers grow
        horizontalAlignment: Text.AlignRight
        color: Tokens.color.onSurfaceVariant
        font.pixelSize: Appearance.font.pixelSize.small
        text: Translation.tr("%1 of %2").arg(root.shown.map(page => page + 1).join("–")).arg(Reader.pages)
        TextMetrics {
            id: widest
            font: number.font
            text: Translation.tr("%1 of %2").arg(root.shown.map(() => Reader.pages).join("–")).arg(Reader.pages)
        }
    }
}
