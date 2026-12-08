"""Ponto de entrada (executável do PyInstaller ou python -P opensees_interface.py [modelo.$2k])."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from interface.app import main  # noqa: E402

if __name__ == "__main__":
    main()
