"""Entry point for preparing the isolated SQLite demo database."""

from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.demo_bootstrap import main


if __name__ == "__main__":
    raise SystemExit(main())
