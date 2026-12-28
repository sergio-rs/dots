#!/usr/bin/env python3
"""The shell's text and state colours can be read on every surface level, in light mode and in dark, in isolated,
offscreen Quickshell (tests/shell_harness.py): each colour scheme of tests/schemes.json goes through the shell's own
theme loader, as a wallpaper change does, and what Tokens.color gives is measured as WCAG 2 does: 4.5:1 for text, 3:1
for a mark. The pointer on a row, a selected row, the coloured containers and the shell's transparency, over a black
wallpaper and a white one, count as surfaces too. And what isn't a token's: a selected row's own texts, the calendar's
weekdays and days outside the month, with the opacity they're drawn at, a field's placeholder, and About's links, which
must be StyledText's: Qt paints a link in Markdown or rich text a blue of its own, whatever its linkColor.

tests/schemes.json is matugen 4.2.0's, each of the shell's colour styles from a seed of its own (the default
wallpaper's first), and a red and a purple one in the two styles that keep a wallpaper's own colour (Fidelity, Content):
matugen color hex SEED --type scheme-STYLE --mode MODE --json hex --dry-run (without --dry-run it writes the desktop's
own colours)
Run with: python3 tests/run.py contrast
"""
import json
import struct
import unittest
import zlib
from pathlib import Path

from shell_harness import ShellHarnessTest

SCHEMES = json.loads((Path(__file__).parent / 'schemes.json').read_text())
SURFACES = ('surface', 'surfaceContainerLowest', 'surfaceContainerLow', 'surfaceContainer', 'surfaceContainerHigh',
            'surfaceContainerHighest')
TEXT = ('onSurface', 'onSurfaceVariant', 'subtext', 'primary', 'secondary', 'tertiary', 'error')
MARKS = ('success', 'pending', 'warning')
# What is painted on each coloured fill
PAIRS = {role: f'on{role[0].upper()}{role[1:]}' for name in ('primary', 'secondary', 'tertiary', 'error', 'success')
         for role in (name, f'{name}Container')}
# The levels a see-through surface can sit on, and a hovered one of them: a row's own container is solid
LEVELS = ('surface', 'surfaceContainerLow', 'surfaceContainer', 'surfaceContainerHigh', 'surfaceContainerHighest')
HOVERED_LEVELS = LEVELS[:3]
WALLPAPERS = {'black': 0, 'white': 255}

HARNESS = '''//@ pragma UseQApplication
//@ pragma Env QT_QUICK_CONTROLS_STYLE=Basic
import qs
import qs.services
import qs.modules.common
import qs.modules.common.widgets
import qs.modules.settings
import qs.modules.ii.bar
import qs.modules.ii.sidebarRight.calendar
import QtQuick
import Quickshell

ShellRoot {
    id: harness
    readonly property var schemes: SCHEMES
    readonly property var roles: ROLES
    readonly property var levels: LEVELS
    // Each scheme's tokens; with `through`, what the transparency makes of its surfaces
    function read(through) {
        return harness.schemes.map(scheme => {
            MaterialThemeLoader.applyColors(JSON.stringify(scheme.colors));
            const out = {};
            harness.roles.forEach(role => out[role] = String(Tokens.color[role]));
            out.rowTexts = {};
            harness.texts(row).filter(text => text.visible && text.text.length > 0).forEach(text => out.rowTexts[text.text] = String(text.color));
            if (through) {
                out.panelLetsThrough = Appearance.backgroundTransparency;
                harness.levels.forEach(level => out["through " + level] = { color: String(Tokens.seeThrough[level]), opacity: Tokens.seeThrough[level].a });
            }
            return out;
        });
    }
    readonly property var wallpapers: WALLPAPERS
    property int wallpaper: -1
    // A wallpaper is read off the main thread, so the next step waits for its colour
    Timer {
        id: throughWallpapers
        interval: 600
        onTriggered: {
            if (harness.wallpaper >= 0)
                console.log("TEST through" + harness.wallpaper + ": " + JSON.stringify(harness.read(true)));
            if (++harness.wallpaper === harness.wallpapers.length) {
                console.log("TEST load ok: true");
                Qt.quit();
                return;
            }
            Config.options.appearance.transparency.enable = true;
            Config.options.background.wallpaperPath = harness.wallpapers[harness.wallpaper];
            restart();
        }
    }

    FloatingWindow {
        implicitWidth: 900
        implicitHeight: 900
        About { id: about; anchors.fill: parent }
        CalendarMonth { id: month }
        PopupRow { id: row; width: 400; segmented: true; tappable: true; showChevron: false; selected: true; label: "label"; subtitle: "subtitle"; tag: "tag"; value: "value" }
        MaterialTextField { id: field; placeholderText: "Name" }
        MaterialTextArea { id: area; placeholderText: "Notes" }
        StyledTextArea { id: plainArea; placeholderText: "Notes" }
        ToolbarTextField { id: search; placeholderText: "Search" }
    }

    function texts(item) {
        const own = item.linkColor !== undefined && item.textFormat !== undefined ? [item] : [];
        return own.concat(...Array.from(item.children).map(child => harness.texts(child)));
    }
    // Where a click on the text opens something, and what
    function link(text) {
        for (let x = 0; x < text.contentWidth; x += 4)
            if (text.linkAt(x, text.height / 2).length > 0)
                return text.linkAt(x, text.height / 2);
        return "";
    }
    // A calendar cell's text: its colour, with the opacity it and what holds it are drawn at
    function drawn(text) {
        let opacity = 1;
        for (let item = text; item && item !== month; item = item.parent)
            opacity *= item.opacity;
        return { color: String(text.color), opacity };
    }
    function shown() {
        const cells = harness.texts(month);
        const day = kind => harness.drawn(cells.find(text => text.parent.parent?.isToday === kind && text.parent.parent.enabled));
        const out = { weekday: harness.drawn(cells.find(text => text.text === "Mo")), outsideDay: day(-1), day: day(0) };
        for (const [name, input] of Object.entries({ field, area, plainArea, search }))
            out[name + "Placeholder"] = { color: String(input.placeholderTextColor), opacity: 1 };
        return out;
    }

    StepTimer {
        interval: 600 // Past the calendar's and the page's colour fades, as a scheme comes
        property int step: -1
        running: Config.ready && ForkConfig.ready
        onFired: {
            if (step >= 0)
                console.log("TEST " + step + ": " + JSON.stringify(harness.shown()));
            if (++step < harness.pick.length) {
                MaterialThemeLoader.applyColors(JSON.stringify(harness.schemes[harness.pick[step]].colors));
                return;
            }
            SystemInfo.homeUrl = 'https://example.org/?a=1&b="2"';
            SystemInfo.repoUrl = "https://example.com/user/dots";
            console.log("TEST links: " + JSON.stringify(harness.texts(about).map(text => ({ format: text.textFormat, link: harness.link(text),
                follows: Qt.colorEqual(text.linkColor, Tokens.color.primary) })).filter(text => text.link.length > 0)));
            console.log("TEST styledText: " + Text.StyledText);
            console.log("TEST tokens: " + JSON.stringify(harness.read(false)));
            throughWallpapers.start();
        }
    }
    readonly property var pick: PICK
}
'''


def luminance(colour):
    channels = [int(colour[-6:][i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return sum(weight * (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
               for weight, c in zip((0.2126, 0.7152, 0.0722), channels))


def seen(drawn, surface):
    """A colour drawn at an opacity over a surface, as the one colour it comes to."""
    channel = lambda colour, i: int(colour[-6:][i:i + 2], 16)
    return '#' + ''.join(f'{round(channel(surface, i) + (channel(drawn["color"], i) - channel(surface, i)) * drawn["opacity"]):02x}'
                         for i in (0, 2, 4))


def hovered(surface, ink):
    """A surface under the pointer: M3's state layer, its content's colour at 8%."""
    return seen({'color': ink, 'opacity': 0.08}, surface)


def selected_row(tokens):
    """A selected row's fill in each state: at rest, and with the pointer on it and pressed, whose layer is onSurface in a
    group's row (PopupRow) and onSecondaryContainer in one of its own (PillState, StateSurface)."""
    fill = tokens['secondaryContainer']
    yield 'selected', fill
    for ink in ('onSurface', 'onSecondaryContainer'):
        for state, opacity in (('hovered', 0.08), ('pressed', 0.10)):
            yield f'selected, {state} ({ink})', seen({'color': tokens[ink], 'opacity': opacity}, fill)


def picture(path, level):
    """A plain grey PNG, 8 by 8."""
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 8, 8, 8, 0, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress((b'\0' + bytes([level] * 8)) * 8)) + chunk(b'IEND', b''))


def contrast(one, other):
    light, dark = sorted((luminance(one), luminance(other)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


class ContrastTest(ShellHarnessTest):
    KEPT_SERVICES = ShellHarnessTest.KEPT_SERVICES + ('MaterialThemeLoader.qml', 'SystemInfo.qml', 'GoogleCalendar.qml', 'GoogleCloud.qml')
    CONFIG = {'bar': {'googleCalendar': {'enable': False}}}
    # One scheme per mode for what is drawn, the default wallpaper's, as it reads the tokens; every scheme for those
    PICK = [next(i for i, scheme in enumerate(SCHEMES) if scheme['mode'] == mode) for mode in ('dark', 'light')]
    SHELL = (HARNESS.replace('SCHEMES', json.dumps(SCHEMES)).replace('PICK', json.dumps(PICK))
             .replace('ROLES', json.dumps(sorted({*SURFACES, *TEXT, *MARKS, *PAIRS, *PAIRS.values()})))
             .replace('LEVELS', json.dumps(LEVELS)))
    maxDiff = None

    def run_once(self):
        shell = self.config / 'shell.qml'
        for name, level in WALLPAPERS.items():
            picture(self.scratch / f'{name}.png', level)
        shell.write_text(shell.read_text().replace('WALLPAPERS', json.dumps([str(self.scratch / f'{name}.png') for name in WALLPAPERS])))
        values = self.run_harness()
        self.schemes = [(f"{scheme['mode']} {scheme['style']} {scheme['seed']}", tokens)
                        for scheme, tokens in zip(SCHEMES, json.loads(values['tokens']), strict=True)]
        self.shown = [(*self.schemes[index], json.loads(values[str(step)])) for step, index in enumerate(self.PICK)]
        self.through = {wallpaper: [(name, read) for (name, _), read in zip(self.schemes, json.loads(values[f'through{i}']), strict=True)]
                        for i, wallpaper in enumerate(WALLPAPERS)}
        self.links = json.loads(values['links'])
        self.styled_text = int(values['styledText'])

    def weak(self, roles, least):
        """Each role under `least` on a surface level, in any scheme."""
        return [f'{name}: {role} on {surface} {contrast(tokens[role], tokens[surface]):.2f}'
                for name, tokens in self.schemes for role in roles for surface in SURFACES
                if contrast(tokens[role], tokens[surface]) < least]

    def test_the_schemes_are_several_in_each_mode(self):
        self.assertEqual(len({json.dumps(tokens) for _, tokens in self.schemes}), len(SCHEMES))
        for mode in ('dark', 'light'):
            self.assertEqual(len({scheme['style'] for scheme in SCHEMES if scheme['mode'] == mode}), 9)
            # A saturated colour in the styles that keep it, where a container comes out as strong as the wallpaper
            self.assertLessEqual({('#ff0000', 'fidelity'), ('#8000ff', 'fidelity'), ('#d01020', 'content'), ('#a020f0', 'content')},
                                 {(scheme['seed'], scheme['style']) for scheme in SCHEMES if scheme['mode'] == mode})

    def test_text_reads_on_every_surface(self):
        self.assertEqual(self.weak(TEXT, 4.5), [])

    def test_a_state_mark_shows_on_every_surface(self):
        self.assertEqual(self.weak(MARKS, 3), [])

    # A row's container is surfaceContainerHigh; grey text is held on the level above it too. No row has a text in
    # secondary, the navigation rail's own label.
    def test_text_reads_on_a_row_under_the_pointer(self):
        weak = []
        for name, tokens in self.schemes:
            under = {surface: hovered(tokens[surface], tokens['onSurface']) for surface in SURFACES}
            weak += [f'{name}: {role} on a hovered {surface} {contrast(tokens[role], fill):.2f}'
                     for surface, fill in under.items() for role in TEXT if role != 'secondary'
                     and (role == 'subtext' or surface != 'surfaceContainerHighest') and contrast(tokens[role], fill) < 4.5]
        self.assertEqual(weak, [])

    # A row's icons, chevron, focus ring and state colours stay as they are when it is selected; its text takes the container's own
    def test_a_selected_rows_marks_show(self):
        weak = []
        for name, tokens in self.schemes:
            for state, under in selected_row(tokens):
                weak += [f'{name}: {mark} on a {state} row {contrast(tokens[mark], under):.2f}'
                         for mark in (*MARKS, 'error', 'primary', 'secondary', 'tertiary', 'subtext', 'onSurfaceVariant') if contrast(tokens[mark], under) < 3]
        self.assertEqual(weak, [])

    def test_a_selected_rows_texts_read(self):
        for _, tokens in self.schemes:
            self.assertEqual(set(tokens['rowTexts']), {'label', 'subtitle', 'tag', 'value'})
        self.assertEqual([f'{name}: the {text} of a {state} row {contrast(colour, under):.2f}' for name, tokens in self.schemes
                          for state, under in selected_row(tokens) for text, colour in tokens['rowTexts'].items()
                          if contrast(colour, under) < 4.5], [])

    def test_text_reads_on_the_container_it_pairs_with(self):
        self.assertEqual([f'{name}: {ink} on {fill} {contrast(tokens[ink], tokens[fill]):.2f}' for name, tokens in self.schemes
                          for fill, ink in PAIRS.items() if contrast(tokens[ink], tokens[fill]) < 4.5], [])

    def test_a_container_is_light_in_light_mode_and_dark_in_dark(self):
        self.assertEqual([name for name, tokens in self.schemes
                          if (luminance(tokens['successContainer']) > 0.2) != name.startswith('light')], [])

    def through_the_panel(self, tokens, wallpaper):
        """What each see-through level comes to over a wallpaper: on the level under it, and straight on the panel."""
        level = lambda name: tokens[f'through {name}']
        panel = seen(level('surface'), '#' + f'{WALLPAPERS[wallpaper]:02x}' * 3)
        yield 'surface', panel
        under = panel
        for name in LEVELS[1:]:
            under = seen(level(name), under)
            yield name, under
            yield name, seen(level(name), panel)

    def test_text_reads_with_transparency_on(self):
        weak = []
        for wallpaper, schemes in self.through.items():
            for name, tokens in schemes:
                for level, fill in self.through_the_panel(tokens, wallpaper):
                    states = [('', fill)] + [(' hovered', hovered(fill, tokens['onSurface']))] * (level in HOVERED_LEVELS)
                    weak += [f'{name}, {wallpaper} wallpaper: {role} on{state} {level} {contrast(tokens[role], under):.2f}'
                             for state, under in states for role in TEXT + MARKS
                             if contrast(tokens[role], under) < (3 if role in MARKS else 4.5)]
        self.assertEqual(weak, [])

    def test_the_wallpaper_still_shows_through_the_panel(self):
        for mode in ('dark', 'light'):
            shows = {tokens['panelLetsThrough'] > 0 for name, tokens in self.through['black'] if name.startswith(mode)}
            self.assertEqual(shows, {True}, mode)

    def test_grey_text_stays_quieter_than_a_label(self):
        louder = [f'{name}: {surface}' for name, tokens in self.schemes for surface in SURFACES
                  if contrast(tokens['subtext'], tokens[surface]) > contrast(tokens['onSurfaceVariant'], tokens[surface]) - 1]
        self.assertEqual(louder, [])

    def test_the_calendar_and_a_placeholder_read(self):
        weak = [f'{name}: {what} on {surface} {contrast(seen(drawn, tokens[surface]), tokens[surface]):.2f}'
                for name, tokens, shown in self.shown for what, drawn in shown.items() for surface in SURFACES
                if contrast(seen(drawn, tokens[surface]), tokens[surface]) < 4.5]
        self.assertEqual(weak, [])

    def test_a_weekday_and_a_day_outside_the_month_stay_quieter_than_a_day(self):
        louder = [f'{name}: {what} on {surface}' for name, tokens, shown in self.shown for what in ('weekday', 'outsideDay')
                  for surface in SURFACES if contrast(seen(shown[what], tokens[surface]), tokens[surface])
                  > contrast(seen(shown['day'], tokens[surface]), tokens[surface]) - 1]
        self.assertEqual(louder, [])

    # Only StyledText follows linkColor; primary's contrast is above
    def test_the_links_in_about_take_the_themes_colour(self):
        self.assertEqual({link['link'] for link in self.links},
                         {'https://example.org/?a=1&b=%222%22', 'https://example.com/user/dots', 'https://github.com/end-4/dots-hyprland'})
        self.assertEqual([link for link in self.links if link['format'] != self.styled_text or not link['follows']], [])


if __name__ == '__main__':
    unittest.main()
