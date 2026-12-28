import QtQuick
import QtQuick.Layouts
import Quickshell
import Quickshell.Widgets
import qs.services
import qs.modules.common
import qs.modules.common.functions
import qs.modules.common.widgets
import qs.modules.ii.bar

ContentPage {
    id: page
    forceWidth: true

    ContentSection {
        title: Translation.tr("Dotfiles")

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: Appearance.sizes.panelBlockSpacing
            Layout.topMargin: Appearance.sizes.aboutLogoMargin
            Layout.bottomMargin: Appearance.sizes.aboutLogoMargin
            IconOrSymbol {
                implicitSize: 80
                symbol: "dashboard"
            }
            ColumnLayout {
                Layout.alignment: Qt.AlignVCenter
                // spacing: 10
                StyledText {
                    text: SystemInfo.repoName || "dots"
                    font.pixelSize: Appearance.font.pixelSize.title
                }
                StyledText {
                    visible: SystemInfo.repoUrl.length > 0
                    text: StringUtils.link(SystemInfo.repoUrl, SystemInfo.repoUrl)
                    font.pixelSize: Appearance.font.pixelSize.normal
                    textFormat: Text.StyledText
                    onLinkActivated: (link) => {
                        Qt.openUrlExternally(link)
                    }
                    PointingHandLinkHover {}
                }
                StyledText {
                    text: Translation.tr("Built on %1").arg(StringUtils.link(SystemInfo.upstreamUrl, "end-4's dots-hyprland"))
                    font.pixelSize: Appearance.font.pixelSize.normal
                    textFormat: Text.StyledText
                    onLinkActivated: (link) => {
                        Qt.openUrlExternally(link)
                    }
                    PointingHandLinkHover {}
                }
            }
        }

        Flow {
            visible: SystemInfo.repoUrl.length > 0
            Layout.fillWidth: true
            spacing: Appearance.sizes.sectionSpacing

            PopupButton {
                symbol: "auto_stories"
                label: Translation.tr("Documentation")
                onClicked: {
                    Qt.openUrlExternally(`${SystemInfo.repoUrl}#readme`)
                }
            }
            PopupButton {
                symbol: "bug_report"
                label: Translation.tr("Report a Bug")
                onClicked: {
                    Qt.openUrlExternally(`${SystemInfo.repoUrl}/issues`)
                }
            }
        }
    }
    ContentSection {
        title: Translation.tr("Getting started")

        PopupButton {
            symbol: "waving_hand"
            label: Translation.tr("Welcome window")
            onClicked: Quickshell.execDetached(["qs", "-p", Quickshell.shellPath("welcome.qml")])
        }
    }
    ContentSection {
        title: Translation.tr("Distro")

        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: Appearance.sizes.panelBlockSpacing
            Layout.topMargin: Appearance.sizes.aboutLogoMargin
            Layout.bottomMargin: Appearance.sizes.aboutLogoMargin
            IconOrSymbol {
                implicitSize: 80
                icon: SystemInfo.logo
                symbol: "computer"
            }
            ColumnLayout {
                Layout.alignment: Qt.AlignVCenter
                // spacing: 10
                StyledText {
                    text: SystemInfo.distroName
                    font.pixelSize: Appearance.font.pixelSize.title
                }
                StyledText {
                    font.pixelSize: Appearance.font.pixelSize.normal
                    text: StringUtils.link(SystemInfo.homeUrl, SystemInfo.homeUrl)
                    textFormat: Text.StyledText
                    onLinkActivated: (link) => {
                        Qt.openUrlExternally(link)
                    }
                    PointingHandLinkHover {}
                }
            }
        }

        Flow {
            Layout.fillWidth: true
            spacing: Appearance.sizes.sectionSpacing

            PopupButton {
                symbol: "auto_stories"
                label: Translation.tr("Documentation")
                about: SystemInfo.distroName
                onClicked: {
                    Qt.openUrlExternally(SystemInfo.documentationUrl)
                }
            }
            PopupButton {
                symbol: "support"
                label: Translation.tr("Help & Support")
                onClicked: {
                    Qt.openUrlExternally(SystemInfo.supportUrl)
                }
            }
            PopupButton {
                symbol: "bug_report"
                label: Translation.tr("Report a Bug")
                about: SystemInfo.distroName
                onClicked: {
                    Qt.openUrlExternally(SystemInfo.bugReportUrl)
                }
            }
            PopupButton {
                symbol: "policy"
                label: Translation.tr("Privacy Policy")
                onClicked: {
                    Qt.openUrlExternally(SystemInfo.privacyPolicyUrl)
                }
            }

        }

    }
}
