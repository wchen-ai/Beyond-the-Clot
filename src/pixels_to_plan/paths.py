"""Default locations of the repository's data folders (all overridable on the command line).

The root is $P2P_ROOT if set, else the repository the package sits in (editable install, `pip install -e .`), else the
current working directory."""
import os
from pathlib import Path


def _root():
    if os.environ.get("P2P_ROOT"):
        return Path(os.environ["P2P_ROOT"]).resolve()
    repo = Path(__file__).resolve().parents[2]
    return repo if (repo / "knowledge").is_dir() else Path.cwd()


ROOT = _root()
TREE = ROOT / "knowledge" / "tree.json"
DEMO = ROOT / "demo"
SITE = ROOT / "docs"
