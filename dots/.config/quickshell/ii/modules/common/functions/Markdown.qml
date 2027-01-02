pragma Singleton
import Quickshell
import qs.services

// Markdown that other people and programs write, read into what MarkdownView draws: GitHub's flavour of it, with every line
// break kept, and the HTML people mix into it (Vikunja's descriptions are nothing else) read as the Markdown it stands for.
// It is anyone's text, so what comes out is data: a tag not known here stays letters, a picture is a link, and an address
// is one only if `opens` takes it. `html` is the one place that makes markup, all of it its own, with the text escaped.
// Each step goes through its text once, whatever is in it: 60 KB of brackets must not stop the shell.
Singleton {
    id: root
    readonly property int maxDepth: 6 // Quotes and lists inside one another; past it, the marks stay letters
    readonly property int maxColumns: 12 // Of a table; past it, the rest shares the last one

    // ---- Links ----

    // Not one with a "\" in its site: a browser ends the site there and Qt doesn't, so its name could be another's
    function opens(address) {
        return /^(?:https?:\/\/(?![^\/?#]*\\)[^\s\/]|mailto:[^\s])/i.test(address);
    }

    // What an address is called: "#12" for a pull request or an issue on any forge ("owner/repo#12" for one outside the
    // repository `numberLinks` belongs to), else its site
    function nameOf(address, numberLinks) {
        const numbered = url => /^https?:\/\/([^\s\/?#]+\/(?:[^\s\/?#]+\/)+?)(?:-\/)?(?:pull|pulls|issues|merge_requests)\/(\d*)(?:[\/?#]|$)/i.exec(url);
        const found = numbered(address);
        if (found && found[2].length > 0) {
            const here = numbered(numberLinks ?? "");
            const elsewhere = here && here[1].toLowerCase() !== found[1].toLowerCase();
            return `${elsewhere ? found[1].split("/").slice(1, -1).join("/") : ""}#${found[2]}`;
        }
        return root.siteOf(address);
    }
    function siteOf(address) {
        return /^(?:mailto:|https?:\/\/(?:[^\/?#]*@)?(?:www\.)?)([^\/?#:]+)/i.exec(address)?.[1] ?? address;
    }

    // Whether a link's words name a site that isn't the one it leads to, as "bank.example" or "www.bank.example/login" over
    // thief.example: any word of them with a site's shape or an address's (127.0.0.1). A file's name (restore.toml) has the
    // same shape, so it is one only over a link whose path ends in it, and with a file's ending: the path is the writer's too.
    readonly property var fileEnd: /\.(?:md|txt|log|pdf|html?|css|scss|less|js|cjs|mjs|jsx|ts|tsx|vue|svelte|ipynb|rst|adoc|tex|docx?|xlsx?|pptx?|od[tsp]|epub|json5?|jsonc|ya?ml|toml|ini|cfg|conf|lock|env|xml|csv|tsv|sql|db|sqlite|py|rs|go|c|h|cc|cpp|cxx|hpp|cs|csproj|sln|fs|vb|java|kt|kts|gradle|scala|dart|ex|exs|hs|rb|php|lua|qml|sh|fish|bash|zsh|pl|swift|nix|patch|diff|service|timer|socket|desktop|png|jpe?g|gif|svg|webp|avif|ico|mp[34]|mkv|webm|mov|wav|flac|ogg|opus|ttf|otf|zip|tar|gz|xz|zst|7z|iso|deb|rpm|apk|exe|dll|so|bin|bak|tmp)$/i
    function namesAnother(words, address) {
        const stops = text => text.replace(/([a-z0-9])[\u3002\uff0e\uff61](?=[a-z0-9])/gi, "$1."); // A browser reads these as a "."
        const own = stops(root.siteOf(address)).split("@").pop().toLowerCase();
        let file = /^https?:\/\/[^\/?#]*\/(?:[^\/?#]*\/)*([^\/?#]*)/i.exec(address)?.[1] ?? "";
        try {
            file = decodeURIComponent(file);
        } catch (error) { // Not UTF-8, so no name to compare
            file = "";
        }
        return stops(words).replace(/[\u00ad\u200b-\u200f\u2060-\u2064\ufeff]/g, "").split(/[^\w.\-@:\/?#%=&+~\u00c0-\u1fff\u2c00-\uffff]+/).some(word => {
            const site = /^[^\w\u00c0-\uffff]*([a-z][a-z+.-]*:\/\/|mailto:)?([^\/?#]*@)?(www\.)?((?:[\w\u00c0-\uffff-]+\.)+[a-z\u00c0-\uffff][\w\u00c0-\uffff-]+|\d{1,3}(?:\.\d{1,3}){3}(?!\.\d))(?![\w\u00c0-\uffff-])(.?)/i.exec(word);
            const isFile = site && !site[1] && !site[2] && !site[3] && site[5] !== "/" && site[4] === file && root.fileEnd.test(file);
            return site && !isFile && site[4].toLowerCase() !== own;
        });
    }

    // ---- Text inside a block ----

    // Tables looked up by a name in the text are on no prototype, or "toString" would be in them
    readonly property var entities: Object.assign(Object.create(null), {amp: "&", lt: "<", gt: ">", quot: "\"", apos: "'", nbsp: "\u00a0", hellip: "…", mdash: "—", ndash: "–",
        copy: "©", reg: "®", trade: "™", middot: "·", bull: "•", rarr: "→", larr: "←", times: "×", laquo: "«", raquo: "»", euro: "€",
        AMP: "&", LT: "<", GT: ">", QUOT: "\"", COPY: "©", REG: "®"})
    function decode(text) {
        return text.replace(/&(?:#(\d{1,7})|#x([0-9a-f]{1,6})|([a-z]{2,8}));/gi, (whole, decimal, hex, name) => {
            const code = decimal ? Number(decimal) : hex ? parseInt(hex, 16) : 0;
            return name ? root.entities[name] ?? whole : code > 0 && code <= 0x10ffff ? String.fromCodePoint(code) : "\ufffd";
        });
    }
    function attribute(attributes, name) {
        const found = new RegExp(`(?:^|\\s)${name}\\s*=\\s*(?:"([^"]*)"|'([^']*)'|([^\\s"']+))`, "i").exec(attributes);
        return found ? root.decode(found[1] ?? found[2] ?? found[3]).trim() : "";
    }
    // Where the code opened by `size` backticks closes, or -1; `missed` remembers the sizes with no more of them ahead
    function codeEnd(text, from, size, missed) {
        const runs = /`+/g;
        runs.lastIndex = from;
        for (let run = missed[size] ? null : runs.exec(text); run; run = runs.exec(text)) {
            if (run[0].length === size)
                return run.index;
        }
        missed[size] = true;
        return -1;
    }

    readonly property var looks: Object.assign(Object.create(null), {b: "bold", strong: "bold", i: "italic", em: "italic", s: "strike", del: "strike", strike: "strike", a: "link"})
    readonly property list<string> silent: ["span", "font", "small", "big", "sub", "sup", "u", "ins", "mark", "label", "input", "picture", "source", "wbr", "abbr",
        "cite", "q", "var", "dfn", "time", "g-emoji"]

    // A block's text as runs, each { text, bold, italic, strike, code, image, href }. `refs` are the addresses its text's
    // [name]: lines give, and a "#12" leads to `numberLinks` with the number after it, where there is one.
    function runs(text, refs, numberLinks) {
        const pieces = []; // A run, or a mark: { look, on, href }
        const open = {}; // Each kind of mark still waiting for its other half: where it is in pieces
        const missed = {};
        const brackets = [];
        let letters = "";
        let at = 0;
        const put = piece => {
            if (letters.length > 0)
                pieces.push({text: letters});
            letters = "";
            if (piece)
                pieces.push(piece);
            return pieces.length - 1;
        };
        const sticky = (pattern, from) => {
            pattern.lastIndex = from;
            return pattern.exec(text);
        };
        const blank = c => c === "" || /\s/.test(c);
        const mark = c => /[!-\/:-@\[-`{-~\u00a1-\u00bf\u2010-\u205e\u3001-\u3003\u300c-\u300f]/.test(c);
        const close = (key, look) => {
            pieces[open[key]] = Object.assign({look, on: true}, pieces[open[key]].href ? {href: pieces[open[key]].href} : {});
            put({look, on: false});
            delete open[key];
        };
        const image = (alt, address) => {
            const name = alt.replace(/\s+/g, " ").trim();
            put({text: name.length > 0 ? name : Translation.tr("Image"), image: true, href: root.opens(address) ? address : ""});
        };

        const special = /[\\`*_~\[\]<&\n]|!\[|https?:\/\/|#(?=\d)/gi;
        for (let found = sticky(special, 0); found; found = sticky(special, at)) {
            const start = found.index;
            const what = found[0][0].toLowerCase();
            letters += text.slice(at, start);
            at = start + found[0].length;
            if (what === "\\") {
                if (/[!-\/:-@\[-`{-~]/.test(text.charAt(at)))
                    letters += text.charAt(at++);
                else if (text.charAt(at) !== "\n")
                    letters += "\\";
            } else if (what === "\n") {
                letters += "\n";
            } else if (what === "&") {
                const entity = sticky(/&#?\w{1,8};/y, start);
                letters += entity ? root.decode(entity[0]) : "&";
                at = start + (entity ? entity[0].length : 1);
            } else if (what === "`") {
                const size = sticky(/`+/y, start)[0].length;
                const end = root.codeEnd(text, start + size, size, missed);
                at = start + size;
                if (end < 0) {
                    letters += "`".repeat(size);
                } else {
                    const code = text.slice(at, end).replace(/\n/g, " ");
                    put({text: code.startsWith(" ") && code.endsWith(" ") && code.trim().length > 0 ? code.slice(1, -1) : code, code: true});
                    at = end + size;
                }
            } else if (what === "*" || what === "_" || what === "~") {
                const size = what === "*" ? sticky(/\*+/y, start)[0].length : what === "_" ? sticky(/_+/y, start)[0].length : sticky(/~+/y, start)[0].length;
                at = start + size;
                const before = text.charAt(start - 1), after = text.charAt(at);
                const left = !blank(after) && (!mark(after) || blank(before) || mark(before));
                const right = !blank(before) && (!mark(before) || blank(after) || mark(after));
                const opening = what === "_" ? left && (!right || mark(before)) : left;
                const closing = what === "_" ? right && (!left || mark(after)) : right;
                let rest = size;
                if (what === "~" ? size !== 2 : size > 3)
                    letters += what.repeat(size);
                else {
                    while (closing && rest > 0) {
                        const key = [what, what + what].filter(key => key.length <= rest && open[key] !== undefined).sort((a, b) => open[b] - open[a])[0];
                        if (!key)
                            break;
                        close(key, what === "~" ? "strike" : key.length === 2 ? "bold" : "italic");
                        rest -= key.length;
                    }
                    for (const part of rest === 3 ? [2, 1] : rest > 0 ? [rest] : []) {
                        if (opening)
                            open[what.repeat(part)] = put({text: what.repeat(part)});
                        else
                            letters += what.repeat(part);
                    }
                }
            } else if (what === "[" || what === "!") {
                brackets.push({at: put({text: found[0]}), from: at, image: what === "!"});
            } else if (what === "]") {
                const bracket = brackets.pop();
                const target = bracket ? root.targetOf(text, at, text.slice(bracket.from, Math.min(start, bracket.from + 200)), refs) : null;
                if (!target) {
                    letters += "]";
                    continue;
                }
                at = target.end;
                put();
                if (bracket.image) {
                    const alt = pieces.splice(bracket.at).slice(1).map(piece => piece.text ?? "").join("");
                    for (const key of Object.keys(open).filter(key => open[key] >= bracket.at))
                        delete open[key];
                    image(alt, target.address);
                } else {
                    pieces[bracket.at] = {look: "link", on: true, href: target.address};
                    pieces.push({look: "link", on: false});
                    brackets.length = 0; // No link inside another
                }
            } else if (what === "h") {
                let address = sticky(/https?:\/\/[^\s<>"`\[\]]*/iy, start)[0];
                // A sentence's own marks after it, and a bracket it didn't open, aren't part of it
                let extra = address.split(")").length - address.split("(").length;
                let end = address.length;
                while (".,;:!?'*_~".includes(address[end - 1]) || (address[end - 1] === ")" && extra-- > 0))
                    end--;
                at = start + end;
                address = root.decode(address.slice(0, end));
                if (root.opens(address))
                    put({text: address, bare: true, href: address});
                else
                    letters += address;
            } else if (what === "#") {
                const number = numberLinks && !/[\w&\/#]/.test(text.charAt(start - 1)) ? sticky(/#\d{1,9}(?!\w)/y, start) : null;
                at = start + (number ? number[0].length : 1);
                if (number)
                    put({text: number[0], href: numberLinks + number[0].slice(1)});
                else
                    letters += "#";
            } else {
                const address = root.decode(sticky(/<(https?:\/\/[^\s<>]+)>/iy, start)?.[1] ?? "");
                if (root.opens(address)) {
                    put({text: address, bare: true, href: address});
                    at = text.indexOf(">", start) + 1;
                    continue;
                }
                const tag = sticky(/<(\/?)([a-z][a-z0-9-]*)(?=[\s\/>])([^<>]*)>/iy, start);
                const name = tag?.[2].toLowerCase();
                const look = root.looks[name];
                const code = name === "code" || name === "kbd" || name === "samp" || name === "tt";
                if (!tag || !(look || code || name === "br" || name === "img" || root.silent.includes(name))) {
                    letters += "<";
                    continue;
                }
                at = start + tag[0].length;
                if (name === "br") {
                    letters += "\n";
                } else if (name === "img") {
                    image(root.attribute(tag[3], "alt"), root.attribute(tag[3], "src"));
                } else if (code && !tag[1]) { // Its text is code, whatever Markdown would make of it
                    const end = missed[name] ? -1 : text.indexOf(`</${tag[2]}>`, at);
                    missed[name] = end < 0;
                    if (end >= 0) {
                        put({text: root.decode(text.slice(at, end).replace(/<[^<>]*>/g, "")).replace(/\n/g, " "), code: true});
                        at = end + tag[2].length + 3;
                    }
                } else if (look && !tag[1]) {
                    open["<" + look] = put({text: "", href: look === "link" ? root.attribute(tag[3], "href") : ""});
                } else if (look && open["<" + look] !== undefined) {
                    put();
                    close("<" + look, look);
                }
            }
        }
        letters += text.slice(at);
        put();

        const on = {bold: 0, italic: 0, strike: 0};
        const made = [];
        let link = "", label = "", shown = ""; // The open link, its words as written and as drawn
        const add = run => {
            const last = made[made.length - 1];
            if (last && !run.image && ["bold", "italic", "strike", "code", "image", "href"].every(key => last[key] === run[key]))
                last.text += run.text;
            else
                made.push(run);
        };
        // Where a link goes, after words that name another site
        const told = (words, drawn, href) => {
            const site = root.siteOf(href);
            if (href.length > 0 && drawn !== site && root.namesAnother(words, href))
                add({text: ` (${site})`, bold: false, italic: false, strike: false, code: false, image: false, href});
        };
        for (const piece of pieces) {
            if (piece.look === "link") {
                told(label, shown, link);
                label = shown = "";
                link = piece.on && root.opens(piece.href ?? "") ? piece.href : "";
            } else if (piece.look) {
                on[piece.look] += piece.on ? 1 : -1;
            } else if (piece.text.length > 0) {
                const href = link || piece.href || "";
                const text = piece.bare ? root.nameOf(href, numberLinks) : piece.text;
                add({text, bold: on.bold > 0, italic: on.italic > 0, strike: on.strike > 0,
                    code: !!piece.code, image: !!piece.image, href});
                if (link.length > 0) {
                    label += piece.text;
                    shown += text;
                } else if (piece.image) {
                    told(piece.text, text, href);
                }
            }
        }
        return made;
    }

    // Where the link whose text ends at `at` leads: (address "title"), [name], or its own text as the name
    function targetOf(text, at, own, refs) {
        const next = text.charAt(at);
        if (next === "(") {
            let end = at + 1;
            for (let depth = 1; depth > 0; end++) {
                const c = text.charAt(end);
                if (c === "" || c === "\n" || depth > 8 || end - at > 4096)
                    return null;
                depth += c === "(" ? 1 : c === ")" ? -1 : 0;
            }
            const inside = /^\s*<?([^\s<>]*)>?(?:\s+["'(][\s\S]*)?\s*$/.exec(text.slice(at + 1, end - 1));
            return inside ? {address: root.decode(inside[1]), end} : null;
        }
        const named = next === "[" ? /^\[([^\[\]\n]{0,200})\]/.exec(text.slice(at, at + 202)) : null;
        const address = refs?.[(named?.[1] || own).toLowerCase()];
        return address ? {address, end: at + (named?.[0].length ?? 0)} : null;
    }

    // A text with places to break inside its long words (a hash, base64): Qt takes seconds to wrap one of 8,000 letters.
    // Chinese and Japanese, which break anywhere, stay as they are.
    function breakable(text) {
        return text.replace(/[^\s\u2e80-\uffff]{40,}/g, word => word.replace(/.{8}/g, "$&\u200b"));
    }
    readonly property int maxRuns: 300 // Changes of look in one block; past it the rest is plain, as Qt takes seconds to lay out thousands
    // `look`: { link, mono, monoSize, fill, symbols }, colours and fonts as CSS writes them
    function html(runs, look) {
        const drawn = runs.length <= root.maxRuns ? runs
            : runs.slice(0, root.maxRuns).concat({text: runs.slice(root.maxRuns).map(run => run.text).join(""), href: ""});
        let solid = 0; // Letters since the last place to break, over runs that touch
        return drawn.map(run => {
            const space = run.text.search(/\s\S*$/);
            solid = space < 0 ? solid + run.text.length : run.text.length - space;
            const seam = solid > 40 ? "\u200b" : "";
            solid = seam ? 0 : solid;
            const words = StringUtils.escapeHtml(root.breakable(run.text) + seam).replace(/\n/g, "<br>");
            const style = [run.bold ? "font-weight:600" : "", run.italic ? "font-style:italic" : "", run.strike ? "text-decoration:line-through" : "",
                run.code ? `font-family:'${look.mono}';font-size:${look.monoSize}px;background-color:${look.fill}` : ""].filter(part => part.length > 0).join(";");
            const shown = (run.image ? `<span style="font-family:'${look.symbols}'">image</span>&nbsp;` : "") + (style.length > 0 ? `<span style="${style}">${words}</span>` : words);
            return run.href.length > 0 ? `<a href="${StringUtils.escapeHtml(run.href)}" style="color:${look.link}">${shown}</a>` : shown;
        }).join("");
    }

    // ---- Blocks ----

    readonly property var ruleLine: /^ {0,3}([-*_])(?: *\1){2,} *$/
    readonly property var itemLine: /^( {0,3})([-*+]|\d{1,9}[.)])( +|$)/
    readonly property var fenceLine: /^( {0,3})(`{3,}(?=[^`]*$)|~{3,}) *(\S*)/
    function startsBlock(line) {
        return /^ {0,3}(?:>|#{1,6}(?: |$))/.test(line) || root.itemLine.test(line) || root.ruleLine.test(line) || root.fenceLine.test(line);
    }

    function cellsOf(line) {
        const cells = [];
        let cell = "";
        const row = line.trim();
        for (let at = row.startsWith("|") ? 1 : 0; at < row.length; at++) {
            const c = row[at];
            if (c === "\\" && row[at + 1] === "|") {
                cell += "|";
                at++;
            } else if (c === "|") {
                cells.push(cell.trim());
                cell = "";
            } else {
                cell += c;
            }
        }
        return cell.trim().length > 0 || cells.length === 0 ? cells.concat(cell.trim()) : cells;
    }

    // The text's blocks from the top, flat, so a view can draw the first of a long one: each
    // { kind, lead, near } and by its kind
    //   "text": text, level (1 to 6 for a heading, else 0)      "code": text, lang
    //   "row": cells, head, table { heads, aligns, wants, words } (its columns' longest text and word)
    //   "rule": a line across
    // `lead` is what it is inside of, from the edge in: { quote, first } or an item's { marker, checked (null for no box),
    // widest }, the marker "" but on its first block. `near` is one of a list's after another. Text goes through `runs`, with
    // the `refs` that come beside the blocks.
    function read(text) {
        const blocks = [], refs = Object.create(null);
        const top = {list: null};
        const inside = []; // The quotes and list items open
        let leaf = null; // The paragraph, code or table open
        let lastList = null;
        const parent = () => inside[inside.length - 1] ?? top;

        const emit = block => {
            parent().list = null;
            const list = inside.find(one => one.item)?.of ?? null;
            block.lead = inside.map(one => one.quote ? {quote: true, first: !one.used}
                : {quote: false, marker: one.used ? "" : one.marker, checked: one.used ? null : one.checked, list: one.of});
            block.near = list !== null && list === lastList;
            lastList = list;
            for (const one of inside)
                one.used = true;
            blocks.push(block);
        };
        const closeLeaf = () => {
            const ended = leaf;
            leaf = null;
            if (ended?.kind === "code") {
                while (ended.lines.length > 0 && ended.lines[ended.lines.length - 1].trim().length === 0)
                    ended.lines.pop();
                emit({kind: "code", text: ended.lines.join("\n"), lang: ended.lang});
            } else if (ended?.kind === "text") {
                let from = 0;
                for (let ref; (ref = /^\[([^\[\]^][^\[\]]*)\]: *<?([^\s<>]+)>?(?: +["'(].*)?$/.exec(ended.lines[from] ?? "")); from++)
                    refs[ref[1].toLowerCase()] = refs[ref[1].toLowerCase()] ?? root.decode(ref[2]);
                const lines = ended.lines.slice(from);
                const note = parent().quote ? /^\[!([a-z]+)\]$/i.exec(lines[0] ?? "") : null; // GitHub's > [!NOTE]
                if (note)
                    lines[0] = `**${note[1][0].toUpperCase()}${note[1].slice(1).toLowerCase()}**`;
                if (lines.length > 0)
                    emit({kind: "text", text: lines.join("\n"), level: 0});
            }
        };
        const closeTo = depth => {
            closeLeaf();
            while (inside.length > depth) {
                if (inside[inside.length - 1].item && !inside[inside.length - 1].used)
                    emit({kind: "text", text: "", level: 0});
                inside.pop();
            }
        };

        for (const raw of root.withoutHtml(text.replace(/\r\n?/g, "\n")).split("\n")) {
            let line = /^\s*\t/.test(raw) ? raw.replace(/^\s+/, lead => lead.replace(/\t/g, "    ")) : raw;
            let depth = 0;
            for (; depth < inside.length; depth++) {
                const quote = inside[depth].quote ? /^ {0,3}> ?/.exec(line) : null;
                if (quote)
                    line = line.slice(quote[0].length);
                else if (inside[depth].item && line.trim().length > 0 && /^ */.exec(line)[0].length >= inside[depth].indent)
                    line = line.slice(inside[depth].indent);
                else if (!inside[depth].item || line.trim().length > 0)
                    break;
            }
            const empty = line.trim().length === 0;

            if (leaf?.kind === "code" && depth === inside.length) {
                const end = leaf.fence ? /^ {0,3}(`{3,}|~{3,}) *$/.exec(line) : null;
                if (leaf.fence ? end && end[1][0] === leaf.fence[0] && end[1].length >= leaf.fence.length : !empty && !line.startsWith("    ")) {
                    closeLeaf();
                    if (end)
                        continue;
                } else {
                    leaf.lines.push(line.slice(Math.min(leaf.indent, /^ */.exec(line)[0].length)));
                    continue;
                }
            }
            if (depth < inside.length) {
                if (!empty && leaf?.kind === "text" && !root.startsBlock(line)) { // A paragraph goes on without its marks
                    leaf.lines.push(line.trim());
                    continue;
                }
                closeTo(depth);
            }

            while (inside.length < root.maxDepth) {
                const quote = /^ {0,3}> ?/.exec(line);
                if (quote) {
                    closeLeaf();
                    parent().list = null;
                    inside.push({quote: true, list: null});
                    line = line.slice(quote[0].length);
                    continue;
                }
                const item = root.ruleLine.test(line) ? null : root.itemLine.exec(line);
                // "1986. A good year" in a paragraph's middle is no list
                if (!item || (leaf?.kind === "text" && (item[0].length === line.length || (item[2].length > 1 && !/^1.$/.test(item[2])))))
                    break;
                closeLeaf();
                const ordered = item[2].length > 1, type = item[2].slice(-1);
                if (parent().list?.type !== type)
                    parent().list = {type, next: Number(item[2].slice(0, -1)) || 0, widest: ""};
                const list = parent().list;
                const marker = ordered ? `${list.next++}.` : "•";
                if (marker.length > list.widest.length)
                    list.widest = marker;
                const indent = item[1].length + item[2].length + (item[3].length > 4 ? 1 : Math.max(1, item[3].length));
                line = line.slice(indent);
                const box = /^\[([ xX])\](?: +|$)/.exec(line);
                if (box)
                    line = line.slice(box[0].length);
                inside.push({item: true, list: null, of: list, marker, checked: box ? box[1] !== " " : null, indent});
            }

            if (line.trim().length === 0) {
                closeLeaf();
                continue;
            }
            const underline = leaf?.kind === "text" ? /^ {0,3}(=+|-+) *$/.exec(line) : null;
            const heading = /^ {0,3}(#{1,6})(?= |$)/.exec(line);
            const fence = root.fenceLine.exec(line);
            const ruler = leaf?.kind === "text" && /^[-:| ]+$/.test(line) && line.includes("|") ? root.cellsOf(line) : [];
            if (underline) {
                const words = leaf.lines.join("\n");
                leaf = null;
                emit({kind: "text", text: words, level: underline[1][0] === "=" ? 1 : 2});
            } else if (heading) {
                closeLeaf();
                emit({kind: "text", text: line.slice(heading[0].length).trim().replace(/(?:^| )#+$/, ""), level: heading[1].length});
            } else if (root.ruleLine.test(line)) {
                closeLeaf();
                emit({kind: "rule"});
            } else if (fence) {
                closeLeaf();
                leaf = {kind: "code", fence: fence[2], indent: fence[1].length, lang: fence[3], lines: []};
            } else if (!leaf && line.startsWith("    ")) {
                leaf = {kind: "code", fence: "", indent: 4, lang: "", lines: [line.slice(4)]};
            } else if (ruler.length > 0 && ruler.every(cell => /^:?-+:?$/.test(cell)) && root.cellsOf(leaf.lines[leaf.lines.length - 1]).length === ruler.length) {
                const heads = leaf.lines.pop();
                closeLeaf();
                const aligns = ruler.slice(0, root.maxColumns).map(cell => cell.endsWith(":") ? (cell.startsWith(":") ? "center" : "right") : "left");
                leaf = {kind: "table", table: {heads: [], aligns, wants: aligns.map(() => ""), words: aligns.map(() => "")}};
                leaf.table.heads = root.rowOf(leaf.table, heads);
                emit({kind: "row", cells: leaf.table.heads, head: true, table: leaf.table});
            } else if (leaf?.kind === "table" && !root.startsBlock(line)) {
                emit({kind: "row", cells: root.rowOf(leaf.table, line), head: false, table: leaf.table});
            } else if (leaf?.kind === "text") {
                leaf.lines.push(line.trim());
            } else {
                leaf = {kind: "text", lines: [line.trim()]};
            }
        }
        closeTo(0);
        return {blocks, refs};
    }

    // The same blocks with each command on its own a "code" one, to draw in a box and copy: a line that is one piece of code
    // and nothing else, and one a line ends in after a colon ("Run on the server: `make`").
    function withCommands(content) {
        const alone = text => { // What it is a command of, when it is one piece of code and nothing else
            const runs = text.startsWith("`") ? root.runs(text, content.refs, "") : [];
            return runs.length === 1 && runs[0].code ? runs[0].text : null;
        };
        const split = block => {
            const parts = [];
            const say = (kind, text) => {
                const last = parts[parts.length - 1];
                if (kind === "text" && last?.kind === "text")
                    last.text += "\n" + text;
                else
                    parts.push(Object.assign({}, block, {kind, text, near: parts.length > 0 || block.near,
                        lead: block.lead.map(one => one.quote ? Object.assign({}, one, {first: one.first && parts.length === 0})
                            : parts.length > 0 ? Object.assign({}, one, {marker: "", checked: null}) : one)}));
            };
            for (const line of block.text.split("\n")) {
                const ending = /^([^`]*:[*_]*) *(`.*)$/.exec(line.trim());
                const code = alone(ending ? ending[2] : line.trim());
                if (ending && code !== null)
                    say("text", ending[1]);
                if (code !== null)
                    say("code", code);
                else
                    say("text", line);
            }
            // An item that is a command alone is the box, with no bullet beside it
            if (parts[0].kind === "code" && block.lead[block.lead.length - 1]?.marker === "•" && block.lead[block.lead.length - 1].checked === null)
                parts[0].lead = parts[0].lead.slice(0, -1);
            return parts;
        };
        return {refs: content.refs, blocks: [].concat(...content.blocks.map(block => block.kind === "text" && block.level === 0 && block.text.includes("`") ? split(block) : [block]))};
    }

    // A row as wide as its table, which learns from it how much room each column wants
    function rowOf(table, line) {
        const found = root.cellsOf(line), columns = table.aligns.length;
        const cells = table.aligns.map((_, i) => i === columns - 1 && columns === root.maxColumns ? found.slice(i).join(" | ") : found[i] ?? "");
        cells.forEach((cell, i) => {
            const shown = cell.replace(/\]\([^()]*\)/g, "").replace(/https?:\/\/(?:www\.)?([^\s\/]+)\S*/gi, "$1").slice(0, 200);
            const longest = (most, one) => one.length > most.length ? one : most;
            table.wants[i] = shown.split(/<br\s*\/?>/i).reduce(longest, table.wants[i]);
            table.words[i] = shown.split(/[\s<>]+/).reduce(longest, table.words[i]);
        });
        return cells;
    }

    // ---- HTML that stands for blocks ----

    readonly property list<string> breaks: ["p", "div", "center", "section", "article", "header", "footer", "figure", "figcaption", "details", "aside", "main", "nav", "dl", "dt", "dd"]
    readonly property list<string> containers: ["ul", "ol", "li", "blockquote", "table", "thead", "tbody", "tfoot", "tr", "td", "th", "caption", "colgroup", "col",
        "h1", "h2", "h3", "h4", "h5", "h6", "summary", "pre", "hr"]
    // The text with its block tags as the Markdown they stand for, and its comments gone, but in code. What shapes a word (<b>, <a>, <br>, <img>) stays for `runs`.
    function withoutHtml(text) {
        if (!/<(?:!--|\/?[a-z])/i.test(text))
            return text;
        const out = [];
        const inside = []; // { tag, add } what each line starts with inside it
        const lists = []; // The next number of each, 0 for bullets
        const missed = {};
        let base = "", at = 0, lineStart = 0, paragraphEnd = -1;
        let flat = false, cell = false, loose = false, row = null;
        const lead = () => base + inside.map(one => one.add).join("");
        const put = to => {
            let words = text.slice(at, to);
            const end = words.lastIndexOf("\n");
            if (end >= 0)
                lineStart = at + end + 1;
            at = to;
            if (flat || cell) {
                words = words.replace(/\n/g, " ");
            } else if (row && words.trim().length === 0) {
                return;
            } else if (inside.length > 0) {
                words = words.replace(/\n[ \t]*/g, "\n" + lead());
            } else if (loose) { // An HTML block goes on to the next empty line, whatever its lines' indent
                const over = /\n[ \t]*\n/.exec(words);
                const mine = over ? words.slice(0, over.index) : words;
                loose = !over;
                words = mine.replace(/\n[ \t]+/g, "\n") + words.slice(mine.length);
            }
            out.push(cell ? words.replace(/\|/g, "\\|") : words);
        };
        const apart = () => {
            out.push(cell || flat ? " " : "\n" + lead() + "\n" + lead());
            loose = true;
        };
        const leave = tag => {
            const depth = inside.map(one => one.tag).lastIndexOf(tag);
            if (depth >= 0)
                inside.length = depth;
        };

        const special = /(`+|~~~+)|<!--|<(\/?)([a-z][a-z0-9]*)(?=[\s\/>])([^<>]*)>/gi;
        for (let found = special.exec(text); found; found = special.exec(text)) {
            put(found.index);
            const from = found.index;
            const name = (found[3] ?? "").toLowerCase(), closing = found[2] === "/";
            const starts = /^[ \t>]*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)?$/.test(text.slice(lineStart, Math.min(from, lineStart + 80))) && from - lineStart < 80;
            if (found[1]) {
                const size = found[1].length;
                let end = -1;
                if (starts && size >= 3) {
                    const over = new RegExp(`\\n[ \\t>]*${found[1][0]}{${size},}[ \\t]*(?=\\n|$)`, "g");
                    over.lastIndex = from;
                    end = over.exec(text) ? over.lastIndex : text.length;
                } else if (found[1][0] === "`") {
                    if (paragraphEnd < from)
                        paragraphEnd = text.indexOf("\n\n", from) < 0 ? text.length : text.indexOf("\n\n", from);
                    const closed = root.codeEnd(text, from + size, size, missed);
                    end = closed >= 0 && closed < paragraphEnd ? closed + size : -1;
                }
                at = end < 0 ? from + size : end;
                const code = text.slice(from, at);
                lineStart = code.includes("\n") ? from + code.lastIndexOf("\n") + 1 : lineStart;
                out.push(cell ? code.replace(/\|/g, "\\|") : code);
            } else if (found[0] === "<!--") {
                const end = missed.comment ? -1 : text.indexOf("-->", from);
                missed.comment = end < 0;
                at = end < 0 ? from + 4 : end + 3;
                if (end < 0)
                    out.push("<!--");
            } else if (!root.breaks.includes(name) && !root.containers.includes(name)) {
                at = from + found[0].length;
                out.push(found[0]);
            } else {
                at = from + found[0].length;
                if (inside.length === 0) { // In a quote or an item of Markdown's own, it stays there
                    const own = /^(?:[ \t]*>)*[ \t]*(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)?/.exec(text.slice(lineStart, Math.min(from, lineStart + 80)))[0];
                    base = own.trim().length > 0 ? own.replace(/[^>\s]/g, " ") : "";
                }
                if (name === "ul" || name === "ol") {
                    if (closing)
                        lists.pop();
                    else
                        lists.push(name === "ol" ? Number(root.attribute(found[4], "start")) || 1 : 0);
                    apart();
                } else if (name === "li") {
                    if (closing || inside[inside.length - 1]?.tag === "li" + lists.length)
                        leave("li" + lists.length);
                    if (!closing && inside.length < 2 * root.maxDepth) {
                        const checked = root.attribute(found[4], "data-checked");
                        const marker = lists[lists.length - 1] > 0 ? `${lists[lists.length - 1]++}. ` : "- ";
                        out.push("\n" + lead() + marker + (checked.length > 0 ? (checked === "true" ? "[x] " : "[ ] ") : ""));
                        inside.push({tag: "li" + lists.length, add: " ".repeat(marker.length)});
                    }
                } else if (name === "blockquote") {
                    apart();
                    if (closing)
                        leave(name);
                    else if (inside.length < 2 * root.maxDepth)
                        inside.push({tag: name, add: "> "});
                    apart();
                } else if (/^h\d$/.test(name) || name === "summary") {
                    flat = false;
                    out.push(closing && name === "summary" ? "</b>" : "");
                    apart();
                    out.push(closing ? "" : name === "summary" ? "<b>" : "#".repeat(Number(name[1])) + " ");
                    flat = !closing;
                } else if (name === "hr") {
                    apart();
                    out.push("---");
                    apart();
                } else if (name === "pre") {
                    if (closing || cell)
                        continue;
                    const over = /<\/pre>/gi;
                    over.lastIndex = at;
                    const end = over.exec(text)?.index ?? text.length;
                    const code = root.decode(text.slice(at, end).replace(/<br\s*\/?>/gi, "\n").replace(/<[^<>]*>/g, "")).replace(/^\n|\n$/g, "");
                    const longest = (code.match(/`+/g) ?? []).reduce((most, run) => Math.max(most, run.length), 2);
                    const lang = /language-([\w+#-]+)/.exec(text.slice(from, Math.min(end, from + 200)))?.[1] ?? "";
                    apart();
                    out.push(["`".repeat(longest + 1) + lang].concat(code.split("\n"), "`".repeat(longest + 1)).join("\n" + lead()));
                    at = end;
                    apart();
                } else if (name === "table") {
                    cell = false;
                    apart();
                    row = closing ? null : {cells: 0, ruled: false};
                } else if (name === "tr" && row) {
                    out.push(closing ? "|" : "\n" + lead());
                    if (closing && !row.ruled && row.cells > 0) {
                        out.push("\n" + lead() + "|" + "---|".repeat(Math.min(row.cells, 100)));
                        row.ruled = true;
                    }
                } else if ((name === "td" || name === "th") && row) {
                    cell = !closing;
                    row.cells += closing || row.ruled ? 0 : 1;
                    out.push(closing ? " " : "| ");
                } else if (root.breaks.includes(name)) {
                    apart();
                }
            }
            special.lastIndex = at;
        }
        put(text.length);
        return out.join("");
    }

    // ---- As one plain text, and whether a text is Markdown at all ----

    // Its words with none of its marks, a line for each block
    function plain(text) {
        const all = root.read(text);
        const words = text => root.runs(text, all.refs, "").map(run => run.text).join("");
        return all.blocks.map(block => {
            const item = block.lead[block.lead.length - 1];
            const marker = item?.marker ? (item.checked ? "✓ " : item.marker + " ") : "";
            return marker + (block.kind === "code" ? block.text : block.kind === "row" ? block.cells.map(words).filter(cell => cell.length > 0).join(" · ") : words(block.text ?? ""));
        }).filter(line => line.trim().length > 0).join("\n");
    }

    readonly property list<var> evidence: [
        /^ {0,3}```/m, // Code
        /^#{2,6} +\S/m, /^# +\S[^\n]*\n[ \t]*\n/m, // A heading: one "#" is a shell's comment unless a line apart follows
        /^[ \t]*[-*+] \[[ xX]\] +\S/m, // A box to tick
        /^[ \t]*\|?[ \t]*:?-{3,}:?[ \t]*\|[-:| \t]*$/m, // The line under a table's heads
        /\[[^\[\]\n]+\]\((?:https?:\/\/|mailto:)[^\s()]+/i, // A link, or a picture
        /(?:^|[\s("'\[:;,.!?-])\*{2,3}[^\s*](?:[^\n*]*[^\s*])?\*{2,3}(?![\w*])/, // **Bold**, not a**b nor src/**/*.py
        /(?:^|[\s("'\[:;,])`[^\s`](?:[^\n`]*[^\s`])?`(?![\w`])/ // `Code`, not `quoted'
    ]
    readonly property var htmlTag: new RegExp("<\\/?(?:a|abbr|acronym|address|area|article|aside|audio|b|base|basefont|bdi|bdo|big|blink|blockquote|body|br|button|canvas|caption|center|"
        + "cite|code|col|colgroup|data|datalist|dd|del|details|dfn|dialog|dir|div|dl|dt|em|embed|fieldset|figcaption|figure|font|footer|form|frame|frameset|h[1-6]|"
        + "head|header|hgroup|hr|html|i|iframe|img|input|ins|kbd|label|legend|li|link|main|map|mark|marquee|menu|meta|meter|nav|nobr|noscript|object|ol|optgroup|"
        + "option|output|p|param|picture|pre|progress|q|rp|rt|ruby|s|samp|script|search|section|select|slot|small|source|span|strike|strong|style|sub|summary|"
        + "sup|svg|table|tbody|td|template|textarea|tfoot|th|thead|time|title|tr|track|tt|u|ul|var|video|wbr)(?:\\s(?:[^<>\"']|\"[^\"]*\"|'[^']*')*)?\\/?>", "i")
    // Whether a text that may be HTML, Markdown or neither is Markdown: only with a pair of marks nobody writes by
    // chance, and never with a tag in it. A lone *, _, # or - is no sign: file names, commands and prices have them.
    function evident(text) {
        const start = text.slice(0, 4000);
        return root.evidence.some(sign => sign.test(start)) && !root.htmlTag.test(text);
    }
}
