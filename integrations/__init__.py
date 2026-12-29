"""Optional connections to scholarly services, R, Jupyter and MCP. Nothing here is needed for basic use."""
import sys
from pathlib import Path

_scripts = str(Path(__file__).resolve().parents[1] / "scripts")
if _scripts not in sys.path:
    sys.path.insert(0, _scripts)
