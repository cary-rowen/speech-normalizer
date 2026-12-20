"""Run the documented Python examples against the public API."""

import doctest
from pathlib import Path


def load_tests(loader, tests, pattern):
	root = Path(__file__).resolve().parents[1]
	for name in ("README.md", "docs/integration.md"):
		tests.addTests(doctest.DocFileSuite(str(root / name), module_relative=False, encoding="utf-8"))
	return tests
