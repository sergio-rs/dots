"""What a copied text is, for the clipboard's preview (clipboard.py): code and its language, a colour, or neither."""
import colorsys
import json
import re

# A line of code or of a shell: how it starts, what only code has in it, how it ends
CODE = re.compile(r"""^\s*(?:\$\ |\#!|//|/\*|</?\w|[}\])]|@\w+
    |(?:sudo|git|cd|ssh|curl|docker|npm|pip|pacman|yay|systemctl|chmod|mkdir)\ \S
    |(?:def|function)\ \w+\(|(?:const|let|var)\ \w+\ ?=|import\ [\w.]+$|from\ \S+\ import[ ]
    |"[^"]*":|[\w.-]+\ ?=\ ?\S|local\ \w+\ =|(?:done|fi|esac|end)$|[\w.]+\(.*\)$)
    |=>|[!=]=|&&|\|\||::|\w\(\)|\ --?[a-z][\w-]*(?:[\ =]|$)|\ \|\ \w|\$\{?[A-Za-z_]
    |;\ *(?:do|then)$|[{};\\]\s*$""", re.VERBOSE)
# What gives each language away, the surest first; its name is the one the shell's highlighter has for it (CodeView.qml)
LANGUAGES = [(name, re.compile(mark, re.MULTILINE)) for name, mark in (
    ('Python', r'\A#!.*python'),
    ('Bash', r'\A(?:#!.*sh\b|\$ )'),
    ('Diff', r'^(?:diff --git |@@ -\d)'),
    ('HTML', r'\A\s*<(?:!DOCTYPE html|!--|/?[a-z][\w-]*[\s>])'),
    ('XML', r'\A\s*<(?:\?xml|[A-Za-z][\w:.-]*[\s>])'),
    ('QML', r'^import (?:Qt\w*|Quickshell)\b|^\s*(?:property \w+ \w+:|anchors[.\s{])'),
    ('Python', r'^\s*(?:def \w+\(.*\).*:|class \w+.*:|from \S+ import |import [\w.]+(?: as \w+)?$|elif .*:|if .*:$|for .* in .*:$|print\()'),
    ('C++', r'^\s*#include\b|\bstd::|^\s*(?:int|void) \w+\(.*\) ?\{'),
    ('Rust', r'\bfn \w+.*\{|\blet mut |^use \w+::|^impl\b'),
    ('Go', r'^package \w+$|^func .*\{|\w := '),
    ('Java', r'\b(?:public|private) (?:static |final )*(?:class|void|int|String) '),
    ('SQL', r'^\s*(?:SELECT .+ FROM|SELECT\b.*$|INSERT INTO|UPDATE \w+ SET|CREATE TABLE|DELETE FROM) ?'),
    ('TypeScript', r'^\s*(?:export )?(?:interface|type) \w+.*[={]|\w\??: (?:string|number|boolean)\b'),
    ('JavaScript', r'\b(?:const|let|var) [\w{\[]|\bfunction\b.*\(|=>|\bconsole\.|^\s*(?:if|for|while) \(.*\) ?\{'),
    ('CSS', r'^\s*[.#@:]?[\w.:#-]+[^;({\n]*\{\s*(?:$|[\w-]+: )'),
    ('Lua', r'^\s*local \w+|\bthen$'),
    ('TOML', r'\A(?:#.*\n|\s)*\[[\w."-]+\]$'),
    ('Bash', r'^\s*(?:sudo|git|cd|ssh|curl|docker|npm|pip|pacman|yay|systemctl|chmod|mkdir|ls|cat|echo|export|for \w+ in|if \[|qs|python3?) ?|\$\{?\w|&&|\|\||\ --?[a-z]|\ \|\ \w'),
)]
NUMBER = r'\s*(-?\d+(?:\.\d+)?|-?\.\d+)'
COLOR = re.compile(rf'rgb\({NUMBER}(%?)[\s,]{NUMBER}(%?)[\s,]{NUMBER}(%?)\s*\)|hsl\({NUMBER}(?:deg)?[\s,]{NUMBER}%[\s,]{NUMBER}%\s*\)', re.IGNORECASE)


def looks_like_code(text):
    """Whether half of its lines read as code or a shell's."""
    lines = [line for line in text.splitlines()[:200] if line.strip()]
    return 2 * sum(bool(CODE.search(line)) for line in lines) >= max(1, len(lines))


def language(text):
    """The language of a text that is code, 'None' for one that can't be told, and '' for any other text."""
    if text.lstrip()[:1] in ('{', '['):
        try:
            if isinstance(json.loads(text), (dict, list)):
                return 'JSON'
        except (ValueError, RecursionError):
            pass
    if not looks_like_code(text):
        return ''
    if re.match(r'\s*[{\[]\s*(?:"[^"]*"\s*:|[{\[]|$)', text) and re.search(r'^\s*"[^"]*"\s*:', text, re.MULTILINE):
        return 'JSON'  # Cut short
    return next((name for name, mark in LANGUAGES if mark.search(text)), 'None')


def color(text):
    """A colour each way it is written, from its red, green and blue, None for any other text."""
    text = text.strip()
    short = re.fullmatch('#([0-9a-f]{3}|[0-9a-f]{6})', text, re.IGNORECASE)
    if short:
        digits = short[1] if len(short[1]) == 6 else ''.join(2 * digit for digit in short[1])
        return ways(*(int(digits[at:at + 2], 16) for at in (0, 2, 4)))
    found = COLOR.fullmatch(text) if len(text) < 100 else None
    if not found:
        return None
    if found[1]:
        return ways(*(float(found[at]) * 255 / (100 if found[at + 1] else 255) for at in (1, 3, 5)))
    hue, saturation, lightness = (float(found[at]) for at in (7, 8, 9))
    part = lambda percent: min(1, max(0, percent / 100))
    return ways(*(255 * one for one in colorsys.hls_to_rgb(hue % 360 / 360, part(lightness), part(saturation))))


def ways(*channels):
    red, green, blue = (min(255, max(0, round(channel))) for channel in channels)
    hue, lightness, saturation = colorsys.rgb_to_hls(red / 255, green / 255, blue / 255)
    return {'hex': f'#{red:02X}{green:02X}{blue:02X}', 'rgb': [red, green, blue], 'hsl': [round(360 * hue) % 360, round(100 * saturation), round(100 * lightness)]}
