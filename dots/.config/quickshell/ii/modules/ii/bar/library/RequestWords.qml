pragma Singleton

import qs.services
import QtQuick
import Quickshell

// What a film or series asked for says of itself (WatchRequests' items, steps and episodes), in the words its rows, its
// page and the summaries share. Only what the servers record: why nobody has a copy, none of them says.
Singleton {
    id: root

    function joined(parts) {
        return parts.filter(part => (part ?? "").length > 0).join(" · ");
    }
    function near(date) { // Told without its year
        return Math.abs(date - DateTime.clock.date) < 300 * 24 * 3600000;
    }
    function day(at) { // A day to come, or gone by, inside a line: Translation.date's capital is for the start of one
        const date = new Date(at);
        return Translation.dateLocale.toString(date, Translation.tr(root.near(date) ? "ddd d MMM" : "MMM d, yyyy"));
    }
    function moment(at) {
        const date = new Date(at);
        return root.near(date) ? DateTime.momentWords(date, DateTime.clock.date) : root.day(at);
    }
    function percent(share) {
        return `${Math.floor(share * 100)} %`;
    }
    function app(item) {
        return item.app === "radarr" ? "Radarr" : "Sonarr";
    }

    function source(key) { // Whose an item is, by its key: a request Seerr's, what nobody asked for its server's
        return ({sonarr: "Sonarr", radarr: "Radarr", seerr: "Seerr"})[WatchRequests.owner(key)];
    }

    // "Season 3", "Seasons 1 to 4", "Seasons 1, 3", with the specials (Sonarr's season 0) by their name
    function seasons(numbers) {
        const own = numbers.filter(number => number > 0);
        const run = own.length > 2 && own[own.length - 1] - own[0] === own.length - 1;
        return root.joined([own.length === 0 ? "" : own.length === 1 ? Translation.tr("Season %1").arg(own[0])
            : run ? Translation.tr("Seasons %1 to %2").arg(own[0]).arg(own[own.length - 1]) : Translation.tr("Seasons %1").arg(own.join(", ")),
            numbers.includes(0) ? Translation.tr("Specials") : ""]);
    }
    // Two series of one name are told apart by their year
    function title(item) {
        const twin = WatchRequests.items.some(other => other.title === item.title && (other.app !== item.app || other.tmdbId !== item.tmdbId));
        return twin && item.year.length > 0 ? `${item.title} (${item.year})` : item.title;
    }
    function kind(item) {
        return item.kind === "tv" ? Translation.tr("Series") : Translation.tr("Film");
    }

    // The language names Sonarr and Radarr give, in the shell's
    readonly property var languageNames: ({
        "English": Translation.tr("English"), "Spanish": Translation.tr("Spanish"), "Spanish (Latino)": Translation.tr("Latin American Spanish"),
        "French": Translation.tr("French"), "German": Translation.tr("German"), "Italian": Translation.tr("Italian"),
        "Portuguese": Translation.tr("Portuguese"), "Japanese": Translation.tr("Japanese"), "Korean": Translation.tr("Korean"), "Chinese": Translation.tr("Chinese")
    })
    function languages(names) {
        return (names ?? []).map(name => root.languageNames[name] ?? name).join(", ");
    }
    function size(bytes) {
        return !(bytes > 0) ? "" : bytes >= 1e9 ? `${Translation.number(bytes / 1e9, 1)} GB` : `${Math.max(1, Math.round(bytes / 1e6))} MB`;
    }
    function copy(entry) { // A file's quality and languages
        return root.joined([].concat(entry.quality ?? []).concat(root.languages(entry.languages)));
    }

    // A download on its way, or what stopped it
    function download(item) {
        const now = item.download;
        const said = Translation.said(now.error);
        switch (now.state) {
        case "failed":
            return said.length > 0 ? Translation.tr("The download failed: %1").arg(said) : Translation.tr("The download failed");
        case "warning":
            return said.length > 0 ? Translation.tr("The download needs a look: %1").arg(said) : Translation.tr("The download needs a look");
        case "importing":
            return Translation.tr("Downloaded, going into the library");
        case "paused":
            return Translation.tr("Download paused");
        case "queued":
            return Translation.tr("Waiting to download");
        default:
            const minutes = Math.ceil((now.eta ?? 0) / 60);
            return root.joined([Translation.tr("Downloading"), root.percent(now.progress), minutes < 1 ? "" : minutes === 1 ? Translation.tr("1 min left")
                : minutes < 120 ? Translation.tr("%1 min left").arg(minutes) : Translation.tr("%1 h left").arg(Math.round(minutes / 60))]);
        }
    }
    function here(item) { // How many of a series' episodes are in, once some are
        return item.kind !== "tv" || item.total === 0 ? "" : item.total === 1 ? (item.here === 1 ? Translation.tr("1 episode in") : Translation.tr("The one episode isn't in"))
            : Translation.tr("%1 of %2 episodes in").arg(item.here).arg(item.total);
    }
    function looked(at) {
        return at.length === 0 ? Translation.tr("not looked for yet") : Translation.tr("last looked %1").arg(root.moment(at));
    }
    function coming(item) { // When what isn't out yet comes
        if (item.next.length === 0)
            return item.kind === "tv" ? Translation.tr("No air date yet") : Translation.tr("No release date yet");
        if (item.kind === "tv")
            return (item.here > 0 || item.missing > 0 ? Translation.tr("next episode %1") : Translation.tr("Starts %1")).arg(root.day(item.next));
        return ({digital: Translation.tr("Out %1"), disc: Translation.tr("Out on disc %1")}[item.nextHow] ?? Translation.tr("Expected %1")).arg(root.day(item.next));
    }

    // How an item stands, in a line: a row's, under its title
    function standing(item) {
        const inside = item.here > 0 ? root.here(item) : "";
        switch (WatchRequests.standing(item)) {
        case "pending":
            return root.joined([item.year, root.kind(item), root.seasons(item.seasons)]);
        case "approved":
            return item.fourK === "partial" ? Translation.tr("Partly here, in 4K") : item.fourK ? Translation.tr("Approved, in 4K")
                : Translation.tr("Approved, on its way to %1").arg(root.app(item));
        case "declined":
            return Translation.tr("Declined");
        case "unsent":
            return Translation.tr("Seerr couldn't send it to %1").arg(root.app(item));
        case "gone":
            return Translation.tr("No longer in %1").arg(root.app(item));
        case "failed":
        case "stuck":
        case "downloading":
            return root.joined([inside, root.download(item)]);
        case "airing":
            return root.joined([inside, root.coming(item)]);
        case "missing":
            return item.kind === "tv" ? root.joined([inside, root.missing(item.missing), root.looked(item.looked)])
                : root.joined([Translation.tr("No copy yet"), root.looked(item.looked)]);
        case "unaired":
            return root.coming(item);
        case "unmonitored":
            return Translation.tr("%1 isn't watching for it").arg(root.app(item));
        case "partial":
            return root.joined([inside, Translation.tr("%1 isn't watching for the rest").arg(root.app(item))]);
        case "complete":
            return root.joined([item.at.length > 0 ? root.moment(item.at) : "", item.kind === "tv" ? root.here(item) : "", item.fourK ? Translation.tr("In 4K") : root.copy(item)]);
        default:
            return Translation.tr("Can't reach %1").arg(root.app(item));
        }
    }
    // What a search is doing or found (WatchRequests.looks), `busy` while it's followed; "" with none
    function look(item, look, busy) {
        return ({failed: Translation.tr("Couldn't look: %1").arg(Translation.said(look?.error ?? "")), looking: busy,
            none: item?.missing > 0 && item.download === null ? Translation.tr("%1 has just looked and found no copy").arg(root.app(item)) : "",
            slow: Translation.tr("%1 was still looking after 3 minutes").arg(root.app(item))})[look?.state] ?? "";
    }
    function missing(count) {
        return count === 1 ? Translation.tr("1 episode missing") : Translation.tr("%1 episodes missing").arg(count);
    }

    // The page's own first line
    function headline(item) {
        const state = WatchRequests.standing(item);
        if (["pending", "approved", "declined"].includes(state) || item.kind === "movie" || item.total === 0)
            return ({pending: Translation.tr("Waiting for your yes"), approved: Translation.tr("Approved"), declined: Translation.tr("Declined"),
                unsent: Translation.tr("Not sent"), gone: Translation.tr("No longer there"), failed: Translation.tr("The download failed"),
                stuck: Translation.tr("The download needs a look"), downloading: Translation.tr("On the way"), complete: Translation.tr("Here"),
                missing: Translation.tr("Not here yet"), unaired: Translation.tr("Not out yet"), unmonitored: Translation.tr("Not here"),
                unknown: Translation.tr("Can't reach %1").arg(root.app(item))})[state] ?? "";
        return root.here(item);
    }

    // The summary: how many wait, are on their way and aren't here
    function summary(waiting) {
        const groups = WatchRequests.groups;
        const said = root.joined([groups.coming.length > 0 ? Translation.tr("%1 on the way").arg(groups.coming.length) : "",
            groups.missing.length > 0 ? Translation.tr("%1 not here yet").arg(groups.missing.length) : "",
            waiting && groups.waiting.length > 0 ? Translation.tr("%1 waiting for you").arg(groups.waiting.length) : ""]);
        return said.length > 0 ? said : groups.arrived.length > 0 ? Translation.tr("Everything asked for is here") : Translation.tr("Ask for a film or series");
    }

    // The steps of a request's page as StepList takes them, what it lacks now the last
    function who(step) {
        return step.itself ? Translation.tr("By itself") : step.you ? Translation.tr("By you") : step.by ? Translation.tr("By %1").arg(step.by) : "";
    }
    function episodeNumbers(pairs, seasons) { // "Episodes 1 to 6", by season where there are several
        const bySeason = {};
        for (const [season, number] of pairs ?? [])
            (bySeason[season] = bySeason[season] ?? []).push(number);
        return Object.keys(bySeason).map(season => {
            const runs = [];
            for (const number of bySeason[season]) {
                const last = runs[runs.length - 1];
                if (last && number === last[1] + 1)
                    last[1] = number;
                else
                    runs.push([number, number]);
            }
            const episodes = (bySeason[season].length === 1 ? Translation.tr("Episode %1") : Translation.tr("Episodes %1")).arg(runs.map(run => run[0] === run[1] ? String(run[0]) : `${run[0]}–${run[1]}`).join(", "));
            return seasons.length > 1 ? root.joined([root.seasons([Number(season)]), episodes]) : episodes;
        }).join("; ");
    }
    function step(item, step) {
        const count = (step.episodes ?? []).length;
        const what = item.kind === "tv" ? root.episodeNumbers(step.episodes, item.seasons) : "";
        const app = root.app(item);
        const say = ({
            asked: () => [Translation.tr("Asked for"), root.who(step)],
            approved: () => [Translation.tr("Approved"), root.who(step)],
            declined: () => [Translation.tr("Declined"), root.who(step)],
            unsent: () => [Translation.tr("Seerr couldn't send it to %1").arg(app), ""],
            added: () => [Translation.tr("Added to %1").arg(app), ""],
            found: () => [step.copies > 1 ? Translation.tr("%1 copies found").arg(step.copies) : Translation.tr("Copy found"), root.joined([what, root.copy(step), root.size(step.size)])],
            arrived: () => [count === 0 ? Translation.tr("Arrived") : count === 1 ? Translation.tr("1 episode arrived") : Translation.tr("%1 episodes arrived").arg(count),
                root.joined([what, root.copy(step), root.size(step.size)])],
            failed: () => [step.copies > 1 ? Translation.tr("%1 downloads failed").arg(step.copies) : Translation.tr("The download failed"), root.joined([what, step.why])],
            removed: () => [step.copies > 1 ? Translation.tr("%1 files deleted").arg(step.copies) : Translation.tr("Its file was deleted"), what],
            watchable: () => [item.kind === "tv" ? (step.count === 1 ? Translation.tr("1 episode in Jellyfin") : Translation.tr("%1 episodes in Jellyfin").arg(step.count)) : Translation.tr("In Jellyfin"), ""]
        })[step.kind];
        const [title, detail] = say ? say() : [step.kind, ""];
        return {title, detail, at: step.at ? root.moment(step.at) : "", open: false, tone: step.kind === "failed" ? "error" : ""};
    }
    function now(item) { // null once nothing is left to come
        const state = WatchRequests.standing(item);
        if (state === "approved" && item.fourK) // Seerr says no more of it
            return null;
        const looked = item.looked.length > 0 ? root.looked(item.looked) : "";
        const next = item.kind === "tv" && item.next.length > 0 ? Translation.tr("Next episode %1").arg(root.day(item.next)) : "";
        const say = ({
            pending: () => [Translation.tr("Waiting for your yes"), "", ""],
            approved: () => [Translation.tr("On its way to %1").arg(root.app(item)), "", ""],
            gone: () => [Translation.tr("No longer in %1").arg(root.app(item)), "", ""],
            failed: () => [root.download(item), "", ""],
            stuck: () => [root.download(item), "", ""],
            downloading: () => [root.download(item), "", ""],
            missing: () => [item.kind === "tv" ? root.missing(item.missing) : Translation.tr("No copy yet"),
                root.joined([item.looked.length > 0 ? "" : Translation.tr("Not looked for yet"), next]), looked],
            airing: () => [Translation.tr("The rest hasn't aired yet"), next || Translation.tr("No air date yet"), ""],
            unaired: () => [Translation.tr("Not out yet"), root.coming(item), ""],
            unmonitored: () => [Translation.tr("%1 isn't watching for it").arg(root.app(item)), "", ""],
            partial: () => [Translation.tr("%1 isn't watching for the rest").arg(root.app(item)), "", ""]
        })[state];
        if (!say)
            return null;
        const [title, detail, at] = say();
        return {title, detail, at, open: true, tone: ["failed", "unsent"].includes(state) ? "error" : ["stuck", "missing", "gone"].includes(state) ? "warning" : ""};
    }
    function steps(item, told) {
        return told.map(step => root.step(item, step)).concat(root.now(item) ?? []);
    }

    function episode(row) {
        switch (row.state) {
        case "here":
            return root.copy(row) || Translation.tr("Here");
        case "coming":
            return row.progress > 0 ? root.joined([Translation.tr("Downloading"), root.percent(row.progress)]) : Translation.tr("On the way");
        case "missing":
            return root.joined([Translation.tr("No copy yet"), root.looked(row.looked)]);
        case "unaired":
            return row.airs ? Translation.tr("Airs %1").arg(root.day(row.airs)) : Translation.tr("No air date yet");
        default:
            return Translation.tr("Sonarr isn't watching for it");
        }
    }
}
