pragma Singleton
pragma ComponentBehavior: Bound
import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common.functions

/**
 * The fork's own settings, apart from end-4's Config: its bar widgets and services, and the few
 * shell-wide options it adds. They live in ~/.config/illogical-impulse/fork.json, read and written
 * the way Config reads and writes config.json, so end-4's Config.qml stays as upstream has it.
 */
Singleton {
    id: root
    property string filePath: `${Directories.shellConfig}/fork.json`
    property alias options: adapter
    property bool ready: false
    property bool mistaken: false // As Config's
    // What Hyprland reads off the file as it loads its config (hypr/custom/general.lua), as last seen in the file
    property string hyprlandRead
    function readByHyprland() {
        return [adapter.appearance.motionScheme, adapter.keyboardLayout].join();
    }

    // What to run for an app of the homeserver's that isn't set up: its address first, then its key (modules/*.toml's names)
    function setUp(app) {
        const [address, name, key] = ({
            "Uptime Kuma": [adapter.bar.homeserver.statusUrl, "server.status-", "url"],
            "Beszel": [adapter.bar.homeserver.beszelUrl, "server.beszel-", "password"],
            "Kavita": [adapter.library.kavitaUrl, "read.", "token"],
            "Jellyfin": [adapter.bar.jellyfin.url, "watch.", "token"],
            "Seerr": [adapter.bar.jellyfin.seerrUrl, "watch.seerr-", "token"],
            "Immich": [adapter.library.immichUrl, "photos.", "token"],
            "Paperless": [adapter.library.paperlessUrl, "documents.", "token"],
            "Vikunja": [adapter.todo.vikunja.baseUrl, "tasks.", "token"],
            "Sonarr": [adapter.bar.downloads.sonarrUrl, "downloads.sonarr-", "token"],
            "Radarr": [adapter.bar.downloads.radarrUrl, "downloads.radarr-", "token"],
            "Decypharr": [adapter.bar.downloads.decypharrUrl, "downloads.decypharr-", "login"]
        })[app];
        return `bin/dots config set ${name}${address.length === 0 ? "url <address>" : key + " -"}`;
    }

    Timer {
        id: fileReloadTimer
        interval: 50
        onTriggered: fileView.reload()
    }

    Timer {
        id: fileWriteTimer
        interval: 50
        onTriggered: {
            if (!root.ready || root.mistaken) // Not read, or not yet: the defaults would go over what it says
                return;
            onDisk.reload();
            if (!StringUtils.isJson(onDisk.text())) // Saved with a mistake a moment ago, and about to be read
                return;
            fileView.writeAdapter();
            // Hyprland reads them only as it loads its config, so it reloads once a new one is on disk.
            if (root.readByHyprland() !== root.hyprlandRead) {
                root.hyprlandRead = root.readByHyprland();
                Quickshell.execDetached(["hyprctl", "reload"]);
            }
        }
    }

    // Writes now what waits to be written
    function save() {
        if (!fileWriteTimer.running)
            return;
        fileWriteTimer.stop();
        fileWriteTimer.triggered();
    }

    FileView {
        id: onDisk
        path: root.filePath
        preload: false
        blockAllReads: true
        printErrors: false
    }

    FileView {
        id: fileView
        path: root.filePath
        watchChanges: true
        // Written at once, as Config is: an async write loads what it wrote back into the adapter.
        blockWrites: true
        onFileChanged: fileReloadTimer.restart()
        onAdapterUpdated: fileWriteTimer.restart()
        onLoaded: {
            root.mistaken = !StringUtils.isJson(fileView.text());
            root.hyprlandRead = root.readByHyprland();
            root.ready = true;
        }
        onLoadFailed: error => {
            if (error == FileViewError.FileNotFound) {
                writeAdapter();
            }
        }

        JsonAdapter {
            id: adapter

            // The modules (bin/dots, modules/*.toml) with no settings of their own: whether bin/dots installs them. Only
            // keepAwake changes the shell, its toggles hidden and nothing held while it's off (Idle).
            property JsonObject modules: JsonObject {
                property bool terminal: true
                property bool appsLook: true
                property bool videoPlayer: true
                property bool keepAwake: true
                property bool memory: true
                property bool updatesPassword: false
            }

            // "layout" or "layout:variant", as XKB names them; hypr/custom/general.lua reads it straight off this file
            property string keyboardLayout: "us:altgr-intl"

            property JsonObject appearance: JsonObject {
                property bool reducedMotion: false // Things appear at once, and pulses hold still, whatever the system says
                property bool motionFromSystem: true // Without reducedMotion, the system's own preference says (SystemMotion)
                property bool shrinkOnPress: false // A button's shape pulls in a little while held, besides darkening; its label stays
                // How Hyprland moves windows and the shell's panels (hypr/custom/general.lua, which reads it straight
                // off this file): "expressive" (what comes in or moves passes its place by 2.5% and settles),
                // "standard" (the same, nothing passing its place) or "calm" (the fork's short ease-out until Dec 2026).
                property string motionScheme: "expressive"
            }

            property JsonObject clipboard: JsonObject {
                // A copied link's picture, title and author beside it, asked of its site if it is one of those
                // scripts/clipboard/links.py knows; any other link is never asked about
                property bool linkPreviews: true
            }

            property JsonObject bar: JsonObject {
                property string dateFormat: "ddd d MMM" // The date beside the bar's time (Qt's format; its names are in the language shown)
                // A bar popup's look, overriding the one its widget picks: "card" (sections in
                // groups), "compact" (a dense list) or "glance" (its main figure, large). Empty: the widget's.
                property JsonObject popupStyle: JsonObject {
                    property string battery: ""
                    property string bitwarden: ""
                    property string clock: ""
                    property string dj: ""
                    property string github: ""
                    property string home: ""
                    property string resources: ""
                    property string tasks: ""
                    property string updates: ""
                    property string weather: ""
                }
                // The island on the bar's middle: with resources, its last page is always the memory and CPU in use
                // (their card, the apps using the most memory, opens from it); without, the island shows only what's
                // live and hides with nothing, that page live only past a warning
                property JsonObject island: JsonObject {
                    property bool resources: true
                }
                property JsonObject googleCalendar: JsonObject {
                    property bool enable: false
                    property int fetchInterval: 10 // minutes
                    // With a service account, "primary" means the service account's OWN
                    // calendar, not the user's - it must be set to the real owner's calendar ID
                    // (their Google account email) instead.
                    property string calendarId: ""
                    // A CalDAV server read in Google's place: a calendar's address, or the one they are all under
                    property string caldavUrl: ""
                }
                property JsonObject github: JsonObject {
                    property bool enable: false
                    property int fetchInterval: 5 // minutes
                    // Org/owner names to leave out of both the "Organizations" list and the
                    // review queue - e.g. a work employer's org, when this widget should only
                    // surface personal accounts/repos, not work ones.  Yours go in fork.json.
                    property list<string> excludedOwners: []
                    // Repos ("owner/name") to leave out of both pull request lists: a work repo that
                    // lives on the personal account.  Also fork.json's.
                    property list<string> excludedRepos: []
                    // The account's monthly Actions minutes for private repos (2000 on GitHub Free), what
                    // the popup's minutes line counts against.
                    property int includedActionsMinutes: 2000
                }
                // The vault the `bw` CLI is logged in to (Bitwarden or Vaultwarden): search it
                // and copy a login's username, password or TOTP code. Log in once with `bw login`.
                property JsonObject bitwarden: JsonObject {
                    property bool enable: false
                    property real lockTimeout: 15 // minutes without using it, then it locks; 0: never
                    property int clipboardClearSeconds: 30 // a copied secret leaves the clipboard; 0: never
                }
                property JsonObject updates: JsonObject {
                    property bool enable: true
                }
                // The homeserver at a glance: an Uptime Kuma status page (read without a login),
                // ntfy topics (their new messages also as desktop notifications), and the machine
                // itself through a key the server only lets run its read-only status script. URLs and
                // topics go in fork.json.
                property JsonObject homeserver: JsonObject {
                    property bool enable: false
                    property bool sidebarTab: true // Its tab in the left sidebar; off, the card has what only the tab has
                    property string statusUrl: "" // Uptime Kuma, like https://uptime.<tailnet>
                    property string statusSlug: "site" // Its public status page
                    property string homepageUrl: "" // Opened on click
                    property string beszelUrl: "" // A button in the popup
                    property string ntfyUrl: ""
                    property list<string> ntfyTopics: []
                    property bool notify: true
                    // The popup's Needs you: these ntfy topics' latest messages (a to-do, a pet's), each
                    // until ntfy clears or deletes it or it is needsYouHours old. One under needsYouPriority
                    // (a meal given, "works again") only replaces its sequence's. Only ntfyTopics notify.
                    property list<string> needsYouTopics: []
                    property int needsYouHours: 24
                    property int needsYouPriority: 3
                    // The homeserver's public status.json, like https://status.example.com/status.json:
                    // the popup's line of the last deploy, CI and the agents at work.
                    property string siteStatusUrl: ""
                    // The popup's areas, each { key, label, rows: [{ icon, label, checks: [Uptime Kuma
                    // check names], rest }] }. The row with rest takes every check no row names; the
                    // area keyed "infra" (else the last) the machine's rows. "Deploy" and "Backrest"
                    // are the server's own checks (Homeserver.deploy, the Backrest row).
                    property list<var> areas: [
                        { key: "infra", label: "Server", rows: [
                            { icon: "rocket_launch", label: "Deploy", checks: ["Deploy"] },
                            { icon: "backup", label: "Backup", checks: ["Backrest"] },
                            { icon: "apps", label: "Apps", checks: [], rest: true }
                        ] }
                    ]
                    property int fetchInterval: 1 // minutes, for the status page, status.json and Backrest
                    // Backrest, for the last backup, like https://backup.<tailnet>; its login in the
                    // keyring as "user:password" (secret-tool: service illogical-impulse-bar,
                    // account backrest). Empty as the URLs above are, so nothing is fetched unasked.
                    property string backrestUrl: ""
                    // The Homeserver popup's shortcuts, beside statusUrl (Kuma) and beszelUrl.
                    property string immichUrl: ""
                    property string vikunjaUrl: ""
                    // The machine's stats from Beszel (beszelUrl), logged in as identity, its password
                    // in the keyring (secret-tool: service illogical-impulse-bar, account beszel).
                    property JsonObject beszel: JsonObject {
                        property string identity: "" // Its login's email
                        property string system: "" // Its name in Beszel; empty for the first
                        property int fetchInterval: 60 // seconds
                    }
                }
                // Who is watching and what came in. The API key is read from the keyring
                // (secret-tool: service illogical-impulse-bar, account jellyfin). seerrUrl is where
                // the Watching card and the Watch tab answer requests.
                property JsonObject jellyfin: JsonObject {
                    property bool enable: false
                    property string url: ""
                    property string seerrUrl: ""
                    property int fetchInterval: 30 // seconds
                }
                // What Sonarr, Radarr and Decypharr are downloading, in the Library popup. Their keys, and
                // Decypharr's login as user:password, are read from the keyring (secret-tool: service
                // illogical-impulse-bar, account sonarr, radarr or decypharr).
                property JsonObject downloads: JsonObject {
                    property bool enable: true
                    property string sonarrUrl: ""
                    property string radarrUrl: ""
                    property string decypharrUrl: ""
                    property int fetchInterval: 10 // seconds, while the Library popup is open
                    property int backgroundFetchInterval: 300 // seconds, while it is closed
                }
                // This PC's coding agents at work, for Keep awake while agents work.
                property JsonObject agents: JsonObject {
                    property bool enable: true
                    property int fetchInterval: 60 // seconds
                }
                // Home Assistant's address and the readings the bar's pills and Today take. The token is read from the
                // keyring (secret-tool: service illogical-impulse-bar, account home-assistant); entity ids go in
                // fork.json. The Home tab's and card's rows are homeAssistant.sections.
                property JsonObject homeAssistant: JsonObject {
                    property bool enable: false // The Home module (bin/dots): off, the pill, the card and the tab hide
                    property string url: ""
                    property string dashboardPath: "" // Opened from the card and the tab, like "home"
                    // The clock card's day: a feeder's grams given and planned, and what it calls its meals and the day's
                    // food ("Meal" and "Fed" when empty).
                    property string foodDispensed: ""
                    property string foodPlanned: ""
                    property string mealLabel: ""
                    property string fedLabel: ""
                    // A feeder's next meal, like "sensor.feeder_next_meal": its state the next meal's time,
                    // `unavailable` with no plan; its attribute `meals` today's, { time, grams, dispensed, status }.
                    property string nextMeal: ""
                    // A CO₂ sensor, like "sensor.air_carbon_dioxide": past co2High ppm (Home Assistant's own 1200 by
                    // default) the Home pill shows it.
                    property string co2: ""
                    property int co2High: 1200
                    property int fetchInterval: 60 // seconds
                }
                // The media pill turns into a button for these folders while nothing plays.
                property JsonObject dj: JsonObject {
                    property bool enable: false
                    property string folder: "" // One folder per playlist inside, for rekordbox
                    property string setsFolder: "" // Recorded sets (.wav)
                }
            }

            property JsonObject layouts: JsonObject {
                // What the Monitor layout's server slot runs in a terminal ("ssh home status"); empty, there is no such
                // slot. Read straight off this file by hypr/hyprland/scripts/hyprlayout.py
                property string serverCommand: ""
            }

            property JsonObject lock: JsonObject {
                // The lock says today's next event under the clock. Its title too, to anyone in front of the screen: off,
                // only that there is one and when
                property bool eventTitle: false
            }

            property JsonObject media: JsonObject {
                // A player playing a file under one of these never shows (the bar's media pill, the
                // DJ card): its file names are private. Absolute folders, in fork.json.
                property list<string> hiddenPaths: []
            }

            property JsonObject screenRecord: JsonObject {
                // Read straight off this file by scripts/videos/record.sh: "high" spends CPU and file
                // size on fidelity (low CRF, no low-latency tuning), "maximum" adds full colour
                // resolution (4:4:4, desktop players only), "balanced" leaves wf-recorder's own
                // speed-first defaults alone.
                property string quality: "high"
            }

            property JsonObject todo: JsonObject {
                // The bar's Tasks and the sidebar's board are a client of this Vikunja; the token
                // file holds the bare API token, outside the repo
                property JsonObject vikunja: JsonObject {
                    property bool enable: true // The To-do lists module (bin/dots): off, the bar's tasks and the board hide
                    property string baseUrl: "" // such as https://tasks.example.com/api/v1; empty: no board
                    property string tokenPath: "~/.config/illogical-impulse/vikunja-token"
                    property int pollInterval: 60 // seconds
                    property int doneDays: 14 // finished tasks stay on the board this long
                }
            }

            property JsonObject updates: JsonObject {
                property bool enableAurCheck: true
                property int aurCheckInterval: 480 // minutes - longer than Config's updates.checkInterval since this hits the AUR RPC, not just the local pacman DB
                // Packages whose updates are always flagged as critical regardless of Config's
                // thresholds (kernel/driver/core-library bumps that usually want a reboot or extra
                // care). A trailing "*" matches by prefix.
                property list<string> criticalPackages: ["linux", "linux-lts", "linux-zen", "linux-hardened", "systemd", "glibc", "mesa", "nvidia*"]
            }

            property JsonObject homeAssistant: JsonObject {
                // The Home card's sections, each { "title", "entities", "kind" }, its rows by domain (modules/ii/home).
                // An entity is its id, like "light.desk", or { "entity", and any of "label", "icon", "decimals",
                // "unit", "format" and "formatOne" ("%1 visits", "%1 visit"), "total" (an id: "30 / 56 g"), "high"
                // (a figure past which it's tagged High), "battery" (a vacuum's battery sensor), "busy" (a button's
                // label while it runs, "Feeding…"), "formatZero" ("None yet"), and for the Home tab: "status", "room" and
                // "progress" (a vacuum's sensors), "schedule" (a sensor whose `meals` attribute is the day's meals, on the
                // row of the amount given), "figure" (side by side with the figures next to it), "plan" (an
                // input_select of a week's plan, with "day", 1 for Monday, and "icons", an option's symbol), "trend" (true or
                // false: a sensor's last day as a line on the Home tab; by default those Home Assistant measures), "live"
                // (on a camera: the camera whose video the Home tab plays over the still while it's on screen, often the
                // same one's sharper stream; with none, the still alone) }.
                // A section's "trends" is its entries' "trend" where they don't set one.
                // A section of kind "attention" shows a row only while its condition holds: "below" or "above" a
                // figure, its state one of "is" (["error"]), and with none, a binary_sensor's on. Its "reading" (a
                // sensor's id) is the figure it shows, for an alert raised on one: "Office CO₂ high", "1777 ppm".
                // A section's "primary" (entity ids) shows those rows folded on the Home tab, the rest behind its
                // chevron; with none it shows them all. The Home tab shows them all, its attention sections pinned above
                // the rest.
                property list<var> sections: []
                // The Home card's own shorter list, in the same shape; with none, the card shows sections.
                property list<var> card: []
                // The Home tab's chips on top, each an entry as above with "label" and "icon": one with a condition
                // shows first, while it holds; the others always.
                property list<var> glance: []
            }

            // Read, Watch, Music, Photos and Documents (the left sidebar, the media cards). Kavita's and Immich's API
            // keys, Paperless's token and Navidrome's login (user:password) are in the keyring (secret-tool: service
            // illogical-impulse-bar, account kavita, immich, paperless or navidrome), read by scripts/homeserver/library.py. Jellyfin, Sonarr, Radarr, Seerr and the DJ sets folder
            // are the bar's own settings.
            property JsonObject library: JsonObject {
                // The Read and Music modules (bin/dots): off, their tab hides, and Read's pill
                property bool read: true
                property bool music: true
                // The Photos module (bin/dots): its tab and pill show while it's on with Immich's address
                property bool photos: false
                // The Documents module (bin/dots): Paperless-ngx's inbox and latest documents
                property bool documents: false
                property string kavitaUrl: ""
                // The library's requests service, where books and manga are asked for and answered (docs/library-requests.md):
                // "https://library.example.com"; empty, nothing of it shows and nothing is asked.
                property string requestsUrl: ""
                property string immichUrl: ""
                property string paperlessUrl: ""
                property string navidromeUrl: ""
                // Soulbeet, where music is asked for and filed into Navidrome's library: a search that finds little
                // offers to look there ("https://soulbeet.example.com"); empty, it doesn't.
                property string soulbeetUrl: ""
                // The music's requests service, which follows playlists and looks for better copies (docs/music-requests.md):
                // "https://requests.example.com"; empty, nothing of it shows and nothing is asked.
                property string musicRequestsUrl: ""
            }
        }
    }
}
