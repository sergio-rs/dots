pragma Singleton

import qs.services
import QtQuick
import Quickshell

// What a book or manga asked for says of itself (ReadRequests' rows and copies), in the words its rows, its page and the
// summaries share: only what the library's requests service says, whose codes are docs/library-requests.md's.
Singleton {
    id: root

    readonly property string service: Translation.tr("the library's requests")
    function title(item) {
        return item.volume !== null && item.state !== "asked" ? Translation.tr("%1, volume %2").arg(item.title).arg(item.volume) : item.title; // One somebody asks for is the whole series
    }
    function kind(item) {
        return item?.kind === "manga" ? Translation.tr("Manga") : Translation.tr("Book");
    }
    function count(number) {
        return Translation.number(number, 0);
    }
    function names(list) {
        return list.length < 2 ? list.join("") : Translation.tr("%1 and %2").arg(list.slice(0, -1).join(", ")).arg(list[list.length - 1]);
    }
    function who(item) { // Whose it is, but for the library's owner's own
        return item.by?.length > 0 ? Translation.tr("Asked for by %1").arg(root.names(item.by)) : ({series: Translation.tr("From a series you follow"), lists: Translation.tr("From the monthly lists")})[item.from] ?? "";
    }
    function day(at) {
        return DateTime.clock.date.toDateString() === new Date(at).toDateString() ? Translation.tr("today") : RequestWords.day(at);
    }

    // How it stands: how many go before it is known, and how long they take isn't
    function standing(item) {
        const ahead = item.ahead > 0 ? root.count(item.ahead) : "";
        switch (item.state) {
        case "asked":
            return item.kind === "manga" ? Translation.tr("%1 asked for the whole series").arg(root.names(item.by)) : Translation.tr("%1 asked for it").arg(root.names(item.by));
        case "guest":
            return Translation.tr("%1 asked for it · you can answer once the library has read it").arg(root.names(item.by));
        case "asking":
            return Translation.tr("Just asked for · the library hasn't read it yet");
        case "held":
            return root.takeableWords(item);
        case "new":
            return ahead ? Translation.tr("Waiting · %1 before it").arg(ahead) : item.ahead === 0 ? Translation.tr("Next in the queue") : Translation.tr("Waiting");
        case "downloading":
            return ahead ? Translation.tr("Found · %1 before it").arg(ahead) : RequestWords.joined([Translation.tr("Downloading"),
                item.copy > 0 && item.copies > 0 ? Translation.tr("copy %1 of %2").arg(item.copy).arg(item.copies) : ""]);
        case "approved":
            return ahead ? Translation.tr("Approved · %1 before it").arg(ahead) : Translation.tr("Approved, on its way to the library");
        case "notfound":
            return RequestWords.joined([root.lost(item), item.tried ? Translation.tr("last looked %1").arg(RequestWords.moment(item.tried)) : ""]);
        default: // One newer than the shell
            return "";
        }
    }
    function takeableWords(item) {
        const copies = ReadRequests.takeable(item);
        if (copies.length > 1)
            return Translation.tr("%1 copies to choose from").arg(copies.length);
        const copy = copies[0];
        return copy ? RequestWords.joined([root.reasons(copy)[0] ?? Translation.tr("A copy waits for your yes"), [copy.publisher, copy.size].filter(part => part.length > 0).join(", ")])
            : Translation.tr("None of its copies can be taken");
    }
    function lost(item) {
        return item.copies === 1 ? Translation.tr("The one copy found is no good") : item.copies > 1 ? Translation.tr("%1 copies found, none good").arg(root.count(item.copies)) : Translation.tr("Nobody has it");
    }
    function headline(item) { // Its page's, shorter than its row
        return item.state === "asked" ? Translation.tr("Waiting for your yes") : item.state === "notfound" ? root.lost(item)
            : item.state !== "held" ? root.standing(item) : ReadRequests.takeable(item).length > 0 ? Translation.tr("A copy waits for your yes") : Translation.tr("None of its copies can be taken");
    }

    // What came of an answer: on its way, refused, or taken and not carried out. "" for a row nobody answered
    function answer(item) {
        const hand = ReadRequests.inHand(item);
        if (hand !== null) {
            const said = ({approve: Translation.tr("You said yes"), drop: Translation.tr("You said no"), retry: Translation.tr("To be looked for again")})[hand.act];
            return hand.state === "undoing" ? said : RequestWords.joined([said, hand.state === "sending" ? Translation.tr("sending it…") : Translation.tr("the library hasn't read it yet")]);
        }
        const press = ReadRequests.presses[item?.key];
        if (press)
            return root.failure(press.kind);
        return ({approve: Translation.tr("The library didn't carry out your yes. Look at it again"), drop: Translation.tr("The library didn't carry out your no"),
            retry: Translation.tr("The library didn't look for it again")})[ReadRequests.returned[item?.key]] ?? "";
    }
    function troubled(item) { // Its answer needs a look
        return ReadRequests.inHand(item) === null && root.answer(item).length > 0;
    }
    function failure(kind) {
        return ({invalid: Translation.tr("The library didn't understand the answer"), rejected: Translation.tr("The library doesn't take answers from this computer"),
            mismatch: Translation.tr("The library has somebody else signed in on this computer"), busy: Translation.tr("The library couldn't save it. Try again")})[kind]
            ?? Translation.tr("The library didn't reply, so it may not have arrived");
    }

    // ---- A copy that waits for a yes ----
    function copy(copy) {
        return RequestWords.joined([copy.publisher, [copy.format.toUpperCase(), copy.size].filter(part => part.length > 0).join(" "),
            copy.pages > 0 ? copy.pages === 1 ? Translation.tr("1 page") : Translation.tr("%1 pages").arg(root.count(copy.pages)) : "", copy.px,
            copy.words > 0 ? Translation.tr("%1 words").arg(root.count(copy.words)) : "", copy.translator ? Translation.tr("translated by %1").arg(copy.translator) : "", copy.year]);
    }
    readonly property var tongues: ({en: "English", es: "Spanish", fr: "French", de: "German", it: "Italian", pt: "Portuguese", ja: "Japanese", ko: "Korean", zh: "Chinese"})
    function tongue(code) {
        const [language, place] = String(code).toLowerCase().split(/[-_]/);
        return language === "es" && place && place !== "es" ? RequestWords.languages(["Spanish (Latino)"]) : root.tongues[language] ? RequestWords.languages([root.tongues[language]]) : code;
    }
    // Each code's words, a number of facts in their places. One newer than the shell is said as it came.
    readonly property var held: ({
        locked: Translation.tr("The file is damaged or locked"), damaged: Translation.tr("The file is damaged"), unchecked: Translation.tr("The file couldn't be checked"),
        unreadable: Translation.tr("The file can't be opened"), unconverted: Translation.tr("The file couldn't be converted"), noDownload: Translation.tr("It couldn't be downloaded"),
        copyGone: Translation.tr("Its file is gone: a yes downloads it again"), faults: Translation.tr("The file has faults that can't be repaired safely (%1)"),
        faultsAfter: Translation.tr("The file has faults once its series is written in it"), emptyPage: Translation.tr("A page may have lost its text (%1)"),
        restyled: Translation.tr("A repair changed how it looks"), lostLink: Translation.tr("A link goes nowhere: a note or a chapter may be missing"),
        lostLinks: Translation.tr("%1 links go nowhere: notes or chapters may be missing"), fewWords: Translation.tr("It's very short: %1 words"), fewPages: Translation.tr("It's very short: %1 pages"),
        languageSays: Translation.tr("It says it's in %1, but its text isn't"), notSpain: Translation.tr("Its language is %1, not Spanish from Spain"), language: Translation.tr("It's in %1"),
        notSpanish: Translation.tr("It isn't in Spanish"), languageUnknown: Translation.tr("It isn't clear what language it's in"),
        latinTranslation: Translation.tr("Its translator, %1, is Latin American"), latinEdition: Translation.tr("Its credits are a Latin American edition's"),
        noTranslator: Translation.tr("It doesn't say who translated it"), author: Translation.tr("It's by another author: %1"), book: Translation.tr("It's another book: “%1”"),
        volume: Translation.tr("It's volume %1, not %2"), title: Translation.tr("The copy is called “%1”"), name: Translation.tr("Is it %1? The copy is called “%2”"),
        volumeUnknown: Translation.tr("It isn't clear which volume it is"), noPublisher: Translation.tr("It names no publisher in Spain, only “%1”"),
        noPublisherName: Translation.tr("It doesn't say who published it"), otherPublisher: Translation.tr("Your series is from %1 and this copy from %2"),
        unprovenPublisher: Translation.tr("It's from %1, and your other volumes don't say theirs"), newSeries: Translation.tr("It starts a new series in your library"),
        noComicInfo: Translation.tr("Your other volumes have no series details to copy"), noFolder: Translation.tr("There are no series details to add it with"),
        repacked: Translation.tr("The file was damaged when its details were written in it"), backup: Translation.tr("The copy you have couldn't be backed up, so it wasn't replaced"),
        notInstalled: Translation.tr("It couldn't be added to the library"), changed: Translation.tr("It may not be the file you saw: look at it again"), other: "%1"
    })
    function reason(told) {
        const [code, ...facts] = told;
        if (code === "language" && /^(.?|und|mul|mis|zxx|not set)$/i.test(facts[0] ?? "")) // It names none
            return root.held.notSpanish;
        const said = ["languageSays", "notSpain", "language"].includes(code) ? facts.map(root.tongue) : facts;
        const words = root.held[code];
        return words === undefined ? told.join(" ") : words.replace(/%(\d)/g, (_, at) => said[at - 1] ?? "?"); // In one go: a fact that holds "%2" stays as it is
    }
    function reasons(copy) {
        return copy.reasons.map(root.reason);
    }
    readonly property var missed: ({
        none: Translation.tr("No copy of it has turned up"), damaged: Translation.tr("What turned up was damaged or incomplete"), language: Translation.tr("What turned up was in another language"),
        different: Translation.tr("What turned up was another book or volume"), doubt: Translation.tr("What turned up couldn't be told to be a good edition")
    })
    function why(item) {
        return item.why.map(code => root.missed[code] ?? code);
    }

    // ---- Everything asked for ----
    function coming() {
        return Translation.tr("%1 on the way").arg(root.count(ReadRequests.coming));
    }
    function summary() {
        const lost = ReadRequests.answers.lost.length, needed = ReadRequests.needed;
        return RequestWords.joined([needed === 1 ? Translation.tr("1 needs you") : needed > 0 ? Translation.tr("%1 need you").arg(needed) : "", ReadRequests.coming > 0 ? root.coming() : "",
            lost > 0 ? Translation.tr("%1 not found").arg(lost) : ""]) || Translation.tr("Ask for a book or a manga");
    }
    function way() { // The card's one row on what needs nobody
        const many = ReadRequests.answers.followed.length;
        return RequestWords.joined([many === 1 ? Translation.tr("1 series followed") : many > 0 ? Translation.tr("%1 series followed").arg(many) : "", ReadRequests.coming > 0 ? root.coming() : ""]) || root.summary();
    }
    function late() {
        const checked = ReadRequests.answers.checked;
        return checked ? Translation.tr("The library hasn't looked at its requests since %1").arg(RequestWords.moment(checked)) : Translation.tr("The library hasn't looked at its requests yet");
    }
    function newest(item) { // The library's clock says no zone, so only the day
        return RequestWords.joined([item.kind === "manga" ? item.newest > 0 ? Translation.tr("Volume %1").arg(item.newest) : "" : item.author, item.added ? root.day(item.added) : ""]);
    }
}
