import sys
from pathlib import Path

# Lets `pytest` run from a fresh clone without `pip install -e .`.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
