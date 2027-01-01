import qs.modules.common
import QtQuick

// Pages of one surface in the same place, the one at `current` shown, as Android's "See all" opens a page of its own
// (Material's shared axis X): going on, the page shown fades out (Tokens.motion.fadeThroughOut) and slides `shift` px
// left as the next comes in from as far right, fading in as it slides (Tokens.motion.standard.defaultEffects), both
// sliding on Tokens.motion.move, about 220 ms in all, as the Pixel's Settings drills into a page (230 ms, measured);
// going back to a lower index runs it the other way. The next page fades in from the start rather than once the last
// has gone, as on move's ease-out the slide is nearly done by then and would be spent unseen. Changed mid-way, it turns round from where it
// is. Reduce motion keeps the fades and drops the slide. Its height is the current page's, so a card holding it eases
// to it once; a page is clipped at the sides while it slides, a taller one leaving overflowing below into the card,
// which clips as its height eases. show(current, true) lands on the current page at once (a card
// reopening), the caller having set `current`, which show() never writes, so a binding to it holds.
// At another width the page shown is laid out at once and the hidden ones after it, one a frame, as all of the sidebar's
// tabs in one held the shell still.
Item {
    id: root
    property int current: 0
    property real shift: Tokens.motion.axisShift
    // Whether a change of `current` runs back: to a lower index, unless a page can be under another and over it (Music's lists)
    property var goesBack: (from, to) => to < from
    readonly property alias sliding: slide.running
    property bool atOnce: false // A change of `current` lands at once: its owner moves the pages itself (PopupPages)
    default property alias content: holder.data
    readonly property list<Item> pages: holder.children.filter(child => child !== null)
    readonly property real distance: Tokens.motion.reduced ? 0 : root.shift
    implicitWidth: Math.max(...root.pages.map(page => page.implicitWidth), 0)
    implicitHeight: root.pages[root.current]?.implicitHeight ?? 0
    Item {
        id: holder
        width: root.width
        height: Math.max(root.height, slide.running ? slide.leaving?.height ?? 0 : 0)
        clip: slide.running
    }

    property int shown: 0
    function show(index, atOnce) {
        slide.stop();
        const coming = root.pages[index];
        const leaving = root.pages[root.shown];
        root.shown = index;
        for (const page of root.pages) {
            if (page === coming || page === leaving || !root.placed)
                page.width = root.width;
            page.enabled = true;
            page.z = 0;
            if (page !== coming && page !== leaving) {
                page.visible = false;
                page.x = 0;
                page.opacity = 1;
            }
        }
        if (atOnce || leaving === coming || !leaving || !coming) { // No page at an index past them (the sidebar's tabs all off)
            for (const page of [leaving, coming].filter(page => page)) {
                page.x = 0;
                page.opacity = 1;
                page.visible = page === coming;
            }
            return;
        }
        const back = root.goesBack(root.pages.indexOf(leaving), root.pages.indexOf(coming));
        if (!coming.visible) {
            coming.opacity = 0;
            coming.x = back ? -root.distance : root.distance;
            coming.visible = true;
        }
        // The page going takes no clicks while it fades, under the one coming, which a click is aimed at
        leaving.enabled = false;
        coming.z = 1;
        slide.leaving = leaving;
        slide.coming = coming;
        slide.away = back ? root.distance : -root.distance;
        slide.start();
    }
    property bool placed: false
    onWidthChanged: {
        if (!root.placed)
            return;
        for (const page of [root.pages[root.shown], slide.running ? slide.leaving : null])
            if (page)
                page.width = root.width;
        others.restart();
    }
    Timer {
        id: others
        interval: 16
        repeat: true
        onTriggered: {
            const page = root.pages.find(page => page.width !== root.width);
            if (page)
                page.width = root.width;
            else
                others.stop();
        }
    }
    onCurrentChanged: if (root.current !== root.shown) root.show(root.current, root.atOnce)
    Component.onCompleted: {
        root.show(root.current, true);
        root.placed = true;
    }

    ParallelAnimation {
        id: slide
        property Item leaving
        property Item coming
        property real away
        NumberAnimation {
            target: slide.leaving
            property: "opacity"
            to: 0
            duration: Tokens.motion.fadeThroughOut.duration
            easing.type: Tokens.motion.fadeThroughOut.type
            easing.bezierCurve: Tokens.motion.fadeThroughOut.bezierCurve
        }
        NumberAnimation {
            target: slide.leaving
            property: "x"
            to: slide.away
            duration: Tokens.motion.move.duration
            easing.type: Tokens.motion.move.type
            easing.bezierCurve: Tokens.motion.move.bezierCurve
        }
        NumberAnimation {
            target: slide.coming
            property: "opacity"
            to: 1
            duration: Tokens.motion.standard.defaultEffects.duration
            easing.type: Tokens.motion.standard.defaultEffects.type
            easing.bezierCurve: Tokens.motion.standard.defaultEffects.bezierCurve
        }
        NumberAnimation {
            target: slide.coming
            property: "x"
            to: 0
            duration: Tokens.motion.move.duration
            easing.type: Tokens.motion.move.type
            easing.bezierCurve: Tokens.motion.move.bezierCurve
        }
        onFinished: {
            slide.leaving.visible = false;
            slide.leaving.x = 0;
            slide.leaving.opacity = 1;
            slide.leaving.enabled = true;
            slide.coming.z = 0;
        }
    }
}
