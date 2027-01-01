pragma Singleton
import Quickshell

// What yay and pacman print as an upgrade goes, read a line at a time into where it is: read(step, line) gives the next
// step, or the same one when the line says nothing. A step is
//   kind      starting, downloading, preparing (an AUR package fetched or built), installing, removing or finishing
//   name      the package it is on
//   done, total   how many of the transaction's, where counted: the repos' packages are one transaction, the AUR's another
//   making    the AUR package makepkg is on, which goes on being it while what that needs is installed
//   changed   the packages that are in, or replaced by another, over every transaction
//   troubles  what went wrong, in order: { kind, name, other, final }. One that isn't final may have got over it
//             (another mirror had the file) and only names what a final one leaves out.
// The texts are pacman's, makepkg's, yay's and pkexec's own, in English (scripts/updates/apply.sh asks for it).
Singleton {
    id: root
    readonly property var start: ({ kind: "starting", job: "", name: "", making: "", done: 0, total: 0, batch: 0, changed: [], troubles: [] })

    // The kinds SystemUpdates.whyText puts in words
    readonly property var clues: [
        [/^error: failed retrieving file '(?!\S*\.db(?:\.sig)?')(.+?)(?:-[^-]+-[^-]+-[^-]+\.pkg\.tar[^']*)?' from /, "download", false],
        [/^error: .*\(failed to retrieve some files\)/, "download", true],
        [/^error: failed to synchronize all databases/, "download", true],
        [/^==> ERROR: Failure while downloading /, "download", true],
        [/^:: \(\d+\/\d+\) Failed to download PKGBUILD: (\S+)/, "download", true],
        [/^(\S+): \/\S+ exists in filesystem/, "files", true],
        [/^error: .*\(conflicting files\)/, "files", true],
        [/^:: (\S+)-[^-\s]+-[^-\s]+ and (\S+)-[^-\s]+-[^-\s]+ are in conflict/, "conflict", false],
        [/^error: .*\(conflicting dependencies\)/, "conflict", true],
        [/^error: unresolvable package conflicts detected/, "conflict", true],
        [/^:: (?:installing|removing) (\S+) .*breaks dependency .* required by (\S+)/, "depends", false],
        [/^error: .*\(could not satisfy dependencies\)/, "depends", true],
        [/^==> ERROR: Could not resolve all dependencies/, "depends", true],
        [/^error: (\S+): (?:signature from|missing required signature)/, "signature", false],
        [/^error: .*\(invalid or corrupted (?:package|database) \(PGP signature\)\)/, "signature", true],
        [/^==> ERROR: One or more PGP signatures could not be verified/, "signature", true],
        [/^error: .*\(invalid or corrupted package(?: \(checksum\))?\)/, "corrupt", true],
        [/^==> ERROR: One or more files did not pass the validity check/, "corrupt", true],
        [/^error: (?:Partition \S+ too full|not enough free disk space)/, "space", true],
        [/\bNo space left on device\)?$/, "space", true],
        [/^error: .*\(unable to lock database\)/, "locked", true],
        [/^==> ERROR: A failure occurred in \w+\(\)/, "build", true],
        [/^Error executing command as another user: Not authorized/, "refused", true],
        [/^error: (\S+) needs (\S+) from the other updates$/, "others", true], // This and the next two are apply.sh's, of one package alone
        [/^error: (\S+) is not in the AUR$/, "gone", true],
        [/^error: the AUR didn't answer$/, "download", true],
        [/^ -> No AUR package found for .*\(required by *: *([^,\s)]+)/, "depends", true]
    ]
    readonly property var hint: /^(?:error: |==> ERROR: |:: |Error executing | -> No AUR package found for )|exists in filesystem|No space left on device\)?$/

    function read(step, raw) {
        const line = raw.replace(/\x1b\[[0-9;]*m/g, "").replace(/^\n+/, ""); // SplitParser leaves an empty line on the next one
        const go = (kind, name) => {
            const job = kind === "removing" ? "installing" : kind; // One transaction's packages count together
            const counted = job === "downloading" || job === "installing";
            return Object.assign({}, step, {
                kind, name, job,
                done: counted ? Math.min((step.job === job ? step.done : 0) + (name ? 1 : 0), step.batch) : 0,
                total: counted ? step.batch : 0,
                changed: root.changed(step) // The one it was on is in, now that it goes on to something else
            });
        };
        const found = pattern => line.match(pattern)?.[1];
        const size = found(/^Packages? \((\d+)\)/);
        if (size)
            return Object.assign({}, step, { batch: Number(size) });
        const making = found(/^==> Making package: (\S+)/);
        if (making)
            return Object.assign(go("preparing", making), { making });
        if (line === ":: Synchronizing package databases...")
            return go("starting", "");
        if (line === ":: Retrieving packages...")
            return go("downloading", "");
        const fetching = step.kind === "downloading" ? found(/^ (\S+) downloading\.\.\.$/) : undefined; // The databases' own come before it
        if (fetching)
            return go("downloading", fetching);
        const changing = found(/^(?:upgrading|installing|reinstalling|downgrading) (\S+)\.\.\.$/);
        if (changing)
            return go("installing", changing);
        const removing = found(/^removing (\S+)\.\.\.$/);
        if (removing)
            return go("removing", removing);
        if (line === ":: Running post-transaction hooks...")
            return go("finishing", "");
        if (line.includes("Failed to install layer, rolling up to next layer")) // yay tries what failed again with its next step
            return Object.assign({}, step, { troubles: [] });
        return root.hint.test(line) ? root.trouble(step, line) : step;
    }

    // The packages in once the one it is on is: for a step that goes on, or an upgrade that ended well
    function changed(step) {
        return ["installing", "removing"].includes(step.kind) && !step.changed.includes(step.name) ? step.changed.concat(step.name) : step.changed;
    }

    function trouble(step, line) {
        for (const [pattern, kind, final] of root.clues) {
            const found = line.match(pattern);
            if (found) // makepkg names no package: it is the one being made
                return Object.assign({}, step, { troubles: step.troubles.concat({ kind, final, name: found[1] ?? (line.startsWith("==>") ? step.making : ""), other: found[2] ?? "" }) });
        }
        return step;
    }

    // Why an upgrade that failed did: a full disk, which brings the rest with it, what apply.sh made of it, or the first thing it couldn't get over, with the package said beside it, before (a
    // file no mirror had) or after (the one whose files clash). { kind: "" } when the log doesn't tell
    function why(step) {
        const sure = step.troubles.findIndex(trouble => ["space", "others"].includes(trouble.kind));
        const at = sure >= 0 ? sure : step.troubles.findIndex(trouble => trouble.final);
        if (at < 0)
            return { kind: "", name: "", other: "" };
        const kind = step.troubles[at].kind;
        const names = trouble => trouble.kind === kind && trouble.name.length > 0;
        const named = step.troubles.slice(0, at + 1).reverse().find(names) ?? step.troubles.slice(at).find(names);
        return { kind, name: named?.name ?? "", other: named?.other ?? "" };
    }
}
