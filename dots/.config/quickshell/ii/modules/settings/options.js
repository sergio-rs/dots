.pragma library

// The options of Settings' pages, read from the pages' own files without making them: what the search looks through
// (SettingsSearch). A page is read as the QML it is, just enough of it: which object is in which, and the text of each
// binding. So an option added to a page is in the search with nothing else to write, as Android's Settings reads its
// pages' XML. tests/test_settings_search_qml.py opens every page and fails on a control none of these options leads to.

// A control, and the property with its name
const controls = {
    "ContentSubpage": "title",
    "ConfigSwitch": "text",
    "ConfigSpinBox": "text",
    "ConfigSlider": "text",
    "MaterialTextArea": "placeholderText",
    "StyledComboBox": "label",
    "PopupButton": "label",
    "ConfigSelectionArray": "" // A choice has none: it goes by its group's title, or by what it offers
};
const groups = ["ContentSection", "ContentSubsection", "ContentSubpage"];
// A part of a page in a file of its own (modules/common/widgets), by how those are called
const part = /^(Fork\w+|\w+(Settings|Choice))$/;

// --- The QML ---------------------------------------------------------------------------------------------------------

const space = /(?:\s|;|\/\/[^\n]*|\/\*[^]*?\*\/)*/y;
const member = /(?:(?:default|readonly|required)\s+)*(?:property\s+(?:[\w.]+(?:<[^>]*>)?)\s+)?([\w.]+)\s*(:)?/y;
const notable = /["'`\/(){}\[\]\n;]/g;

function at(pattern, text, from) {
    pattern.lastIndex = from;
    return pattern.exec(text);
}

// Past the string, comment or pattern that starts at `i`, or `i` + 1 for any other character
function past(text, i) {
    const first = text[i];
    if (first === "/") {
        if (text[i + 1] === "/" || text[i + 1] === "*") {
            const end = text.indexOf(text[i + 1] === "/" ? "\n" : "*/", i + 2);
            return end < 0 ? text.length : text[i + 1] === "/" ? end : end + 2;
        }
        if (!/[(,=:\[!&|?{}]\s*$/.test(text.slice(Math.max(0, i - 20), i)))
            return i + 1; // A division
        for (let inClass = false, j = i + 1; j < text.length; j++) {
            if (text[j] === "\\") j++;
            else if (text[j] === "[") inClass = true;
            else if (text[j] === "]") inClass = false;
            else if (text[j] === "/" && !inClass) return j + 1;
        }
    }
    if (first !== '"' && first !== "'" && first !== "`")
        return i + 1;
    for (i++; i < text.length && text[i] !== first; i++) {
        if (text[i] === "\\")
            i++;
        else if (first === "`" && text[i] === "$" && text[i + 1] === "{")
            i = closing(text, i + 1) - 1;
    }
    return i + 1;
}
// Past the bracket that closes the one at `i`
function closing(text, i) {
    for (let depth = 0; i < text.length;) {
        if ("({[".includes(text[i])) depth++;
        else if (")}]".includes(text[i]) && --depth === 0) return i + 1;
        const next = at(notable, text, past(text, i));
        i = next ? next.index : text.length;
    }
    return i;
}
// What is between two places without its comments
function code(text, i, end) {
    let kept = text.slice(i, end);
    if (/\/[\/*]/.test(kept))
        for (kept = ""; i < end;) {
            const next = past(text, i);
            if (text[i] !== "/" || !"/*".includes(text[i + 1])) kept += text.slice(i, next);
            i = next;
        }
    return kept.trim();
}
// Where the expression that starts at `i` ends: its line's end, unless an operator carries it on
function expressionEnd(text, i) {
    while (i < text.length) {
        const next = at(notable, text, i);
        if (!next) return text.length;
        const char = next[0];
        i = next.index;
        if (char === ";" || char === "}")
            return i;
        if (char === "\n") {
            if (!/[?:&|+,=(]\s*$/.test(text.slice(Math.max(0, i - 20), i)) && !/^\s*[?:&|+.,)]/.test(text.slice(i, i + 80)))
                return i;
            i++;
        } else {
            i = "({[".includes(char) ? closing(text, i) : past(text, i);
        }
    }
    return i;
}

// The object whose `{` is at `i`: { type, own: its bindings' text by name, inside: the objects in it, end }
function object(text, type, i) {
    const found = { type, own: {}, inside: [], end: 0 };
    for (i++; ;) {
        i += at(space, text, i)[0].length;
        if (i >= text.length || text[i] === "}") {
            found.end = i + 1;
            return found;
        }
        const head = at(member, text, i);
        if (!head) { // Nothing a page has: on to the next line
            i = past(text, i);
            continue;
        }
        const name = head[1];
        i += head[0].length;
        if (head[2]) { // A binding, to an object (a row of the page's if it is what a Repeater or a Loader makes) or to an expression
            i += at(space, text, i)[0].length;
            const value = at(/[A-Z][\w.]*\s*(?=\{)/y, text, i);
            const end = value ? closing(text, i + value[0].length) : expressionEnd(text, i);
            if (!value)
                found.own[name] = code(text, i, end);
            else if (name === "delegate" || name === "sourceComponent")
                found.inside.push(object(text, value[0].trim(), i + value[0].length));
            i = end;
            continue;
        }
        const brace = at(/[^{}\n;]*(?=\{)/y, text, i);
        if (/^[A-Z]/.test(name) && at(/\s*\{/y, text, i)) {
            const child = object(text, name, text.indexOf("{", i));
            found.inside.push(child);
            i = child.end;
        } else if (brace && name !== "property" && name !== "signal") { // A function, `font { }`, an inline component
            i = closing(text, i + brace[0].length);
        } else {
            i = expressionEnd(text, i);
        }
    }
}
function root(text) {
    const first = /^([A-Z]\w*)\s*\{/m.exec(text);
    return object(text, first[1], first.index + first[0].length - 1);
}

// --- Its options ----------------------------------------------------------------------------------------------------

// The texts an expression gives Translation.tr, each { text, sense }
function texts(expression) {
    const call = /\btr\(\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\s*(?:,\s*"([^"]*)"\s*)?\)/g, found = [];
    for (let match; (match = call.exec(expression ?? "")); )
        found.push({ text: match[1].slice(1, -1).replace(/\\(.)/g, (_, char) => char === "n" ? "\n" : char), sense: match[2] });
    return found;
}

// Every option of the page `file`, in the page's order. `read` gives the text of a file of the shell's.
// Each is { type, property, names, label, offers, icon, says, keywords, groups, shown, enabled }: `names`, what its name can be, and
// `label`, the expression that says which when they are several; `says`, the texts that explain it; `groups`, the titled ones it is in, from the page down, each
// { type, names, keywords }; `shown` and `enabled`, the conditions the page shows it and lets it be used under.
// Controls whose name comes from data have one option for all in their group, by its title, with their type in `each`.
function read(file, readFile) {
    const found = [];
    const walk = (node, within) => {
        if (part.test(node.type)) {
            const own = root(readFile(`modules/common/widgets/${node.type}.qml`));
            return walk({ type: own.type, own: Object.assign({}, own.own, node.own), inside: own.inside }, within);
        }
        const here = {
            groups: within.groups,
            shown: within.shown.concat(node.own.visible ?? [], node.type === "Loader" ? node.own.active ?? [] : []),
            enabled: node.own.enabled ? within.enabled.concat(node.own.enabled) : within.enabled
        };
        const keywords = texts(node.own.keywords);
        const title = texts(node.own.title);
        const type = node.type;
        if (controls[type] !== undefined) {
            const offers = texts(node.own.options);
            const group = within.groups[within.groups.length - 1];
            const named = texts(node.own["Accessible.name"] ?? node.own.said); // What a screen reader says, where what shows says too little
            const own = texts(node.own[controls[type]]);
            const titled = type === "ConfigSelectionArray" && (group?.type === "ContentSubsection" || offers.length === 0);
            const tips = node.inside.filter(child => child.type === "StyledToolTip").map(child => texts(child.own.text));
            const names = named.length > 0 ? named : titled ? group.names : own;
            if (names.length + offers.length === 0) {
                // On a subpage with no titled part it has no option, as the subpage is one: the test says so
                if (group && group.type !== "ContentSubpage" && !found.some(option => option.each === type && option.own === group.names))
                    found.push({ type: group.type, property: "title", own: group.names, names: group.names, label: "", titled: false, offers, icon: "", says: group.says,
                        keywords: group.keywords, groups: within.groups.slice(0, -1), shown: within.groupShown, enabled: [], groupShown: within.groupShown, each: type });
                return;
            }
            found.push({
                type,
                property: controls[type],
                own,
                names,
                label: names.length > 1 && !titled ? node.own["Accessible.name"] ?? node.own.said ?? node.own[controls[type]] : "",
                titled, // By its group's title: while the page hides the option, that is still there
                offers,
                icon: (/^"([a-z0-9_]+)"$/.exec(node.own.buttonIcon ?? node.own.icon ?? node.own.symbol ?? "") ?? [])[1] ?? "",
                says: [].concat(named.length > 0 ? own : [], texts(node.own.summary), texts(node.own.tip), ...tips, titled ? group.says : []),
                keywords: titled ? keywords.concat(group.keywords) : keywords,
                groups: within.groups,
                shown: here.shown,
                enabled: here.enabled,
                groupShown: within.groupShown
            });
        }
        if (groups.includes(type) && title.length > 0) {
            here.groups = within.groups.concat({ type, names: title, keywords, says: texts(node.own.tooltip) });
            here.groupShown = here.shown;
        } else {
            here.groupShown = within.groupShown;
        }
        if (controls[type] === undefined || type === "ContentSubpage")
            node.inside.forEach(child => walk(child, here));
    };
    walk(root(readFile(file)), { groups: [], shown: [], enabled: [], groupShown: [] });
    return found;
}
