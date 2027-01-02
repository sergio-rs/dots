#!/usr/bin/env python3
"""The shell builds its UI from the shared components, not by hand (DESIGN.md, "Components"): a tinted background
for hover, focus, press or selection is a `StateSurface`, never a fill a file works out for itself. A text is drawn
as written (`StyledText`): one that draws markup says why here. And a list in the
bar or a sidebar keeps its rows across a refresh: its model is a `ScriptModel`, not an array that rebuilds them. And a
service's list is a `var`, as reading a `list<var>` from JavaScript can copy all of it for each item.

A lint kept as a test, as tests/test_token_lint.py is: it forbids classes of text and never requires a string. The
shared components themselves (modules/common/widgets) are where these belong; every other file that still builds
one by hand is in ALLOWED with the reason, until the component that replaces it lands. Each rule is shown to fire on
a seeded violation.
Run with: python3 tests/run.py component_lint
"""
import re
import unittest

from test_token_lint import SHELL, Source, shell_files

SHARED = 'modules/common/widgets/'
DEFINITIONS = {'modules/common/Tokens.qml'}

# (path, rule) -> why it still builds its own
ALLOWED = {
    ('modules/ii/bar/SysTrayItem.qml', 'bare MouseArea button'): "a tray icon: its app's own menu and activation, by button, from the item itself",
    ('modules/ii/filePicker/FilePickerItem.qml', 'bare MouseArea button'): "a file tile in the picker's grid: a cell, picked and opened, not a button",
    ('modules/ii/home/HomeCells.qml', 'bare MouseArea button'): "a Home cell (a meal, a plan's day) on its StateSurface: a cell of a segmented row",
    ('modules/ii/home/HomeStill.qml', 'bare MouseArea button'): 'the camera still on its StateSurface: the picture opens Home Assistant',
    ('modules/ii/library/CoverItem.qml', 'bare MouseArea button'): 'a cover cell, its root: picked, opened and asked for its menu, with its own keys',
    ('modules/ii/overview/OverviewWidget.qml', 'bare MouseArea button'): "the overview's workspaces and windows: drop targets and drag handles, not buttons",
    ('modules/ii/reader/ReaderPages.qml', 'bare MouseArea button'): "the reader's page, a picture: a click on a side turns towards it, found by position",
    ('modules/ii/sidebarRight/EditTilesPage.qml', 'bare MouseArea button'): "Edit tiles' tray: a press adds the tile under it, which it finds by position",
    ('modules/ii/sidebarRight/quickToggles/AndroidQuickPanel.qml', 'bare MouseArea button'): 'the tile grid while editing: presses pick, drags move and resize tiles',
    ('modules/ii/sidebarRight/quickToggles/androidStyle/AndroidQuickToggleButton.qml', 'bare MouseArea button'): "a two-target tile's icon target, on its StateSurface inside the tile's button",
    ('modules/ii/sidebarRight/todo/TaskDetail.qml', 'bare MouseArea button'): "a task's picture thumbnails: a picture that opens full size, a cell, not a button",
    ('modules/ii/wallpaperSelector/WallpaperDirectoryItem.qml', 'bare MouseArea button'): "a wallpaper tile in the selector's grid: a cell, picked and applied, not a button",
    ('modules/ii/overlay/notes/NotesContent.qml', 'scroller without its edge fade'): 'a text editor\'s ScrollView, what lets a TextArea scroll: a fade over its edge would hide the line being typed',
    ('modules/ii/sidebarRight/todo/VikunjaBoard.qml', 'scroller without its edge fade'): 'the new task\'s text area in a ScrollView, what lets it scroll: a fade would hide the line being typed',
    ('modules/common/models/AdaptedMaterialScheme.qml', 'hand-made state layer'): 'a cover-tinted card\'s scheme, which defines the hover and press of the buttons on it',
    ('modules/ii/wallpaperSelector/WallpaperDirectoryItem.qml', 'hand-made state fill'): 'end-4\'s wallpaper selector item, a RippleButton whose fill is its selection; the button set (PR 4) takes it',
    ('modules/ii/overview/OverviewWidget.qml', 'hand-made state layer'): 'a workspace\'s fill while a window is dragged over it, a drop target and no hover',
    ('modules/ii/sidebarRight/quickToggles/androidStyle/AndroidQuickToggleButton.qml', 'hand-made state layer'): 'the tile itself, a RippleButton; the button set (PR 4) takes it (its icon target is a StateSurface)',
    ('modules/ii/gallery/GalleryButtons.qml', 'hand-made state layer'): 'the design gallery, which shows the state-layer colours themselves',
    ('modules/common/widgets/NotificationItem.qml', 'text drawn as markup'): "a notification's body, markup by the notification spec (bold, links, line breaks and pictures), its links opened; its summary is plain",
    ('modules/common/widgets/SearchItem.qml', 'text drawn as markup'): "the launcher's match underlined in a result's name, the name itself escaped (StringUtils.escapeHtml)",
    ('modules/ii/screenTranslator/ScreenTextOverlay.qml', 'text drawn as markup'): "the translator's error: a bold title and the wiki's link around the service's message, which is escaped (StringUtils.escapeHtml)",
    ('modules/common/widgets/MarkdownView.qml', 'text drawn as markup'): "Markdown someone else wrote, drawn from the shell's own markup: Markdown.html makes every tag in it and escapes the text",
    **{(f'services/{name}.qml', 'list copied whole as it is read'): why for name, why in (
        ('Audio', "the sound card's devices and the programs that play"), ('BluetoothStatus', 'the Bluetooth devices around'),
        ('GlobalFocusGrab', 'the panels open at once'), ('LauncherSearch', "the launcher's results, cut to what it shows"), ('Network', 'the networks around'),
        ('Notifications', "a notification's buttons"), ('TaskbarApps', 'the apps open or pinned'), ('TrayService', "the tray's icons"))},
    ('modules/settings/About.qml', 'text drawn as markup'): "the About page's credits and the distro's links: the shell's own Markdown, around the home page /etc/os-release names",
}

# Where a list's rows must outlive a refresh: the bar's cards, the sidebars, and the rows they share.
LISTS = ('modules/ii/bar/', 'modules/ii/sidebarLeft/', 'modules/ii/sidebarRight/', 'modules/ii/home/', 'modules/ii/library/')
FIXED = 'a fixed list: nothing refreshes it'
COUNT = 'a number, which the lint cannot tell from an array behind a name'
CONFIG = "fork.json's sections, new only when the settings change: each row reads its own entity's state"
LATER = 'later: rebuilt when its data is read again; to be keyed in a pull request of its own'
# (path, the model as written) -> why it is not a ScriptModel
UNKEYED = {
    ('modules/ii/bar/CalmBar.qml', 'LeftSidebar.allTabs'): FIXED,
    ('modules/ii/bar/ItemMenu.qml', 'root.groups'): "a menu's entries, given once as it opens",
    ('modules/ii/bar/ItemMenu.qml', 'group.modelData'): "a menu's entries, given once as it opens",
    ('modules/ii/bar/PopupStateRows.qml', 'root.loading ? root.room : root.empty ? 1 : 0'): COUNT,
    ('modules/ii/bar/ResourcesPopup.qml', 'ResourceApps.status === "loading" ? root.appRows : 0'): COUNT,
    ('modules/ii/bar/SysTrayMenu.qml', 'menuOpener.children'): "Quickshell's own model of an app's menu",
    ('modules/ii/bar/Workspaces.qml', 'wsModel.shownCount'): COUNT,
    ('modules/ii/bar/Workspaces.qml', 'root.maxIcons'): COUNT,
    ('modules/ii/bar/bitwarden/BitwardenChoice.qml', 'root.options'): FIXED,
    ('modules/ii/bar/bitwarden/BitwardenDetail.qml', 'field.hint.length > 0 ? field.hint.split("+") : []'): "a shortcut's keys, " + FIXED,
    ('modules/ii/bar/bitwarden/BitwardenDetail.qml', 'root.shownFields'): LATER + ' (pairs with no id; shown only while revealed)',
    ('modules/ii/bar/bitwarden/BitwardenDetail.qml', 'root.item.uris'): LATER + ' (plain addresses, which one login may hold twice)',
    ('modules/ii/bar/homeserver/HomePopup.qml', 'root.attentionSections'): CONFIG,
    ('modules/ii/bar/homeserver/HomePopup.qml', 'root.glanceSections'): CONFIG,
    ('modules/ii/bar/island/LiveIsland.qml', 'root.keyList.split("\\n")'): "the pager's dots, from a string that changes only when the island's pages do",
    ('modules/ii/home/HomeCells.qml', 'root.cells.length'): COUNT,
    ('modules/ii/home/HomeSection.qml', 'root.listRows'): CONFIG,
    ('modules/ii/home/HomeTiles.qml', 'root.ordered'): CONFIG,
    ('modules/ii/sidebarLeft/github/PullReading.qml', 'root.lines'): "a file's changes or a log, read whole once as it opens: another file is another list",
    ('modules/ii/sidebarLeft/home/HomeTab.qml', 'root.attentionSections'): CONFIG,
    ('modules/ii/sidebarLeft/home/HomeTab.qml', 'root.pageSections'): CONFIG,
    ('modules/ii/sidebarLeft/music/PlaylistsPage.qml', 'draft'): 'a ListModel, which a drag reorders in place',
    ('modules/ii/sidebarLeft/music/SetsPage.qml', 'setItem.unfolded ? setItem.modelData.tracks : []'): LATER + " (a set's tracks, with no id of their own)",
    ('modules/ii/sidebarLeft/documents/DocumentsTab.qml', 'Documents.state === "" && Documents.waiting.length === 0 ? 3 : 0'): COUNT,
    ('modules/ii/library/CoverGrid.qml', 'root.cellCount'): COUNT,
    ('modules/ii/sidebarRight/BottomWidgetGroup.qml', 'root.tabs'): FIXED,
    ('modules/ii/sidebarRight/EditTilesPage.qml', 'grid.categories'): "the tile catalog's categories, " + FIXED,
    ('modules/ii/sidebarRight/calendar/CalendarMonth.qml', 'CalendarLayout.weekDaysFrom(DateTime.firstDayOfWeek)'): FIXED,
    ('modules/ii/sidebarRight/pomodoro/PomodoroWidget.qml', 'root.tabButtonList'): FIXED,
    ('modules/ii/sidebarRight/todo/TaskDetail.qml', 'root.fields'): LATER + " (a task's fields, read again with the board)",
    ('modules/ii/sidebarRight/todo/TaskDetail.qml', 'root.steps'): LATER + " (a task's steps, read again with the board)",
    ('modules/ii/sidebarRight/todo/TaskDetail.qml', 'root.item?.images ?? []'): LATER + " (a task's pictures, read again with the board)",
    ('modules/ii/sidebarRight/todo/VikunjaBoard.qml', 'dialog.images'): 'the pictures picked for a new task, which only the person changes',
    ('modules/ii/sidebarLeft/server/ServerTab.qml', 'root.checkColumns'): COUNT,
}

STATE = r'Tokens\.state\.(?:hover|focus|press)\b|Tokens\.stateLayer(?:Over)?\([^()]*,\s*0?\.\d+\s*\)'
POINTER = r'\b(?:containsMouse|containsPress|hovered|pressed|down|selected|current)\b'


def state_layers(source):
    """A state layer's opacity read outside the shared components: the file draws a hover, focus or press itself."""
    return (n for n, line in source.numbered() if re.search(STATE, line))


def state_fills(source):
    """A Rectangle filling its parent whose colour follows the pointer or a selection, or a button's background
    colour that does: a hand-made hover or selection background."""
    for number, line in source.numbered():
        value = re.search(r'\bcolBackground\w*\s*:\s*([^;]*)', line)
        # The button set's own colours (ButtonVariants.selected) are the shared fill, not one drawn by hand
        if value and re.search(POINTER, re.sub(r'\bButtonVariants(?:\.\w+)+', '', value.group(1))):
            yield number
    for block in source.blocks:
        if block.header != 'Rectangle':
            continue
        own = block.direct()
        if not any(re.search(r'\banchors\.fill\s*:\s*parent\b', text) for _, text in own):
            continue
        for number, text in own:
            value = re.match(r'\s*color\s*:\s*(.*)', text)
            if value and re.search(POINTER, value.group(1)):
                yield number


GAP = r'[\w.]*(?:[pP]adding|[mM]argins?|[gG]ap|[iI]nset)\b'
RADIUS = r'[\w.]*[rR]adius\b'


def concentric_corners(source):
    """A corner worked out as another's plus or less a padding: Tokens.concentric and Tokens.nested say which way."""
    half = r'[\w.]+\s*/\s*2'  # A pill's radius, half its height
    pattern = rf'\b\w*(?:[rR]adius|[cC]orner)\w*\s*:.*(?:(?:{RADIUS}|{half})\s*[-+]\s*{GAP}|{GAP}\s*\+\s*{RADIUS})'
    return (n for n, line in source.numbered() if re.search(pattern, line))


def unfaded_scrollers(source):
    """A scroller of Qt's own with no EdgeFade: StyledFlickable and StyledListView fade toward an edge with more past it,
    so one that is none of them carries the fade itself."""
    for block in source.blocks:
        if block.header not in ('Flickable', 'ListView', 'GridView', 'ScrollView'):
            continue
        own = [text for _, text in block.direct()]
        if not (any(re.match(r'\s*layer\.effect\s*:\s*EdgeFade\b', text) for text in own)
                and any(re.match(r'\s*layer\.enabled\s*:', text) for text in own)):
            yield block.first


def bare_buttons(source):
    """A MouseArea that clicks under a pointing hand: a button drawn by hand, with no state layer, focus or keys of
    its own. A button is one of M3's set (DESIGN.md, Which button)."""
    for block in source.blocks:
        if not re.search(r'(?:^|:\s*)MouseArea$', block.header):  # A MouseArea, or one given as a delegate
            continue
        own = [text for _, text in block.direct()]
        if any('PointingHandCursor' in text for text in own) and any(re.match(r'\s*on(?:Clicked|Pressed)\s*:', text) for text in own):
            yield block.first


def markup_texts(source):
    """A text that draws markup, or is left to Qt's guess: StyledText draws a text as written, so a tag in a title that
    came from a service is letters and no picture it names is fetched. Another format is asked for by name, and
    Qt's own Text and Label guess unless told."""
    for block in source.blocks:
        own = block.direct()
        formats = [(n, value) for n, text in own for value in re.findall(r'\btextFormat\s*(?::|=(?!=))\s*([^;\n]*)', text)]
        yield from (n for n, value in formats if not re.fullmatch(r'Text(?:Edit)?\.PlainText', value.strip()))
        if re.search(r'(?:^|:\s*)(?:\w+\.)?(?:Text|Label)$', block.header) and not formats:
            yield block.first


EVERYWHERE = {'icon read off the main thread', 'text drawn as markup', 'function QML does not have'}  # The shared components too: they are where a service's text is drawn

LIST = r'(?:^|:\s*)(?:Repeater|\w*(?:List|Grid|Path)View|MediaPageList)$'


def list_models(source):
    """Each list's model that is neither a ScriptModel nor a number, as (line, the model as written), where rows must
    outlive a refresh (LISTS). A new array resets a Repeater or a list view, so every row is made again and fades in,
    losing its hover, its focus and a press in progress; a text lint cannot tell an array behind a name from a model,
    so it asks for the type."""
    if not source.path.startswith(LISTS):
        return
    for block in source.blocks:
        if not re.search(LIST, block.header):
            continue
        for number, text in block.direct():
            model = re.match(r'\s*model\s*:\s*(.*\S)', text)
            if model and not re.match(r'\d+$|(?:ScriptModel|KeyedRows|SongRows)\b', model.group(1)):  # The others are ones, SongRows keyed by the songs' ids
                yield number, model.group(1)


def unkeyed_lists(source):
    return (number for number, model in list_models(source) if (source.path, model) not in UNKEYED)


def missing_functions(source):
    """Object.fromEntries, which Quickshell's JavaScript engine doesn't have: it fails only when the line runs, often one that's seldom reached."""
    return (n for block in source.blocks for n, text in block.direct() if re.search(r'\bObject\.fromEntries\b', text))


# The services hold what grows (a library's series, songs, documents), and the left sidebar's tabs list it
GROWS = ('services/', 'modules/ii/sidebarLeft/')


def copied_lists(source):
    """A `list<var>` where a list grows. One element read through the property can copy the whole list, so a spread, a slice or
    a loop is quadratic: 6 s over a library of 1,600 series, and nothing over a test's fifteen. A `var` holds the array itself."""
    if source.path.startswith(GROWS):
        yield from (n for n, line in source.numbered() if re.search(r'\bproperty\s+list\s*<\s*var\s*>', line))


# An icon read on the image loader's thread: KDE's icon library can't be used from two at once, and the shell crashes
# (test_icon_thread_qml has the rest of it)
def threaded_icons(source):
    for block in source.blocks:
        lines = block.direct()
        loads = [n for n, text in lines if re.search(r'\basynchronous\s*:(?!\s*false\s*(?:$|[;}/]))', text)]
        if re.search(r'\b(?:Fallback)?IconImage$', block.header):
            yield from loads
        elif re.search(r'\b(?:Styled)?Image$', block.header):  # A picture that shows an icon; StyledImage is asynchronous by itself
            kept = any(re.search(r'\basynchronous\s*:', text) for _, text in lines)
            yield from (n for n, text in lines if re.search(r'\bsource\s*:.*[iI]con', text) and (loads or 'StyledImage' in block.header and not kept))


RULES = [
    ('icon read off the main thread', 'take `asynchronous` out: IconOrSymbol says why', threaded_icons),
    ('hand-made state layer', 'use StateSurface, or a shared button', state_layers),
    ('hand-made state fill', 'use StateSurface', state_fills),
    ('hand-made concentric corner', 'use Tokens.concentric or Tokens.nested', concentric_corners),
    ('bare MouseArea button', 'use a PopupButton variant, FloatingActionButton or a ConnectedButton', bare_buttons),
    ('scroller without its edge fade', 'use StyledListView or StyledFlickable, or give it layer.effect: EdgeFade', unfaded_scrollers),
    ('text drawn as markup', "use StyledText, plain as it is; escape a service's text inside markup of your own, and say why in ALLOWED", markup_texts),
    ('function QML does not have', 'build the object with a loop or reduce', missing_functions),
    ('list copied whole as it is read', 'property var, replaced whole when it changes (a var says nothing of a push)', copied_lists),
    ('list that rebuilds its rows', 'model: ScriptModel { values: …; objectProp: the item\'s id }, or name it in UNKEYED with why', unkeyed_lists),
]


def lint(path, text):
    shared = path.startswith(SHARED) or path in DEFINITIONS
    source = Source(text, path)
    return [(path, rule, source.lines[n - 1].strip(), n, advice) for rule, advice, check in RULES
            if (path, rule) not in ALLOWED and (not shared or rule in EVERYWHERE) for n in sorted(set(check(source)))]


class ComponentLintTest(unittest.TestCase):
    def test_the_shell_draws_no_state_by_hand(self):
        found = [f for path in shell_files() for f in lint(path, (SHELL / path).read_text())]
        self.assertEqual(found, [], '\n' + '\n'.join(f'{p}:{n}: {rule} ({advice}): {code}' for p, rule, code, n, advice in found))

    def test_every_allowance_is_still_needed(self):
        files, checks = set(shell_files()), {rule: check for rule, _, check in RULES}
        stale = [(path, rule) for path, rule in ALLOWED
                 if path not in files or not any(checks[rule](Source((SHELL / path).read_text(), path)))]
        self.assertEqual(stale, [], 'an allowance whose file no longer breaks its rule: take it out')
        unkeyed = {path: {model for _, model in list_models(Source((SHELL / path).read_text(), path))}
                   for path in {path for path, _ in UNKEYED} & files}
        self.assertEqual([key for key in UNKEYED if key[1] not in unkeyed.get(key[0], ())], [],
                         'a list named in UNKEYED that is gone, or keyed now: take it out')

    def test_each_rule_fires_on_its_seeded_violation(self):
        seeds = {
            'icon read off the main thread': ['IconImage {\n source: root.icon\n asynchronous: true\n}', 'sourceComponent: IconImage {\n asynchronous: root.late\n}',
                                              'FallbackIconImage {\n asynchronous : true\n}', 'IconImage {\n asynchronous: false || root.late\n}',
                                              'StyledImage {\n source: root.iconPath\n}', 'Image {\n source: root.app.icon\n asynchronous: true\n}'],
            'function QML does not have': ['readonly property var byId: Object.fromEntries(root.rows.map(row => [row.id, row]))'],
            'hand-made state layer': [
                'color: Tokens.stateLayer(Tokens.color.onSurface, area.containsMouse ? Tokens.state.hover : 0)',
                'colBackgroundHover: Tokens.stateLayerOver(fill, ink, Tokens.state.hover)',
                'opacity: area.pressed ? Tokens.state.press : 0',
                'color: Tokens.stateLayer(Tokens.color.onSurface, 0.08)'],
            'hand-made state fill': [
                'Rectangle {\n anchors.fill: parent\n color: area.containsMouse ? Tokens.color.surfaceContainerHigh : "transparent"\n}',
                'Rectangle {\n anchors.fill: parent\n color: root.selected ? Tokens.color.secondaryContainer : Tokens.color.surfaceContainer\n}',
                'colBackground: root.current ? Tokens.color.secondaryContainer : Tokens.color.surfaceContainer'],
            'hand-made concentric corner': ['radius: card.radius - card.padding', 'buttonRadius: popupBackground.radius - Layout.margins',
                                            'topLeftRadius: leftRadius + gap', 'property real contentRadius: radius - padding',
                                            'radius: padding + inner.radius', 'radius: Appearance.sizes.tileHeight / 2 + Appearance.sizes.gridPadding'],
            'bare MouseArea button': ['MouseArea {\n anchors.fill: parent\n cursorShape: Qt.PointingHandCursor\n onClicked: root.open()\n}',
                                      'MouseArea {\n cursorShape: Qt.PointingHandCursor\n onPressed: event => root.go(event)\n}',
                                      'delegate: MouseArea {\n cursorShape: Qt.PointingHandCursor\n onClicked: root.open(index)\n}'],
            'scroller without its edge fade': ['ListView {\n model: 3\n clip: true\n}', 'Flickable {\n contentHeight: 900\n}',
                                               'GridView {\n cellWidth: 40\n}',
                                               'ListView {\n layer.effect: EdgeFade {\n target: list\n }\n}',
                                               'ListView {\n // EdgeFade some day\n clip: true\n}'],
            'text drawn as markup': ['StyledText {\n textFormat: Text.StyledText\n text: root.title\n}',
                                     'StyledText {\n text: root.body\n textFormat: Text.RichText\n}',
                                     'StyledText {\n textFormat: root.rich ? Text.MarkdownText : Text.PlainText\n}',
                                     'Text {\n text: root.title\n}', 'contentItem: Label {\n text: root.title\n}',
                                     'StyledText { text: root.body; textFormat: Text.RichText }', 'QQC2.Label {\n text: root.title\n}',
                                     'Component.onCompleted: {\n label.textFormat = Text.RichText\n}'],
            'list copied whole as it is read': ['property list<var> series: []', 'readonly property list<var> rows: root.series.filter(row => row.shown)'],
            'list that rebuilds its rows': ['Repeater {\n model: root.items\n}', 'Repeater {\n model: Jellyfin.watching.slice(0, 3)\n}',
                                            'Repeater {\n model: [{\n "id": ""\n }].concat(Bitwarden.folders)\n}',
                                            'StyledListView {\n model: root.shown\n}', 'delegate: PopupListView {\n model: rows\n}',
                                            'Repeater {\n model: scriptModel\n}'],
        }
        clean = ['StyledImage {\n asynchronous: true\n}', 'IconImage {\n asynchronous: false\n source: root.icon\n}',
                 'StyledImage {\n source: root.iconPath\n asynchronous: false // why\n}',
                 'StateSurface {\n anchors.fill: parent\n hovered: area.containsMouse\n selected: root.current\n}',
                 'color: Tokens.stateLayer(Tokens.color.onSurface, Tokens.state.disabledContent)',
                 'Rectangle { // a mark, not a background\n width: 4\n color: root.selected ? Tokens.color.onPrimary : Tokens.color.primary\n}',
                 'StyledText {\n anchors.fill: parent\n color: root.selected ? Tokens.color.onPrimary : Tokens.color.onSurface\n}',
                 '// colour: Tokens.state.hover',
                 'radius: Tokens.nested(card.radius, card.padding)', 'radius: height / 2',
                 'selectedRadius: Tokens.shape.extraSmall + (Tokens.shape.largeIncreased - Tokens.shape.extraSmall) * root.roundness',
                 'StyledListView {\n model: 3\n}',
                 'Repeater {\n model: ScriptModel {\n values: root.items\n objectProp: "key"\n }\n}',
                 'Repeater {\n model: 7\n}', 'ComboBox {\n model: root.options\n}',
                 'MouseArea {\n anchors.fill: parent\n hoverEnabled: true\n onClicked: root.dismiss()\n}',
                 'PopupButton {\n variant: "text"\n label: "Done"\n onClicked: root.close()\n}',
                 'ListView {\n clip: true\n layer.enabled: true\n layer.effect: EdgeFade {\n target: list\n }\n}',
                 'GroupButton { colBackground: Tokens.color.surfaceContainerHigh; Component.onCompleted: down = true }',
                 'StyledText {\n text: root.title\n}', 'Text {\n textFormat: Text.PlainText\n text: root.title\n}',
                 'property var series: []', 'property list<string> ids: []', 'property list<int> later: []', '// a list<var> before',
                 'TextArea {\n textFormat: TextEdit.PlainText\n}', 'StyledText { textFormat: Text.PlainText; text: root.title }', 'plain: node.textFormat === Text.PlainText', 'StyledText {\n // textFormat: Text.RichText\n}']
        folder = {'list copied whole as it is read': GROWS[0]}
        missed = {rule: [s for s in lines if rule not in {f[1] for f in lint(folder.get(rule, LISTS[0]) + 'seed.qml', s)}] for rule, lines in seeds.items()}
        self.assertEqual({rule: lines for rule, lines in missed.items() if lines}, {}, 'a rule missed its seed')
        self.assertEqual({rule for rule, *_ in RULES}, set(seeds), 'every rule has a seed')
        self.assertEqual([f for s in clean for f in lint(LISTS[0] + 'clean.qml', s) + lint(GROWS[0] + 'clean.qml', s)], [])
        self.assertEqual(lint(SHARED + 'StateSurface.qml', seeds['hand-made state layer'][0]), [],
                         'the shared components are where state is drawn')
        self.assertEqual([rule for _, rule, *_ in lint(SHARED + 'Card.qml', seeds['text drawn as markup'][0])], ['text drawn as markup'],
                         'a shared component draws a text as written too')
        self.assertEqual(lint('modules/ii/overview/SearchWidget.qml', seeds['list that rebuilds its rows'][0]), [],
                         'a list outside the bar and the sidebars is not this rule\'s')


if __name__ == '__main__':
    unittest.main()
