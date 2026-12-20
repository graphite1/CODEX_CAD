"""Shared F geometry. Keep the current build.py ahead of the old one on sys.path."""

import sys
from pathlib import Path

folder = Path(__file__).resolve().parents[1] / "df06f"
sys.path.append(str(folder))
import duraforce_mk6r as drive
import kc_s603
import keeper
import plates
import shell
from alignment import TRAVEL

__all__ = ["TRAVEL", "drive", "kc_s603", "keeper", "plates", "shell"]

for module in (drive, kc_s603, keeper, plates, shell):
    if Path(module.__file__).resolve().parent != folder:
        raise ImportError(
            f"{module.__file__} is not the released F stock in {folder}. Use a clean PYTHONPATH."
        )
