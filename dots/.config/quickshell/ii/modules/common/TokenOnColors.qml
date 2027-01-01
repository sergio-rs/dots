import QtQuick

// Tokens.color's `on` colours, in a type of their own: QML reads `onSurface: …` on an object that has a `surface`
// as a handler for surface's change signal, so declared beside it the colour would never be bound (it stays black).
// Tokens.color adds the colours they are painted on.
QtObject {
    readonly property color onBackground: Appearance.m3colors.m3onBackground
    readonly property color onSurface: Appearance.m3colors.m3onSurface
    readonly property color onSurfaceVariant: Appearance.m3colors.m3onSurfaceVariant
    readonly property color inverseOnSurface: Appearance.m3colors.m3inverseOnSurface
    readonly property color onPrimary: Appearance.m3colors.m3onPrimary
    readonly property color onPrimaryContainer: Appearance.m3colors.m3onPrimaryContainer
    readonly property color onPrimaryFixed: Appearance.m3colors.m3onPrimaryFixed
    readonly property color onSecondary: Appearance.m3colors.m3onSecondary
    readonly property color onSecondaryContainer: Appearance.m3colors.m3onSecondaryContainer
    readonly property color onSecondaryFixed: Appearance.m3colors.m3onSecondaryFixed
    readonly property color onTertiary: Appearance.m3colors.m3onTertiary
    readonly property color onTertiaryContainer: Appearance.m3colors.m3onTertiaryContainer
    readonly property color onError: Appearance.m3colors.m3onError
    readonly property color onErrorContainer: Appearance.m3colors.m3onErrorContainer
    readonly property color onSuccess: Appearance.m3colors.m3onSuccess
    readonly property color onSuccessContainer: Appearance.m3colors.m3onSuccessContainer
}
