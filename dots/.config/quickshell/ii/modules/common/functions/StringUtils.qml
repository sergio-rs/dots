pragma Singleton
import Quickshell

Singleton {
    id: root

    /**
     * Formats a string according to the args that are passed inc
     * @param { string } str
     * @param  {...any} args
     * @returns { string }
     */
    function format(str, ...args) {
        return str.replace(/{(\d+)}/g, (match, index) => typeof args[index] !== 'undefined' ? args[index] : match);
    }

    /**
     * Returns the domain of the passed in url or null
     * @param { string } url
     * @returns { string| null }
     */
    function getDomain(url) {
        const match = url.match(/^(?:https?:\/\/)?(?:www\.)?([^\/]+)/);
        return match ? match[1] : null;
    }

    /**
     * Returns the base url of the passed in url or null
     * @param { string } url
     * @returns { string | null }
     */
    function getBaseUrl(url) {
        const match = url.match(/^(https?:\/\/[^\/]+)(\/.*)?$/);
        return match ? match[1] : null;
    }

    /**
     * Escapes single quotes in shell commands
     * @param { string } str
     * @returns { string }
     */
    function shellSingleQuoteEscape(str) {
        return String(str)
        // .replace(/\\/g, '\\\\')
        .replace(/'/g, "'\\''");
    }

    /**
     * Returns the original string with backslashes escaped
     * @param { string } str
     * @returns { string }
     */
    function escapeBackslashes(str) {
        return str.replace(/\\/g, '\\\\');
    }

    /**
     * Wraps words to supplied maximum length
     * @param { string | null } str
     * @param { number } maxLen
     * @returns { string }
     */
    function wordWrap(str, maxLen) {
        if (!str)
            return "";
        let words = str.split(" ");
        let lines = [];
        let current = "";
        for (let i = 0; i < words.length; ++i) {
            if ((current + (current.length > 0 ? " " : "") + words[i]).length > maxLen) {
                if (current.length > 0)
                    lines.push(current);
                current = words[i];
            } else {
                current += (current.length > 0 ? " " : "") + words[i];
            }
        }
        if (current.length > 0)
            lines.push(current);
        return lines.join("\n");
    }

    /**
     * Cleans up a music title by removing bracketed and special characters.
     * @param { string } title
     * @returns { string }
     */
    function cleanMusicTitle(title) {
        if (!title)
            return "";
        // Brackets
        title = title.replace(/^ *\([^)]*\) */g, " "); // Round brackets
        title = title.replace(/^ *\[[^\]]*\] */g, " "); // Square brackets
        title = title.replace(/^ *\{[^\}]*\} */g, " "); // Curly brackets
        // Japenis brackets
        title = title.replace(/^ *【[^】]*】/, ""); // Touhou
        title = title.replace(/^ *《[^》]*》/, ""); // ??
        title = title.replace(/^ *「[^」]*」/, ""); // OP/ED thingie
        title = title.replace(/^ *『[^』]*』/, ""); // OP/ED thingie

        return title.trim();
    }

    /**
     * Converts seconds to a friendly time string (e.g. 1:23 or 1:02:03).
     * @param { number } seconds
     * @returns { string }
     */
    function friendlyTimeForSeconds(seconds) {
        if (isNaN(seconds) || seconds < 0)
            return "0:00";
        seconds = Math.floor(seconds);
        const h = Math.floor(seconds / 3600);
        const m = Math.floor((seconds % 3600) / 60);
        const s = seconds % 60;
        if (h > 0) {
            return `${h}:${m.toString().padStart(2, '0')}:${s.toString().padStart(2, '0')}`;
        } else {
            return `${m}:${s.toString().padStart(2, '0')}`;
        }
    }

    /**
     * A text for a place with one line: its line breaks, tabs and runs of spaces as one space.
     * A no-break space stays, for a gap a caller means (a forecast's rain and its temperatures)
     * @param { string } str
     * @returns { string }
     */
    function oneLine(str) {
        return String(str ?? "").replace(/[ \t\n\v\f\r\u2028\u2029]+/g, " ").replace(/^ | $/g, "");
    }

    /**
     * What a screen reader says of a control: its texts that say something, on one line ("Updates, 5")
     * @param { list<string> } parts
     * @returns { string }
     */
    function spoken(parts) {
        return parts.map(part => root.oneLine(part)).filter(part => part.length > 0).join(", ");
    }

    /**
     * A control's name and, where another beside it has the same one, what it is about ("Enable, Quote")
     * @param { string } name
     * @param { string } what
     * @returns { string }
     */
    function about(name, what) {
        return what ? root.spoken([name, what]) : name;
    }

    /**
     * Escapes HTML special characters in a string.
     * @param { string } str
     * @returns { string }
     */
    function escapeHtml(str) {
        if (typeof str !== 'string')
            return str;
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    /**
     * Text to compare without minding case or accents. Each letter stays in its place, so a match found in it is where
     * it is in the text
     * @param { string } str
     * @returns { string }
     */
    function fold(str) {
        return str.toLowerCase().replace(/[^\x00-\x7f]/g, letter => letter.normalize("NFD")[0]);
    }

    /**
     * A link for StyledText (Text.StyledText), the one format whose links follow linkColor: Qt paints Markdown's its own
     * blue. It opens an address as written, entities and all, so what would end the tag is percent-encoded there, not
     * made an entity.
     * @param { string } url
     * @param { string } label
     * @returns { string }
     */
    function link(url, label) {
        return `<a href="${url.replace(/["<>]/g, encodeURIComponent)}">${root.escapeHtml(label)}</a>`;
    }

    /**
     * Cleans a cliphist entry by removing its ID (a number, or a pin's) and tab.
     * @param { string } str
     * @returns { string }
     */
    function cleanCliphistEntry(str: string): string {
        return str.replace(/^\w+\t/, "");
    }

    /**
     * Removes the given prefix from the string if present.
     * @param { string } str
     * @param { string } prefix
     * @returns { string }
     */
    function cleanPrefix(str, prefix) {
        if (str.startsWith(prefix)) {
            return str.slice(prefix.length);
        }
        return str;
    }

    /**
     * Removes the first matching prefix from the string if present.
     * @param { string } str
     * @param { string[] } prefixes
     * @returns { string }
     */
    function cleanOnePrefix(str, prefixes) {
        for (let i = 0; i < prefixes.length; ++i) {
            if (str.startsWith(prefixes[i])) {
                return str.slice(prefixes[i].length);
            }
        }
        return str;
    }

    function toTitleCase(str) {
        // Replace "-" and "_" with space, then capitalize each word
        return str.replace(/[-_]/g, " ").replace(
            /\w\S*/g,
            function(txt) {
            return txt.charAt(0).toUpperCase() + txt.substr(1).toLowerCase();
            }
        );
    }

    // Whether a settings file's text is a JSON object, as strictly as Quickshell's JsonAdapter reads it: no space but JSON's
    // own around it, and no bytes that aren't UTF-8, which come here as U+FFFD. An empty file has nothing to lose, so it
    // counts as one
    function isJson(text) {
        if (/^[ \t\r\n]*$/.test(text))
            return true;
        try {
            const read = JSON.parse(text);
            const numbers = text.replace(/"(?:[^"\\]|\\.)*"/g, '""').match(/[-+.\d][-+.\deE]*/g) ?? [];
            if (!numbers.every(number => /^-?(0|[1-9]\d*)(\.\d+)?([eE][-+]?\d+)?$/.test(number)))
                return false; // QML's parser takes 1. and .2
            return read !== null && typeof read === "object" && !Array.isArray(read) && !text.includes("\uFFFD");
        } catch (e) {
            return false;
        }
    }
}
