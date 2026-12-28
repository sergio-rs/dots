import QtQuick
import qs.modules.common
import qs.modules.common.functions

/**
 * The shell's colour roles mixed toward a given colour (a cover's), for a card tinted from it: only the roles that card reads.
 */
QtObject {
    id: root
    required property color color
    readonly property bool colorIsDark: color.hslLightness < 0.5

    property color colLayer0: ColorUtils.mix(Tokens.seeThrough.surface, root.color, (colorIsDark && Tokens.dark) ? 0.6 : 0.5)
    property color colOnLayer0: ColorUtils.mix(Tokens.color.onBackground, root.color, 0.5)
    property color colSubtext: ColorUtils.mix(Tokens.color.onSurfaceVariant, root.color, 0.5)
    property color colPrimary: ColorUtils.mix(ColorUtils.adaptToAccent(Tokens.color.primary, root.color), root.color, 0.5)
    property color colPrimaryHover: ColorUtils.mix(ColorUtils.adaptToAccent(Tokens.stateLayerOver(Tokens.color.primary, Tokens.color.onPrimary, Tokens.state.hover), root.color), root.color, 0.3)
    property color colPrimaryActive: ColorUtils.mix(ColorUtils.adaptToAccent(Tokens.stateLayerOver(Tokens.color.primary, Tokens.color.onPrimary, Tokens.state.press), root.color), root.color, 0.3)
    property color colSecondaryContainer: ColorUtils.mix(Tokens.color.secondaryContainer, root.color, 0.15)
    property color colOnPrimary: ColorUtils.mix(ColorUtils.adaptToAccent(Tokens.color.onPrimary, root.color), root.color, 0.5)
    property color colOnSecondaryContainer: ColorUtils.mix(Tokens.color.onSecondaryContainer, root.color, 0.5)
}
