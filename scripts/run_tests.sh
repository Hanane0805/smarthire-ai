#!/usr/bin/env bash
# Lance tous les tests backend
set -e
cd "$(dirname "$0")/../backend"
pytest -v --cov=app --cov-report=term-missing "$@"
