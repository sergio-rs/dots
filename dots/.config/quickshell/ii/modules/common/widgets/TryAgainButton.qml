import qs.services

// A failed view's Try again: `busy` while its source is asked, when it takes no more clicks
PopupButton {
    id: root
    objectName: "tryAgain"
    symbol: "refresh"
    label: Translation.tr("Try again")
    opens: false
    enabled: !root.busy
}
