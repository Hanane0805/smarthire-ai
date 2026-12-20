#!/usr/bin/env python3
"""Initialise la base et charge le référentiel initial."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from app.init_db import init_db
from scripts.seed_referentiel import seed


def main():
    init_db()
    seed()


if __name__ == "__main__":
    main()
