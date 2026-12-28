import qs.modules.common
import QtQuick
import QtQuick.Layouts

// A figure that changes while it is shown ("42%", "1h 12m", "$3.94"), laid out so it keeps still:
// as wide as itself with every digit the font's widest ("5%" takes the room of "0%"), so counting
// within a format never moves what follows it.  Only a change of format ("1h 2m" to "59m") or of the
// number of digits ("9" to "10") still does.  It reserves no digit it doesn't show: a spare one sat
// between the figure and the next pill and made the gaps along a group uneven.  A figure that must
// keep one width across its formats says so with `room`: the text whose room to keep, each digit in
// it standing for one ("0h 00m" for a countdown under ten hours).  Its digits are the font's
// own: tabular figures (tnum) would have kept them one width too, but in Google Sans Flex they
// widen the letters around them as well, and the figure stops looking like the text beside it.
// It sits at the start of its room (Text's default alignment; keep it beside an icon), so the gap to the
// icon before it stays the standard one and the spare room goes to the pill's outer padding.
StyledText {
    id: root
    // The widest digit is "0" in most fonts and "4" in some: the room of whichever is wider.
    readonly property real reservedWidth: Math.ceil(Math.max(zeros.advanceWidth, fours.advanceWidth))
    Layout.minimumWidth: root.reservedWidth

    property string room: ""

    function widened(digit) {
        if (root.room.length)
            return root.room.replace(/\d/g, digit);
        return root.text.replace(/\d/g, digit);
    }
    TextMetrics {
        id: zeros
        font: root.font
        text: root.widened("0")
    }
    TextMetrics {
        id: fours
        font: root.font
        text: root.widened("4")
    }
}
