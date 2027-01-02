pragma Singleton
import qs.modules.common
import QtQuick
import Quickshell

// Moving the focus with the keyboard, the same way everywhere: arrows within a list or a menu, a
// key from one area to the next.  Whatever moves it here says the keyboard is driving, which is
// what shows the focus ring (FocusRing); a press of the pointer says it no longer is (a
// PointerWatch).  Controls take the focus with Qt's other reason, not Tab's, so their own
// `visualFocus` stays for Qt's own Tab, and a click hides the ring this draws.
Singleton {
    id: root

    // The keyboard moved the focus last, and no pointer has been pressed since.
    property bool shown: false
    // The window it did so in: a click elsewhere in the shell (the bar, the other sidebar) focuses a
    // button there without the ring.
    property var window: null
    // What had the focus as the pointer was last pressed: no ring on it until the focus has left it, though Qt still
    // says that Tab brought it there.
    property Item clicked: null
    // The focus is being given to what took a gone row's place: the list stays where it is (FocusRing).
    property bool still: false

    // Whether what just changed in `item`'s window came from the keys: Qt's own Tab too, which only the ring tells
    function drives(item) {
        return root.shown || !!item.Window.activeFocusItem?.focusRing?.shown;
    }

    // `quiet` moves it without showing the ring: a menu the pointer opened takes the focus so its
    // arrows work, but nothing was done with the keyboard yet.
    function focus(item, quiet) {
        if (!item) return false;
        if (!quiet) {
            root.shown = true;
            root.clicked = null;
            root.window = item.Window.window;
        }
        item.forceActiveFocus();
        reveal(item);
        return true;
    }

    // Focus the next of `items` after the one with the focus (`step` -1 for the one before), or the
    // first (or last) when none has it.  `wrap` goes round; otherwise it stops at the ends, and
    // says it did by returning false.
    function move(items, step, wrap) {
        const usable = items.filter(item => item && item.visible && item.enabled);
        if (usable.length === 0) return false;
        const at = usable.findIndex(item => item.activeFocus);
        let next = at < 0 ? (step > 0 ? 0 : usable.length - 1) : at + step;
        if (wrap) next = (next + usable.length) % usable.length;
        else if (next < 0 || next >= usable.length) return false;
        return focus(usable[next]);
    }

    // Arrows among what `container` holds that the keyboard can land on (Up and Down, or Left and
    // Right for a row of them), and Home and End.  It takes those keys even at an end, so that they
    // don't reach the pane, which would hand them to the input.  Says whether it took the key.
    function listKeys(event, container, horizontal, wrap) {
        if (event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier | Qt.ShiftModifier)) return false;
        const items = focusables(container);
        if (event.key === (horizontal ? Qt.Key_Left : Qt.Key_Up)) move(items, -1, wrap);
        else if (event.key === (horizontal ? Qt.Key_Right : Qt.Key_Down)) move(items, 1, wrap);
        else if (event.key === Qt.Key_Home) focus(items[0]);
        else if (event.key === Qt.Key_End) focus(items[items.length - 1]);
        else return false;
        event.accepted = true;
        return true;
    }

    // What under `item` the keyboard can land on, in the order it is laid out: the controls that
    // take Tab, shown and enabled.
    function focusables(item) {
        const found = [];
        const walk = node => {
            for (const child of node.children) {
                if (!child.visible) continue;
                if (child.activeFocusOnTab && child.enabled) found.push(child);
                else walk(child);
            }
        };
        if (item) walk(item);
        return found;
    }

    // What under `item` is `wanted`, shown and enabled, in the order it is laid out (a list view's rows by their
    // index, not by when each was made).  It doesn't look inside one it took.
    function under(item, wanted) {
        const found = [];
        const walk = node => {
            if (!node || !node.visible || !node.enabled) return;
            if (wanted(node)) {
                found.push(node);
            } else if (typeof node.itemAtIndex === "function") {
                walk(node.headerItem);
                for (let i = 0; i < node.count; i++) walk(node.itemAtIndex(i));
                walk(node.footerItem);
            } else {
                for (const child of node.children) walk(child);
            }
        };
        walk(item);
        return found;
    }

    // The item everything in `item`'s window is under.
    function top(item) {
        let node = item;
        while (node.parent) node = node.parent;
        return node;
    }

    // A list row the keyboard can land on (PopupRow), and the rows of the surface `item` is in.
    function isRow(item) {
        return item.keyStop === true && item.plate !== undefined;
    }
    function rows(item) {
        return under(top(item), node => isRow(node) || waits(node));
    }
    // One whose turn to be built hasn't come (RowTurns) is a stop as well, by the place it holds: the keys count every
    // row and tile there will be. What `pick` picks is built then, and it picks again, until what it picks is there.
    function waits(item) {
        return item.sourceComponent !== undefined && RowTurns.waits(item);
    }
    function built(pick) {
        let found = pick();
        while (found && waits(found)) {
            RowTurns.now(found);
            found = pick();
        }
        return found;
    }
    // Those a page shows only once they are built (a pull request's), so with no place yet: the next of them, until
    // one has a stop, or all of them, for `last`. They are laid out at once, so the page can follow.
    function unshown(base, last) {
        let found = null, more;
        const before = under(base, isStop);
        while ((last || !found) && (more = RowTurns.turns.waiting.find(loader => !loader.visible && loader.parent?.visible && within(loader, base)))) {
            RowTurns.now(more);
            found = under(base, isStop).filter(stop => !waits(stop) && !before.includes(stop))[0] ?? null;
        }
        for (let node = found; node; node = node.parent) node.ensurePolished();
        return found;
    }
    // Whether `item` is in a row pinned beside the lists (keyPinned: the Music tab's player), which is neither an end of
    // theirs nor what takes a gone row's place.
    function pinned(item) {
        for (let node = item; node; node = node.parent) {
            if (node.keyPinned === true) return true;
        }
        return false;
    }
    // The first row of the surface `item` is in, or its last. A list view builds only the rows near what it
    // shows, so one that holds that end is taken to it first.
    function endRow(item, last) {
        const surface = top(item), apart = pinned(item); // Kept, as the row `item` goes with the scroll
        if (last) unshown(surface, true);
        const end = () => {
            const found = rows(surface).filter(row => pinned(row) === apart);
            return found[last ? found.length - 1 : 0];
        };
        let view = end();
        while (view && typeof view.itemAtIndex !== "function") view = view.parent;
        if (last) view?.positionViewAtEnd();
        else view?.positionViewAtBeginning();
        return built(end);
    }
    // A media cover (CoverItem), and either kind: what the arrows move among in a card or a sidebar tab.
    function isCover(item) {
        return item.coverSourceSize !== undefined && item.acceptedButtons !== undefined;
    }
    function isStop(item) {
        return isRow(item) || isCover(item) || waits(item);
    }
    function inRow(item) {
        for (let node = item; node; node = node.parent) {
            if (isStop(node)) return true;
        }
        return false;
    }

    // A list (PopupListView) keeps the row the focus is on as its current one: it stays however far the list is
    // scrolled, and as the rows change Qt moves the place with it, or to the next one when it goes.
    function listOf(item) {
        for (let node = item; node; node = node.parent) {
            const view = node.parent?.parent;
            if (view?.keepsFocused === true) return {view: view, row: node};
        }
        return null;
    }
    property Item holding: null // The list whose row the focus was on last, or null: a row in its header or footer isn't one of its rows
    function hold(item) {
        const list = listOf(item);
        const at = !list ? -1 : list.row === list.view.currentItem ? list.view.currentIndex // Even far out of the view
            : list.view.indexAt(list.row.x + list.row.width / 2, list.row.y + list.row.height / 2);
        root.holding = at < 0 ? null : list.view;
        if (at < 0) return;
        const had = item.activeFocus;
        list.view.currentIndex = at;
        list.view.held = at;
        if (had && !item.activeFocus) item.forceActiveFocus(); // Qt gave it to the row as a whole
    }
    // What `pick` takes from the stops of the list's rows, from the one `at` on, each scrolled to when it isn't made (the
    // current one always is)
    function along(view, at, step, pick) {
        for (let i = at; i >= 0 && i < view.count; i += step) {
            const row = () => i === view.currentIndex ? view.currentItem : view.itemAtIndex(i);
            if (!row()) view.positionViewAtIndex(i, ListView.Contain);
            const found = built(() => pick(under(row(), isStop)));
            if (found) return found;
        }
        return null;
    }

    // The row or cover next to `from` the way an arrow `key` points. In a list, the next of its rows that takes the
    // focus; past its ends, and anywhere else, by where each is drawn.
    function toward(from, key) {
        const down = key === Qt.Key_Down;
        const list = down || key === Qt.Key_Up ? listOf(from) : null;
        if (list && list.row !== list.view.currentItem) hold(from);
        const next = list && list.row === list.view.currentItem ? along(list.view, list.view.currentIndex, down ? 1 : -1, stops => nearest(from, key, stops)) : null;
        const found = next ?? built(() => nearest(from, key, under(top(from), isStop))) ?? (down ? unshown(top(from), false) : null);
        return found ? found.plate ?? found : null;
    }
    // Of `stops`, the nearest to `from`: Down and Up take the nearest line below or above and, in it, what starts
    // nearest `from`'s own left edge (the cover under a cover, a shelf's first cover under a row); Right and Left the
    // next one on `from`'s own line.
    function nearest(from, key, stops) {
        const base = top(from);
        const box = item => item.mapToItem(base, 0, 0, item.width, item.height);
        const f = box(from);
        const others = stops.filter(item => item !== from).map(item => ({item: item, r: box(item)}));
        const down = key === Qt.Key_Down, up = key === Qt.Key_Up, right = key === Qt.Key_Right;
        let best = null;
        if (down || up) {
            const edge = o => down ? o.r.y : -(o.r.y + o.r.height); // The smaller, the nearer
            const past = others.filter(o => down ? o.r.y >= f.y + f.height - 1 : o.r.y + o.r.height <= f.y + 1);
            const line = Math.min(...past.map(edge));
            for (const o of past) {
                if (edge(o) <= line + 1 && (!best || Math.abs(o.r.x - f.x) < Math.abs(best.r.x - f.x))) best = o;
            }
        } else {
            for (const o of others) {
                const shared = Math.min(o.r.y + o.r.height, f.y + f.height) - Math.max(o.r.y, f.y);
                if (shared * 2 < Math.min(o.r.height, f.height)) continue;
                if (right ? o.r.x < f.x + f.width - 1 : o.r.x + o.r.width > f.x + 1) continue;
                if (!best || (right ? o.r.x < best.r.x : o.r.x > best.r.x)) best = o;
            }
        }
        return best?.item ?? null;
    }

    // The section `item` is in (a PopupSection, a CoverRow): Tab's stop, though the arrows go on from one section's
    // rows into the next's.  Null outside one, where the whole surface's rows are one stop.
    function group(item) {
        for (let node = item; node; node = node.parent) {
            if (node.keyGroup === true) return node;
        }
        return null;
    }
    // Where Tab lands when it reaches `item`: the first row or cover of its section, by where each is drawn (a
    // grid reuses its cells, and a list view makes its rows in no order), or `item` itself outside one.
    function entry(item) {
        const section = group(item);
        if (!section) return item;
        const first = built(() => {
            let first = null, at = null;
            for (const stop of under(section, isStop)) {
                if (group(stop) !== section) continue; // Of a section within it, as a list's header has
                const p = stop.mapToItem(section, 0, 0);
                if (!first || p.y < at.y - 1 || Math.abs(p.y - at.y) <= 1 && p.x < at.x) {
                    first = stop;
                    at = p;
                }
            }
            return first;
        });
        return first ? (first.plate ?? first) : item;
    }
    // Qt's own Tab brought the focus to `item`, a row's plate or one of its buttons (from a control above its section, or below): it
    // goes to its section's first, shown and with the ring.  A cover, no control, does this on the key's release.
    function arrived(item) {
        if (!item.activeFocus) return;
        const byTab = item.focusReason === Qt.TabFocusReason || item.focusReason === Qt.BacktabFocusReason;
        hold(item);
        if (byTab) focus(entry(item));
    }

    // A field, which wears no ring: Qt's own Tab onto it brings it into view, as FocusRing does for the rest
    function reached(field) {
        if (field.activeFocus && (field.focusReason === Qt.TabFocusReason || field.focusReason === Qt.BacktabFocusReason)) reveal(field);
    }

    // The search field above `from` in its surface, the nearest: where Up on the first row goes, and a letter
    // typed on a row or cover.
    function fieldAbove(from) {
        const base = top(from);
        const y = from.mapToItem(base, 0, 0).y;
        let best = null, at = -Infinity;
        for (const field of under(base, item => item.searchField === true)) { // Not a form's field, or a password's
            const fy = field.mapToItem(base, 0, 0).y;
            if (fy < y && fy > at) {
                best = field;
                at = fy;
            }
        }
        return best;
    }
    // An arrow `key` pressed on `from`, a row, a cover or a search field: to the row or cover that way, or from
    // the first of them Up to the search field.
    function arrow(from, key) {
        return focus(toward(from, key) ?? (key === Qt.Key_Up ? fieldAbove(from) : null));
    }
    // A letter typed on `from`, a row or cover, goes to the search field above it, which takes the focus.  Says
    // whether it took the key.
    function typed(from, event) {
        if (event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier)) return false;
        if (event.text.length !== 1 || event.text.trim().length === 0 || event.text < " " || event.text === "\x7f") return false;
        const field = fieldAbove(from);
        if (!field) return false;
        focus(field);
        field.insert(field.length, event.text);
        return true;
    }

    // Left and Right, Home and End along the buttons `container` holds (chips, a filter's choices), from the one
    // with the focus.  With `choosing`, the one the focus moves to is chosen as it goes: only for a row whose
    // chips pick what shows, and keep the focus.  One that a click takes away (`removes`, an input chip) is landed
    // on, never pressed, and so is one that opens a menu (`menu`), which would open it.  It takes those keys even at
    // an end.  Says whether it took the key.
    function chipKeys(event, container, choosing) {
        if (event.modifiers !== Qt.NoModifier) return false;
        const chips = under(container, item => item.toggled !== undefined && item.down !== undefined);
        const at = chips.findIndex(chip => chip.activeFocus);
        const to = at < 0 ? -1
            : event.key === Qt.Key_Left ? Math.max(0, at - 1)
            : event.key === Qt.Key_Right ? Math.min(chips.length - 1, at + 1)
            : event.key === Qt.Key_Home ? 0
            : event.key === Qt.Key_End ? chips.length - 1 : -1;
        if (to < 0) return false;
        event.accepted = true;
        if (to === at) return true;
        focus(chips[to]);
        if (choosing && !chips[to].removes && !chips[to].menu) chips[to].clicked();
        return true;
    }

    // Tab from `from` by Qt's own order, for a control that isn't in it: to what follows `from`, a section at
    // its first.
    function tabOn(from, forward) {
        const next = from.nextItemInFocusChain(forward);
        return focus(next && inRow(next) ? entry(next) : next);
    }

    // The first cover of the section `cover` is in, or its last (Home and End on a cover).  A shelf is a list
    // view, which builds only the covers near what it shows, so it is taken to that end first; so is a pooled grid, which
    // finds its own (CoverGrid's endCover).
    function endCover(cover, last) {
        for (let view = cover.parent; view; view = view.parent) {
            if (typeof view.endCover === "function") return view.endCover(last) ?? cover;
            if (typeof view.itemAtIndex !== "function") continue;
            if (last) view.positionViewAtEnd();
            else view.positionViewAtBeginning();
            return view.itemAtIndex(last ? view.count - 1 : 0) ?? cover;
        }
        const base = group(cover) ?? top(cover);
        return built(() => {
            let best = cover, at = cover.mapToItem(base, 0, 0);
            for (const other of under(base, item => isCover(item) || waits(item))) {
                const p = other.mapToItem(base, 0, 0);
                const further = last ? (p.y > at.y + 1 || Math.abs(p.y - at.y) <= 1 && p.x > at.x)
                                     : (p.y < at.y - 1 || Math.abs(p.y - at.y) <= 1 && p.x < at.x);
                if (further) {
                    best = other;
                    at = p;
                }
            }
            return best;
        });
    }

    // Whether `item`, a row or cover that was in `top`, went from its list: removed, or hidden by itself or with its
    // section. Hidden with the whole page it is in, it only waits there, and what shows instead takes the focus itself.
    function gone(item, top) {
        if (!item || !item.parent || !within(item, top)) return true;
        if (item.visible) return false;
        let hidden = item;
        while (hidden.parent && !hidden.parent.visible) hidden = hidden.parent;
        return hidden === item || hidden.keyGroup === true;
    }
    // Where the focus goes with no row or cover left to take it: the surface's first field
    function firstField(top) {
        return under(top, item => item.cursorPosition !== undefined && item.activeFocusOnTab)[0];
    }

    // The focus left `cover`, which was at `x`, `y` in `top`.  If it left because the cover went rather than
    // for another control, the row or cover now nearest that place takes it (in its `section`, while that
    // shows), else the search field, as a row's does (recover).
    function recoverNear(top, section, x, y, cover) {
        try {
            if (!gone(cover, top)) return;
            const has = top.Window.activeFocusItem;
            if (!top.visible || has && has.visible && (has.activeFocusOnTab || has.cursorPosition !== undefined)) return;
            const best = built(() => {
                let found = section && section.visible ? under(section, isStop) : [];
                if (found.length === 0) found = under(top, isStop);
                let best = null, least = Infinity;
                for (const stop of found) {
                    const p = stop.mapToItem(top, 0, 0);
                    const far = Math.abs(p.x - x) + Math.abs(p.y - y);
                    if (far <= least) { // The later of two as near: the one after it, before the list has closed up
                        best = stop;
                        least = far;
                    }
                }
                return best;
            }) ?? firstField(top);
            if (best) focusStill(best.plate ?? best);
        } catch (e) {
            // The surface went with the cover
        }
    }

    // Tab from `item` (Shift+Tab when not `forward`), a row or cover or a button in one, to the next stop: past
    // the rest of its own section, to the next control or the next section's first.  False when there is none,
    // which leaves the key to Qt.
    function tabPast(item, forward) {
        const mine = group(item);
        let next = item;
        for (let n = 0; n < 500; n++) {
            next = next.nextItemInFocusChain(forward);
            if (!next || next === item) return false;
            if (!inRow(next)) return focus(next);
            if (group(next) !== mine) return focus(entry(next));
        }
        return false;
    }

    // The focus left `row`, which was `at` among `top`'s rows. If it left because the row went (gone) rather than for
    // another control, the row now in its place takes it, else the last one, else the search field. If it was on a
    // `button` of the row's that went off or hid, its answer given, the row itself takes it.  It doesn't scroll: a list view also drops a row scrolled far
    // out of sight, and the view must stay where the wheel left it. A PopupListView knows its place itself (hold);
    // one whose rows all started again (another order) has forgotten it, and the same place takes it.
    function recover(top, at, row, button) {
        try {
            const has = top.Window.activeFocusItem;
            if (!top.visible || has && has.visible && (has.activeFocusOnTab || has.cursorPosition !== undefined)) return;
            // Qt hands the focus to the list's next row as a whole, or leaves it on the list: it is that row's plate's
            if (has && has.visible && isRow(has)) return focusStill(has.plate);
            const list = root.holding?.visible && root.holding.count > 0 && root.holding.held >= 0 && within(root.holding, top) ? root.holding : null;
            const went = gone(row, top);
            if (!went && row.plate.visible && row.plate.enabled && button && !(button.visible && button.enabled)) return focusStill(row.plate); // Not in a page sliding away, which is off
            if (!went && !(list && has && within(has, list))) return;
            const place = list?.currentIndex > 0 ? list.currentIndex : Math.min(list?.held ?? 0, (list?.count ?? 0) - 1);
            const next = (list ? along(list, place, 1, stops => stops[0]) ?? along(list, place, -1, stops => stops[stops.length - 1]) : null) ?? built(() => {
                const left = rows(top).filter(row => !pinned(row));
                return left[Math.min(at, left.length - 1)];
            }) ?? firstField(top);
            if (next) focusStill(next.plate ?? next);
        } catch (e) {
            // The surface went with the row
        }
    }

    function focusStill(item) {
        root.still = true;
        item.forceActiveFocus();
        root.still = false;
        hold(item);
    }

    // Whether the focus in `item`'s window fell out from under `container`: on nothing, or on
    // `container` or a scope above it, as when the control that had it went away.
    function lost(container) {
        const at = container?.Window.activeFocusItem;
        return !at || within(container, at);
    }

    // Whether `item` is `container` or inside it.
    function within(item, container) {
        for (let node = item; node; node = node.parent) {
            if (node === container) return true;
        }
        return false;
    }

    // Scroll every Flickable above `item` just far enough to show it, clear of the fade at its edge, down and across, at
    // once: an action from the keyboard doesn't animate, so a view that eases a script's scroll (StyledFlickable's
    // smoothScroll) doesn't here.
    function reveal(item) {
        for (let view = item.parent; view; view = view.parent) {
            if (view.contentY === undefined || view.flicking === undefined || !view.contentItem) continue;
            const smooth = view.smoothScroll;
            if (smooth !== undefined) view.smoothScroll = false;
            const at = item.mapToItem(view.contentItem, 0, 0);
            const place = (at, size, from, room, origin, whole) => {
                const clear = view.edgeFade ? Math.max(4, Math.min(44, (room - size) / 2)) : 4; // The ring, and EdgeFade's 40
                const first = Math.max(origin, at - clear);
                const last = Math.min(origin + whole - room, at + size + clear - room, first); // `first` for one taller than the view
                return first < from ? first : Math.max(from, last);
            };
            view.contentY = place(at.y, item.height, view.contentY, view.height, view.originY, view.contentHeight);
            view.contentX = place(at.x, item.width, view.contentX, view.width, view.originX, view.contentWidth);
            if (smooth !== undefined) view.smoothScroll = smooth;
        }
    }
}
