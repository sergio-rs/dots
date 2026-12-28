pragma Singleton
pragma ComponentBehavior: Bound

import QtQuick
import Quickshell
import Quickshell.Io
import qs.modules.common

/**
 * Provides some system info: distro, username, and where this desktop comes from.
 */
Singleton {
    id: root
    property string distroName: Translation.tr("Unknown")
    property string distroId: "unknown"
    property string distroIcon: "linux-symbolic"
    property string username: "user"
    property string homeUrl: ""
    property string documentationUrl: ""
    property string supportUrl: ""
    property string bugReportUrl: ""
    property string privacyPolicyUrl: ""
    property string logo: ""
    property string desktopEnvironment: ""
    property string windowingSystem: ""
    // This desktop's repository on the web: what the clone `dots` runs from calls origin, so its address is written
    // nowhere here and a rename or a fork needs no edit. "" when there is no clone, or its origin is not on the web
    property string repoUrl: Fixture.active ? "https://github.com/user/dots" : ""
    readonly property string repoName: root.repoUrl.split("/").pop()
    readonly property string upstreamUrl: "https://github.com/end-4/dots-hyprland" // Whose shell it is built on

    Timer {
        triggeredOnStart: true
        interval: 1
        running: true
        repeat: false
        onTriggered: {
            if (!Fixture.active) // The fixture names its own user
                getUsername.running = true
            fileOsRelease.reload()
            const textOsRelease = fileOsRelease.text()

            // Extract the friendly name (PRETTY_NAME field, fallback to NAME)
            const prettyNameMatch = textOsRelease.match(/^PRETTY_NAME=['"](.+?)['"]/m)
            const nameMatch = textOsRelease.match(/^NAME=['"](.+?)['"]/m)
            distroName = prettyNameMatch ? prettyNameMatch[1] : (nameMatch ? nameMatch[1].replace(/Linux/i, "").trim() : Translation.tr("Unknown"))

            // Extract the ID
            const idMatch = textOsRelease.match(/^ID=['"]?(.+?)['"]?$/m)
            distroId = idMatch ? idMatch[1] : "unknown"

            // Extract additional URLs and logo
            const homeUrlMatch = textOsRelease.match(/^HOME_URL=['"](.+?)['"]/m)
            homeUrl = homeUrlMatch ? homeUrlMatch[1] : ""
            const documentationUrlMatch = textOsRelease.match(/^DOCUMENTATION_URL=['"](.+?)['"]/m)
            documentationUrl = documentationUrlMatch ? documentationUrlMatch[1] : ""
            const supportUrlMatch = textOsRelease.match(/^SUPPORT_URL=['"](.+?)['"]/m)
            supportUrl = supportUrlMatch ? supportUrlMatch[1] : ""
            const bugReportUrlMatch = textOsRelease.match(/^BUG_REPORT_URL=['"](.+?)['"]/m)
            bugReportUrl = bugReportUrlMatch ? bugReportUrlMatch[1] : ""
            const privacyPolicyUrlMatch = textOsRelease.match(/^PRIVACY_POLICY_URL=['"](.+?)['"]/m)
            privacyPolicyUrl = privacyPolicyUrlMatch ? privacyPolicyUrlMatch[1] : ""
            const logoFieldMatch = textOsRelease.match(/^LOGO=['"]?(.+?)['"]?$/m)
            logo = logoFieldMatch ? logoFieldMatch[1] : ""

            // Update the distroIcon property based on distroId
            switch (distroId) {
                case "artix":
                case "arch": distroIcon = "arch-symbolic"; break;
                case "manjaro": distroIcon = "manjaro-symbolic"; break;
                case "endeavouros": distroIcon = "endeavouros-symbolic"; break;
                case "cachyos": distroIcon = "cachyos-symbolic"; break;
                case "nixos": distroIcon = "nixos-symbolic"; break;
                case "fedora": distroIcon = "fedora-symbolic"; break;
                case "linuxmint":
                case "ubuntu":
                case "zorin":
                case "popos": distroIcon = "ubuntu-symbolic"; break;
                case "debian":
                case "raspbian":
                case "kali": distroIcon = "debian-symbolic"; break;
                case "funtoo":
                case "gentoo": distroIcon = "gentoo-symbolic"; break;
                default: distroIcon = "linux-symbolic"; break;
            }
            if (textOsRelease.toLowerCase().includes("nyarch")) {
                distroIcon = "nyarch-symbolic"
            }

            if (logo.trim().length === 0) {
                logo = distroIcon
            }

        }
    }

    Process {
        id: getUsername
        command: ["whoami"]
        stdout: SplitParser {
            onRead: data => {
                root.username = data.trim()
            }
        }
    }

    Process {
        id: getDesktopEnvironment
        running: true
        command: ["bash", "-c", "echo $XDG_CURRENT_DESKTOP,$WAYLAND_DISPLAY"]
        stdout: StdioCollector {
            id: deCollector
            onStreamFinished: {
                const [desktop, wayland] = deCollector.text.split(",")
                root.desktopEnvironment = desktop.trim()
                root.windowingSystem = wayland.trim().length > 0 ? "Wayland" : "X11" // Are there others? 🤔
            }
        }
    }

    Process {
        running: !Fixture.active
        command: ["bash", "-c", 'dots=$(readlink -e "${XDG_BIN_HOME:-$HOME/.local/bin}/dots") && git -C "${dots%/*}" remote get-url origin']
        stdout: StdioCollector {
            onStreamFinished: root.repoUrl = root.webAddress(this.text.trim())
        }
    }

    // A git remote's address as a browser opens it, without the user or token one can carry; "" for a folder's or a
    // host that only ssh's own config knows
    function webAddress(remote) {
        const web = remote.match(/^(https?:\/\/)(?:[^\/]*@)?([^@\/]+\/[^@]+?)(?:\.git)?\/?$/);
        if (web)
            return web[1] + web[2];
        const ssh = remote.match(/^(?:ssh:\/\/)?(?:[^@\/]*@)?([\w.-]+\.[a-z]+)(?::\d+(?=\/))?[:\/]([^@]+?)(?:\.git)?\/?$/);
        // ssh.github.com is GitHub's ssh over the port of https
        return ssh ? `https://${ssh[1].replace(/^ssh\.github\.com$/, "github.com")}/${ssh[2]}` : "";
    }

    FileView {
        id: fileOsRelease
        path: "/etc/os-release"
    }
}