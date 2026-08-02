import sys
from pathlib import Path

# Make the package importable when tests are run from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))