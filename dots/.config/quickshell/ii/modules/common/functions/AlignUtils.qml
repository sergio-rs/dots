pragma Singleton
import Quickshell
import QtQuick

// Lining an icon (or a button's glyph) up with the text beside it: see RowIcon.
Singleton {
    id: root

    // One FontMetrics per font, made when first asked for: its axes too, as an optical size moves its letters
    property var metricsByFont: ({})
    function metricsFor(font) {
        const key = `${font.family}|${font.pixelSize}|${font.weight}|${JSON.stringify(font.variableAxes ?? {})}`;
        if (!root.metricsByFont[key])
            root.metricsByFont[key] = Qt.createQmlObject("import QtQuick; FontMetrics {}", root);
        const metrics = root.metricsByFont[key];
        metrics.font = font;
        return metrics;
    }

    // The height of an "H" in `font`: its capitals' height, as drawn.
    function capHeight(font) {
        return root.metricsFor(font).tightBoundingRect("H").height;
    }

    /**
     * Where `textItem`'s capitals are centred, as a y in `target`'s coordinates: its baseline as Qt
     * draws it, less half the height of an "H" in its font.  Called from a binding, it reads every
     * position the answer depends on up to the two items' nearest common ancestor, so the binding
     * follows the layout (and not beyond it, so a view scrolling above them does not re-evaluate it).
     *
     * If `textItem` is a StyledText with `animateChange` on, its own `x`/`y` swing away from and
     * back to `restingX`/`restingY` while it rolls to new text; a caller aligning to it would
     * otherwise follow the swing rather than the line it is rolling in place on, so that offset is
     * measured out here. `restingX`/`restingY` are captured once, at that text's own completion, so
     * they are only trustworthy where the animation actually keeps returning to them -- reading them
     * for any other text (`animateChange` off, the common case) has bitten a real regression here
     * before: most labels settle their layout position a tick after completion, which the capture
     * misses, so treating that stale snapshot as "resting" moved things that were never rolling.
     * @param { Text } textItem
     * @param { Item } target
     * @returns { number }
     */
    function capMiddle(textItem, target) {
        const chain = [];
        for (let item = target; item; item = item.parent) chain.push(item);
        let common = null;
        for (let item = textItem; item; item = item.parent) {
            if (chain.includes(item)) { common = item; break; }
            item.y; item.height;
        }
        for (let item = target; item && item !== common; item = item.parent) { item.y; item.height; }
        const rollOffset = (textItem.animateChange && textItem.restingY !== undefined)
            ? textItem.y - textItem.restingY : 0;
        return textItem.mapToItem(target, 0, textItem.baselineOffset - root.capHeight(textItem.font) / 2).y - rollOffset;
    }
}
