import QtQuick
import QtQuick.Layouts
import qs.services
import qs.modules.common
import qs.modules.common.widgets

ContentPage {
    forceWidth: true

    ContentSection {
        title: Translation.tr("Music Recognition")
        keywords: Translation.tr("Shazam, identify a song")

        ConfigSpinBox {
            icon: "timer_off"
            text: Translation.tr("Total duration timeout (s)")
            value: Config.options.musicRecognition.timeout
            from: 10
            to: 100
            stepSize: 2
            onValueChanged: {
                Config.options.musicRecognition.timeout = value;
            }
        }
        ConfigSpinBox {
            icon: "av_timer"
            text: Translation.tr("Polling interval (s)")
            value: Config.options.musicRecognition.interval
            from: 2
            to: 10
            stepSize: 1
            onValueChanged: {
                Config.options.musicRecognition.interval = value;
            }
        }
    }

    ContentSection {
        title: Translation.tr("Networking")

        MaterialTextArea {
            Layout.fillWidth: true
            placeholderText: Translation.tr("User agent (for services that require it)")
            text: Config.options.networking.userAgent
            wrapMode: TextEdit.Wrap
            onTextChanged: {
                Config.options.networking.userAgent = text;
            }
        }
    }

    ContentSection {
        title: Translation.tr("Resources")
        keywords: Translation.tr("processor, CPU, memory")

        ConfigSpinBox {
            icon: "av_timer"
            text: Translation.tr("Polling interval (ms)")
            value: Config.options.resources.updateInterval
            from: 100
            to: 10000
            stepSize: 100
            onValueChanged: {
                Config.options.resources.updateInterval = value;
            }
        }
        
    }

    ContentSection {
        title: Translation.tr("Save paths")
        keywords: Translation.tr("folder, where files go")

        MaterialTextArea {
            Layout.fillWidth: true
            placeholderText: Translation.tr("Video Recording Path")
            text: Config.options.screenRecord.savePath
            wrapMode: TextEdit.Wrap
            onTextChanged: {
                Config.options.screenRecord.savePath = text;
            }
        }
        
        MaterialTextArea {
            Layout.fillWidth: true
            placeholderText: Translation.tr("Screenshot Path (leave empty to just copy)")
            text: Config.options.screenSnip.savePath
            wrapMode: TextEdit.Wrap
            onTextChanged: {
                Config.options.screenSnip.savePath = text;
            }
        }
    }

    ContentSection {
        title: Translation.tr("Screen recording")
        keywords: Translation.tr("video, capture")

        ContentSubsection {
            title: Translation.tr("Quality")
            // Rendered behind ContentSubsection's info icon, shown on hover. A StyledToolTip
            // dropped in as a plain child here would sit there permanently: its visibility test
            // is "the parent is hovered", and a layout has no hovered property to read.
            tooltip: Translation.tr("Every level records at the monitor's own resolution and colours.\nHigh spends CPU time and disk space on a low CRF instead of\nwf-recorder's speed-first defaults. Maximum also keeps full colour\nresolution (4:4:4) for sharper coloured text, but only desktop\nplayers such as mpv or VLC can open it.")

            ConfigSelectionArray {
                currentValue: ForkConfig.options.screenRecord.quality
                onSelected: newValue => {
                    ForkConfig.options.screenRecord.quality = newValue;
                }
                options: [
                    {
                        displayName: Translation.tr("Maximum (4:4:4)"),
                        value: "maximum"
                    },
                    {
                        displayName: Translation.tr("High", "quality"),
                        value: "high"
                    },
                    {
                        displayName: Translation.tr("Balanced (smaller files)"),
                        value: "balanced"
                    }
                ]
            }
        }
    }

    ContentSection {
        title: Translation.tr("Search")
        keywords: Translation.tr("launcher")

        ConfigSwitch {
            text: Translation.tr("Forgive typos in the launcher")
            checked: Config.options.search.sloppy
            onCheckedChanged: {
                Config.options.search.sloppy = checked;
            }
            StyledToolTip {
                text: Translation.tr("Finds Firefox for \"fierfox\", but not an app by its initials:\n\"gimp\" may not find the GNU Image Manipulation Program")
            }
        }

        ConfigSwitch {
            text: Translation.tr("Show what a copied link leads to")
            keywords: Translation.tr("preview, privacy")
            checked: ForkConfig.options.clipboard.linkPreviews
            onCheckedChanged: {
                ForkConfig.options.clipboard.linkPreviews = checked;
            }
            StyledToolTip {
                text: Translation.tr("The clipboard asks the site for its picture, title and author, only for YouTube, Vimeo,\nSpotify, SoundCloud, Mixcloud, X, Bluesky, Reddit, GitHub and Stack Overflow.\nThe site sees that you looked, and no other link is ever asked about")
            }
        }

        ContentSubsection {
            title: Translation.tr("Prefixes")
            ConfigRow {
                uniform: true
                MaterialTextArea {
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Action")
                    text: Config.options.search.prefix.action
                    wrapMode: TextEdit.Wrap
                    onTextChanged: {
                        Config.options.search.prefix.action = text;
                    }
                }
                MaterialTextArea {
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Clipboard")
                    text: Config.options.search.prefix.clipboard
                    wrapMode: TextEdit.Wrap
                    onTextChanged: {
                        Config.options.search.prefix.clipboard = text;
                    }
                }
                MaterialTextArea {
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Emojis")
                    text: Config.options.search.prefix.emojis
                    wrapMode: TextEdit.Wrap
                    onTextChanged: {
                        Config.options.search.prefix.emojis = text;
                    }
                }
            }

            ConfigRow {
                uniform: true
                MaterialTextArea {
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Math")
                    text: Config.options.search.prefix.math
                    wrapMode: TextEdit.Wrap
                    onTextChanged: {
                        Config.options.search.prefix.math = text;
                    }
                }
                MaterialTextArea {
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Shell command")
                    text: Config.options.search.prefix.shellCommand
                    wrapMode: TextEdit.Wrap
                    onTextChanged: {
                        Config.options.search.prefix.shellCommand = text;
                    }
                }
                MaterialTextArea {
                    Layout.fillWidth: true
                    placeholderText: Translation.tr("Web search")
                    text: Config.options.search.prefix.webSearch
                    wrapMode: TextEdit.Wrap
                    onTextChanged: {
                        Config.options.search.prefix.webSearch = text;
                    }
                }
            }
        }
        ContentSubsection {
            title: Translation.tr("Web search")
            MaterialTextArea {
                Layout.fillWidth: true
                placeholderText: Translation.tr("Base URL")
                text: Config.options.search.engineBaseUrl
                wrapMode: TextEdit.Wrap
                onTextChanged: {
                    Config.options.search.engineBaseUrl = text;
                }
            }
        }
    }

    ContentSection {
        title: Translation.tr("Window layouts")
        keywords: Translation.tr("Super+O, tiles, split, home server")

        MaterialTextArea { // hyprlayout.py runs it in a terminal; empty, Monitor has no server's slot
            Layout.fillWidth: true
            placeholderText: Translation.tr("Command for the server's slot in Monitor, such as: ssh home status")
            text: ForkConfig.options.layouts.serverCommand
            wrapMode: TextEdit.Wrap
            onTextChanged: {
                ForkConfig.options.layouts.serverCommand = text;
            }
        }
    }
}
