from __future__ import annotations

import os
import sys
from pathlib import Path

if __package__ in {None, ""}:
    sys.path.insert(0, os.fspath(Path(__file__).resolve().parents[1]))

from app.cli.main import main as cli_main


def main() -> None:
    cli_main()


if __name__ == "__main__":
    main()
