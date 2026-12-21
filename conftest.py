"""pytest configuration: add project root to sys.path so imports resolve."""
import sys
from pathlib import Path

# Allow `import backend.*` without installing the package.
sys.path.insert(0, str(Path(__file__).parent))
