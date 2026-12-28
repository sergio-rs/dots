#!/usr/bin/env python3
"""The bar popups' buttons and tappable rows, measured in isolated, offscreen Quickshell
(tests/shell_harness.py): an icon sits on the middle of its button by its ink (not its text box), the
buttons of a row share one size, and a tappable row's hover background (end-4's RippleButton) has the
same space left and right of its content, close to what it has above and below.
Run with: python3 tests/run.py ui_foundations
"""
import json
import unittest

from shell_harness import ShellHarnessTest

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar
import QtQuick
import QtQuick.Layouts
import Quickshell

ShellRoot {
    id: harnessRoot
    FloatingWindow {
        id: win
        implicitWidth: 500
        implicitHeight: 620
        Column { // Off the corner, where the offscreen pointer rests and would hover the first button
            x: 60
            y: 60
            spacing: 8
            Row {
                spacing: 6
                PopupButton { objectName: "prev"; symbol: "skip_previous" }
                PopupButton { objectName: "play"; symbol: "play_arrow" }
                PopupButton { objectName: "pause"; symbol: "pause" }
                PopupButton { objectName: "next"; symbol: "skip_next" }
            }
            Row {
                spacing: 6
                PopupButton { objectName: "copy"; symbol: "content_copy"; label: "Copy" }
            }
            Rectangle {
                width: 300
                height: 40
                color: "transparent"
                PopupRow { objectName: "row"; width: 300; icon: "dns"; label: "Server"; value: "1 down"; tappable: true }
            }
            ColumnLayout {
                width: 340
                readonly property int popupStyle: PopupFrame.Glance
                PopupButton { objectName: "wide"; variant: "filled"; symbol: "download"; label: "Update now" }
                PopupButton { objectName: "delete"; variant: "filled"; symbol: "delete"; label: "Delete the note" }
            }
            PopupButton { objectName: "jellyfin"; variant: "filled"; symbol: "play_arrow"; label: "Open Jellyfin" }
            PopupSection {
                objectName: "mixed"
                width: 340
                label: "Checks"
                PopupRow { icon: "monitor_heart"; label: "Status page"; tappable: true }
                Repeater {
                    model: ["Outage"]
                    PopupRow { required property string modelData; label: modelData; dotColor: "#ff2222" }
                }
                PopupRow { label: "Other checks"; trailing: StyledSwitch { objectName: "switch" } }
            }
            Item { // A popup card's content, which outdents its sections' rows (PopupFrame)
                readonly property bool panelInsetsContent: true
                width: 340
                height: insetSection.implicitHeight
                PopupSection {
                    id: insetSection
                    objectName: "inset"
                    width: 340
                    label: "Open"
                    PopupRow { objectName: "insetRow"; label: "Jellyfin"; tappable: true }
                    PopupButton { objectName: "insetButton"; symbol: "open_in_new"; label: "Open" }
                    PopupRow { objectName: "insetMusic"; label: "Song"; subtitle: "Artist"; tappable: true } // A song's row, with a second line
                }
            }
            PopupSection { // A viewer arrives above a row that was the group's first, as the Watching card's do
                objectName: "late"
                width: 340
                Repeater {
                    id: lateViewers
                    model: []
                    PopupRow { required property string modelData; label: modelData }
                }
                PopupRow { label: "Downloads" }
                Timer {
                    running: true
                    interval: 300
                    onTriggered: lateViewers.model = ["Viewer"]
                }
            }
            PopupSection { // A keyed list's rows change places, as viewers and pull requests do between two readings
                objectName: "moved"
                width: 340
                Repeater {
                    id: movedRows
                    property var order: ["First", "Middle", "Last"]
                    model: ScriptModel {
                        values: movedRows.order.map(name => ({ name }))
                        objectProp: "name"
                    }
                    PopupRow { required property var modelData; label: modelData.name }
                }
                Timer {
                    running: true
                    interval: 300
                    onTriggered: movedRows.order = ["Last", "Middle", "First"]
                }
            }
            PopupSection {
                objectName: "plain"
                width: 340
                label: "Beszel"
                PopupRow { label: "CPU" }
                PopupRow { label: "Memory" }
            }
        }
        Item { // A page with a long list in it, which goes when another opens over it
            objectName: "longPage"
            x: 480
            PopupSection {
                width: 20
                Repeater {
                    model: 3000
                    Item { readonly property bool popupSegment: true; readonly property bool hasMark: false }
                }
            }
        }
    }
    function find(item, name) {
        for (const child of item.children) {
            if (child.objectName === name)
                return child;
            const inner = harnessRoot.find(child, name);
            if (inner)
                return inner;
        }
        return null;
    }
    function glyph(item) {
        for (const child of item.children) {
            if (child.visible && child.iconSize !== undefined && child.text !== undefined)
                return child;
            const inner = harnessRoot.glyph(child);
            if (inner)
                return inner;
        }
        return null;
    }
    function textItem(item, text) {
        for (const child of item.children) {
            if (!child.visible)
                continue;
            if (child.text === text && child.font !== undefined)
                return child;
            const inner = harnessRoot.textItem(child, text);
            if (inner)
                return inner;
        }
        return null;
    }
    property TextMetrics ink: TextMetrics {}
    function textInk(item, relativeTo) {
        harnessRoot.ink.font = item.font;
        harnessRoot.ink.text = item.text;
        const rect = harnessRoot.ink.tightBoundingRect;
        const at = item.mapToItem(relativeTo, rect.x, item.baselineOffset + rect.y);
        return [at.x, at.y, at.x + rect.width, at.y + rect.height];
    }
    function buttonInk(button) {
        const icon = harnessRoot.glyph(button);
        const g = harnessRoot.textInk(icon, button);
        const t = harnessRoot.textInk(harnessRoot.textItem(button, button.label), button);
        return {
            w: button.width, h: button.implicitHeight,
            horizontalPadding: button.implicitWidth - button.contentItem.implicitWidth,
            font: String(icon.fontInfo.family),
            dx: (Math.min(g[0], t[0]) + Math.max(g[2], t[2]) - button.width) / 2,
            dy: (Math.min(g[1], t[1]) + Math.max(g[3], t[3]) - button.height) / 2
        };
    }
    function icons(item) {
        let sizes = [];
        for (const child of item.children) {
            if (child.visible && child.iconSize !== undefined && child.text !== undefined && child.fontInfo !== undefined)
                sizes.push(child.iconSize);
            sizes = sizes.concat(harnessRoot.icons(child));
        }
        return sizes;
    }
    function ripple(item) {
        for (const child of item.children) {
            if (child.buttonRadius !== undefined)
                return child;
        }
        return null;
    }
    function measure(item) {
        const g = harnessRoot.glyph(item);
        const at = g.mapToItem(item, 0, 0);
        return {
            w: item.width, h: item.height, font: String(g.fontInfo.family),
            dx: at.x + g.width / 2 - item.width / 2,
            dy: g.mapToItem(item, 0, g.baselineOffset).y - g.iconSize / 2 - item.height / 2
        };
    }
    Timer {
        interval: 1500
        running: Config.ready
        onTriggered: {
            const out = {};
            for (const name of ["prev", "play", "pause", "next", "copy"])
                out[name] = harnessRoot.measure(harnessRoot.find(win.contentItem, name));
            const row = harnessRoot.find(win.contentItem, "row");
            const hover = harnessRoot.ripple(row);
            const content = row.children.find(child => child !== hover && child.spacing !== undefined);
            const label = harnessRoot.textItem(content, "Server");
            out.row = {
                hover: [hover.x, hover.y, hover.width, hover.height, hover.buttonRadius],
                content: [content.x, content.y, content.width, content.height],
                text: [label.mapToItem(content, 0, 0).y, label.height], // The label sits in a column with its subtitle
                heightBeyondContent: row.implicitHeight - content.implicitHeight
            };
            for (const name of ["wide", "delete", "jellyfin"])
                out[name] = harnessRoot.buttonInk(harnessRoot.find(win.contentItem, name));
            const mixed = harnessRoot.find(win.contentItem, "mixed");
            const plain = harnessRoot.find(win.contentItem, "plain");
            out.mixed = ["Status page", "Outage", "Other checks"].map(text => harnessRoot.textItem(mixed, text).mapToItem(mixed, 0, 0).x);
            out.iconSizes = [mixed, plain].map(section => harnessRoot.icons(section)).reduce((all, sizes) => all.concat(sizes), []);
            const sw = harnessRoot.find(mixed, "switch");
            out.switchRight = sw.mapToItem(mixed, sw.width, 0).x - mixed.width;
            out.plain = ["Beszel", "CPU", "Memory"].map(text => harnessRoot.textItem(plain, text).mapToItem(plain, 0, 0).x);
            const inset = harnessRoot.find(win.contentItem, "inset");
            const insetRow = harnessRoot.find(inset, "insetRow");
            const insetButton = harnessRoot.find(inset, "insetButton");
            out.inset = {
                plate: [insetRow.mapToItem(inset, 0, 0).x, insetRow.mapToItem(inset, insetRow.width, 0).x - inset.width],
                text: [harnessRoot.textItem(inset, "Open").mapToItem(inset, 0, 0).x, harnessRoot.textItem(insetRow, "Jellyfin").mapToItem(inset, 0, 0).x],
                button: insetButton.mapToItem(inset, 0, 0).x,
                music: (music => [music.mapToItem(inset, 0, 0).x, music.mapToItem(inset, music.width, 0).x - inset.width,
                                  harnessRoot.textItem(music, "Song").mapToItem(inset, 0, 0).x])(harnessRoot.find(inset, "insetMusic"))
            };
            // In the order they are laid out (a Repeater's row is restacked before the rows after it)
            out.late = harnessRoot.find(win.contentItem, "late").rows.filter(row => row.popupSegment === true)
                .map(row => [row.label, row.first, row.last]);
            out.moved = harnessRoot.find(win.contentItem, "moved").rows.filter(row => row.popupSegment === true)
                .sort((a, b) => a.y - b.y).map(row => [row.label, row.first, row.last]);
            const longPage = harnessRoot.find(win.contentItem, "longPage"), since = Date.now();
            longPage.visible = false;
            out.longPageGoes = Date.now() - since;
            console.log("TEST measured: " + JSON.stringify(out));
            console.log("TEST load ok: true");
            Qt.quit();
        }
    }
}
'''


# CI has no Material Symbols: an icon there is its name in a fallback font, whose ink is elsewhere, so
# what is measured on the glyph is skipped without the font.
def has_symbols(font):
    return 'Material' in font


class UiFoundationsTest(ShellHarnessTest):
    SHELL = HARNESS

    def run_once(self):
        self.stub_bar_popups()
        self.measured = json.loads(self.run_harness()['measured'])

    def test_an_icon_sits_on_the_middle_of_its_button_by_its_ink(self):
        for name in ('prev', 'play', 'pause', 'next'):
            state = self.measured[name]
            if not has_symbols(state['font']):
                continue
            with self.subTest(name):
                self.assertLessEqual(abs(state['dx']), 0.5, state)
                self.assertLessEqual(abs(state['dy']), 0.5, state)

    def test_the_buttons_of_a_row_share_one_size(self):
        sizes = {(self.measured[n]['w'], self.measured[n]['h']) for n in ('prev', 'play', 'pause', 'next')}
        self.assertEqual(sizes, {(28, 28)})

    def test_a_full_width_buttons_icon_and_label_ink_are_centered_together(self):
        self.assertEqual(self.measured['wide']['w'], 340)
        self.assertEqual(self.measured['delete']['w'], 340)
        if not has_symbols(self.measured['wide']['font']):
            self.skipTest('Material Symbols required for ink bounds')
        for name in ('wide', 'delete', 'jellyfin'):
            with self.subTest(name=name):
                measured = self.measured[name]
                self.assertLessEqual(abs(measured['dx']), 1, measured)
                self.assertLessEqual(abs(measured['dy']), 1, measured)

    def test_rows_with_an_icon_a_dot_or_no_mark_share_one_left_edge(self):
        left_edges = self.measured['mixed']
        self.assertEqual(len(set(left_edges)), 1, left_edges)

    def test_a_row_that_arrives_above_the_groups_first_takes_its_round_end(self):
        self.assertEqual(self.measured['late'], [['Viewer', True, False], ['Downloads', False, True]])

    def test_a_kept_row_that_moves_to_an_end_of_its_group_takes_that_ends_corners(self):
        self.assertEqual(self.measured['moved'], [['Last', True, False], ['Middle', False, False], ['First', False, True]])

    def test_a_page_with_thousands_of_rows_goes_without_holding_the_shell(self):
        self.assertLess(self.measured['longPageGoes'], 500, 'ms: 1,900 with the rows looked through again for each one, and takes tens')

    def test_a_rows_control_sits_on_the_right_edge(self):
        self.assertEqual(self.measured['switchRight'], -16)  # Appearance.sizes.groupRowSidePadding, in from its row's container

    def test_in_a_popup_card_a_segmented_rows_container_sits_on_the_content_edge(self):
        inset = self.measured['inset']
        self.assertEqual(inset['plate'], [0, 0])  # As wide as a search field or a grid of figures on that edge
        self.assertEqual(inset['text'], [8, 16])  # Pixel's: the heading groupHeadingInset in, the row's label groupRowSidePadding inside its container
        self.assertEqual(inset['button'], 0)  # Anything else in the section stays on it
        self.assertEqual(inset['music'], [0, 0, 16])  # A row with a second line (a song's) too

    def test_rows_in_a_section_without_marks_share_one_text_column_inside_their_containers(self):
        self.assertEqual(self.measured['plain'], [8, 16, 16])  # The heading, then each label

    def test_a_tappable_rows_hover_has_equal_space_left_and_right_of_its_content(self):
        row = self.measured['row']
        hx, hy, hw, hh, radius = row['hover']
        cx, _, cw, _ = row['content']
        self.assertEqual((hx, hy), (0, 0))
        self.assertEqual(row['heightBeyondContent'], 16)
        self.assertEqual(cx - hx, hx + hw - (cx + cw), row)
        ty, th = row['text']
        top = ty + row['content'][1] - hy
        # About what it has above and below: end-4's row is content + 16, so the top is 8 plus half what the
        # text leaves of the content, which the font moves by a pixel.
        self.assertLessEqual(abs(cx - hx - top), 4, row)


if __name__ == '__main__':
    unittest.main()
