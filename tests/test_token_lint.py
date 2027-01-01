#!/usr/bin/env python3
"""The shell's QML follows DESIGN.md's motion and token rules: no duration or curve of its own, no scale grown from
nothing, no exit slower than its entry, no see-through colour laid over content to hide it, no text in the colour of a
line, no Markdown drawn by Qt, whose links are a blue of its own, no end-4 colour, rounding or motion, and no literal colour, radius, gap or margin.

A lint kept as a test. It is the one deliberate exception to CLAUDE.md's "don't assert on QML source text": it
forbids classes of text, and never requires a string. It reads every QML file of the shell, end-4's too, as all of
the UI is on the Pixel's design, and tolerates nothing: only the token definitions (DEFINITIONS) and a file a rule's
subject comes from (EXEMPT) are left out. Each rule is shown to fire on a seeded violation.
Run with: python3 tests/run.py token_lint
"""
import functools
import re
import subprocess
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SHELL_PATH = 'dots/.config/quickshell/ii'
SHELL = REPO / SHELL_PATH

# Where the tokens are defined, so the one place their colours, numbers and curves belong.
DEFINITIONS = {'modules/common/Appearance.qml', 'modules/common/Tokens.qml', 'modules/common/TokenOnColors.qml',
               'modules/common/MotionToken.qml'}
# A rule a file is the source of, not a user of: (path, rule) -> why
EXEMPT = {
    ('modules/common/functions/ColorUtils.qml', 'Qt.rgba colour'): 'the colour maths every token is built with',
    ('services/MaterialThemeLoader.qml', 'end-4 scheme colour'): 'it writes the wallpaper\'s scheme into Appearance.m3colors',
    ('modules/ii/overlay/crosshair/CrosshairContent.qml', 'hex colour'): 'the palette of Valorant\'s crosshair codes, the game\'s colours',
    ('modules/common/Fixture.qml', 'hex colour'): 'a colour the user copied, which the clipboard shows',
    ('modules/common/Config.qml', 'numeric radius'): 'the user settings\' defaults, keys of fork.json and config.json',
    ('modules/common/Config.qml', 'numeric margin'): 'the user settings\' defaults, keys of fork.json and config.json',
}
# A wait, not a motion: a property a `duration:` reads that says how long something stays, which no motion token
# holds. (path, property) -> what waits
WAITS = {
    ('ReloadPopup.qml', 'shownFor'): 'how long the reload popup stays up, which its countdown bar runs down',
    ('modules/common/widgets/SettingsGroup.qml', 'pointedFor'): 'how long the option a search led to stays marked',
}

NUMBER = r'(?<![\w.])\d+(?:\.\d*)?(?![\w.])'
ZERO = re.compile(r'(?<![\w.])0(?:\.0*)?(?![\w.\d])')
SEE_THROUGH = re.compile(r'Tokens\.seeThrough\.|Appearance\.colors\.(?:colLayer\d(?!Base)|colSurfaceContainer)')
# A view's transition for what leaves, by the one for what comes
TRANSITION_PAIRS = {'exit': 'enter', 'remove': 'add', 'pushExit': 'pushEnter', 'popExit': 'popEnter', 'replaceExit': 'replaceEnter'}
COMING = re.compile(r'^\s*(!?)\s*\(?\s*[\w.]*\b(?:shown|open|opened|visible|active|expanded|showing|entering)\b')


class Block:
    """A `Header { ... }` of a file: its lines (first and last, counted from 1), the block it sits in, and its own text
    by line, without its children's."""

    def __init__(self, header, first, parent):
        self.header, self.first, self.last, self.parent, self.own = header, first, first, parent, {}

    def direct(self):
        return sorted(self.own.items())


class Source:
    """A QML file with its comments blanked (self.lines), and its blocks, the file's top level first."""

    def __init__(self, text, path=''):
        self.path = path
        top = Block('', 1, None)
        self.blocks, stack, cleaned = [top], [top], []
        state, number, header, i = None, 1, '', 0  # state: None, a comment's '//' or '/*', or a string's quote
        while i < len(text):
            char, pair = text[i], text[i:i + 2]
            if state == '/*' and pair == '*/' or not state and pair in ('//', '/*'):
                out, state = '  ', None if state else pair
            elif state in ('//', '/*'):
                out = char if char == '\n' else ' '
                state = None if char == '\n' and state == '//' else state
                header += out  # A comment's line ends as any other, or the block under it takes its line for a header
            elif state:
                out = pair if char == '\\' else char
                state = None if char == state else state
            else:
                out = char
                state = char if char in '"\'`' else None
                if char == '{':
                    block = Block(header.strip().splitlines()[-1].strip() if header.strip() else '', number, stack[-1])
                    self.blocks.append(block)
                    stack.append(block)
                elif char == '}' and len(stack) > 1:
                    stack.pop().last = number
                header = '' if char in '{};' else header + char
            cleaned.append(out)
            if out not in '{}' or state:
                stack[-1].own[number] = stack[-1].own.get(number, '') + out
            number += char == '\n'
            i += len(out)
        top.last = number
        self.lines = ''.join(cleaned).split('\n')

    def numbered(self, first=1, last=None):
        return [(n, self.lines[n - 1]) for n in range(first, (last or len(self.lines)) + 1)]


def durations():
    """Each motion token's duration in ms, by the name a component reads it through."""
    found = {}
    group = None
    for line in (SHELL / 'modules/common/Tokens.qml').read_text().splitlines():
        if m := re.match(r'(\s*)readonly property QtObject (standard|expressive): QtObject \{', line):
            group = (m.group(2), m.group(1))
        elif group and line == group[1] + '}':
            group = None
        elif m := re.search(r'property MotionToken (\w+): MotionToken \{ settle: (\d+)', line):
            name = f'{group[0]}.{m.group(1)}' if group else m.group(1)
            found[f'Tokens.motion.{name}'] = int(m.group(2))
        elif m := re.search(r'property MotionToken (\w+): (?:motion\.)?((?:standard|expressive)\.\w+)$', line.strip()):
            name = f'{group[0]}.{m.group(1)}' if group else m.group(1)
            found[f'Tokens.motion.{name}'] = found[f'Tokens.motion.{m.group(2)}']
    return found


@functools.cache
def spatial_tokens():
    """The motion tokens Reduce motion takes to 0 (`spatial: true`), by the name a component reads them through."""
    found, group = {}, None
    for line in (SHELL / 'modules/common/Tokens.qml').read_text().splitlines():
        if m := re.match(r'(\s*)readonly property QtObject (standard|expressive): QtObject \{', line):
            group = (m.group(2), m.group(1))
        elif group and line == group[1] + '}':
            group = None
        elif m := re.search(r'property MotionToken (\w+): (?:MotionToken \{.*\bspatial: (\w+)|(?:motion\.)?((?:standard|expressive)\.\w+)$)', line.strip()):
            name = f'Tokens.motion.{group[0]}.{m.group(1)}' if group else f'Tokens.motion.{m.group(1)}'
            found[name] = m.group(2) == 'true' if m.group(2) else found[f'Tokens.motion.{m.group(3)}']
    return {name for name, spatial in found.items() if spatial}


def resolve(expression, table):
    """The duration an expression comes to, in ms, or None when it reads something the lint can't follow."""
    expression = expression.strip().rstrip(',')
    if re.fullmatch(r'\d+', expression):
        return int(expression)
    token = re.fullmatch(r'(Tokens\.motion\.[\w.]+?)\.duration', expression)
    return table.get(token.group(1)) if token else None


def raw_durations(source, table):
    for number, line in source.numbered():
        value = re.search(r'\b(?:duration|\w+Duration)\s*[:=]\s*(.+)', line)
        if value and any(float(n) > 0 for n in re.findall(NUMBER, value.group(1))):
            yield number
    yield from held_in_properties(source, r'\bduration', branches=True, but=WAITS)


def raw_easings(source, table):
    for number, line in source.numbered():
        if re.search(r'\bEasing\.(?!BezierSpline\b)\w+|\bbezierCurve\s*:\s*\[', line):
            yield number


def scales_from_zero(source, table):
    def from_zero(block, key):
        return [n for n, text in block.direct() for value in re.findall(rf'\b{key}\s*:\s*([^;\n]+)', text) if ZERO.search(value)]

    for block in source.blocks:
        if (re.search(r'(?:Animation|Animator) on scale$|^ScaleAnimator$', block.header) or re.search(r'Animation$', block.header)
                and re.search(r'\bpropert(?:y|ies)\s*:\s*"[^"]*\b[xy]?[sS]cale\b', ''.join(block.own.values()))):
            yield from from_zero(block, 'from')
        if any(child.parent is block and child.header == 'Behavior on scale' for child in source.blocks):
            yield from from_zero(block, 'scale')


TOKEN_READ = r'(Tokens\.motion\.(?:(?:standard|expressive)\.)?\w+\b)(?!\.(?:settle|type|bezierCurve)\b)'
OPACITY = r'\bpropert(?:y|ies)\s*:\s*"[^"]*\b(?:opacity|[\w.]*[cC]olou?r\w*)\b'


def fades_on_travel(source, table):
    """An opacity or a colour animated on a token Reduce motion takes to 0, so that with it on the fade is gone too: a
    Behavior or animation of one, or a token's animation made for one (`createObject(this, { property: "opacity" })`)."""
    spatial = spatial_tokens()
    for block in source.blocks:
        own = ''.join(block.own.values())
        if re.fullmatch(r'Behavior on (?:opacity|[\w.]*[cC]olou?r\w*)|ColorAnimation(?: on [\w.]+)?|\w*Animation on opacity|OpacityAnimator', block.header):
            lines = source.numbered(block.first, block.last)
        elif re.search(OPACITY, own):
            lines = block.direct()
        else:
            continue
        yield from (n for n, line in lines if spatial & set(re.findall(TOKEN_READ, line)))
    text = '\n'.join(source.lines)
    for call in re.finditer(TOKEN_READ + r'\.numberAnimation\.createObject\((?:[^(){}]|\([^()]*\)|\{(?:[^{}()]|\([^()]*\))*\})*', text):
        if call.group(1) in spatial and re.search(OPACITY, call.group(0)):
            yield text.count('\n', 0, call.start()) + 1


def unseeded_easings(source, table):
    """An animation given no duration (Qt's 250 ms), or no curve or only half of one (Qt runs it linear), in its block
    or from code by its name (`fade.duration = ...`)."""
    text = '\n'.join(source.lines)
    for block in source.blocks:
        own = ''.join(block.own.values())
        if not re.search(r'\b(?:(?:Number|Color|Property|Rotation)Animation(?: on [\w.]+)?|\w+Animator)$', block.header) or re.search(r'\bduration\s*:\s*0(?:\.0*)?(?![\d.])', own):
            continue
        name = re.search(r'\bid\s*:\s*(\w+)', own) or re.search(r'\bproperty \w+ (\w+)\s*:\s*\w+$', block.header)
        given = lambda key: re.search(rf'\b{key}\s*:', own) or name and re.search(rf'\b{name.group(1)}\.{key}\s*=(?!=)', text)
        if not (given('duration') and given(r'easing\.type') and given(r'easing\.bezierCurve')):
            yield block.first


def longest(source, table, first=1, last=None):
    """The longest duration the lines read that the lint can follow, or None."""
    found = [resolve(v, table) for _, l in source.numbered(first, last) for v in re.findall(r'\bduration\s*:\s*([^;}]+)', l)]
    return max((d for d in found if d is not None), default=None)


def slower_exits(source, table):
    sides = {}
    for block in source.blocks:
        if side := re.match(r'(\w+)\s*:\s*\w*Transition$', block.header):
            sides[block.parent, side.group(1)] = block
    for (parent, name), leaving in sides.items():
        coming = sides.get((parent, TRANSITION_PAIRS.get(name)))
        times = coming and (longest(source, table, coming.first, coming.last), longest(source, table, leaving.first, leaving.last))
        if times and None not in times and times[1] > times[0]:
            yield leaving.first
    for number, line in source.numbered():
        pair = re.search(r'\bduration\s*:\s*([^?;}]+)\?([^:]+):([^;}]+)', line)
        coming = pair and COMING.match(pair.group(1))
        if coming:
            enter, leave = (resolve(pair.group(2), table), resolve(pair.group(3), table))[::-1 if coming.group(1) else 1]
            if None not in (enter, leave) and leave > enter:
                yield number


def see_through_overlays(source, table):
    covers = [(b.first, b.last) for b in source.blocks if re.search(r'\b(?:ScrollEdgeFade|GradientStop)$', b.header)]
    for number, line in source.numbered():
        if SEE_THROUGH.search(line) and (re.match(r'\s*\w*(?:[fF]ade|[mM]ask|[sS]crim)\w*\s*:', line)
                                         or any(f <= number <= l for f, l in covers)):
            yield number


def outline_texts(source, table):
    """A text, or a field's placeholder, in the colour of a line: outline and outlineVariant are too weak to read."""
    for block in source.blocks:
        text = re.search(r'\b(?:\w+Text|Text|PopupBadge)$', block.header)
        yield from (n for n, line in block.direct() if re.search(r'\bTokens\.color\.outline(?:Variant)?\b', line)
                    and (text or 'placeholderTextColor' in line))


def line_rule(pattern):
    return lambda source, table: (n for n, l in source.numbered() if re.search(pattern, l))


def held_in_properties(source, key, branches=False, but=()):
    """A property given a bare number that a `key: name` or `key: root.name` reads: `property real corner: 12` read by
    `radius: root.corner`, or `property int fadeTime: 250` read by `duration: root.fadeTime`. With `branches`, a number
    in a branch of its ternary too (`property int fadeTime: root.slow ? 400 : 250`, on one line or with a branch on
    each), though not one in its condition (`rows.length > 1 ? ...`). Not a property `but` names, by the file's path
    and its own name."""
    held = set(re.findall(key + r'\s*:\s*(?:\w+\.)?([a-z]\w*)\s*(?:$|[;}])', '\n'.join(source.lines), re.M))
    for number, line in source.numbered():
        if m := re.match(r'\s*(?:readonly\s+)?property\s+\w+\s+(\w+)\s*:\s*(.*)', line):
            name, value = m.groups()
            bare = re.search(NUMBER, value) and not re.search(r'[a-zA-Z]', value)
            for more in source.lines[number:]:  # A ternary with its branches on lines of their own
                if not re.match(r'\s*[?:]', more):
                    break
                value += more
            after = re.split(r'\?(?!\.)', value, maxsplit=1)[1:]
            branch = branches and any(float(n) > 0 for n in re.findall(NUMBER, ''.join(after)))
            if name in held and (bare or branch) and (source.path, name) not in but:
                yield number


APPEARANCE = r'\bAppearance\s*\??\.\s*'
MARGIN_KEY = r'\b\w*(?:[mM]argins?|[pP]adding)\w*'
SIZE = r'(?:[1-9]\d*(?:\.\d+)?|0\.\d*[1-9]\d*)(?![\d.])'
COLOUR_KEY = r'\b(?:\w*[cC]olou?r\w*|col[A-Z]\w*|tint|foreground)'
RADIUS_KEY = r'\b\w*(?:[rR]adius|[cC]orner)\w*'

# (rule, what to do instead, the check)
RULES = [
    ('raw duration', 'read Tokens.motion.*', raw_durations),
    ('raw easing', 'read the token\'s type and bezierCurve', raw_easings),
    ('fade on a travel token', 'fade on an effects token (standard.*Effects, exit, fadeThroughIn), which Reduce motion keeps',
     fades_on_travel),
    ('no easing', 'read the token\'s type and bezierCurve too', unseeded_easings),
    ('scale from 0', 'grow from 95% with a fade', scales_from_zero),
    ('exit slower than entry', 'leave on a token no longer than the entry\'s', slower_exits),
    ('see-through overlay', 'fade the content itself (EdgeFade), or cover it in a solid Tokens.color',
     see_through_overlays),
    ('text in a line\'s colour', 'use Tokens.color.subtext, the quietest a text goes', outline_texts),
    # Two pages had a link nobody could read in one of the modes: Qt's Markdown ignores linkColor
    ('links in Qt\'s blue', 'use Text.StyledText with StringUtils.link, or MarkdownView for Markdown someone else wrote',
     line_rule(r'\bText\.MarkdownText\b')),
    ('end-4 colour', 'use Tokens.color or Tokens.seeThrough', line_rule(APPEARANCE + r'colors\b')),
    ('end-4 scheme colour', 'use Tokens.color, or Tokens.dark for the scheme\'s darkness', line_rule(APPEARANCE + r'm3colors\b')),
    ('end-4 rounding', 'use Tokens.shape', line_rule(APPEARANCE + r'rounding\b')),
    ('end-4 motion', 'use Tokens.motion', line_rule(APPEARANCE + r'animation(?:Curves)?\b')),
    ('hex colour', 'use Tokens.color', line_rule(r'"#[0-9a-fA-F]{3,8}"')),
    ('Qt.rgba colour', 'use Tokens.color', line_rule(r'Qt\.rgba\(')),
    # A colour property given a string (after `:` or `?`) other than "transparent"
    ('named colour', 'use Tokens.color', line_rule(
        COLOUR_KEY + r'\s*:.*[:?]\s*"(?!transparent")[a-zA-Z]+"|' + COLOUR_KEY + r'\s*:\s*"(?!transparent")[a-zA-Z]+"')),
    # A number as a radius's value, or as one branch of a radius's ternary
    ('numeric radius', 'use Tokens.shape', line_rule(RADIUS_KEY + r'\s*:\s*-?\d|' + RADIUS_KEY + r'\s*:.*[?:]\s*-?\d')),
    ('numeric radius', 'use Tokens.shape', lambda source, table: held_in_properties(source, r'\b\w*[rR]adius\w*')),
    ('numeric gap', 'use Tokens.space', line_rule(r'\b\w*[sS]pacing\s*:\s*(?:.*[?:]\s*)?[1-9]')),
    # A number as a margin's or padding's value, as one branch of its ternary, or added to or taken from it last
    # (`x + 4`); not a factor or an index (`2 * x`, `length - 1 ? a : b`), which is arithmetic, not a size
    ('numeric margin', 'use Appearance.sizes or Tokens.space', line_rule(
        MARGIN_KEY + rf'\s*:\s*(?:.*[?:]\s*)?(?:-?{SIZE}|\(+-?{SIZE}(?!\s*[-+*/]))|'
        + MARGIN_KEY + rf'\s*:.*[\w)\]]\s*[+-]\s*\(*{SIZE}\s*\)*\s*(?:[;}}]|$)')),
    ('numeric margin', 'use Appearance.sizes or Tokens.space', lambda source, table: held_in_properties(source, MARGIN_KEY)),
    # A font's axes set by hand leave its optical size at the font's default, not its text's size
    ('font axes without opsz', 'set the text\'s `axes`, which StyledText and the shared text widgets draw at its size',
     line_rule(r'\bvariableAxes\s*(?::|=(?!=))')),
    # Tracking is the size's (Appearance.font.trackingAt), written with the optical size
    ('letter spacing by hand', 'leave it to the text\'s size (Appearance.font.keepAtSize)', line_rule(r'\bletterSpacing\s*(?::|=(?!=))')),
]


def lint(path, text, table):
    source = Source(text, path)
    return [(path, rule, source.lines[n - 1].strip(), n, advice) for rule, advice, check in RULES if (path, rule) not in EXEMPT
            for n in sorted(set(check(source, table)))]


def shell_files():
    """The shell's QML files, tracked or new, relative to the shell's folder."""
    listed = subprocess.run(['git', '-C', str(REPO), 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--', f'{SHELL_PATH}/*.qml'],
                            capture_output=True, text=True, check=True).stdout.split('\0')
    return sorted(p.removeprefix(SHELL_PATH + '/') for p in listed if p and (REPO / p).is_file())


def slower_paired_exits(table, texts):
    """Each Exit that runs longer than its Enter: a token (Tokens.motion's popupSwitchExit and popupSwitchEnter, or its
    exit and enter), or a file (FooExit.qml and FooEnter.qml), from texts, its text by its path."""
    pairs = [(name, name[:-4] + 'Enter') for name in table if name.endswith('Exit')] + [('Tokens.motion.exit', 'Tokens.motion.enter')]
    slower = [leave for leave, enter in pairs if leave in table and enter in table and table[leave] > table[enter]]
    spans = {path: longest(Source(text), table) for path, text in texts.items()}
    return slower + [leave for leave in spans if leave.endswith('Exit.qml') and None not in (spans[leave], spans.get(leave[:-8] + 'Enter.qml'))
                     and spans[leave] > spans[leave[:-8] + 'Enter.qml']]

def report(found):
    return '\n' + '\n'.join(f'{path}:{n}: {rule} ({advice}): {code}' for path, rule, code, n, advice in found)


class TokenLintTest(unittest.TestCase):
    def test_the_shell_breaks_no_rule(self):
        table = durations()
        found = [f for path in shell_files() if path not in DEFINITIONS for f in lint(path, (SHELL / path).read_text(), table)]
        self.assertEqual(found, [], report(found))
        sources = {path: Source((SHELL / path).read_text()) for path, _ in WAITS}
        stale = [(path, name) for path, name in WAITS
                 if not any(re.search(rf'\bproperty\s+\w+\s+{name}\b', sources[path].lines[n - 1])
                            for n in held_in_properties(sources[path], r'\bduration', branches=True))]
        self.assertEqual(stale, [], 'a wait in WAITS that no duration reads any more: take it out')

    def test_no_exit_outlasts_its_entry(self):
        table = durations()
        self.assertLessEqual({'Tokens.motion.popupSwitchEnter', 'Tokens.motion.popupSwitchExit', 'Tokens.motion.enter',
                              'Tokens.motion.exit', 'Tokens.motion.standard.fastEffects'}, set(table),
                             'durations() no longer reads the tokens\' file')
        texts = {path: (SHELL / path).read_text() for path in shell_files() if re.search(r'(Enter|Exit)\.qml$', path)}
        self.assertEqual(slower_paired_exits(table, texts), [])
        seeded = {'w/FooEnter.qml': 'Transition { NumberAnimation { duration: Tokens.motion.exit.duration } }',
                  'w/FooExit.qml': 'Transition { NumberAnimation { duration: Tokens.motion.enter.duration } }'}
        self.assertEqual(slower_paired_exits(table, seeded), ['w/FooExit.qml'])
        self.assertEqual(slower_paired_exits({**table, 'Tokens.motion.popupSwitchExit': 900}, {}),
                         ['Tokens.motion.popupSwitchExit'])

    # Each rule on a seed it exists to stop, and on lines it must let through.
    def test_each_rule_fires_on_its_seeded_violation(self):
        table = {'Tokens.motion.enter': 200, 'Tokens.motion.exit': 120, 'Tokens.motion.moveSmall': 150}
        seeds = {
            'raw duration': ['NumberAnimation { duration: 250 }', 'property int animationDuration: 300',
                             'Behavior on x { animation: A.createObject(this, { duration: 180 }) }',
                             'duration: Tokens.motion.moveSmall.duration * 2',
                             'property int fadeTime: 250\nNumberAnimation { duration: root.fadeTime }',
                             'property int fadeTime: root.slow ? 400 : 250\nNumberAnimation { duration: root.fadeTime }',
                             'readonly property int shownFor: root.failed ? Tokens.motion.enter.duration : (1000)\nNumberAnimation { duration: shownFor }',
                             'property int fadeTime: root.slow\n    ? Tokens.motion.enter.duration\n    : 250\nNumberAnimation { duration: root.fadeTime }',
                             'property int fadeTime: root.slow ? Tokens.motion.enter.duration * 2 : 0\nNumberAnimation { duration: root.fadeTime }'],
            'raw easing': ['easing.type: Easing.OutCubic', 'easing.bezierCurve: [0.2, 0, 0, 1, 1, 1]'],
            'fade on a travel token': ['Behavior on opacity { animation: Tokens.motion.enter.numberAnimation.createObject(this) }',
                                       'Behavior on color {\n ColorAnimation { duration: Tokens.motion.moveSmall.duration }\n}',
                                       'NumberAnimation { target: row; property: "opacity"; duration: Tokens.motion.move.duration }',
                                       'add: Transition {\n animations: [Tokens.motion.move.numberAnimation.createObject(this, {\n  properties: "opacity,scale"\n })]\n}',
                                       'Anim {\n property: "opacity"\n motion: Tokens.motion.release\n}',
                                       'Behavior on border.color { animation: Tokens.motion.move.colorAnimation.createObject(this) }',
                                       'NumberAnimation on opacity { duration: Tokens.motion.move.duration }',
                                       'Tokens.motion.move.numberAnimation.createObject(this, {\n to: Math.max(a, b),\n property: "opacity"\n})'],
            'no easing': ['NumberAnimation { property: "x"; duration: Tokens.motion.move.duration }',
                          'Behavior on x {\n NumberAnimation {}\n}', 'OpacityAnimator { duration: Tokens.motion.exit.duration }',
                          'NumberAnimation { duration: Tokens.motion.move.duration; easing.type: Tokens.motion.move.type }',
                          'NumberAnimation {\n id: fade\n easing.type: Tokens.motion.move.type\n easing.bezierCurve: Tokens.motion.move.bezierCurve\n}'],
            'scale from 0': ['NumberAnimation { property: "scale"; from: 0; to: 1 }',
                             'NumberAnimation on scale {\n from: 0.0\n}',
                             'Item {\n scale: root.shown ? 1 : 0\n Behavior on scale { NumberAnimation {} }\n}',
                             'ScaleAnimator { target: card; from: 0; to: 1 }',
                             'ParallelAnimation { NumberAnimation { properties: "xScale,yScale"; from: 0 } }'],
            'exit slower than entry': [
                'Popup {\n enter: Transition { NumberAnimation { duration: Tokens.motion.exit.duration } }\n'
                ' exit: Transition { NumberAnimation { duration: Tokens.motion.enter.duration } }\n}',
                'Item {\n Popup {\n  enter: Transition { NumberAnimation { duration: Tokens.motion.exit.duration } }\n'
                '  exit: Transition { NumberAnimation { duration: Tokens.motion.enter.duration } }\n }\n'
                ' Popup {\n  enter: Transition {}\n  exit: Transition {}\n }\n}',
                'ListView {\n add: Transition { NumberAnimation { duration: Tokens.motion.moveSmall.duration } }\n'
                ' remove: Transition { NumberAnimation { duration: Tokens.motion.enter.duration } }\n}',
                'duration: root.shown ? Tokens.motion.moveSmall.duration : Tokens.motion.enter.duration',
                'duration: !popup.open ? Tokens.motion.enter.duration : Tokens.motion.exit.duration'],
            'see-through overlay': ['ScrollEdgeFade {\n color: Appearance.colors.colLayer1\n}',
                                    'fadeColor: Tokens.seeThrough.surfaceContainerLow',
                                    'GradientStop { position: 1; color: Appearance.colors.colSurfaceContainerHigh }'],
            'text in a line\'s colour': ['StyledText {\n color: root.dim ? Tokens.color.onSurface\n  : Tokens.color.outlineVariant\n}',
                                       'component End: CounterText { color: Tokens.color.outline }',
                                       'TextField { placeholderTextColor: root.failed ? Tokens.color.error : Tokens.color.outline }'],
            'links in Qt\'s blue': ['textFormat: Text.MarkdownText', 'textFormat: root.rich ? Text.MarkdownText : Text.PlainText'],
            'end-4 colour': ['color: Appearance.colors.colSubtext', 'property color c: Appearance?.colors.colPrimary ?? Tokens.color.primary'],
            'end-4 scheme colour': ['color: Appearance.m3colors.m3primary', 'visible: Appearance.m3colors.darkmode'],
            'end-4 rounding': ['radius: Appearance.rounding.small', 'radius: Appearance?.rounding.full ?? 9999'],
            'end-4 motion': ['animation: Appearance.animation.elementMoveFast.numberAnimation.createObject(this)',
                             'easing.bezierCurve: Appearance?.animationCurves.calm'],
            'hex colour': ['color: "#ff0000"'],
            'Qt.rgba colour': ['color: Qt.rgba(0, 0, 0, 0.5)'],
            'named colour': ['border.color: "black"', 'color: root.on ? "white" : Tokens.color.primary'],
            'numeric radius': ['radius: 4', 'text: "a // b"; radius: 4', 'topRadius: root.first ? Tokens.shape.large : 4', 'property real targetRadius: 0',
                               'property real corner: 12\nRectangle { radius: root.corner }', 'cornerSize: 6'],
            'numeric gap': ['spacing: 2', 'columnSpacing: root.dense ? 0 : 4'],
            'font axes without opsz': ['font.variableAxes: Appearance.font.variableAxes.title', 'font {\n variableAxes: ({})\n}',
                                       'onCompleted: label.font.variableAxes = { "wght": 500 }'],
            'letter spacing by hand': ['font.letterSpacing: 0.5', 'font {\n letterSpacing: -1\n}'],
            'numeric margin': ['anchors.margins: 8', 'Layout.leftMargin: 4', 'padding: root.dense ? 0 : 10', 'leftPadding: -2',
                               'anchors.topMargin: 0.5', 'property real pad: 6\nItem { padding: root.pad }',
                               'Layout.leftMargin: root.gap + 2', 'topMargin: a ? 0 : (c + 1)', 'padding: x ? (4) : 0',
                               'bottomMargin: row.implicitHeight + 16'],
        }
        clean = ['NumberAnimation { duration: Tokens.motion.moveSmall.duration; easing.type: Tokens.motion.moveSmall.type; easing.bezierCurve: Tokens.motion.moveSmall.bezierCurve }',
                 'Behavior on opacity { animation: Tokens.motion.standard.fastEffects.numberAnimation.createObject(this) }',
                 'Behavior on opacity { animation: Tokens.motion.exit.numberAnimation.createObject(this) }',
                 'Behavior on x { animation: Tokens.motion.move.numberAnimation.createObject(this) }',
                 'NumberAnimation {\n id: fade\n easing.type: Tokens.motion.move.type\n easing.bezierCurve: Tokens.motion.move.bezierCurve\n}\nfunction go() { fade.duration = Tokens.motion.move.duration; }',
                 'Tokens.motion.move.numberAnimation.createObject(this, {\n property: "x"\n})',
                 'Tokens.motion.exit.numberAnimation.createObject(this, {\n property: "opacity"\n})',
                 'NumberAnimation { property: "opacity"; duration: root.pressed ? Tokens.motion.press.settle : 0; easing.type: Tokens.motion.press.type; easing.bezierCurve: Tokens.motion.press.bezierCurve }',
                 'duration: Tokens.motion.enter.duration', 'duration: parseFloat(data.format?.duration) || 0',
                 'easing.type: Easing.BezierSpline', 'easing.bezierCurve: Tokens.motion.exit.bezierCurve',
                 'NumberAnimation { property: "scale"; from: 0.95; to: 1; duration: Tokens.motion.enter.duration; easing.type: Tokens.motion.enter.type; easing.bezierCurve: Tokens.motion.enter.bezierCurve }', 'NumberAnimation { property: "opacity"; from: 0; duration: Tokens.motion.exit.duration; easing.type: Tokens.motion.exit.type; easing.bezierCurve: Tokens.motion.exit.bezierCurve }',
                 'ParallelAnimation {\n NumberAnimation { property: "scale"; from: 0.95; duration: Tokens.motion.enter.duration; easing.type: Tokens.motion.enter.type; easing.bezierCurve: Tokens.motion.enter.bezierCurve } NumberAnimation { property: "opacity"; from: 0; duration: Tokens.motion.exit.duration; easing.type: Tokens.motion.exit.type; easing.bezierCurve: Tokens.motion.exit.bezierCurve }\n}',
                 'property string durationText: Math.floor(secs / 60)', 'coverTint: Tokens.seeThrough.surfaceContainer',
                 'scale: root.shown ? 1 : 0',
                 'Popup {\n enter: Transition { NumberAnimation { duration: Tokens.motion.enter.duration; easing.type: Tokens.motion.enter.type; easing.bezierCurve: Tokens.motion.enter.bezierCurve } }\n'
                 ' exit: Transition { NumberAnimation { duration: Tokens.motion.exit.duration; easing.type: Tokens.motion.exit.type; easing.bezierCurve: Tokens.motion.exit.bezierCurve } }\n}',
                 'duration: root.shown ? Tokens.motion.enter.duration : Tokens.motion.exit.duration',
                 'fadeColor: Tokens.color.surfaceContainer', 'ScrollEdgeFade {\n color: Tokens.color.surfaceContainerLow\n}',
                 'GradientStop { position: 0; color: Tokens.color.surface }',
                 'color: Tokens.seeThrough.surfaceContainer', 'color: "transparent"', 'color: root.tone === "ok" ? Tokens.color.success : Tokens.color.error',
                 'textFormat: Text.StyledText',
                 'MaterialSymbol { color: Tokens.color.outline }', 'TextField { border.color: Tokens.color.outline }',
                 'StyledText {\n color: Tokens.color.subtext\n Rectangle { color: Tokens.color.outlineVariant }\n}',
                 'radius: height / 2', 'buttonRadius: root.player?.isPlaying ? Tokens.shape.large : implicitHeight / 2',
                 'radius: Tokens.shape.full // not Appearance.rounding.full', 'source: "https://example.org//x"',
                 'axes: Appearance.font.variableAxes.title', 'anchors.margins: 0', 'padding: Appearance.sizes.rowPadding', 'Layout.topMargin: root.first ? Appearance.sizes.rowPadding : 0',
                 'anchors.leftMargin: Appearance.sizes.rowPadding * 2', 'rightMargin: (root.workaround && root.right) * -1',
                 'rightPadding: clear.width + 2 * clear.anchors.rightMargin', 'topMargin: root.height - 0',
                 'property real rightMargin: index < widths.length - 1 ? root.gap : 0', 'rightMargin: near ? 0 : (1 - at) * width', 'duration: Tokens.motion.move.duration',
                 '/* color: "#ff0000" */', 'spacing: 0', 'spacing: Tokens.space.connectedGap', 'spacing: root.segmented ? Tokens.space.connectedGap : 0',
                 'property real corner: Tokens.shape.large\nRectangle { radius: root.corner }',
                 'property int fadeTime: root.rows?.length > 1 ? Tokens.motion.enter.duration : 0\nNumberAnimation { duration: root.fadeTime; easing.type: Tokens.motion.enter.type; easing.bezierCurve: Tokens.motion.enter.bezierCurve }',
                 'const edgeInset = Config.options.bar.cornerStyle === 1 ? Appearance.sizes.hyprlandGapsOut : 0;']
        self.assertEqual(lint('modules/common/functions/ColorUtils.qml', 'return Qt.rgba(c.r, c.g, c.b, a);', table), [],
                         'a file is exempt from a rule it is the source of')
        self.assertEqual({f[1] for f in lint('modules/common/functions/ColorUtils.qml', 'color: "#ff0000"', table)}, {'hex colour'},
                         'and only from that rule')
        wait = 'property int shownFor: root.failed ? 10000 : 1000\nPauseAnimation { duration: root.shownFor }'
        self.assertEqual(lint('ReloadPopup.qml', wait, table), [], 'a wait named in WAITS is not a motion\'s time')
        self.assertEqual({f[1] for f in lint('ReloadPopup.qml', wait.replace('shownFor', 'fadeTime'), table)}, {'raw duration'},
                         'and only the property it names')
        silent = {rule: [s for s in lines if rule not in {f[1] for f in lint('seed.qml', s, table)}]
                  for rule, lines in seeds.items()}
        self.assertEqual({rule: lines for rule, lines in silent.items() if lines}, {}, 'a rule missed its seed')
        self.assertEqual({rule for rule, *_ in RULES}, set(seeds), 'every rule has a seed')
        self.assertEqual([f for s in clean for f in lint('clean.qml', s, table)], [])
        solid = ['ScrollEdgeFade {\n color: Appearance.colors.colLayer1Base\n}', 'GradientStop { position: 0; color: "black" }']
        self.assertEqual([f for s in solid for f in lint('clean.qml', s, table) if f[1] == 'see-through overlay'], [],
                         'a solid colour or a mask\'s black is not see-through')

if __name__ == '__main__':
    unittest.main()
