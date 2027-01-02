import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Io
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.ii.bar

// The fork's group of the Bar page (modules/settings/BarConfig.qml), under end-4's: a row for each of its cards, each
// opening a page of its own.
ContentSection {
    ForkWeatherSettings {}

    ContentSubpage {
        title: Translation.tr("Island")
        keywords: Translation.tr("music, now playing")
        summary: Translation.tr("What the middle of the bar shows")
        ConfigSwitch {
            objectName: "islandResources"
            buttonIcon: "memory"
            text: Translation.tr("Show memory and CPU as the island's last page")
            checked: ForkConfig.options.bar.island.resources
            onCheckedChanged: {
                ForkConfig.options.bar.island.resources = checked;
            }
        }
    }

    ContentSubpage {
        title: Translation.tr("Calendar")
        keywords: Translation.tr("agenda, appointments, Radicale, Nextcloud")
        summary: Translation.tr("Your events, from Google or a CalDAV server")
        ConfigSwitch {
            buttonIcon: "check"
            text: Translation.tr("Show my calendar's events in the bar and sidebar")
            checked: ForkConfig.options.bar.googleCalendar.enable
            onCheckedChanged: {
                ForkConfig.options.bar.googleCalendar.enable = checked;
            }
        }
        ConfigSpinBox {
            icon: "av_timer"
            text: Translation.tr("How often to check for new events (minutes)")
            value: ForkConfig.options.bar.googleCalendar.fetchInterval
            from: 1
            to: 120
            stepSize: 1
            onValueChanged: {
                ForkConfig.options.bar.googleCalendar.fetchInterval = value;
            }
        }

        ContentSubsection {
            title: Translation.tr("Calendar server (CalDAV)")
            StyledText {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                visible: GoogleCalendar.caldav
                color: GoogleCalendar.load.status === "error" ? Tokens.color.error : Tokens.color.subtext
                text: GoogleCalendar.load.status === "error" ? GoogleCalendar.load.error
                    : !GoogleCalendar.load.has || GoogleCalendar.load.refreshing ? Translation.tr("Getting your events...")
                    : (GoogleCalendar.calendarCount === 1 ? Translation.tr("Connected. Showing 1 calendar, updated at %1.")
                        : Translation.tr("Connected. Showing %1 calendars, updated at %2.").arg(GoogleCalendar.calendarCount))
                        .arg(Qt.formatTime(new Date(GoogleCalendar.load.updatedAt), "HH:mm"))
            }
            MaterialTextArea {
                objectName: "caldavUrl"
                Layout.fillWidth: true
                Accessible.name: Translation.tr("Calendar server (CalDAV)")
                placeholderText: Translation.tr("https://calendar.example.com/you/")
                text: ForkConfig.options.bar.googleCalendar.caldavUrl
                wrapMode: TextEdit.Wrap
                onActiveFocusChanged: {
                    if (!activeFocus)
                        ForkConfig.options.bar.googleCalendar.caldavUrl = text.trim();
                }
            }
            StyledText {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Tokens.color.subtext
                text: Translation.tr("Radicale, Nextcloud and the like, read in Google's place while this has an address. Save its login in your keyring with bin/dots config set calendar.caldav-login - (user:password).")
            }
        }

        ContentSubsection {
            id: googleCalendarSetup
            visible: !GoogleCalendar.caldav
            title: Translation.tr("Connect your Google Calendar")

            readonly property string helperEmail: GoogleCloud.keyContent?.client_email ?? ""
            property bool showSteps: false

            // Where things stand, in one line: what's wrong and what to do, or that it works.
            StyledText {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                color: GoogleCalendar.load.status === "error" ? Tokens.color.error : Tokens.color.subtext
                text: {
                    if (GoogleCalendar.load.status === "error")
                        return GoogleCalendar.load.error;
                    if (!GoogleCloud.keyReady)
                        return Translation.tr("Checking your connection...");
                    if (GoogleCloud.keyError)
                        return Translation.tr("Not connected yet. It takes about 5 minutes, once:");
                    if (GoogleCalendar.load.status === "loading" || GoogleCalendar.load.refreshing)
                        return Translation.tr("Getting your events...");
                    if (!GoogleCalendar.load.has)
                        return Translation.tr("Connected");
                    const count = GoogleCalendar.calendarIds.length;
                    const updated = Qt.formatTime(new Date(GoogleCalendar.load.updatedAt), "HH:mm");
                    return (count === 1 ? Translation.tr("Connected. Showing 1 calendar, updated at %1.").arg(updated)
                        : Translation.tr("Connected. Showing %1 calendars, updated at %2.").arg(count).arg(updated));
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.topMargin: Appearance.sizes.subsectionSpacing
                visible: !GoogleCloud.connected || googleCalendarSetup.showSteps
                spacing: Appearance.sizes.subsectionSpacing

                component StepText: StyledText {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    font.pixelSize: Appearance.font.pixelSize.small
                    color: Tokens.color.subtext
                }

                StepText {
                    text: Translation.tr("You'll create a free helper account at Google that can only read the calendars you share with it. Google calls it a \"service account\".")
                }
                StepText {
                    text: Translation.tr("1. Open console.cloud.google.com and create a project (any name).")
                }
                StepText {
                    text: Translation.tr("2. In \"APIs & Services\" > \"Library\", search for \"Google Calendar API\" and click Enable.")
                }
                StepText {
                    text: Translation.tr("3. In \"IAM & Admin\" > \"Service Accounts\", click \"Create service account\". Any name works; skip the optional steps.")
                }
                StepText {
                    text: Translation.tr("4. Open the new account, go to the \"Keys\" tab, and choose \"Add key\" > \"Create new key\" > JSON. A key file downloads.")
                }
                StepText {
                    text: Translation.tr("5. Click \"Select key file\" below and pick that file. You can delete the file afterwards.")
                }
                StepText {
                    text: Translation.tr("6. In Google Calendar, open Settings > your calendar > \"Share with specific people\", and add the email shown below with \"See all event details\".")
                }
                StepText {
                    text: Translation.tr("7. Type your Google email under \"Calendars to show\".")
                }
            }

            RowLayout {
                Layout.topMargin: Appearance.sizes.sectionItemSpacing
                spacing: Appearance.sizes.sectionSpacing

                PopupButton {
                    id: browseKeyButton
                    symbol: "key"
                    label: GoogleCloud.connected ? Translation.tr("Change key file...") : Translation.tr("Select key file...")
                    onClicked: keyFilePicker.pick()

                    ErrorShakeAnimation {
                        id: invalidKeyAnimation
                        target: browseKeyButton
                    }
                }
                PopupButton {
                    visible: GoogleCloud.connected
                    symbol: "refresh"
                    label: Translation.tr("Refresh now")
                    onClicked: {
                        GoogleCalendar.refresh();
                        // This window is a process of its own: refresh the bar's events too.
                        Quickshell.execDetached(["qs", "-p", Quickshell.shellPath(""), "ipc", "call", "googleCalendar", "refresh"]);
                    }
                }
                PopupButton {
                    visible: GoogleCloud.connected
                    symbol: googleCalendarSetup.showSteps ? "expand_less" : "help"
                    label: !googleCalendarSetup.showSteps ? Translation.tr("Setup steps") : Translation.tr("Hide setup steps") // At rest first, as the search says it
                    onClicked: googleCalendarSetup.showSteps = !googleCalendarSetup.showSteps
                }
            }

            StyledText {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                visible: keyFilePicker.pickError.length > 0
                color: Tokens.color.error
                text: keyFilePicker.pickError
            }

            // Reads the picked file directly rather than importing it into the repo/config -
            // once its contents are stored in the keyring below, the original file can be
            // deleted from disk.
            Process {
                id: keyFilePicker
                property string pickError: ""
                command: ["bash", "-c", //
                    `path=$(kdialog --getopenfilename "$HOME" "$2" --title "$1"); ` //
                    + `if [ -n "$path" ]; then cat -- "$path"; fi`, "pick", Translation.tr("Select service account key JSON"), "*.json|" + Translation.tr("JSON files (*.json)")]
                stdout: StdioCollector {
                    onStreamFinished: {
                        if (text.trim().length === 0)
                            return; // Dialog was cancelled.
                        const success = GoogleCloud.setKeyJson(text);
                        if (success) {
                            keyFilePicker.pickError = "";
                            GoogleCalendar.refresh();
                        } else {
                            keyFilePicker.pickError = Translation.tr("That isn't a key file. Pick the .json file Google downloaded in step 4.");
                            invalidKeyAnimation.restart();
                        }
                    }
                }
                function pick() {
                    keyFilePicker.running = true;
                }
            }

            // The helper account's email: every calendar to show has to be shared with it.
            ColumnLayout {
                Layout.fillWidth: true
                Layout.topMargin: Appearance.sizes.sectionSpacing
                visible: GoogleCloud.connected && !!GoogleCloud.keyContent?.client_email
                spacing: Appearance.sizes.subsectionSpacing

                StyledText {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap
                    text: Translation.tr("Share your calendars with this email")
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: Appearance.sizes.settingsRowGap

                    StyledText {
                        Layout.fillWidth: true
                        wrapMode: Text.WrapAnywhere
                        font.pixelSize: Appearance.font.pixelSize.small
                        color: Tokens.color.subtext
                        text: googleCalendarSetup.helperEmail
                    }
                    PopupButton {
                        id: copyEmailButton
                        property bool copied: false
                        symbol: copied ? "check" : "content_copy"
                        label: !copied ? Translation.tr("Copy") : Translation.tr("Copied") // At rest first, as the search says it
                        onClicked: {
                            Quickshell.clipboardText = googleCalendarSetup.helperEmail;
                            copied = true;
                            copiedTimer.restart();
                        }
                        Timer {
                            id: copiedTimer
                            interval: 2000
                            onTriggered: copyEmailButton.copied = false
                        }
                    }
                }
            }

            StyledText {
                Layout.fillWidth: true
                Layout.topMargin: Appearance.sizes.groupHeadingGap
                text: Translation.tr("Calendars to show")
            }
            MaterialTextArea {
                Layout.fillWidth: true
                Accessible.name: Translation.tr("Calendars to show")
                placeholderText: Translation.tr("you@gmail.com")
                text: ForkConfig.options.bar.googleCalendar.calendarId
                wrapMode: TextEdit.Wrap
                onTextChanged: {
                    ForkConfig.options.bar.googleCalendar.calendarId = text;
                }
            }
            StyledText {
                Layout.fillWidth: true
                wrapMode: Text.Wrap
                font.pixelSize: Appearance.font.pixelSize.smaller
                color: Tokens.color.subtext
                text: Translation.tr("One per line. For your main calendar, type your Google email. For another calendar, copy its \"Calendar ID\" from Google Calendar (Settings > that calendar > \"Integrate calendar\") and share that calendar with the email above too.")
            }
        }
    }

    ContentSubpage {
        title: Translation.tr("Homeserver")
        keywords: Translation.tr("server, Uptime Kuma, Beszel, ntfy, backup")
        summary: Translation.tr("Where the server's state shows")
        ConfigSwitch {
            objectName: "homeserverTab"
            buttonIcon: "dns"
            text: Translation.tr("Show the Server tab in the left sidebar")
            checked: ForkConfig.options.bar.homeserver.sidebarTab
            enabled: ForkConfig.options.bar.homeserver.enable
            onCheckedChanged: {
                ForkConfig.options.bar.homeserver.sidebarTab = checked;
            }
        }
        StyledText {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: Appearance.font.pixelSize.smaller
            color: Tokens.color.subtext
            text: ForkConfig.options.bar.homeserver.enable
                ? Translation.tr("Without it, the bar's Homeserver card has it all: the graphs, every check and the services to open.")
                : Translation.tr("The server isn't set up. Turn it on with: bin/dots enable server")
        }
    }

    ContentSubpage {
        title: Translation.tr("GitHub")
        keywords: Translation.tr("code review")
        summary: Translation.tr("Your pull requests, and those waiting on your review")
        ConfigSwitch {
            buttonIcon: "check"
            text: Translation.tr("Show my open pull requests and those waiting on my review")
            checked: ForkConfig.options.bar.github.enable
            onCheckedChanged: {
                ForkConfig.options.bar.github.enable = checked;
            }
        }
        ConfigSpinBox {
            icon: "av_timer"
            text: Translation.tr("Refresh interval (minutes)")
            value: ForkConfig.options.bar.github.fetchInterval
            from: 1
            to: 120
            stepSize: 1
            onValueChanged: {
                ForkConfig.options.bar.github.fetchInterval = value;
            }
        }
        MaterialTextArea {
            Layout.fillWidth: true
            placeholderText: Translation.tr("Orgs/owners to exclude, comma-separated (e.g. work employer's org)")
            text: ForkConfig.options.bar.github.excludedOwners.join(", ")
            wrapMode: TextEdit.Wrap
            onActiveFocusChanged: {
                if (!activeFocus) {
                    ForkConfig.options.bar.github.excludedOwners = text.split(",").map(s => s.trim()).filter(s => s.length > 0);
                }
            }
        }
        StyledText {
            visible: ForkConfig.options.bar.github.enable
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: Appearance.font.pixelSize.smaller
            color: (Github.account.error || Github.lastError).length > 0 ? Tokens.color.error : Tokens.color.subtext
            text: Github.account.error || Github.lastError || Translation.tr("Uses the 'gh' CLI's own login on this machine - run 'gh auth login' in a terminal first if this is empty.")
        }
    }

    ContentSubpage {
        title: Translation.tr("Bitwarden")
        keywords: Translation.tr("password manager, vault, logins")
        summary: Translation.tr("Your passwords from the bar, and when the vault locks")
        ConfigSwitch {
            buttonIcon: "check"
            text: Translation.tr("Search the vault and copy logins (needs 'bw login' first)")
            checked: ForkConfig.options.bar.bitwarden.enable
            onCheckedChanged: {
                ForkConfig.options.bar.bitwarden.enable = checked;
            }
        }
        ConfigSpinBox {
            icon: "lock_clock"
            text: Translation.tr("Lock after this many idle minutes (0: never)")
            value: ForkConfig.options.bar.bitwarden.lockTimeout
            from: 0
            to: 240
            stepSize: 1
            onValueChanged: {
                ForkConfig.options.bar.bitwarden.lockTimeout = value;
            }
        }
        ConfigSpinBox {
            icon: "content_paste_off"
            text: Translation.tr("Clear a copied secret after this many seconds (0: never)")
            value: ForkConfig.options.bar.bitwarden.clipboardClearSeconds
            from: 0
            to: 600
            stepSize: 5
            onValueChanged: {
                ForkConfig.options.bar.bitwarden.clipboardClearSeconds = value;
            }
        }
    }

    ContentSubpage {
        title: Translation.tr("System updates")
        keywords: Translation.tr("upgrade, packages, pacman, AUR")
        summary: Translation.tr("How many are waiting, and how often it checks")
        ConfigSwitch {
            buttonIcon: "check"
            text: Translation.tr("Show pending pacman/AUR update counts")
            checked: ForkConfig.options.bar.updates.enable
            onCheckedChanged: {
                ForkConfig.options.bar.updates.enable = checked;
            }
        }
        ConfigSpinBox {
            icon: "av_timer"
            text: Translation.tr("Pacman check interval (minutes)")
            value: Config.options.updates.checkInterval
            from: 10
            to: 1440
            stepSize: 10
            onValueChanged: {
                Config.options.updates.checkInterval = value;
            }
        }
        ConfigSwitch {
            buttonIcon: "travel_explore"
            text: Translation.tr("Also check the AUR (via 'yay')")
            checked: ForkConfig.options.updates.enableAurCheck
            onCheckedChanged: {
                ForkConfig.options.updates.enableAurCheck = checked;
            }
        }
        ConfigSpinBox {
            icon: "av_timer"
            text: Translation.tr("AUR check interval (minutes)")
            value: ForkConfig.options.updates.aurCheckInterval
            from: 30
            to: 1440
            stepSize: 30
            onValueChanged: {
                ForkConfig.options.updates.aurCheckInterval = value;
            }
        }
        ConfigSpinBox {
            icon: "priority_high"
            text: Translation.tr("Advise updating past this many packages")
            value: Config.options.updates.adviseUpdateThreshold
            from: 1
            to: 500
            stepSize: 5
            onValueChanged: {
                Config.options.updates.adviseUpdateThreshold = value;
            }
        }
        ConfigSpinBox {
            icon: "warning"
            text: Translation.tr("Strongly advise updating past this many packages")
            value: Config.options.updates.stronglyAdviseUpdateThreshold
            from: 1
            to: 1000
            stepSize: 5
            onValueChanged: {
                Config.options.updates.stronglyAdviseUpdateThreshold = value;
            }
        }
        MaterialTextArea {
            Layout.fillWidth: true
            placeholderText: Translation.tr("Packages always flagged critical, comma-separated (e.g. linux, nvidia*)")
            text: ForkConfig.options.updates.criticalPackages.join(", ")
            wrapMode: TextEdit.Wrap
            onActiveFocusChanged: {
                if (!activeFocus) {
                    ForkConfig.options.updates.criticalPackages = text.split(",").map(s => s.trim()).filter(s => s.length > 0);
                }
            }
        }
        StyledText {
            Layout.fillWidth: true
            wrapMode: Text.Wrap
            font.pixelSize: Appearance.font.pixelSize.smaller
            color: Tokens.color.subtext
            text: Translation.tr("Requires 'checkupdates' (pacman-contrib) for pacman, and 'yay' for AUR checks. A trailing '*' in the critical packages list matches by prefix.")
        }
    }
}
