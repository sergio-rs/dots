import QtQuick
import Quickshell
import Quickshell.Io
import qs.services
import qs.modules.common
import qs.modules.common.models
import qs.modules.common.widgets
import qs.modules.common.functions
import "options.js" as Options

// The search of the settings app: what Settings' field asks, over every page's options, which are read from the pages'
// files (options.js) as the first letter is typed. settings.qml makes it then, and not as the window opens.
Item {
    id: root
    property var pages: [] // settings.qml's
    property string query: ""
    signal chosen(var option, bool fromKeys)

    readonly property var results: root.search(root.words(root.query))
    readonly property int count: root.results.length

    // --- What there is to find ---

    Component {
        id: file
        FileView {
            blockLoading: true
        }
    }
    function readFile(path) {
        const view = file.createObject(root, { path: Quickshell.shellPath(path) });
        const text = view.text();
        view.destroy();
        return text;
    }
    readonly property var read: root.pages.map(page => Options.read(page.component, root.readFile))
    // The pages and their options as the shell's language has them, each text's words in it and in English
    readonly property var options: [].concat(...root.pages.map((page, index) => [
        root.described(page, index, { type: "", names: [], label: "", offers: [], says: [], keywords: [], groups: [], shown: [], enabled: [], icon: "" }),
        ...root.read[index].map(option => root.described(page, index, option))
    ]))
    function said(text) {
        return Translation.tr(text.text, text.sense);
    }
    // The one of its names the page has now; none if only the page can tell, by an id of its own
    function nameNow(option) {
        try {
            return root.conditions.get(option.label)?.();
        } catch (error) {
            return undefined;
        }
    }
    function described(page, index, option) {
        const own = option.type === "";
        const said = texts => texts.map(root.said);
        const both = texts => root.words(texts.map(text => text.text).concat(said(texts)).join(" "));
        const titles = option.groups.map(group => said(group.names)[0]);
        const name = own ? page.name : root.nameNow(option) ?? said(option.names)[0] ?? said(option.offers).join(" · ");
        const pageWords = root.words(`${page.name} ${page.english}`);
        return Object.assign({}, option, {
            page: index,
            name,
            where: own ? "" : [page.name, ...titles.filter((title, at) => title !== name || at < titles.length - 1)].join(" › "),
            symbol: option.icon || (page.searchIcon ?? page.icon),
            looks: [ // Where a word can be, the best place first
                own ? pageWords : option.names.length > 0 ? both(option.names) : both(option.offers),
                both(option.keywords),
                both([].concat(...option.groups.map(group => group.names.concat(group.keywords)))),
                both(option.says.concat(option.offers))
            ],
            pageWords
        });
    }

    // The conditions the pages write (`visible`, `enabled`, which of two names), each as a function: a page that isn't made can't be asked.
    // They are in the words of the services and the settings, as an id of the page means nothing here
    readonly property var conditions: {
        const all = [...new Set([].concat(...[].concat(...root.read).map(option => option.shown.concat(option.groupShown, option.enabled, option.label || []))))];
        const made = Qt.createQmlObject(`import QtQuick
import qs.services
import qs.modules.common
QtObject { readonly property var checks: [${all.map(condition => `() => (${condition})`).join(",\n")}] }`, root, "conditions");
        return new Map(all.map((condition, index) => [condition, made.checks[index]]));
    }
    function holds(conditions) {
        return conditions.every(condition => root.conditions.get(condition)());
    }

    // --- Finding it ---

    function words(text) {
        // What isn't a letter or a number, by its range: this engine reads no \p{L}
        return StringUtils.fold(text).split(/[\u0000-\u002f\u003a-\u0040\u005b-\u0060\u007b-\u00bf\u2000-\u206f\u3000-\u303f]+/).filter(word => word !== "");
    }
    // How well a typed word is one of `words`: 0 the start of one (or one with its plural's ending), 1 inside one, -1 none
    function fits(typed, words) {
        if (words.some(word => word.startsWith(typed) || word.length > 3 && typed.startsWith(word) && typed.length - word.length <= 2))
            return 0;
        return typed.length > 2 && words.some(word => word.includes(typed)) ? 1 : -1;
    }
    // Every typed word has to be somewhere; the nearer to its name, the higher. Its page's name only helps another word
    function rank(option, typed) {
        let sum = 0, own = option.type === "";
        for (const word of typed) {
            const place = option.looks.findIndex(words => root.fits(word, words) >= 0);
            if (place < 0 && root.fits(word, option.pageWords) < 0)
                return -1;
            own = own || place >= 0;
            sum += place < 0 ? 8 : place * 2 + root.fits(word, option.looks[place]);
        }
        const name = root.words(option.name);
        const whole = name.length === typed.length && name.every((word, at) => word.startsWith(typed[at]));
        return own ? sum * 3 + (whole ? 0 : name[0]?.startsWith(typed[0]) ? 1 : 2) : -1;
    }
    function search(typed) {
        if (typed.length === 0)
            return [];
        return root.options.map((option, place) => ({ option, place, rank: root.rank(option, typed) }))
            .filter(found => found.rank >= 0 && (root.holds(found.option.shown) || found.option.titled && root.holds(found.option.groupShown)))
            .sort((a, b) => a.rank - b.rank || a.place - b.place) // As good, in the pages' order
            .map(found => found.option);
    }
    // The typed words its name shows, for SearchItem to mark
    function marked(name) {
        const shown = root.words(name);
        return root.words(root.query).map(typed => shown.some(word => word.includes(typed)) ? typed : shown.find(word => word.length > 3 && typed.startsWith(word)) ?? "")
            .filter(word => word !== "").join(" ");
    }

    // --- In the page ---

    // The option as `page` has it: { subpage, item, group }, the item with its name in the groups it is in
    readonly property var types: ({
        "ContentSection": ContentSection,
        "ContentSubsection": ContentSubsection,
        "ContentSubpage": ContentSubpage,
        "ConfigSwitch": ConfigSwitch,
        "ConfigSpinBox": ConfigSpinBox,
        "ConfigSlider": ConfigSlider,
        "MaterialTextArea": MaterialTextArea,
        "StyledComboBox": StyledComboBox,
        "PopupButton": PopupButton,
        "ConfigSelectionArray": ConfigSelectionArray
    })
    function is(item, type, property, texts) {
        return item instanceof root.types[type] && (property === "" || texts.some(text => item[property] === root.said(text)));
    }
    function find(page, option) {
        const offered = option.offers.map(root.said).join("\n");
        const isIt = item => root.is(item, option.type, option.property, option.own)
            && (option.property !== "" || offered === "" || Array.from(item.options, choice => choice.displayName).join("\n") === offered);
        const look = (item, groups, subpage, group) => {
            if (groups.length === 0 && isIt(item))
                // A choice under its title inside a row goes with its title
                return { subpage, item: option.titled && group?.settingsOwnGroup === false ? group : item, group };
            if (groups.length > 0 && root.is(item, groups[0].type, "title", groups[0].names)) {
                group = item;
                groups = groups.slice(1);
            }
            const inside = Array.from(item.children);
            if (item instanceof ContentSubpage) {
                subpage = item;
                inside.push(item.body);
            }
            for (const child of inside) {
                const found = look(child, groups, subpage, group);
                if (found)
                    return found;
            }
            return null;
        };
        return look(page, option.groups, null, null);
    }

    // --- The results, and the keys, which the field keeps (as the launcher's) ---

    property bool browsing: false
    onQueryChanged: root.browsing = false
    onResultsChanged: {
        list.currentIndex = 0;
        list.positionViewAtBeginning();
    }
    function select(index) {
        if (index < 0 || index >= root.count)
            return;
        list.currentIndex = index;
        list.forceLayout();
        list.positionViewAtIndex(index, ListView.Contain);
        KeyNav.reveal(list.currentItem);
    }
    function accept() {
        if (root.count > 0)
            root.chosen(root.results[list.currentIndex], true);
    }
    // A key of the field's: whether it was for the results
    function take(event) {
        if (root.count === 0 || event.modifiers & ~(Qt.ShiftModifier | Qt.KeypadModifier))
            return false;
        switch (event.key) {
        case Qt.Key_Down:
        case Qt.Key_Tab: root.select(list.currentIndex + 1); break;
        case Qt.Key_Up:
        case Qt.Key_Backtab: root.select(list.currentIndex - 1); break;
        case Qt.Key_PageUp: root.select(0); break;
        case Qt.Key_PageDown: root.select(root.count - 1); break;
        case Qt.Key_Home:
        case Qt.Key_End:
            if (!root.browsing)
                return false; // The caret's, until the keys are in the results
            root.select(event.key === Qt.Key_Home ? 0 : root.count - 1);
            break;
        case Qt.Key_Enter: root.accept(); return true; // The keypad's; Return is the field's own (accepted)
        default: return false;
        }
        root.browsing = true;
        return true;
    }

    StyledListView {
        id: list
        objectName: "settingsResults"
        anchors.fill: parent
        visible: root.count > 0
        clip: true
        animateAppearance: false // Typing changes them: they are there at once
        highlightMoveDuration: 0
        header: Item { // Scrolled to with the first row, which a margin isn't
            height: Appearance.sizes.settingsPageMargin
        }
        footer: Item {
            height: Appearance.sizes.settingsPageMargin
        }
        spacing: Tokens.space.connectedGap
        model: root.results
        delegate: SearchItem {
            id: row
            required property var modelData
            required property int index
            readonly property var option: row.modelData
            readonly property bool off: !root.holds(row.option.enabled)
            anchors.horizontalCenter: parent?.horizontalCenter
            width: Math.min(Appearance.sizes.settingsColumnWidth, list.width - 2 * Appearance.sizes.settingsPageMargin)
            horizontalMargin: 0
            current: ListView.isCurrentItem
            first: row.index === 0
            last: row.index === root.count - 1
            query: root.marked(row.option.name)
            entry: LauncherSearchResult {
                name: row.option.name
                type: row.off ? Translation.tr("%1 · Not available now").arg(row.option.where) : row.option.where
                iconName: row.option.symbol
                iconType: LauncherSearchResult.IconType.Material
                stays: true
                execute: () => root.chosen(row.option, false)
            }
        }
    }

    PagePlaceholder {
        objectName: "settingsNothing"
        shown: root.count === 0
        instant: true
        icon: "search_off"
        title: Translation.tr("No setting found")
        description: Translation.tr("Try another word. Some settings are only in the config file")
    }
}
