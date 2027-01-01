pragma ComponentBehavior: Bound
pragma Singleton
import qs.modules.common
import qs.modules.common.utils
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.services
import QtQuick
import QtQuick.Controls
import Qt.labs.synchronizer
import Quickshell

Singleton {
    id: root

    enum Action {
        Copy,
        Edit,
        Search,
        CharRecognition,
        Record,
        RecordWithSound
    }

    property string imageSearchEngineBaseUrl: Config.options.search.imageSearch.imageSearchEngineBaseUrl
    property string fileUploadApiEndpoint: "https://uguu.se/upload" // dead (NXDOMAIN); only non-Lens engines still use it
    readonly property string lensSearchScriptPath: FileUtils.trimFileProtocol(`${Directories.scriptPath}/images/lens-search.sh`)

    // The area is in the picture's pixels, or for a recording in the layout's points. The picture is deleted after
    function getCommand(x, y, width, height, screenshotPath, action, saveDir = "") {
        const quote = text => `'${StringUtils.shellSingleQuoteEscape(text)}'`;
        const picture = quote(screenshotPath);
        const crop = `magick ${picture} -crop ${width}x${height}+${x}+${y} +repage`;
        const cropInPlace = `${crop} png:${picture}`;
        // What doesn't work out says so
        const run = (steps, app, title, body) => ["bash", "-c", `set -o pipefail; { ${steps}; } `
            + `|| notify-send -a ${quote(app)} ${quote(title)} ${quote(body)}; rm -f ${picture}`];
        switch (action) {
            case ScreenshotAction.Action.Copy: {
                // One at a time, in the order they were taken, as the clipboard keeps the last: a large area takes longer
                // than a small one. wl-copy stays behind with what it copied, without the lock
                const inTurn = `taken=$(date '+%Y-%m-%d_%H.%M.%S'); exec 9> ${quote(`${Directories.screenshotTemp}/copying`)}; flock 9`;
                const copy = `wl-copy < ${picture} 9>&-`;
                const save = saveDir === "" ? "true" : `mkdir -p ${quote(saveDir)} && { `
                    + `name=${quote(saveDir)}/screenshot-$taken; file="$name.png"; `
                    + `for ((n = 2; ; n++)); do [ -e "$file" ] || break; file="\${name}_$n.png"; done; ` // Another in the same second
                    + `cp ${picture} "$file" || { rm -f "$file"; false; }; }`;
                return run(`${inTurn}; ${cropInPlace} && { ${copy}; copied=$?; ${save} && [ $copied = 0 ]; }`,
                    Translation.tr("Screenshot"), Translation.tr("Screenshot failed"), Translation.tr("Could not copy or save the area"));
            }
            case ScreenshotAction.Action.Edit: {
                // Copying or saving closes it, through wl-copy as its own copy goes with its window. Saved where Copy saves, or
                // in Pictures while that has no folder; a % in the folder's name isn't one of the date's
                const folder = saveDir || FileUtils.trimFileProtocol(Directories.pictures);
                return run(`mkdir -p ${quote(folder)}; `
                    + `${crop} png:- | satty --filename - --copy-command wl-copy --early-exit all --resize smart --floating-hack`
                    + ` --output-filename ${quote(`${folder.replace(/%/g, "%%")}/screenshot-%Y-%m-%d_%H.%M.%S.png`)}`,
                    Translation.tr("Screenshot"), Translation.tr("Screenshot failed"), Translation.tr("Could not open the area to edit it"));
            }
            case ScreenshotAction.Action.Search:
                if (root.imageSearchEngineBaseUrl.includes("lens.google.com")) {
                    // uguu.se, the upload host for uploadbyurl, is gone (NXDOMAIN, 2026-12), so
                    // Lens opened with no image. lens-search.sh has the browser post the crop to
                    // Lens itself (a curl upload opens without the picture); no third-party host
                    // sees the image. The crop is passed by path and deleted right after.
                    return run(`${cropInPlace} && bash ${quote(root.lensSearchScriptPath)} ${picture}`,
                        "Google Lens", Translation.tr("Image search failed"), Translation.tr("Could not prepare the screenshot for Google Lens"));
                }
                return run(`${cropInPlace} && url=$(curl -sfF files[]=@${picture} ${root.fileUploadApiEndpoint} | jq -er '.files[0].url') `
                    + `&& xdg-open ${quote(root.imageSearchEngineBaseUrl)}"$url"`,
                    Translation.tr("Screenshot"), Translation.tr("Image search failed"), Translation.tr("Could not upload the area"));
            case ScreenshotAction.Action.CharRecognition:
                return run(`${cropInPlace} && tesseract ${picture} stdout -l $(tesseract --list-langs | awk 'NR>1{print $1}' | tr '\\n' '+' | sed 's/\\+$/\\n/') | wl-copy`,
                    Translation.tr("Screenshot"), Translation.tr("Text recognition failed"), Translation.tr("Could not copy the text of the area"));
            case ScreenshotAction.Action.Record:
                return ["bash", "-c", `${Directories.recordScriptPath} --region '${x},${y} ${width}x${height}'`];
            case ScreenshotAction.Action.RecordWithSound:
                return ["bash", "-c", `${Directories.recordScriptPath} --region '${x},${y} ${width}x${height}' --sound`];
            default:
                console.warn("[Region Selector] Unknown snip action, skipping snip.");
                return;
        }
    }
}
