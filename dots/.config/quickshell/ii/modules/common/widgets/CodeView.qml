pragma ComponentBehavior: Bound

import qs.modules.common
import QtQuick
import org.kde.syntaxhighlighting

// Code to read, as an editor shows it: in its language's colours and with its lines numbered, a long one going on under
// itself with no number. It takes no keys. Whoever scrolls it says what of it shows, as only those lines are numbered: a
// number has to be where its line was laid out, which is slow to ask for each of ten thousand.
Item {
    id: root
    property string text
    property string language: "None" // KSyntaxHighlighting's name for it
    property real viewTop: 0
    property real viewHeight: 0

    implicitHeight: page.contentHeight

    readonly property string shown: root.text.replace(/\r\n?/g, "\n") // Qt makes one of the two that end a line in a Windows text
    // Where each line starts; the end of the last one is no line
    readonly property var starts: {
        const starts = [0];
        for (let at = root.shown.indexOf("\n"); at >= 0 && at < root.shown.length - 1; at = root.shown.indexOf("\n", at + 1))
            starts.push(at + 1);
        return starts;
    }
    readonly property var numbers: { // What shows: {line, y}
        if (page.width <= 0 || page.contentHeight <= 0)
            return [];
        const top = page.positionAt(0, Math.max(0, root.viewTop)); // Over its start it would answer its end
        let first = 0;
        for (let end = root.starts.length; end - first > 1;) {
            const middle = (first + end) >> 1;
            if (root.starts[middle] <= top)
                first = middle;
            else
                end = middle;
        }
        const numbers = [];
        for (let line = first; line < root.starts.length; line++) {
            const y = page.positionToRectangle(root.starts[line]).y;
            if (y > root.viewTop + root.viewHeight)
                break;
            numbers.push({"line": line + 1, "y": y});
        }
        return numbers;
    }

    TextMetrics {
        id: widest
        font: page.font
        text: String(root.starts.length)
    }

    Repeater {
        model: root.numbers.length
        StyledText {
            required property int index
            readonly property var number: root.numbers[index] ?? null
            objectName: "codeLine"
            y: number?.y ?? 0
            width: widest.width
            horizontalAlignment: Text.AlignRight
            text: number?.line ?? ""
            font.family: page.font.family
            font.pixelSize: page.font.pixelSize
            color: Tokens.color.subtext
        }
    }

    TextEdit {
        id: page
        objectName: "code"
        x: widest.width + Appearance.sizes.sectionTitleGap
        width: root.width - x
        text: root.shown
        textFormat: TextEdit.PlainText
        wrapMode: TextEdit.Wrap
        readOnly: true
        activeFocusOnPress: false
        selectByMouse: false
        renderType: TextEdit.NativeRendering
        font.family: Appearance.font.family.monospace
        font.pixelSize: Appearance.font.pixelSize.smallie
        color: Tokens.color.onSurface
        SyntaxHighlighter {
            textEdit: page
            repository: Repository
            definition: root.language
            theme: Appearance.syntaxHighlightingTheme
        }
    }
}
