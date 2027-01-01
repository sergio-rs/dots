#!/usr/bin/env python3
"""Every text the shell shows has its Spanish from Spain in translations/es_ES.json, and the file has nothing else.

A text is written in English, where it's shown: Translation.tr("Pick a folder"). Beside those are the texts that reach
tr() or Translation.said() from elsewhere: the format of a date with names in it (Translation.date), what a keybind says
it does (keybinds.lua), and what the shell's scripts answer, notify and ask, whose values are the text's %1, %2.
A key "Home|folder" is tr("Home", "folder"): one of the two meanings of "Home".
Run with: python3 tests/run.py translations
"""
import ast
import json
import re
import unittest
from collections import Counter
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[1] / 'dots/.config'
SHELL = CONFIG / 'quickshell/ii'
SPANISH = SHELL / 'translations/es_ES.json'

# tr() on a variable: the file and what it's given, and the pattern the texts it can be have in the file they're in
VARIABLES = {
    ('modules/ii/bar/homeserver/HomeserverPopup.qml', 'area.label'): ('modules/common/ForkConfig.qml', r'\blabel: "([^"]+)"'),
    ('modules/ii/bar/homeserver/HomeserverPopup.qml', 'row.label'): ('modules/common/ForkConfig.qml', r'\blabel: "([^"]+)"'),
    ('modules/ii/sidebarRight/calendar/CalendarMonth.qml', 'modelData.day'): ('modules/ii/sidebarRight/calendar/calendar_layout.js', r"day: '(\w+)'"),
    ('services/LauncherSearch.qml', 'action.name'): ('../../hypr/hyprland/scripts/hyprlayout.py', r'\{"name": "([A-Z]\w+)"'),
    ('modules/ii/cheatsheet/CheatsheetKeybindsCategory.qml', 'root.group.name'): ('services/HyprlandKeybinds.qml', r'"(Other)"'),
    ('modules/ii/cheatsheet/CheatsheetKeybindsCategory.qml', 'bindLine.modelData.text'): None,  # keybinds() below
    ('modules/settings/SettingsSearch.qml', 'text.text'): None,  # the settings pages' own, which are in their tr()
    ('services/Translation.qml', 'message'): None,  # what scripts say, below
    ('services/Translation.qml', 'found.text'): None,
    ('services/Translation.qml', 'format'): None,  # Translation.date's, below
}


class Unknown(Exception):
    pass


# --- The shell's own code -------------------------------------------------------------------------------------------

def parts(expression):
    """The expression cut where its nesting and its strings leave it at the top: (operator before, text) each."""
    found, operator, start, depth, i = [], '', 0, 0, 0
    while i < len(expression):
        char = expression[i]
        if char in '"\'`':
            i += 1
            while expression[i] != char:
                i += 2 if expression[i] == '\\' else 1
        elif char in '([{':
            depth += 1
        elif char in ')]}':
            depth -= 1
        elif depth == 0:
            token = next((token for token in ('??', '||', '?.', '?', ':', '+', ',') if expression.startswith(token, i)), '')
            if token and token != '?.':
                found.append((operator, expression[start:i].strip()))
                operator, start = token, i + len(token)
            i += max(len(token) - 1, 0)
        i += 1
    return found + [(operator, expression[start:].strip())]


ESCAPES = {'n': '\n', 't': '\t', 'r': '\r', '\n': ''}


def literal(text):
    """What a JavaScript string literal says, its escapes read."""
    def escape(match):
        said = match[1]
        return chr(int(re.sub(r'[ux{}]', '', said), 16)) if len(said) > 1 else ESCAPES.get(said, said)
    return re.sub(r'\\(u\{[0-9a-fA-F]+\}|u[0-9a-fA-F]{4}|x[0-9a-fA-F]{2}|[^])'.replace('[^]', r'[\s\S]'), escape, text[1:-1])


def texts(expression):
    """Every text the expression can be: a literal, literals joined with +, either side of a ternary or a ??."""
    expression = expression.strip()
    if re.fullmatch(r'''"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`(?:[^`\\$]|\\.|\$(?!\{))*`''', expression, re.S):
        return [literal(expression)]
    if expression.startswith('(') and len(parts(expression)) == 1 and expression.endswith(')'):
        return texts(expression[1:-1])
    pieces = parts(expression)
    operators = [operator for operator, _ in pieces]
    if '?' in operators:
        first = operators.index('?')
        depth = 0
        for at in range(first, len(pieces)):
            depth += {'?': 1, ':': -1}.get(operators[at], 0)
            if depth == 0:
                join = lambda some: ''.join((operator if i else '') + text for i, (operator, text) in enumerate(some))
                return texts(join(pieces[first:at])) + texts(join(pieces[at:]))
    if '??' in operators or '||' in operators:
        return [text for _, piece in pieces for text in texts(piece) if text]
    if len(pieces) > 1 and set(operators[1:]) == {'+'}:
        joined = ['']
        for _, piece in pieces:
            joined = [start + end for start in joined for end in texts(piece)]
        return joined
    raise Unknown(expression)


def calls(source, name):
    """Each call of Translation's `name` outside a comment: its line and its arguments."""
    for match in re.finditer(rf'\b(?:Translation|root)\.{name}\(', source):
        if re.search(r'(^|\s)//', source[source.rfind('\n', 0, match.start()) + 1:match.start()]):
            continue
        depth, i = 1, match.end()
        while depth:
            if source[i] in '"\'`':
                quote, i = source[i], i + 1
                while source[i] != quote:
                    i += 2 if source[i] == '\\' else 1
            depth += {'(': 1, ')': -1}.get(source[i], 0)
            i += 1
        arguments = ['']
        for operator, piece in parts(source[match.end():i - 1]):
            if operator == ',':
                arguments.append('')
                operator = ''
            arguments[-1] += f'{operator} {piece} ' if operator else piece
        yield source.count('\n', 0, match.start()) + 1, arguments


def shell_texts():
    """The texts of the shell's QML and JavaScript, each with where it is, and the calls whose text can't be read."""
    found, unread = {}, []
    for path in sorted(path for path in SHELL.rglob('*') if path.suffix in ('.qml', '.js', '.mjs')):
        name, source = str(path.relative_to(SHELL)), path.read_text()
        translation = name == 'services/Translation.qml'
        for line, arguments in calls(source, 'tr'):
            where = f'{name}:{line}'
            if translation and arguments[0] not in ('message', 'format', 'found.text'):
                continue
            try:
                said = texts(arguments[0])
                sense = '|' + literal(arguments[1]) if len(arguments) > 1 else ''
                for text in said:
                    found.setdefault(text + sense, where)
            except Unknown:
                variable = re.sub(r'\s*\?\?\s*""\s*$', '', arguments[0]).strip()
                if (name, variable) not in VARIABLES:
                    unread.append(f'{where}: tr({arguments[0]})')
                elif VARIABLES[name, variable]:
                    file, pattern = VARIABLES[name, variable]
                    for text in re.findall(pattern, (SHELL / file).read_text()):
                        found.setdefault(text, file)
        if name.startswith('services/'):  # What a service says in its script's place, kept in English and translated as it shows
            for match in re.finditer(r'\b(?:error|reason): "(\w[^"]* [^"]*)"|\.fail\("\w+", "([^"]+)"\)|rror = "([^"]+)"', source):
                found.setdefault(next(filter(None, match.groups())), f'{name}:{source.count(chr(10), 0, match.start()) + 1}')
        for line, arguments in [] if translation else calls(source, 'date'):
            try:
                for text in texts(arguments[1]):
                    found.setdefault(text, f'{name}:{line}')
            except Unknown:
                pass  # The user's own format, from the settings
    return found, unread


# --- What comes from outside it -------------------------------------------------------------------------------------

def numbered(text):
    """A script's text with each of its values, "\\0" here, as %1, %2..."""
    count = iter(range(1, 10))
    return re.sub('\0', lambda _: f'%{next(count)}', text)


def worded(text):
    """Whether it's a text to read, not a name, a key, a state or an icon: more than a word, or one with a capital."""
    return bool(re.search(r'[a-z]', text)) and (' ' in text.strip() or text[:1].isupper())


def keybinds():
    """What the keybinds say they do, "Group: What it does", and what Hyprland's own scripts notify."""
    found = {}
    for path in sorted((CONFIG / 'hypr').rglob('*.lua')):
        for said in re.findall(r'\bdescription = "([^"]+)"', path.read_text()):
            group, colon, text = said.partition(': ')
            for part in (group, text) if colon else (said,):
                found.setdefault(part, f'{path.relative_to(CONFIG)}')
    return found


# A notify-send's options that take a word of their own; -A's is "id=Label"
OPTIONS = r'''(?:-a|-u|-i|-c|-t|--[a-z-]+=?)\s*(?:"[^"]*"|'[^']*'|\S+)'''


def notified():
    """The summary, the body and the buttons of each notify-send in the shell and Hyprland scripts."""
    found = {}
    for path in sorted([*(SHELL / 'scripts').rglob('*.sh'), *(CONFIG / 'hypr').rglob('*.sh'), *(CONFIG / 'hypr').rglob('*.lua')]):
        source = path.read_text().replace('\\"', '"').replace('\\\n', ' ')
        for line in source.split('\n'):
            if 'notify-send' not in line or line.lstrip().startswith(('#', '--')):
                continue
            for double, single in re.findall(rf'''"([^"]*)"|'([^']*)'|{OPTIONS}''', line.split('notify-send', 1)[1]):
                text = re.sub(r'^\w+=', '', double or single)
                text = numbered(re.sub(r'\$\{[^}]*\}|\$\([^)]*\)|\$\w+', '\0', text))
                if worded(re.sub(r'%\d', '', text)):
                    found.setdefault(text, str(path.relative_to(CONFIG)))
    return found


# In the Python scripts: the calls whose words are shown, the names a shown text is kept or answered under, and the
# functions that make one
SHOWN_CALLS = ('Failure', 'Unanswered', 'Refused', 'notify', 'ask_text', 'choose', 'choose_action', 'launch_app', 'set_busy')
SHOWN_NAMES = ('error', 'stopped', 'prompt', 'label', 'detail', 'title', 'subtitle', 'reason', 'entries', 'STATUS_TEXT', 'FATAL', 'ASKING')
SHOWN_FUNCTIONS = ('counted',)


def python_texts(node, names):
    """Every text the expression can be, a value in it "\\0": f-strings, joins, either side of an if or an or."""
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else ['\0']
    if isinstance(node, ast.JoinedStr):
        return [''.join(part.value if isinstance(part, ast.Constant) else '\0' for part in node.values)]
    if isinstance(node, ast.IfExp):
        return python_texts(node.body, names) + python_texts(node.orelse, names)
    if isinstance(node, ast.BoolOp):
        return [text for value in node.values for text in python_texts(value, names)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and any(isinstance(part, (ast.List, ast.ListComp)) for part in ast.walk(node)):
        return python_texts(node.left, names) + python_texts(node.right, names)  # A menu's entries
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return [left + right for left in python_texts(node.left, names) for right in python_texts(node.right, names)]
    if isinstance(node, (ast.Tuple, ast.List)):
        return [text for value in node.elts for text in python_texts(value, names)]
    if isinstance(node, ast.Dict):
        return [text for value in node.values for text in python_texts(value, names)]
    if isinstance(node, ast.Name) and node.id in names:
        return names[node.id]
    return ['\0']


def said_by_python():
    found = {}
    for path in sorted([*(SHELL / 'scripts').rglob('*.py'), *(CONFIG / 'hypr').rglob('*.py')]):
        if path.parent.name in ('demo', 'images'):  # Sample data, and what no one reads
            continue
        tree, shown, names = ast.parse(path.read_text(), str(path)), [], {}
        for node in tree.body:  # The menu entries of hyprlayout.py are constants
            if isinstance(node, ast.Assign) and path.name == 'hyprlayout.py':
                targets, values = (node.targets[0].elts, node.value.elts) if isinstance(node.targets[0], ast.Tuple) else (node.targets, [node.value])
                for target, value in zip(targets, values):
                    if isinstance(target, ast.Name) and isinstance(value, ast.Constant) and isinstance(value.value, str):
                        names[target.id] = [value.value]
        for node in ast.walk(tree):
            if isinstance(node, ast.Call) and getattr(node.func, 'id', getattr(node.func, 'attr', '')) in SHOWN_CALLS:
                shown += [*node.args, *(keyword.value for keyword in node.keywords)]
            if isinstance(node, ast.List) and node.elts and getattr(node.elts[0], 'value', '') == 'notify-send':
                shown += node.elts[1:]
            if isinstance(node, ast.keyword) and node.arg in SHOWN_NAMES:
                shown.append(node.value)
            if isinstance(node, ast.Dict):
                shown += [value for key, value in zip(node.keys, node.values) if isinstance(key, ast.Constant) and key.value in SHOWN_NAMES]
            if isinstance(node, ast.Assign) and any(getattr(target, 'id', '') in SHOWN_NAMES or isinstance(target, ast.Subscript)
                                                    and getattr(target.slice, 'value', '') in SHOWN_NAMES for target in node.targets):
                shown.append(node.value)
            if isinstance(node, ast.AugAssign) and getattr(node.target, 'id', '') in SHOWN_NAMES:
                shown.append(node.value)
            if isinstance(node, ast.For) and any(getattr(target, 'id', '') == 'label' for target in ast.walk(node.target)):
                shown.append(node.iter)
            if isinstance(node, ast.FunctionDef) and node.name in SHOWN_FUNCTIONS:
                shown += [inner.value for inner in ast.walk(node) if isinstance(inner, ast.Return)]
        for node in shown:
            for text in python_texts(node, names):
                text = re.sub(r'^\S+\s\s', '', text.removesuffix(' › '))  # A menu's emoji, which the shell draws as a symbol
                if worded(re.sub('\0', '', text)):
                    found.setdefault(numbered(text), f'{path.relative_to(CONFIG)}:{node.lineno}')
    return found


def qml():
    return [(str(path.relative_to(SHELL)), path.read_text()) for path in sorted(SHELL.rglob('*.qml'))]


def every_text():
    found, unread = shell_texts()
    for more in (keybinds(), notified(), said_by_python()):
        for text, where in more.items():
            found.setdefault(text, where)
    return found, unread


# --- The two sides --------------------------------------------------------------------------------------------------

def marks(text):
    """What a translation keeps: its values, its markup, its line breaks and its spaces at either end."""
    return Counter(re.findall(r'%\d|</?(?:a|b|br|code|font|i|tt|u)\b[^<>]*>|\n', text)) + Counter({'space before': text[:1] == ' ', 'space after': text[-1:] == ' '})


def problems(found, spanish):
    quoted = lambda text: json.dumps(text, ensure_ascii=False)
    said = []
    for text, where in found.items():
        if text not in spanish:
            said.append(f'{where}: no Spanish. Add to translations/es_ES.json:  {quoted(text)}: "…",')
    for text, translation in spanish.items():
        if text not in found:
            said.append(f'es_ES.json: the shell no longer has this text. Remove the line of {quoted(text)}')
        elif not translation.strip():
            said.append(f'es_ES.json: {quoted(text)} is empty')
        elif marks(text.split('|')[0] if re.search(r'\S\|\S', text) else text) != marks(translation):
            english, there = marks(text), marks(translation)
            missing = [quoted(mark) for mark in (english - there).elements()]
            extra = [quoted(mark) for mark in (there - english).elements()]
            said.append(f'es_ES.json: {quoted(text)} says {quoted(translation)}, '
                        + ' and '.join(filter(None, [missing and 'without ' + ', '.join(missing), extra and 'with an extra ' + ', '.join(extra)])))
    return said


class TranslationsLintTest(unittest.TestCase):
    def test_every_text_has_its_spanish_and_nothing_else_does(self):
        found, unread = every_text()
        self.assertEqual(unread, [], 'Texts this lint cannot read. Write the text in the tr() itself, or list the variable in VARIABLES')
        pairs = json.loads(SPANISH.read_text(), object_pairs_hook=list) if SPANISH.exists() else []
        twice = [text for text, count in Counter(text for text, _ in pairs).items() if count > 1]
        self.assertEqual(twice, [], 'es_ES.json has these twice')
        said = problems(found, dict(pairs))
        self.assertEqual(said, [], f'{len(said)} to fix:\n' + '\n'.join(said))

    def test_a_file_that_translates_imports_the_service(self):
        lacking = [name for name, source in qml() if not name.startswith('services/') and re.search(r'\bTranslation\.', source)
                   and not re.search(r'^import qs\.services$', source, re.M)]
        self.assertEqual(lacking, [], 'Add "import qs.services": Translation is not defined there')

    def test_nothing_is_decided_by_a_translated_text(self):
        compared = [f'{name}:{source.count(chr(10), 0, match.start()) + 1}' for name, source in qml()
                    for match in re.finditer(r'[!=]==?\s*Translation\.\w+\(|\bTranslation\.\w+\("[^"]*"\)\s*[!=]==?', source)]
        self.assertEqual(compared, [], 'Another language, or a change of it, makes these false. Compare a key, a state or the English words')

    def test_a_window_hyprland_knows_by_its_title_keeps_it_in_english(self):
        ruled = re.findall(r'\btitle = "([^"]+)"', (CONFIG / 'hypr/hyprland/rules.lua').read_text())
        for name in ('settings.qml', 'welcome.qml', 'killDialog.qml'):
            title = re.search(r'^    title: (.*?)(?: //.*)?$', (SHELL / name).read_text(), re.M)[1]
            self.assertRegex(title, r'^"[^"]+"$', f'{name}: rules.lua finds this window by its title, so write it out, with no Translation.tr()')
            self.assertTrue(any(re.fullmatch(rule, title.strip('"')) for rule in ruled if rule != '^()$'), f'{name}: no rule in rules.lua matches {title}')

    def test_it_reads_every_way_a_text_is_written(self):
        source = '''
            // Translation.tr("In a comment")
            text: Translation.tr("A \\"quoted\\" one\\nof two lines, \\u00e9")
            tip: busy ? Translation.tr(
                "Over " +
                'two lines') : `**${Translation.tr(`In a template`)}**`
            label: Translation.tr(open ? "Close it" : count > 1 ? ("Open " + "them") : "Open it")
            name: Translation.tr(root.name ?? "Untitled (%1)").arg(f(1, 2))
        '''
        read = []
        for _, arguments in calls(source, 'tr'):
            try:
                read += texts(arguments[0])
            except Unknown as unknown:
                read.append(f'? {unknown}')
        self.assertEqual(read, ['A "quoted" one\nof two lines, é', 'Over two lines', 'In a template', 'Close it', 'Open them', 'Open it', '? root.name'])

    def test_it_reads_what_the_scripts_say(self):
        answer = "f'no answer from {host}' if host else 'no ' + kind + ' token'"
        self.assertEqual([numbered(text) for text in python_texts(ast.parse(answer, mode='eval').body, {})], ['no answer from %1', 'no %1 token'])

    def test_a_notification_that_names_an_option_is_read(self):
        found = re.findall(rf'''"([^"]*)"|'([^']*)'|{OPTIONS}''', '''-a "Recorder" -i 'icon' "No region for --region" 'Now' --urgency=low''')
        self.assertEqual([double or single for double, single in found if double or single], ['No region for --region', 'Now'])

    def test_the_shell_translates_what_each_script_notifies_as(self):
        scripts = [*(SHELL / 'scripts').rglob('*.sh'), *(CONFIG / 'hypr').rglob('*.sh'), *(CONFIG / 'hypr').rglob('*.lua')]
        names = {name for path in scripts for line in path.read_text().replace('\\"', '"').split('\n') if 'notify-send' in line
                 for name in re.findall(r"""\s-a (?:"([^"]+)"|'([^']+)'|(\w+))""", line) for name in name if name}
        self.assertIn('Screenshot', names)
        said = re.search(r'list<string> scripts: (\[.*\])', (SHELL / 'services/Notifications.qml').read_text())[1]
        self.assertLessEqual(names, set(json.loads(said)))

    def test_it_says_what_to_change(self):
        found = {'Pick a folder': 'a.qml:1', '%1 of %2': 'a.qml:2', 'Home|folder': 'a.qml:3', 'Two\nlines': 'a.qml:4', '<b>Bold</b>': 'a.qml:5'}
        right = {'Pick a folder': 'Elige una carpeta', '%1 of %2': '%1 de %2', 'Home|folder': 'Carpeta personal', 'Two\nlines': 'Dos\nlíneas', '<b>Bold</b>': '<b>Negrita</b>'}
        self.assertEqual(problems(found, right), [])
        self.assertEqual(problems(found, {**right, '%1 of %2': '%1 de %1', 'Gone': 'Ya no'}), [
            'es_ES.json: "%1 of %2" says "%1 de %1", without "%2" and with an extra "%1"',
            'es_ES.json: the shell no longer has this text. Remove the line of "Gone"'])
        self.assertEqual(problems(found, {**right, 'Two\nlines': 'Dos líneas', '<b>Bold</b>': 'Negrita'}), [
            'es_ES.json: "Two\\nlines" says "Dos líneas", without "\\n"', 'es_ES.json: "<b>Bold</b>" says "Negrita", without "<b>", "</b>"'])
        del right['Pick a folder']
        self.assertEqual(problems(found, right), ['a.qml:1: no Spanish. Add to translations/es_ES.json:  "Pick a folder": "…",'])


if __name__ == '__main__':
    unittest.main()
