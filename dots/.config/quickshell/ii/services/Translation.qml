pragma Singleton

import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common

// The interface's texts are written in English, in the code: tr() gives a text's translation, or the text itself when
// the language has none. A language is one <code>.json, such as es_ES.json, of { "English text": "its translation" }:
// the shell's own in translations/, and the user's in ~/.config/illogical-impulse/translations/.
// tests/test_translations_lint.py fails while a text has no Spanish, and says what to add.
Singleton {
    id: root

    property var translations: ({})
    property var generatedTranslations: ({})
    property var availableLanguages: []
    property var availableGeneratedLanguages: []
    property var allAvailableLanguages: {
        const combined = new Set(["en_US", ...root.availableLanguages, ...root.availableGeneratedLanguages]);
        return Array.from(combined).sort();
    }
    // The language setting as the pages show it: a language that is gone counts as English, which is what it shows
    readonly property string chosenLanguage: {
        const chosen = Config.options.language.ui;
        return chosen === "auto" || root.allAvailableLanguages.includes(chosen) ? chosen : "en_US";
    }
    property bool isScanning: scanLanguagesProcess.running
    property bool isLoading: false
    property string translationKeepSuffix: "/*keep*/"
    property string translationsDir: Quickshell.shellPath("translations")
    property string generatedTranslationsDir: Directories.shellConfig + "/translations"

    property string languageCode: {
        var configLang = Config?.options.language.ui ?? "auto";

        if (configLang !== "auto")
            return configLang;

        return Qt.locale().name; // The language of the system's messages (LC_ALL, LC_MESSAGES, LANG), never its formats'
    }
    // Whether the language has a file: with none the texts show in English
    readonly property bool translated: Object.keys(root.translations).length + Object.keys(root.generatedTranslations).length > 0
    // The locale whose day and month names are in the language shown: the system's own for dates where it's in that
    // language ("Sept" in British English), else the language's
    readonly property var dateLocale: {
        const shown = root.translated ? root.languageCode : "en_US";
        const system = Qt.locale((Quickshell.env("LC_ALL") || Quickshell.env("LC_TIME") || Quickshell.env("LANG") || "").split(".")[0]);
        return system.name.split("_")[0] === shown.split("_")[0] ? system : Qt.locale(shown);
    }

    TranslationScanner {
        id: scanLanguagesProcess
        translationsDir: root.translationsDir
        onLanguagesScanned: (languages) => {
            root.availableLanguages = [...languages];
        }
    }

    TranslationScanner {
        id: scanGeneratedLanguagesProcess
        translationsDir: root.generatedTranslationsDir
        onLanguagesScanned: (languages) => {
            root.availableGeneratedLanguages = [...languages];
        }
    }

    onLanguageCodeChanged: {
        print("[Translation] Language changed to", root.languageCode);
        translationFileView.languageCode = root.languageCode;
        generatedTranslationFileView.languageCode = root.languageCode;
        translationFileView.reread();
        generatedTranslationFileView.reread();
    }

    TranslationReader {
        id: translationFileView
        translationsDir: root.translationsDir
        languageCode: root.languageCode
        onContentLoaded: (data) => {
            root.translations = data;
            root.isLoading = false;
        }
    }

    TranslationReader {
        id: generatedTranslationFileView
        translationsDir: root.generatedTranslationsDir
        languageCode: root.languageCode
        onContentLoaded: (data) => {
            root.generatedTranslations = data;
            root.isLoading = false;
        }
    }

    // `sense` tells apart two meanings of one English text: tr("Home", "folder") is the file's "Home|folder"
    function tr(text, sense) {
        // Special cases
        if (!text) return "";
        const english = text.toString();
        const key = sense ? `${english}|${sense}` : english;
        if (root.isLoading || (!root?.translations?.hasOwnProperty(key) && !root?.generatedTranslations?.hasOwnProperty(key)))
            return english;
        
        // Normal cases
        var translation = root.translations[key] || root.generatedTranslations[key] || english;
        // print(key, "-> [", root.translations[key], root.generatedTranslations[key], key, "] ->", translation);
        if (translation.endsWith(root.translationKeepSuffix)) {
            translation = translation.substring(0, translation.length - root.translationKeepSuffix.length).trim();
        }
        return translation;
    }
    // A date by a format with names in it, whose order is the language's too: the file has "MMM d" as "d MMM"
    function date(at, format) {
        if (!at)
            return "";
        if (!root.translated)
            return Qt.formatDateTime(at, format);
        const text = root.dateLocale.toString(at, root.tr(format));
        return text.charAt(0).toUpperCase() + text.slice(1); // Spanish names are lower case, and a date starts its line
    }
    // A number with the decimal mark of the language shown, or of the system's formats in English
    function number(value, decimals) {
        return value.toLocaleString(root.translated ? Qt.locale(root.languageCode) : Qt.locale(), "f", decimals);
    }
    // What the shell's own scripts say comes in English with its values already in it, "no answer from nas.local": this
    // finds the text it was made from, "no answer from %1", and gives its translation with those values. What isn't one
    // of the texts, as a server's own words, stays as it came. Only for a script's words: an episode's title or a file's
    // name, which can say the same, never goes through here. A short text that opens with its value counts something
    // ("%1 items"), so that is a number.
    function said(message) {
        if (!message || !root.translated)
            return message ?? "";
        const whole = root.tr(message);
        if (whole !== message)
            return whole;
        let found = null;
        for (const text of Object.keys(root.translations)) {
            const fixed = text.replace(/%\d/g, "");
            if (fixed === text || fixed.length < 6 || fixed.length <= (found?.fixed.length ?? 0))
                continue;
            const values = message.match(new RegExp("^" + text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&").replace(/%\d/g, "([^]+?)") + "$"));
            if (values && !(text.startsWith("%1") && fixed.length < 12 && !/^[\d.,]+$/.test(values[1])))
                found = {text, fixed, values: values.slice(1)};
        }
        if (!found)
            return message;
        const places = found.text.match(/%\d/g);
        return root.tr(found.text).replace(/%\d/g, place => found.values[places.indexOf(place)]);
    }

    component TranslationScanner: Process {
        id: translationScanner
        required property string translationsDir
        signal languagesScanned(var languages)

        command: ["find", translationScanner.translationsDir, "-name", "*.json", "-exec", "basename", "{}", ".json", ";"]
        running: true

        stdout: StdioCollector {
            id: languagesCollector
            onStreamFinished: {
                const output = languagesCollector.text;
                const files = output.split('\n').map(f => f.trim()).filter(Boolean);
                translationScanner.languagesScanned(files);
            }
        }
    }

    component TranslationReader: FileView {
        id: translationReader
        required property string translationsDir
        property string languageCode: root.languageCode
        signal contentLoaded(var data)

        function reread() { // Proper reload in case the file was incorrect before
            translationReader.path = "";
            translationReader.path = `${translationReader.translationsDir}/${translationReader.languageCode}.json`;
            translationReader.reload();
        }
        path: ""
        printErrors: false // Most languages have no file in one of the two folders, or in either: then it's English

        onLoaded: {
            var textContent = "";
            try {
                textContent = text();
                var jsonData = JSON.parse(textContent);
                translationReader.contentLoaded(jsonData);
            } catch (e) {
                console.log("[Translation] Failed to load translations:", e);
                translationReader.contentLoaded({});
            }
        }
        onLoadFailed: error => {
            translationReader.contentLoaded({});
        }
    }
}
