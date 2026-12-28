"""The fork.json bin/dots init leaves for a choice of modules: every module's on-key written, only the chosen ones on."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))

from cli import checks, config as configs  # noqa: E402


def chosen(*names):
    fork = {}
    for module in checks.load_modules(config=configs.Config(REPO / 'no-config')):
        if module.on_key is None or module.on_key.kind != 'fork':
            continue
        *parents, key = module.on_key.path.split('.')
        node = fork
        for part in parents:
            node = node.setdefault(part, {})
        node[key] = module.name in names
    return fork
